"""
app.py
------
Streamlit arayuzu. Calistirmak icin terminalde:

    streamlit run app.py

Tarayicida http://localhost:8501 acilir.
"""

import streamlit as st

import analysis
import sleeper_api as api

st.set_page_config(page_title="Sleeper Analiz", page_icon="🏈", layout="wide")


# st.cache_data: ayni girdiyle tekrar cagrilinca API'ye gitmeden onceki
# sonucu verir. ttl=600 -> 10 dakika sonra veriyi tazeler.
@st.cache_data(ttl=600, show_spinner=False)
def load_summary(username, season):
    return analysis.user_summary(username, season)


@st.cache_data(ttl=3600, show_spinner=False)
def load_state():
    return api.get_nfl_state()


# ---------------------------------------------------------------------------
# Kenar cubugu: girdiler
# ---------------------------------------------------------------------------
state = load_state()
st.sidebar.title("🏈 Sleeper Analiz")
st.sidebar.caption(f"Sezon {state['season']} · Hafta {state['display_week']}")

username = st.sidebar.text_input("Sleeper kullanici adi", value="baseluzmani")
season = st.sidebar.text_input("Sezon", value=state["league_season"])

if st.sidebar.button("Veriyi yenile"):
    st.cache_data.clear()

# ---------------------------------------------------------------------------
# Ana ekran: Kullanici Ozeti
# ---------------------------------------------------------------------------
st.title("Kullanici Ozeti")

if not username:
    st.info("Soldan bir Sleeper kullanici adi gir.")
    st.stop()

try:
    with st.spinner("Sleeper'dan veri cekiliyor..."):
        user, summary, standings = load_summary(username.strip(), season.strip())
except ValueError as e:  # kullanici bulunamadi
    st.error(str(e))
    st.stop()
except Exception as e:  # internet / API hatasi
    st.error(f"Sleeper API'ye ulasilamadi: {e}")
    st.stop()

st.subheader(f"{user.get('display_name')} · {season} sezonu")

if summary.empty:
    st.warning("Bu sezon icin lig bulunamadi.")
    st.stop()

# Ust kisimda ozet kartlar
c1, c2, c3 = st.columns(3)
c1.metric("Lig sayisi", len(summary))
c2.metric("Ortalama sira", f"{summary['Sira'].mean():.1f}")
in_playoffs = summary["Playoff Hattinda"].sum()
c3.metric("Playoff hattinda", f"{int(in_playoffs)} / {len(summary)}")

# Tum liglerin tek tablo ozeti
st.dataframe(
    summary.drop(columns=["league_id"]),
    hide_index=True,
    use_container_width=True,
    column_config={
        "Sira": st.column_config.NumberColumn(format="%d."),
        "Playoff Hattinda": st.column_config.CheckboxColumn(),
        "Puan (PF)": st.column_config.NumberColumn(format="%.2f"),
    },
)

# Her lig icin acilir puan durumu tablosu
st.markdown("### Lig puan durumlari")
for _, row in summary.iterrows():
    title = f"{row['Lig']} — {row['Sira']}. / {row['Takim Sayisi']}  ({row['G-M-B']})"
    with st.expander(title):
        table = standings[row["league_id"]]
        visible = table.drop(columns=["roster_id", "owner_id", "co_owners"])

        # Kullanicinin satirini vurgula
        my_rank = row["Sira"]
        st.dataframe(
            visible.style.apply(
                lambda r: ["background-color: rgba(255, 200, 0, 0.25)" if r["Sira"] == my_rank else "" for _ in r],
                axis=1,
            ).format(precision=2),
            hide_index=True,
            use_container_width=True,
        )

st.caption(
    "Siralama: galibiyet, sonra atilan puan. Tumen/ozel tiebreak kurali olan "
    "liglerde Sleeper uygulamasindaki siradan farkli olabilir."
)
