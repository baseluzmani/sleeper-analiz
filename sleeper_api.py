"""
sleeper_api.py
--------------
Veri katmani: Sleeper API ile konusan TUM kod burada.

Fikir: Arayuz (app.py) hicbir zaman dogrudan URL cagirmaz, sadece bu
dosyadaki fonksiyonlari kullanir. Boylece API degisirse tek bir yeri
duzeltiriz.

Sleeper API belgeleri: https://docs.sleeper.com
Anahtar (API key) gerekmez, herkese acik bir API.
"""

import json
from datetime import date
from pathlib import Path

import requests

BASE_URL = "https://api.sleeper.app/v1"
SPORT = "nfl"

# Oyuncu listesinin ve gunluk depth chart kayitlarinin tutulacagi klasor
DATA_DIR = Path(__file__).parent / "data"
PLAYERS_DIR = DATA_DIR / "players"
DEPTH_DIR = DATA_DIR / "depth_charts"


# ---------------------------------------------------------------------------
# 1) Temel yardimci: tum istekler buradan gecer
# ---------------------------------------------------------------------------
def make_request(path, params=None):
    """
    Sleeper API'ye GET istegi atar ve JSON cevabini dondurur.

    path   : "/user/baseluzmani" gibi, BASE_URL'den sonraki kisim
    params : URL'e eklenecek ?anahtar=deger parametreleri (opsiyonel)

    Hata olursa (internet yok, kullanici bulunamadi vb.) Exception firlatir.
    Eski scriptlerdeki gibi None dondurmek yerine hata firlatiyoruz; cunku
    arayuz hatayi yakalayip kullaniciya anlamli bir mesaj gosterebilir.
    """
    url = f"{BASE_URL}{path}"
    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()  # 4xx / 5xx ise hata firlat
    return response.json()


# ---------------------------------------------------------------------------
# 2) Sezon / kullanici / lig
# ---------------------------------------------------------------------------
def get_nfl_state():
    """Su anki sezon ve hafta bilgisi. Orn: {'season': '2026', 'week': 12, ...}"""
    return make_request(f"/state/{SPORT}")


def get_user(username):
    """
    Kullanici adindan kullanici bilgisini getirir.
    Sleeper, olmayan kullanici icin hata yerine 'null' dondurur, bu yuzden
    None kontrolu yapiyoruz.
    """
    user = make_request(f"/user/{username}")
    if not user:
        raise ValueError(f"'{username}' adli Sleeper kullanicisi bulunamadi.")
    return user


def get_user_leagues(user_id, season):
    """Kullanicinin verilen sezondaki tum NFL ligleri (liste)."""
    return make_request(f"/user/{user_id}/leagues/{SPORT}/{season}") or []


def get_league(league_id):
    return make_request(f"/league/{league_id}")


def get_league_users(league_id):
    """Ligdeki kullanicilar (takim sahipleri)."""
    return make_request(f"/league/{league_id}/users") or []


def get_league_rosters(league_id):
    """
    Ligdeki tum takimlar (roster). Her roster'da:
      - owner_id, co_owners : takim sahibi
      - players, starters   : oyuncu ID listeleri
      - settings            : wins, losses, ties, fpts (puan) ...
      - metadata.record     : "WLWW..." seklinde mac gecmisi
    """
    return make_request(f"/league/{league_id}/rosters") or []


def get_matchups(league_id, week):
    """Verilen haftanin maclari (ileride takim gucu analizi icin)."""
    return make_request(f"/league/{league_id}/matchups/{week}") or []


# ---------------------------------------------------------------------------
# 3) Oyuncular: buyuk dosya, gunde bir kez indir
# ---------------------------------------------------------------------------
def get_all_players(force_refresh=False):
    """
    Tum NFL oyuncularini {player_id: {...}} sozlugu olarak dondurur.

    Bu dosya ~15 MB, Sleeper de gunde bir kezden fazla cekilmemesini istiyor.
    Bu yuzden:
      - Bugun indirilmis dosya varsa diskten okuruz.
      - Yoksa indirir, kaydeder, ayrica depth chart "fotografini" saklariz
        (waiver analizi icin gunden gune karsilastirma yapacagiz).
    """
    PLAYERS_DIR.mkdir(parents=True, exist_ok=True)
    today_file = PLAYERS_DIR / f"players_{date.today():%Y%m%d}.json"

    if today_file.exists() and not force_refresh:
        with open(today_file, encoding="utf-8") as f:
            return json.load(f)

    players = make_request(f"/players/{SPORT}")
    with open(today_file, "w", encoding="utf-8") as f:
        json.dump(players, f)

    save_depth_chart_snapshot(players)

    # Eski gunlerin buyuk dosyalarini sil (sadece bugununku kalsin)
    for old in PLAYERS_DIR.glob("players_*.json"):
        if old != today_file:
            old.unlink()

    return players


def save_depth_chart_snapshot(players):
    """
    Her oyuncunun o gunku depth chart bilgisini kucuk bir dosyaya yazar.
    Orn: {"4046": {"team": "KC", "pos": "QB", "dc_pos": "QB", "dc_order": 1}}

    Bu dosyalar silinmez; zamanla bir gecmis olusur ve "kim yukseldi,
    kim dustu" sorusunu bu gecmisten cevaplayacagiz.
    """
    DEPTH_DIR.mkdir(parents=True, exist_ok=True)
    snapshot = {
        pid: {
            "name": p.get("full_name") or pid,
            "team": p.get("team"),
            "pos": p.get("position"),
            "dc_pos": p.get("depth_chart_position"),
            "dc_order": p.get("depth_chart_order"),
            "injury": p.get("injury_status"),
        }
        for pid, p in players.items()
        if p.get("team") and p.get("depth_chart_order") is not None
    }
    out_file = DEPTH_DIR / f"depth_{date.today():%Y%m%d}.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(snapshot, f)


# ---------------------------------------------------------------------------
# 4) Istatistik ve projeksiyonlar
#    NOT: Bu uc nokta Sleeper'in resmi belgelerinde yok ama Sleeper'in kendi
#    uygulamasi bunlari kullaniyor. Bir gun degisirse burayi duzeltmek yeterli.
#    Cevap: {player_id: {"pass_yd": 250, "rec": 5, ...}} (ham istatistikler)
# ---------------------------------------------------------------------------
def get_season_stats(season, season_type="regular"):
    """Sezonun toplam istatistikleri (oyuncu basina)."""
    return make_request(f"/stats/{SPORT}/{season_type}/{season}") or {}


def get_week_stats(season, week, season_type="regular"):
    """Tek bir haftanin istatistikleri."""
    return make_request(f"/stats/{SPORT}/{season_type}/{season}/{week}") or {}


def get_week_projections(season, week, season_type="regular"):
    """Sleeper'in o hafta icin projeksiyonlari (tahmini istatistikler)."""
    return make_request(f"/projections/{SPORT}/{season_type}/{season}/{week}") or {}


def depth_chart_changes(days=7):
    """
    Kaydedilmis gunluk depth chart dosyalarini karsilastirir.

    Dondurur: {player_id: degisim}
      degisim > 0  -> oyuncu yukseldi (orn. 3. siradan 1. siraya: +2)
      degisim < 0  -> oyuncu dustu
    En az iki farkli gunun kaydi yoksa bos sozluk dondurur.
    """
    files = sorted(DEPTH_DIR.glob("depth_*.json"))[-(days + 1):]
    if len(files) < 2:
        return {}
    with open(files[0], encoding="utf-8") as f:
        old = json.load(f)
    with open(files[-1], encoding="utf-8") as f:
        new = json.load(f)

    changes = {}
    for pid, now in new.items():
        before = old.get(pid)
        if not before or before.get("team") != now.get("team"):
            continue  # yeni oyuncu ya da takim degistirmis: karsilastirma anlamsiz
        if before.get("dc_order") and now.get("dc_order"):
            delta = before["dc_order"] - now["dc_order"]
            if delta != 0:
                changes[pid] = delta
    return changes


def depth_chart_history_days():
    """Kac gunluk depth chart kaydi birikmis (arayuzde bilgi icin)."""
    return len(list(DEPTH_DIR.glob("depth_*.json"))) if DEPTH_DIR.exists() else 0


def get_trending_players(kind="add", lookback_hours=24, limit=25):
    """
    Son X saatte en cok eklenen (kind='add') ya da birakilan (kind='drop')
    oyuncular. Waiver analizinde kullanacagiz.
    """
    return make_request(
        f"/players/{SPORT}/trending/{kind}",
        params={"lookback_hours": lookback_hours, "limit": limit},
    )
