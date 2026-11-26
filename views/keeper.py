"""
Keeper Firsatlari sayfasi: keeper liglerinde rakiplerin birakmasi beklenen
ama benim takima faydali olabilecek oyuncular.
"""

import pandas as pd
import streamlit as st

import data_cache as dc
import keeper_analysis as ka
import player_values as pv

username = st.session_state.get("username", "").strip()
season = st.session_state.get("season", "").strip()

st.title("Keeper Firsatlari")
if not username:
    st.info("Soldan bir Sleeper kullanici adi gir.")
    st.stop()

try:
    with st.spinner("Ligler, kadrolar ve istatistikler yukleniyor..."):
        bundles = dc.load_leagues(username, season)
except Exception as e:
    st.error(f"Veri yuklenemedi: {e}")
    st.stop()

# Sleeper'da settings.type: 0 = redraft, 1 = keeper, 2 = dynasty
keeper_bundles = [b for b in bundles if (b["league"].get("settings") or {}).get("type") in (1, 2)]
if not keeper_bundles:
    st.warning("Bu sezon keeper/dynasty ligin yok.")
    st.stop()

names = [b["league"]["name"] for b in keeper_bundles]
choice = st.selectbox("Lig", names)
b = keeper_bundles[names.index(choice)]
league, table = b["league"], b["table"]
max_keepers = (league.get("settings") or {}).get("max_keepers") or 0

c1, c2, c3 = st.columns(3)
keepers = c1.number_input("Her takim kac oyuncu tutar?", 1, 40, int(max_keepers or 5),
                          help=f"Ligin ayari: {max_keepers}")
value_col = c2.selectbox("Deger olcusu", ["VORP", "PPG", "Toplam", "Son3"],
                         help="Takimlarin kimi tutacagini bu olcuye gore tahmin ediyoruz. VORP: pozisyonunun yedek seviyesine gore mac basi fazla puan; farkli pozisyonlari adil karsilastirir.")
only_useful = c3.toggle("Sadece takimima faydali olanlar", value=True)

positions = [p for p in pv.POSITION_ORDER if p in pv.league_positions(league)]
position = st.segmented_control("Pozisyon", ["Tumu"] + positions, default="Tumu") or "Tumu"

st.caption(
    f"Varsayim: her rakip, **{value_col}** olcusune gore en iyi **{keepers}** oyuncusunu tutar, gerisini birakir. "
    "Keeper maliyeti (draft turu) ve yas hesaba katilmiyor; liste bir aday listesidir."
)

released = ka.likely_released(table, b["my_roster_id"], keepers, value_col)
result = ka.fit_for_my_team(released, table, league, b["my_roster_id"], keepers, value_col)
if only_useful:
    result = result[result["Faydali"]]
if position != "Tumu":
    result = result[result["Poz"] == position]

st.metric("Aday oyuncu", len(result))
cols = ["Oyuncu", "Poz", "NFL", "Yas", "Sahip", "Takim ici sira", "Mac", "VORP", "PPG", "Son3", "Toplam",
        "Benim pozisyonda sirasi", "Esigim", "Katki"]
st.dataframe(
    result[cols].style.format(precision=2, subset=["VORP", "PPG", "Son3", "Toplam", "Esigim", "Katki"])
    .map(lambda v: "color: #1a9e4b; font-weight: 600" if v > 0 else "", subset=["Katki"]),
    hide_index=True, width="stretch", height=550,
    column_config={
        "Takim ici sira": st.column_config.NumberColumn(help="Sahibinin kadrosunda degere gore kacinci (1 = en iyi)"),
        "Benim pozisyonda sirasi": st.column_config.NumberColumn("Bende kacinci olur"),
        "Esigim": st.column_config.NumberColumn(help="O pozisyonda ilk 11'e giren son oyuncumun degeri"),
        "Katki": st.column_config.NumberColumn(help="Aday - esigim. Pozitifse ilk 11'imi guclendirir."),
    },
)

# Rakiplerin tahmini keeper listeleri
with st.expander("Rakiplerin tahmini keeper listeleri"):
    kept = ka.likely_kept(table, keepers, value_col)
    for owner, grp in kept.sort_values(["Sahip", "Takim ici sira"]).groupby("Sahip", sort=True):
        st.markdown(f"**{owner}**: " + ", ".join(f"{r.Oyuncu} ({r.Poz})" for r in grp.itertuples()))
