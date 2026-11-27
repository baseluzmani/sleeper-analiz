# Sleeper Analiz

Sleeper fantasy football liglerini bir web arayuzunden incelemek icin kucuk bir Python uygulamasi. CSV yok; her sey ekranda.

## Su an neler var

- **Kullanici Ozeti**: Sleeper kullanici adini gir, o kullanicinin sezondaki tum liglerini, her ligdeki sirasini, galibiyet-maglubiyetini, puanini ve playoff hattinda olup olmadigini gor. Her lig icin tam puan durumu acilir tabloda.
- **Oyuncu onbellegi**: ~15 MB'lik oyuncu listesi gunde bir kez indirilir (`data/players/`).
- **Depth chart gecmisi**: Oyuncu listesi her indirildiginde, her oyuncunun takimdaki depth chart sirasi `data/depth_charts/depth_YYYYMMDD.json` olarak saklanir. Waiver analizi bu gecmisi kullanacak.

- **Waiver** sekmesi: liglerindeki bosta oyunculari yan yana karsilastirir. Pozisyon filtresi, "Takimimi goster" anahtari, her ligin kendi puanlamasina gore PPG / son 3 hafta / projeksiyon / VORP, depth chart sirasi ve degisimi (ΔDC), Sleeper trend (24 saatte eklenme sayisi). Her lig sekmesinde "bosta benim ilk 11'imden iyisi var mi" ozeti.
- **Keeper Firsatlari** sekmesi: keeper kuralina gore (varsayilan: her pozisyondan 1 oyuncu) her takimin olasi keeper listesini tahmin eder ve takimlarin birakmak zorunda kalacagi en degerli oyunculari, senin takimina katkisiyla birlikte listeler.

### Kullanilan olculer

- **PPG**: sezon mac basi puan, ligin kendi puanlama ayarlariyla hesaplanir.
- **VORP**: PPG eksi o pozisyonun "yedek seviyesi". Farkli pozisyonlari ayni olcekte karsilastirmak icin.
- Istatistik/projeksiyon uc noktalari (`/stats`, `/projections`) Sleeper'in resmi belgelerinde yok; degisirse `sleeper_api.py` duzeltilir.

## Planlanan

1. Takim gucu analizi (lig bazinda)

## Dosyalar

| Dosya | Gorevi |
|---|---|
| `sleeper_api.py` | Veri katmani. Sleeper API cagrilarinin tamami burada. |
| `analysis.py` | Ham veriyi tablolara ceviren hesaplar (puan durumu, kullanici ozeti). |
| `player_values.py` | Oyunculari ligin puanlamasina gore puanlar (PPG, VORP). |
| `keeper_analysis.py` | Keeper tahmini ve "takimima faydali mi" hesabi. |
| `data_cache.py` | Sayfalarin ortak, onbellekli veri yukleyicileri. |
| `app.py` | Giris noktasi: ortak kenar cubugu ve sekmeler. |
| `views/` | Her sekmenin kodu (kullanici ozeti, waiver, keeper). |

## Kurulum (bir kez)

```bash
cd sleeper-app
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Calistirma

```bash
streamlit run app.py
```

Tarayicida `http://localhost:8501` acilir.

## Mini PC'de surekli calistirma (systemd)

Uygulama `deploy/sleeper-analiz.service` ile arka planda servis olarak calisir: mini PC acilinca baslar, cokerse yeniden baslar.

```bash
sudo cp deploy/sleeper-analiz.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now sleeper-analiz
```

Adres: `http://<minipc-ip>:8501`

| Ne yapmak istiyorsun | Komut |
|---|---|
| Durumu gor | `systemctl status sleeper-analiz` |
| Loglari izle | `journalctl -u sleeper-analiz -f` |
| Kod degisikliginden sonra yeniden baslat | `sudo systemctl restart sleeper-analiz` |
| Durdur | `sudo systemctl stop sleeper-analiz` |

## Notlar

- Siralama kurali: once galibiyet, esitlikte atilan puan. Tumenli (division) liglerde Sleeper uygulamasindan farkli cikabilir.
- Sleeper API'nin dakikada ~1000 istek siniri var; uygulama sonuclari 10 dakika onbellekte tutar. "Veriyi yenile" dugmesi onbellegi temizler.
