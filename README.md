# Sleeper Analiz

Sleeper fantasy football liglerini bir web arayuzunden incelemek icin kucuk bir Python uygulamasi. CSV yok; her sey ekranda.

## Su an neler var

- **Kullanici Ozeti**: Sleeper kullanici adini gir, o kullanicinin sezondaki tum liglerini, her ligdeki sirasini, galibiyet-maglubiyetini, puanini ve playoff hattinda olup olmadigini gor. Her lig icin tam puan durumu acilir tabloda.
- **Oyuncu onbellegi**: ~15 MB'lik oyuncu listesi gunde bir kez indirilir (`data/players/`).
- **Depth chart gecmisi**: Oyuncu listesi her indirildiginde, her oyuncunun takimdaki depth chart sirasi `data/depth_charts/depth_YYYYMMDD.json` olarak saklanir. Waiver analizi bu gecmisi kullanacak.

## Planlanan

1. Takim gucu analizi (lig bazinda)
2. Waiver analizi: depth chart'ta yukselen/dusen oyuncularin isaretlenmesi + Sleeper "trending" ekleme/birakma verisi

## Dosyalar

| Dosya | Gorevi |
|---|---|
| `sleeper_api.py` | Veri katmani. Sleeper API cagrilarinin tamami burada. |
| `analysis.py` | Ham veriyi tablolara ceviren hesaplar (puan durumu, kullanici ozeti). |
| `app.py` | Streamlit arayuzu. |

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
