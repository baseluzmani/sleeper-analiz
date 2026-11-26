"""
app.py
------
Uygulamanin giris noktasi. Calistirmak icin:

    streamlit run app.py

Burada sadece (1) tum sayfalarin ortak kenar cubugu ve (2) sayfa
menusu (sekmeler) var. Her sayfanin kodu views/ klasorunde.
"""

import streamlit as st

import data_cache as dc

st.set_page_config(page_title="Sleeper Analiz", page_icon="🏈", layout="wide")

# ---------------------------------------------------------------------------
# Ortak kenar cubugu: kullanici adi ve sezon tum sayfalarda gecerli.
# key=... ile verilen degerler st.session_state'te saklanir, sayfalar
# oradan okur.
# ---------------------------------------------------------------------------
state = dc.load_state()
st.sidebar.title("🏈 Sleeper Analiz")
st.sidebar.caption(f"Sezon {state['season']} · Hafta {state['display_week']}")

st.session_state.setdefault("username", "baseluzmani")
st.session_state.setdefault("season", state["league_season"])
st.sidebar.text_input("Sleeper kullanici adi", key="username")
st.sidebar.text_input("Sezon", key="season")

if st.sidebar.button("Veriyi yenile"):
    st.cache_data.clear()

# ---------------------------------------------------------------------------
# Sayfalar (ustte sekme olarak gorunur)
# ---------------------------------------------------------------------------
pages = [
    st.Page("views/kullanici_ozeti.py", title="Kullanici Ozeti", icon="🏆", default=True),
    st.Page("views/waiver.py", title="Waiver", icon="🔍"),
    st.Page("views/keeper.py", title="Keeper Firsatlari", icon="🎯"),
]
st.navigation(pages, position="top").run()
