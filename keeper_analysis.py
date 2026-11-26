"""
keeper_analysis.py
------------------
Keeper liglerinde: rakiplerin muhtemelen TUTMAYACAGI (birakacagi) ama
benim takima faydali olabilecek oyunculari bulur.

Varsayim (TAHMIN, ayarlanabilir):
  - Her takim, secilen olcuye gore en degerli N oyuncusunu tutar
    (N = ligin max_keepers ayari).
  - Kalanlar havuza duser.
Gercek hayatta takimlar keeper maliyetine (draft turu), yasa ve
ihtiyaca da bakar; bu yuzden liste bir "aday listesi"dir, kesin degil.
"""

import pandas as pd

import player_values as pv


def rank_rosters(table, value_col):
    """
    Her takimin oyuncularini kendi icinde degerine gore siralar.
    'Takim ici sira' sutunu ekler (1 = takimin en degerlisi).
    """
    owned = table[table["roster_id"].notna()].copy()
    owned["Takim ici sira"] = (
        owned.groupby("roster_id")[value_col].rank(ascending=False, method="first").astype(int)
    )
    owned["Kadro"] = owned.groupby("roster_id")["player_id"].transform("count")
    return owned


def likely_released(table, my_roster_id, keepers, value_col):
    """Rakiplerin, ilk N disinda kalan (birakilmasi beklenen) oyunculari."""
    ranked = rank_rosters(table, value_col)
    others = ranked[ranked["roster_id"] != my_roster_id]
    return others[others["Takim ici sira"] > keepers]


def likely_kept(table, keepers, value_col):
    ranked = rank_rosters(table, value_col)
    return ranked[ranked["Takim ici sira"] <= keepers]


def fit_for_my_team(candidates, table, league, my_roster_id, keepers, value_col):
    """
    Her aday icin: benim takimima gelse o pozisyonda kacinci olur,
    ve benim "esik" oyuncumdan ne kadar iyi.

    Esik = o pozisyonda ilk 11'e giren son oyuncum (sabit + flex slotlar).
    Faydali = adayin degeri esigi geciyor ya da o pozisyonda yeterli oyuncum yok.
    """
    slots = pv.starter_slots(league)
    mine = table[table["roster_id"] == my_roster_id]

    out = candidates.copy()
    ranks, thresholds, gains = [], [], []
    for _, c in out.iterrows():
        my_pos = mine[mine["Poz"] == c["Poz"]][value_col].dropna().sort_values(ascending=False).tolist()
        need = slots.get(c["Poz"], 0)
        threshold = my_pos[need - 1] if need and len(my_pos) >= need else 0.0
        rank = 1 + sum(v > c[value_col] for v in my_pos)
        ranks.append(rank)
        thresholds.append(threshold)
        gains.append(c[value_col] - threshold)

    out["Benim pozisyonda sirasi"] = ranks
    out["Esigim"] = thresholds
    out["Katki"] = gains
    out["Faydali"] = out["Katki"] > 0
    return out.sort_values("Katki", ascending=False)
