"""
Kullanici Ozeti sayfasi: kullanicinin tum ligleri ve her ligdeki sirasi.
"""

import streamlit as st

import data_cache as dc

username = st.session_state.get("username", "").strip()
season = st.session_state.get("season", "").strip()

# ---------------------------------------------------------------------------
# Ana ekran: Kullanici Ozeti
# ---------------------------------------------------------------------------
st.title("Kullanici Ozeti")

if not username:
    st.info("Soldan bir Sleeper kullanici adi gir.")
    st.stop()

try:
    with st.spinner("Sleeper'dan veri cekiliyor..."):
        user, summary, standings = dc.load_user_summary(username, season)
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
    width="stretch",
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
            width="stretch",
        )

st.caption(
    "Siralama: galibiyet, sonra atilan puan. Tumen/ozel tiebreak kurali olan "
    "liglerde Sleeper uygulamasindaki siradan farkli olabilir."
)
