# IEEE 802.15.6 Tabanlı Kablosuz Vücut Alan Ağı Simülasyonu ve Gerçek Zamanlı Veri Akışı Mimarisi ile İzlenmesi

**Öğrenci:** Ali Kağan Şeren (032390010)
**Danışman:** Doç. Dr. Murtaza Cicioğlu
**Bursa Uludağ Üniversitesi, Bilgisayar Mühendisliği Bölümü, 2026-2027 Güz**

Bu depo, Cooja simülatöründe modellenen bir kablosuz vücut alan ağının (WBAN) ve simülasyondan üretilen verilerin gerçek zamanlı izlenmesini sağlayan veri akışı mimarisinin kaynak kodlarını, simülasyon dosyalarını, ölçüm kayıtlarını ve analiz betiklerini içerir.

```
Cooja (13 sensör + hub)  →  Köprü (Python)  →  Mosquitto (MQTT)  →  Node-RED  →  Kafka  →  Spark  →  InfluxDB  →  Grafana
```

---

## Klasör yapısı

```
Kod/
├── README.md                  Bu dosya
├── requirements.txt           Python bağımlılıkları
├── GITHUB.txt                 GitHub deposunun bağlantısı
├── simulasyon/
│   ├── wban/                  WBAN senaryosu (Contiki-NG)
│   │   ├── sensor-node.c      Sensör düğümü kodu (EKG, nabız, sıcaklık, tansiyon)
│   │   ├── controller-node.c  Merkez düğüm (hub) kodu
│   │   ├── Makefile           Derleme dosyası (nullnet ağ katmanı)
│   │   └── wban_sim.csc       Cooja simülasyon dosyası (13 sensör + hub)
│   └── replikasyon/           Referans çalışmanın senaryoları (proje-24.csc, proje-48.csc; RPL-UDP)
├── veri-akisi/                Docker ile çalışan veri akışı bileşenleri
│   ├── docker-compose.yml     Mosquitto, Kafka, Node-RED, Spark, InfluxDB, Grafana
│   ├── bridge/cooja_bridge.py Cooja → MQTT köprüsü
│   ├── mosquitto/             MQTT aracı ayarı
│   ├── nodered/data/          Node-RED akışı (flows.json)
│   ├── spark/wban_stream.py   Spark Structured Streaming uygulaması
│   ├── grafana/               Veri kaynağı ve hazır izleme paneli
│   └── KURULUM_DETAY.md       Veri akışı kurulumunun ayrıntılı anlatımı
├── analiz/
│   ├── wban_analiz.py         WBAN kaydından gecikme, PDR ve verim hesabı + grafikler
│   └── replikasyon_analiz.py  24/36/48 düğüm kayıtlarından hesap + referans çalışmayla karşılaştırma
└── dataset/
    ├── cooja_log.txt          WBAN senaryosu Mote output kaydı (~705 s)
    ├── rep24.txt              24 düğümlü senaryo kaydı (~10 dk)
    ├── rep36.txt              36 düğümlü senaryo kaydı (~10 dk)
    └── rep48.txt              48 düğümlü senaryo kaydı (~10 dk)
```

---

## Gereksinimler

| Bileşen | Sürüm / Not |
|---|---|
| İşletim sistemi | Ubuntu (Windows üzerinde WSL 2 ile test edildi) |
| Contiki-NG ve Cooja | `develop` dalı (v5.2 tabanlı) |
| Docker Engine + Docker Compose | 29.x / 2.40 (Ubuntu paketleri: `docker.io`, `docker-compose-v2`) |
| Python | 3.x |
| Bellek | Kafka ve Spark birlikte yaklaşık 4-6 GB kullanır |

Python bağımlılıkları:
```bash
pip install -r requirements.txt
# veya Ubuntu paketleriyle:
sudo apt install -y python3-paho-mqtt python3-matplotlib python3-numpy
```

Docker kurulumu (Ubuntu / WSL):
```bash
sudo apt update && sudo apt install -y docker.io docker-compose-v2
sudo usermod -aG docker $USER      # terminali kapatıp yeniden açın
sudo service docker start
```

---

## Çalıştırma

### 1) WBAN simülasyonunu hazırlayın
Simülasyon dosyası kodları `contiki-ng/examples/wban-project/` klasöründe arar.
```bash
mkdir -p ~/contiki-ng/examples/wban-project
cp simulasyon/wban/sensor-node.c simulasyon/wban/controller-node.c simulasyon/wban/Makefile ~/contiki-ng/examples/wban-project/
cp simulasyon/wban/wban_sim.csc ~/
```

### 2) Veri akışı bileşenlerini başlatın
```bash
cd veri-akisi
docker compose up -d
docker compose ps        # tüm kapsayıcılar "running" olmalı (kafka-init "exited (0)" normaldir)
```

### 3) Cooja'yı çalıştırın
1. Cooja'yı açın ve `wban_sim.csc` dosyasını yükleyin. Kodlar otomatik derlenir.
2. **Tools → Serial Socket (SERVER)** → düğüm **15** → port **60001** → **Start**
3. Hız: **1X** → **Start**

### 4) Köprüyü çalıştırın (ayrı bir terminalde)
```bash
python3 veri-akisi/bridge/cooja_bridge.py
# Cooja olmadan denemek için:  python3 veri-akisi/bridge/cooja_bridge.py --demo
```

### 5) İzleme

| Arayüz | Adres |
|---|---|
| Grafana paneli | http://localhost:3001 (giriş: admin / admin) |
| Node-RED akışı | http://localhost:1880 |
| MQTT mesajları | `docker exec -it mosquitto mosquitto_sub -t "wban/#" -v` |

Kapatmak için: `cd veri-akisi && docker compose down`

---

## Analiz betikleri

Grafikler ve sonuçlar `cikti/` klasörüne yazılır (`CIKTI` ortam değişkeniyle değiştirilebilir).

```bash
cd analiz
python3 wban_analiz.py ../dataset/cooja_log.txt
python3 replikasyon_analiz.py 24:../dataset/rep24.txt 36:../dataset/rep36.txt 48:../dataset/rep48.txt
```

Kendi kaydınızı almak için: Cooja'da **Mote output → File → Save to file**.

### Elde edilen sonuçlar

**WBAN senaryosu (13 sensör + hub, ~705 s):**
paket teslim oranı %98,56 · ortalama gecikme 22,8 ms · uygulama verimi 136,6 bps

**Yeniden kurulan senaryolar (~600 s):**

| Senaryo | Gecikme (ms) | Verim (bps) | PDR (%) |
|---|---|---|---|
| 24 düğüm | 46,6 | 92,9 | 100,00 |
| 36 düğüm | 77,0 | 89,2 | 96,57 |
| 48 düğüm | 326,0 | 59,9 | 75,99 |

Not: Yeniden kurulan senaryolarda her durumda yalnızca 15 düğüm RPL ağına katılabilmiştir (ayrıntılar raporda).

---

## Sistem ayrıntıları

- **Sensör paketi (4 bayt):** `[düğüm, tip, değer_yüksek, değer_düşük]`. Tipler: 1 EKG, 2 nabız, 3 sıcaklık (×10), 4 tansiyon.
- **Hub çıktısı:** `DATA,düğüm,tip,değer` satırı köprü tarafından okunur.
- **MQTT konusu:** `wban/<sensör>/<düğüm>`, JSON mesaj.
- **Kafka konusu:** `wban-raw`
- **Spark:** eşik tabanlı alarm + 10 saniyelik pencere istatistikleri → InfluxDB (`wban_raw`, `wban_agg`)

Veri akışı kurulumunun ayrıntılı anlatımı ve sorun giderme için: `veri-akisi/KURULUM_DETAY.md`
