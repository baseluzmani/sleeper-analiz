"""
analysis.py
-----------
Ham API verisini tablolara (pandas DataFrame) ceviren hesaplamalar.

Arayuzden bagimsiz: bu fonksiyonlari Jupyter'de ya da bir test
scriptinde de kullanabilirsin.
"""

import pandas as pd

import sleeper_api as api


def _points(settings, key):
    """
    Sleeper puanlari iki alanda tutar: fpts=1981, fpts_decimal=64 -> 1981.64
    """
    whole = settings.get(key, 0) or 0
    decimal = settings.get(f"{key}_decimal", 0) or 0
    return whole + decimal / 100


def league_standings(league_id):
    """
    Bir ligin puan durumu tablosunu dondurur (1. siradan sonuncuya).

    Siralama kurali (TAHMIN): once galibiyet, sonra beraberlik, esitlikte
    atilan toplam puan. Sleeper cogu ligde boyle siralar, ancak tumen
    (division) ya da ozel tiebreak kurali olan liglerde uygulamadaki
    siralamadan farkli cikabilir.
    """
    users = api.get_league_users(league_id)
    rosters = api.get_league_rosters(league_id)

    # user_id -> takim adi / kullanici adi
    names = {}
    for u in users:
        team_name = (u.get("metadata") or {}).get("team_name")
        names[u["user_id"]] = {
            "display_name": u.get("display_name", "?"),
            "team_name": team_name or u.get("display_name", "?"),
        }

    rows = []
    for r in rosters:
        s = r.get("settings") or {}
        owner = names.get(r.get("owner_id"), {"display_name": "(sahipsiz)", "team_name": "(sahipsiz)"})
        rows.append(
            {
                "roster_id": r["roster_id"],
                "owner_id": r.get("owner_id"),
                "co_owners": r.get("co_owners") or [],
                "Takim": owner["team_name"],
                "Kullanici": owner["display_name"],
                "G": s.get("wins", 0),
                "M": s.get("losses", 0),
                "B": s.get("ties", 0),
                "Puan (PF)": round(_points(s, "fpts"), 2),
                "Yenilen (PA)": round(_points(s, "fpts_against"), 2),
                "Max Puan": round(_points(s, "ppts"), 2),
                "Seri": (r.get("metadata") or {}).get("streak", ""),
            }
        )

    df = pd.DataFrame(rows)
    if df.empty:
        return df

    df = df.sort_values(["G", "B", "Puan (PF)"], ascending=False).reset_index(drop=True)
    df.insert(0, "Sira", range(1, len(df) + 1))
    return df


def user_summary(username, season=None):
    """
    Kullanici Ozeti ekraninin verisi.

    Dondurur: (user, summary_df, standings_by_league)
      - user                : Sleeper kullanici bilgisi (sozluk)
      - summary_df          : her lig icin bir satir (sira, G-M, puan ...)
      - standings_by_league : {league_id: o ligin tam puan durumu}
    """
    if season is None:
        season = api.get_nfl_state()["league_season"]

    user = api.get_user(username)
    user_id = user["user_id"]
    leagues = api.get_user_leagues(user_id, season)

    summary_rows = []
    standings_by_league = {}

    for lg in leagues:
        lid = lg["league_id"]
        table = league_standings(lid)
        standings_by_league[lid] = table

        # Kullanicinin satirini bul (sahip ya da ortak sahip olabilir)
        mine = table[
            table.apply(lambda row: row["owner_id"] == user_id or user_id in row["co_owners"], axis=1)
        ]
        if mine.empty:
            continue
        me = mine.iloc[0]

        settings = lg.get("settings") or {}
        playoff_teams = settings.get("playoff_teams")
        summary_rows.append(
            {
                "league_id": lid,
                "Lig": lg.get("name"),
                "Takim Sayisi": lg.get("total_rosters"),
                "Sira": int(me["Sira"]),
                "G-M-B": f"{me['G']}-{me['M']}-{me['B']}",
                "Puan (PF)": me["Puan (PF)"],
                "PF Sirasi": int(table["Puan (PF)"].rank(ascending=False, method="min")[mine.index[0]]),
                "Playoff Hattinda": (me["Sira"] <= playoff_teams) if playoff_teams else None,
                "Seri": me["Seri"],
                "Tur": {0: "Redraft", 1: "Keeper", 2: "Dynasty"}.get(settings.get("type"), "?"),
                "Durum": lg.get("status"),
            }
        )

    summary_df = pd.DataFrame(summary_rows)
    if not summary_df.empty:
        summary_df = summary_df.sort_values("Sira").reset_index(drop=True)
    return user, summary_df, standings_by_league
