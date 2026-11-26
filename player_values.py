"""
player_values.py
----------------
Oyunculari LIGIN KENDI PUANLAMASINA gore degerlendirir.

Neden lige gore? Ligler farkli puanlar: biri PPR (yakalama basina 1 puan),
digeri degil; IDP liglerinde savunma oyunculari da puan aliyor. Ayni oyuncu
bir ligde cok degerli, digerinde vasat olabilir.

Hesap basit: puan = toplam( istatistik x ligin o istatistige verdigi puan )
Ornek: 300 pas yardasi x 0.04 + 2 pas TD x 4 = 12 + 8 = 20 puan.
"""

import pandas as pd

# Lig kadrosundaki her slota hangi pozisyonlar girebilir
SLOT_ELIGIBLE = {
    "QB": {"QB"}, "RB": {"RB"}, "WR": {"WR"}, "TE": {"TE"},
    "K": {"K"}, "DEF": {"DEF"}, "DL": {"DL"}, "LB": {"LB"}, "DB": {"DB"},
    "FLEX": {"RB", "WR", "TE"},
    "WRRB_FLEX": {"RB", "WR"},
    "REC_FLEX": {"WR", "TE"},
    "SUPER_FLEX": {"QB", "RB", "WR", "TE"},
    "IDP_FLEX": {"DL", "LB", "DB"},
}

# Arayuzde pozisyonlari hep bu sirayla gosterelim
POSITION_ORDER = ["QB", "RB", "WR", "TE", "K", "DEF", "DL", "LB", "DB"]


def fantasy_points(stats, scoring):
    """Bir oyuncunun istatistiklerini ligin puanlamasiyla puana cevirir."""
    if not stats:
        return 0.0
    return sum(value * scoring[key] for key, value in stats.items() if key in scoring)


def league_positions(league):
    """Ligde kullanilabilen pozisyonlar. Orn. IDP liginde DL/LB/DB de var."""
    positions = set()
    for slot in league.get("roster_positions", []):
        positions |= SLOT_ELIGIBLE.get(slot, set())
    return positions


def starter_slots(league):
    """
    Her pozisyon icin kac oyuncu ilk 11'e girer (yaklasik).
    Sabit slotlar + o pozisyonu kabul eden flex slotlarin her biri icin +1.
    Orn: RB, RB, FLEX -> RB icin 3. (Flex'i her pozisyona saydigimiz icin
    biraz comert bir esik; "takima faydali mi" sorusunda yeterli.)
    """
    counts = {}
    for slot in league.get("roster_positions", []):
        for pos in SLOT_ELIGIBLE.get(slot, set()):
            counts[pos] = counts.get(pos, 0) + 1
    return counts


def main_position(player, allowed):
    """Oyuncunun bu ligde gecerli ana pozisyonu (yoksa None)."""
    for pos in player.get("fantasy_positions") or [player.get("position")]:
        if pos in allowed:
            return pos
    return None


def build_player_table(league, players, season_stats, recent_stats, projections, min_games=0):
    """
    Bir lig icin tum NFL oyuncularinin tablosu (sahiplik bilgisi haric).

    recent_stats : son birkac haftanin istatistik sozlukleri listesi
    Sutunlar: Oyuncu, Poz, NFL, Yas, DC, Sakatlik, Mac, Toplam, PPG, Son3, Proj
    """
    scoring = league.get("scoring_settings") or {}
    allowed = league_positions(league)
    rows = []

    for pid, p in players.items():
        if not p.get("team"):  # takimsiz (serbest/emekli) oyunculari atla
            continue
        pos = main_position(p, allowed)
        if pos is None:
            continue

        season = season_stats.get(pid) or {}
        games = season.get("gp") or 0
        total = fantasy_points(season, scoring)

        # Son haftalarda oynadigi maclarin ortalamasi (form gostergesi)
        recent_points = [
            fantasy_points(week.get(pid), scoring)
            for week in recent_stats
            if (week.get(pid) or {}).get("gp")
        ]
        recent_ppg = sum(recent_points) / len(recent_points) if recent_points else None
        proj = fantasy_points(projections.get(pid), scoring) if pid in projections else None

        if games < min_games and not proj:
            continue

        name = p.get("full_name") or f"{p.get('first_name', '')} {p.get('last_name', '')}".strip()
        if pos == "DEF":
            name = f"{p.get('first_name', '')} {p.get('last_name', '')} DEF".strip()

        rows.append(
            {
                "player_id": pid,
                "Oyuncu": name or pid,
                "Poz": pos,
                "NFL": p.get("team"),
                "Yas": p.get("age"),
                "DC": p.get("depth_chart_order"),
                "Sakatlik": p.get("injury_status") or "",
                "Mac": int(games),
                "Toplam": round(total, 1),
                "PPG": round(total / games, 2) if games else 0.0,
                "Son3": round(recent_ppg, 2) if recent_ppg is not None else None,
                "Proj": round(proj, 2) if proj is not None else None,
            }
        )

    table = pd.DataFrame(rows)
    if table.empty:
        return table
    # Tam sayi sutunlari (bos degerlere izin veren "Int64" tipi)
    table["Yas"] = table["Yas"].astype("Int64")
    table["DC"] = table["DC"].astype("Int64")
    return add_vorp(table, league)


def replacement_slots(league):
    """
    Ligdeki TUM takimlarin her pozisyonda toplam kac ilk-11 oyuncusu var.
    Flex slotlar, kabul ettigi pozisyonlara esit bolunur
    (orn. FLEX = RB/WR/TE -> her birine 1/3).
    """
    teams = league.get("total_rosters") or 10
    per_team = {}
    for slot in league.get("roster_positions", []):
        eligible = SLOT_ELIGIBLE.get(slot, set())
        if slot == "SUPER_FLEX":
            eligible = {"QB"}  # pratikte superflex'e hemen herkes QB koyar
        for pos in eligible:
            per_team[pos] = per_team.get(pos, 0) + 1 / len(eligible)
    return {pos: max(1, round(n * teams)) for pos, n in per_team.items()}


def add_vorp(table, league, min_games=3):
    """
    VORP (Value Over Replacement Player) = oyuncunun PPG'si - o pozisyonun
    "yedek seviyesi" PPG'si.

    Finans benzetmesi: getiriyi benchmark'a gore olcmek gibi. Bir kicker'in
    9 PPG'si ile bir WR'in 9 PPG'si ayni degerde degil; kicker'lar birbirine
    cok yakin puan alir, iyi WR bulmak ise zordur. VORP bunu duzeltir ve
    farkli pozisyonlari ayni olcekte karsilastirmamizi saglar.

    Yedek seviyesi = ligde ilk 11'lere giren son oyuncunun hemen arkasindaki
    oyuncu (orn. 10 takim x 2 RB -> 21. en iyi RB).
    """
    slots = replacement_slots(league)
    table["VORP"] = None
    for pos, n in slots.items():
        pool = table[(table["Poz"] == pos) & (table["Mac"] >= min_games)]["PPG"].sort_values(ascending=False)
        if pool.empty:
            continue
        replacement = pool.iloc[min(n, len(pool) - 1)]
        mask = table["Poz"] == pos
        table.loc[mask, "VORP"] = (table.loc[mask, "PPG"] - replacement).round(2)
    table["VORP"] = pd.to_numeric(table["VORP"])
    return table


def ownership(rosters, users):
    """
    {player_id: {"roster_id", "owner_id", "Sahip"}} sozlugu.
    Yedek (reserve/IR) ve taxi oyunculari da sahipli sayilir.
    """
    team_names = {}
    for u in users:
        team_names[u["user_id"]] = (u.get("metadata") or {}).get("team_name") or u.get("display_name", "?")

    owned = {}
    for r in rosters:
        owner_id = r.get("owner_id")
        info = {
            "roster_id": r["roster_id"],
            "owner_id": owner_id,
            "co_owners": r.get("co_owners") or [],
            "Sahip": team_names.get(owner_id, "(sahipsiz)"),
        }
        for pid in (r.get("players") or []) + (r.get("reserve") or []) + (r.get("taxi") or []):
            owned[pid] = info
    return owned


def my_roster_id(rosters, user_id):
    for r in rosters:
        if r.get("owner_id") == user_id or user_id in (r.get("co_owners") or []):
            return r["roster_id"]
    return None
