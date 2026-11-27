"""
keeper_analysis.py
------------------
Keeper liglerinde: her takimin muhtemel keeper'larini tahmin eder ve
takimlarin birakmak ZORUNDA kalacagi en degerli oyunculari listeler.

Iki kural destekleniyor:
  - "pozisyon": her takim her pozisyondan en fazla K oyuncu tutar
                (IEL / British Spitfires: K = 1, 8 pozisyon -> 8 keeper).
                Ornek: takimin 2 iyi WR'i varsa ikincisini birakmak zorunda.
  - "toplam"  : her takim, pozisyona bakmadan en degerli N oyuncusunu tutar.

Takimlar her pozisyonda secilen olcuye (varsayilan VORP) gore en iyisini
tutar varsayiyoruz. Keeper maliyeti (draft turu) ve yas hesaba katilmiyor.
"""

import pandas as pd

import player_values as pv


def mark_keepers(table, value_col, rule="pozisyon", per_position=1, total=10):
    """
    Sahipli oyunculara su sutunlari ekler:
      Poz ici sira : takim icinde, ayni pozisyonda kacinci (1 = en iyi)
      Takim ici sira: takim icinde, tum oyuncular arasinda kacinci
      Keeper       : True ise tahminen tutulacak
    """
    owned = table[table["roster_id"].notna()].copy()
    # Degeri olmayanlari (hic oynamamis vb.) en sona at
    owned["_v"] = owned[value_col].fillna(-999)

    owned["Poz ici sira"] = (
        owned.groupby(["roster_id", "Poz"])["_v"].rank(ascending=False, method="first").astype(int)
    )
    owned["Takim ici sira"] = (
        owned.groupby("roster_id")["_v"].rank(ascending=False, method="first").astype(int)
    )

    if rule == "pozisyon":
        owned["Keeper"] = owned["Poz ici sira"] <= per_position
    else:
        owned["Keeper"] = owned["Takim ici sira"] <= total
    return owned.drop(columns="_v")


def keeper_grid(marked, positions):
    """
    Takim x pozisyon tablosu: her hucrede o pozisyonda tutulan oyuncu(lar).
    """
    kept = marked[marked["Keeper"]]
    grid = {}
    for _, row in kept.iterrows():
        team = row["Sahip"]
        cell = f"{row['Oyuncu']} ({row['VORP']:+.1f})" if pd.notna(row["VORP"]) else row["Oyuncu"]
        grid.setdefault(team, {}).setdefault(row["Poz"], []).append(cell)

    rows = []
    for team, by_pos in grid.items():
        rows.append({"Takim": team, **{p: ", ".join(by_pos.get(p, ["—"])) for p in positions}})
    return pd.DataFrame(rows).sort_values("Takim").reset_index(drop=True)


def released_players(marked, my_roster_id, include_mine=False):
    """
    Keeper olmayan oyuncular. Her birine "yerine tutulan" bilgisini ekler:
    ayni takimda ayni pozisyonda keeper olan oyuncu (neden birakildigini gosterir).
    """
    kept = marked[marked["Keeper"]]
    blocker = (
        kept.groupby(["roster_id", "Poz"])["Oyuncu"].apply(lambda s: ", ".join(s)).to_dict()
    )
    out = marked[~marked["Keeper"]].copy()
    if not include_mine:
        out = out[out["roster_id"] != my_roster_id]
    out["Yerine tutulan"] = [blocker.get((r, p), "—") for r, p in zip(out["roster_id"], out["Poz"])]
    return out


def fit_for_my_team(candidates, table, league, my_roster_id, value_col):
    """
    Her aday icin: benim takimima gelse o pozisyonda kacinci olur,
    ve benim "esik" oyuncumdan ne kadar iyi.

    Esik = o pozisyonda ilk 11'e giren son oyuncum (sabit + flex slotlar).
    Faydali = adayin degeri esigi geciyor.
    """
    slots = pv.starter_slots(league)
    mine = table[table["roster_id"] == my_roster_id]

    out = candidates.copy()
    ranks, thresholds = [], []
    for _, c in out.iterrows():
        my_pos = mine[mine["Poz"] == c["Poz"]][value_col].dropna().sort_values(ascending=False).tolist()
        need = slots.get(c["Poz"], 0)
        thresholds.append(my_pos[need - 1] if need and len(my_pos) >= need else 0.0)
        ranks.append(1 + sum(v > (c[value_col] if pd.notna(c[value_col]) else -999) for v in my_pos))

    out["Bende kacinci olur"] = ranks
    out["Esigim"] = thresholds
    out["Katki"] = out[value_col] - out["Esigim"]
    out["Faydali"] = out["Katki"] > 0
    return out
