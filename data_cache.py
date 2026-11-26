"""
data_cache.py
-------------
Sayfalarin ortak kullandigi, Streamlit onbellekli veri yukleyiciler.

st.cache_data     : sonucu kopyalayarak saklar (kucuk/orta veriler icin)
st.cache_resource : tek bir nesneyi paylasir, kopyalamaz (15 MB oyuncu listesi icin)
ttl               : saniye cinsinden gecerlilik suresi, sonra yeniden ceker
"""

import pandas as pd
import streamlit as st

import analysis
import player_values as pv
import sleeper_api as api

RECENT_WEEKS = 3  # "Son3" sutunu icin kac hafta geriye bakilacak


@st.cache_data(ttl=3600, show_spinner=False)
def load_state():
    return api.get_nfl_state()


@st.cache_resource(ttl=6 * 3600, show_spinner=False)
def load_players():
    return api.get_all_players()


@st.cache_data(ttl=600, show_spinner=False)
def load_user_summary(username, season):
    return analysis.user_summary(username, season)


@st.cache_data(ttl=3600, show_spinner=False)
def load_stats(season, current_week):
    """Sezon toplami + son haftalar + bu haftanin projeksiyonu."""
    season_stats = api.get_season_stats(season)
    last_done = max(current_week - 1, 0)
    weeks = range(max(1, last_done - RECENT_WEEKS + 1), last_done + 1)
    recent = [api.get_week_stats(season, w) for w in weeks]
    projections = api.get_week_projections(season, current_week) if current_week else {}
    return season_stats, recent, projections


@st.cache_data(ttl=3600, show_spinner=False)
def load_trending():
    """{player_id: son 24 saatte eklenme sayisi}"""
    return {t["player_id"]: t["count"] for t in api.get_trending_players("add", 24, 200)}


@st.cache_data(ttl=600, show_spinner=False)
def load_leagues(username, season):
    """
    Kullanicinin her ligi icin bir 'paket':
      league, rosters, users, user_id, my_roster_id,
      table : o ligin puanlamasina gore TUM oyuncular + Sahip / Benim sutunlari
    """
    state = load_state()
    week = state["week"] if str(state["season"]) == str(season) else 0
    players = load_players()
    season_stats, recent, projections = load_stats(season, week)

    user = api.get_user(username)
    user_id = user["user_id"]
    bundles = []
    for league in api.get_user_leagues(user_id, season):
        lid = league["league_id"]
        rosters = api.get_league_rosters(lid)
        users = api.get_league_users(lid)
        owned = pv.ownership(rosters, users)
        mine = pv.my_roster_id(rosters, user_id)

        table = pv.build_player_table(league, players, season_stats, recent, projections)
        table["Sahip"] = table["player_id"].map(lambda pid: owned.get(pid, {}).get("Sahip"))
        table["roster_id"] = table["player_id"].map(lambda pid: owned.get(pid, {}).get("roster_id"))
        table["Benim"] = table["roster_id"] == mine

        bundles.append(
            {
                "league": league,
                "rosters": rosters,
                "users": users,
                "user_id": user_id,
                "my_roster_id": mine,
                "table": table,
            }
        )
    return bundles


def short_name(name, limit=14):
    """Uzun lig adlarini sutun basliklari icin kisalt."""
    return name if len(name) <= limit else name[: limit - 1] + "…"


def position_sort_key(series):
    order = {p: i for i, p in enumerate(pv.POSITION_ORDER)}
    return series.map(lambda p: order.get(p, 99))


def depth_flag(changes):
    """Depth chart degisimini ok isaretine cevir: +2 -> '⬆ 2', -1 -> '⬇ 1'"""
    def fmt(pid):
        d = changes.get(pid)
        if not d:
            return ""
        return f"⬆ {d}" if d > 0 else f"⬇ {-d}"
    return fmt


def empty_frame():
    return pd.DataFrame()
