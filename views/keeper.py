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
settings = league.get("settings") or {}
max_keepers = settings.get("max_keepers") or 0
positions = [p for p in pv.POSITION_ORDER if p in pv.league_positions(league)]

# ---------------------------------------------------------------------------
# Kural ve olcu secimi
# ---------------------------------------------------------------------------
c1, c2, c3 = st.columns(3)
rule_label = c1.radio("Keeper kurali", ["Her pozisyondan 1", "Toplam N oyuncu"], horizontal=True,
                      help="Her pozisyondan 1: takim ayni pozisyondan iki oyuncu tutamaz (orn. 2 WR olmaz).")
rule = "pozisyon" if rule_label.startswith("Her") else "toplam"
if rule == "toplam":
    total = c2.number_input("N", 1, 40, int(max_keepers or 8), help=f"Ligin ayari: {max_keepers}")
else:
    total = len(positions)
    c2.metric("Takim basi keeper", len(positions), help=", ".join(positions))
value_col = c3.selectbox("Deger olcusu", ["VORP", "PPG", "Toplam", "Son3"],
                         help="Takimlarin kimi tutacagini bu olcuye gore tahmin ediyoruz. VORP: pozisyonunun "
                              "yedek seviyesine gore mac basi fazla puan; farkli pozisyonlari adil karsilastirir.")

marked = ka.mark_keepers(table, value_col, rule=rule, per_position=1, total=total)
st.caption(
    f"Varsayim: her takim **{value_col}** olcusune gore "
    + ("her pozisyondaki en iyi oyuncusunu tutar." if rule == "pozisyon" else f"en iyi **{total}** oyuncusunu tutar.")
    + " Keeper maliyeti (draft turu) ve yas hesaba katilmiyor; bu bir tahmindir."
)

# ---------------------------------------------------------------------------
# 1) Takimlarin olasi keeper'lari
# ---------------------------------------------------------------------------
st.subheader("Takimlarin olasi keeper'lari")
grid = ka.keeper_grid(marked, positions)
my_team = table.loc[table["roster_id"] == b["my_roster_id"], "Sahip"].dropna()
my_team = my_team.iloc[0] if not my_team.empty else None
st.dataframe(
    grid.style.apply(
        lambda r: ["background-color: rgba(255, 200, 0, 0.30)" if r["Takim"] == my_team else "" for _ in r], axis=1
    ),
    hide_index=True, width="stretch", height=min(40 + 35 * len(grid), 650),
)
st.caption("Parantez icindeki sayi VORP. Sari satir senin takimin.")

# ---------------------------------------------------------------------------
# 2) Birakilacak en degerli oyuncular
# ---------------------------------------------------------------------------
st.subheader("Birakilacak en degerli oyuncular")
f1, f2 = st.columns([3, 1])
position = f1.segmented_control("Pozisyon", ["Tumu"] + positions, default="Tumu") or "Tumu"
only_useful = f2.toggle("Sadece takimima faydali olanlar", value=False)

released = ka.released_players(marked, b["my_roster_id"])
result = ka.fit_for_my_team(released, table, league, b["my_roster_id"], value_col)
if only_useful:
    result = result[result["Faydali"]]
if position != "Tumu":
    result = result[result["Poz"] == position]
result = result.sort_values(value_col, ascending=False, na_position="last").head(150)

st.metric("Aday oyuncu", len(result))
cols = ["Oyuncu", "Poz", "NFL", "Yas", "Sahip", "Yerine tutulan", "Mac", "VORP", "PPG", "Son3", "Toplam",
        "Bende kacinci olur", "Katki"]
st.dataframe(
    result[cols].style.format(precision=2, subset=["VORP", "PPG", "Son3", "Toplam", "Katki"])
    .map(lambda v: "color: #1a9e4b; font-weight: 600" if pd.notna(v) and v > 0 else "", subset=["Katki"]),
    hide_index=True, width="stretch", height=600,
    column_config={
        "Yerine tutulan": st.column_config.TextColumn(help="Ayni takimda bu pozisyonda keeper olarak tahmin edilen oyuncu"),
        "Bende kacinci olur": st.column_config.NumberColumn(help="Takimina gelse o pozisyonda kacinci olur"),
        "Katki": st.column_config.NumberColumn(help="Aday - ilk 11'ine giren son oyuncunun degeri. Pozitifse ilk 11'ini guclendirir."),
    },
)
