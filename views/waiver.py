"""
Waiver sayfasi: kullanicinin liglerinde bosta (sahipsiz) olan oyunculari
yan yana karsilastirir. Istersen kendi oyuncularini da tabloya ekler.
"""

import pandas as pd
import streamlit as st

import data_cache as dc
import player_values as pv
import sleeper_api as api

username = st.session_state.get("username", "").strip()
season = st.session_state.get("season", "").strip()

st.title("Waiver")
if not username:
    st.info("Soldan bir Sleeper kullanici adi gir.")
    st.stop()

try:
    with st.spinner("Ligler, kadrolar ve istatistikler yukleniyor (ilk acilista ~20 sn)..."):
        bundles = dc.load_leagues(username, season)
        trending = dc.load_trending()
except Exception as e:
    st.error(f"Veri yuklenemedi: {e}")
    st.stop()

if not bundles:
    st.warning("Bu sezon icin lig bulunamadi.")
    st.stop()

dc_changes = api.depth_chart_changes(days=7)
dc_flag = dc.depth_flag(dc_changes)

# ---------------------------------------------------------------------------
# Kontroller
# ---------------------------------------------------------------------------
all_positions = sorted(
    {pos for b in bundles for pos in pv.league_positions(b["league"])},
    key=lambda p: pv.POSITION_ORDER.index(p) if p in pv.POSITION_ORDER else 99,
)
position = st.segmented_control("Pozisyon", ["Tumu"] + all_positions, default="RB")
position = position or "Tumu"

c1, c2, c3 = st.columns([1, 1, 2])
show_mine = c1.toggle("Takimimi goster", value=False, help="Kendi oyuncularini da tabloya ekler (sari satirlar).")
metric = c2.selectbox("Siralama olcusu", ["PPG", "Son3", "Proj", "VORP", "Toplam"],
                      help="PPG: sezon mac basi puan · Son3: son 3 haftanin ortalamasi · Proj: bu haftanin projeksiyonu · VORP: pozisyonunun yedek seviyesine gore fazla puan")
min_games = c3.slider("En az oynadigi mac", 0, 10, 1)

if api.depth_chart_history_days() < 2:
    st.caption("ΔDC (depth chart degisimi) icin en az 2 gunluk kayit gerekiyor; "
               "uygulama her gun acildikca birikecek.")


def filtered(table):
    """Pozisyon / mac filtresi + bosta olanlar (ve istenirse benimkiler)."""
    t = table[(table["Sahip"].isna()) | (show_mine & table["Benim"])]
    t = t[(t["Mac"] >= min_games) | t["Benim"]]
    if position != "Tumu":
        t = t[t["Poz"] == position]
    return t


def add_common_columns(t):
    t = t.copy()
    t["ΔDC"] = t["player_id"].map(dc_flag)
    t["Trend"] = t["player_id"].map(trending).fillna(0).astype(int)
    return t


tab_names = ["Ligleri karsilastir"] + [b["league"]["name"] for b in bundles]
tabs = st.tabs(tab_names)

# ---------------------------------------------------------------------------
# 1) Karsilastirma sekmesi: her oyuncu bir satir, her lig bir sutun grubu
# ---------------------------------------------------------------------------
with tabs[0]:
    st.caption("Her lig icin: **Durum** (Bosta / ⭐ Benim / sahibi) ve o ligin puanlamasina gore secilen olcu. "
               "Ayni oyuncu liglerin puanlamasi farkli oldugu icin farkli puan alabilir.")

    base_cols = ["player_id", "Oyuncu", "Poz", "NFL", "Yas", "DC", "Sakatlik"]
    merged = None
    league_cols = []
    for b in bundles:
        short = dc.short_name(b["league"]["name"])
        t = b["table"]
        # Bu ligde ilgilendigimiz oyuncular (bosta ya da benim)
        interest = filtered(t)
        part = interest[base_cols].copy()
        merged = part if merged is None else pd.concat([merged, part]).drop_duplicates("player_id")
        league_cols.append((short, t.set_index("player_id")))

    if merged is None or merged.empty:
        st.info("Bu filtrelerle oyuncu yok.")
    else:
        merged = add_common_columns(merged)
        status_cols, value_cols = [], []
        for short, t in league_cols:
            def status(pid, t=t):
                if pid not in t.index:
                    return "—"  # bu ligde bu pozisyon yok
                row = t.loc[pid]
                if row["Benim"]:
                    return "⭐ Benim"
                return "Bosta" if pd.isna(row["Sahip"]) else row["Sahip"]

            merged[f"{short}"] = merged["player_id"].map(status)
            merged[f"{short} {metric}"] = merged["player_id"].map(
                lambda pid, t=t: t.loc[pid, metric] if pid in t.index else None
            )
            status_cols.append(short)
            value_cols.append(f"{short} {metric}")

        # Siralama: oyuncunun bosta/benim oldugu liglerdeki en yuksek deger
        def best_value(row):
            vals = [row[v] for s, v in zip(status_cols, value_cols)
                    if row[s] in ("Bosta", "⭐ Benim") and pd.notna(row[v])]
            return max(vals) if vals else -1

        merged["_best"] = merged.apply(best_value, axis=1)
        merged = merged.sort_values("_best", ascending=False).head(200)
        show = merged[["Oyuncu", "Poz", "NFL", "Yas", "DC", "ΔDC", "Sakatlik", "Trend"]
                      + [c for pair in zip(status_cols, value_cols) for c in pair]]

        def color_status(v):
            if v == "Bosta":
                return "background-color: rgba(40, 180, 90, 0.20)"
            if v == "⭐ Benim":
                return "background-color: rgba(255, 200, 0, 0.30)"
            return "color: gray"

        st.dataframe(
            show.style.map(color_status, subset=status_cols).format(precision=2, subset=value_cols),
            hide_index=True, width="stretch", height=600,
        )

# ---------------------------------------------------------------------------
# 2) Lig sekmeleri: o ligin bosta oyunculari + pozisyon karsilastirmasi
# ---------------------------------------------------------------------------
for tab, b in zip(tabs[1:], bundles):
    with tab:
        league = b["league"]
        t = b["table"]
        slots = pv.starter_slots(league)

        # Pozisyon ozeti: benim en zayif ilk-11 oyuncum vs en iyi bostaki
        summary = []
        for pos in [p for p in pv.POSITION_ORDER if p in pv.league_positions(league)]:
            mine = t[t["Benim"] & (t["Poz"] == pos)].sort_values(metric, ascending=False)
            free = t[t["Sahip"].isna() & (t["Poz"] == pos) & (t["Mac"] >= min_games)].sort_values(metric, ascending=False)
            fixed_slots = league["roster_positions"].count(pos)  # sadece sabit slotlar
            weakest = mine.iloc[fixed_slots - 1] if fixed_slots and len(mine) >= fixed_slots else None
            best = free.iloc[0] if not free.empty else None
            summary.append({
                "Poz": pos,
                "Benim oyuncu sayisi": len(mine),
                "Ilk 11'deki en zayifim": f"{weakest['Oyuncu']} ({weakest[metric]})" if weakest is not None else "—",
                "En iyi bostaki": f"{best['Oyuncu']} ({best[metric]})" if best is not None else "—",
                "Fark": round(best[metric] - weakest[metric], 2)
                if best is not None and weakest is not None and pd.notna(best[metric]) and pd.notna(weakest[metric]) else None,
            })
        with st.expander("Pozisyon bazinda: bosta benimkinden iyisi var mi?", expanded=True):
            st.caption(f"Olcu: {metric}. Fark > 0 ise bosta, ilk 11'indeki en zayif oyuncundan daha iyi biri var.")
            st.dataframe(
                pd.DataFrame(summary).style.map(
                    lambda v: "color: #1a9e4b; font-weight: 600" if isinstance(v, (int, float)) and v > 0 else "",
                    subset=["Fark"],
                ).format(precision=2, subset=["Fark"]),
                hide_index=True, width="stretch",
            )

        view = add_common_columns(filtered(t)).sort_values(metric, ascending=False, na_position="last").head(200)
        cols = ["Oyuncu", "Poz", "NFL", "Yas", "DC", "ΔDC", "Sakatlik", "Mac", "Toplam", "PPG", "Son3", "Proj", "VORP", "Trend", "Benim"]
        st.dataframe(
            view[cols].style.apply(
                lambda r: ["background-color: rgba(255, 200, 0, 0.30)" if r["Benim"] else "" for _ in r], axis=1
            ).format(precision=2, subset=["Toplam", "PPG", "Son3", "Proj", "VORP"]),
            hide_index=True, width="stretch", height=550,
            column_config={"Benim": st.column_config.CheckboxColumn("⭐")},
        )
