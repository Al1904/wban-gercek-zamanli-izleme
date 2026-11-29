# WBAN Canlı Veri Akışı – Kurulum ve Çalıştırma

## Büyük resim

```
Cooja (13 sensör → hub, düğüm 15)
   │  hub her paketi "DATA,düğüm,tip,değer" diye yazar
   ▼  Cooja "Serial Socket (SERVER)" → port 60001
Köprü (bridge/cooja_bridge.py)
   │  satırı JSON'a çevirir, MQTT ile yayınlar  (konu: wban/<sensör>/<düğüm>)
   ▼
Mosquitto (MQTT broker, 1883)      ← mesajları canlı burada da izleyebilirsin
   ▼
Node-RED (1880)                    ← mesajı kontrol eder, zenginleştirir, Kafka'ya yazar
   ▼
Kafka (topic: wban-raw)            ← mesajları sıraya koyar ve saklar
   ▼
Spark Structured Streaming         ← alarm kontrolü + 10 sn pencere ortalaması
   ▼
InfluxDB (8086)                    ← zaman serisi veritabanı
   ▼
Grafana (3001)                     ← canlı grafik paneli
```

| Parça | Ne işe yarıyor (tek cümle) |
|---|---|
| **Köprü** | Simülasyonun ekrana yazdığı satırı ağ mesajına çevirir. Gerçek hayatta hub'daki ağ geçidi yazılımının yaptığı işi yapar. |
| **Mosquitto (MQTT)** | Hafif bir "yayınla/abone ol" mesaj sunucusu. IoT cihazları veriyi buraya atar. |
| **Node-RED** | Görsel akış aracı. Mesajları alıp kontrol eder, eksik alanları ekler ve Kafka'ya iletir. |
| **Kafka** | Büyük veri akışları için dayanıklı bir kuyruk. Mesajları diske yazar, kaybolmaz, birden çok sistem okuyabilir. |
| **Spark** | Akan veriyi canlı işler: eşik kontrolü (alarm) ve 10 saniyelik ortalamalar hesaplar. |
| **InfluxDB** | Zamana göre veri saklamak için optimize edilmiş bir veritabanı. |
| **Grafana** | InfluxDB'deki verileri 5 saniyede bir yenilenen grafiklere döker. |

---

## Adım 0 – Docker Desktop

1. Microsoft Store'dan **Docker Desktop**'ı kur ve aç (ilk açılışta bilgisayarı yeniden başlatmanı isteyebilir).
2. Docker Desktop → ⚙️ Settings → **Resources → WSL integration** → **Ubuntu** anahtarını aç → *Apply & restart*.
3. Ubuntu terminalinde kontrol et:
   ```bash
   docker --version
   docker compose version
   ```

> **Docker nedir?** Her programı (Kafka, Spark...) kendi kutusunda (container) çalıştırır. Tek tek kurmak yerine `docker-compose.yml` dosyasındaki 6 programı tek komutla ayağa kaldırırız.

## Adım 1 – Proje klasörünü Ubuntu'ya kopyala

```bash
cp -r "/mnt/c/Users/Ali Kağan Şeren/Desktop/wban-cloud" ~/
cd ~/wban-cloud
```

## Adım 2 – Sistemi başlat

```bash
docker compose up -d
```
İlk seferde imajlar indirilir (5–10 dk). Sonra durumu kontrol et:
```bash
docker compose ps
```
`mosquitto, kafka, nodered, spark, influxdb, grafana` → **running** olmalı. `kafka-init` → **exited (0)** olması normal (işini yapıp kapanır).

Spark'ın çalıştığını görmek için:
```bash
docker logs -f spark      # "Spark akisi basladi" yazısını bekle, Ctrl+C ile çık
```

## Adım 3 – Köprü için MQTT kütüphanesi

```bash
sudo apt update && sudo apt install -y python3-paho-mqtt
```

## Adım 4 – Cooja olmadan test (demo)

```bash
python3 ~/wban-cloud/bridge/cooja_bridge.py --demo
```
Şimdi kontrol et:
- **Mosquitto'da canlı veri** (yeni bir Ubuntu terminali):
  ```bash
  docker exec -it mosquitto mosquitto_sub -t "wban/#" -v
  ```
- **Node-RED:** tarayıcıda http://localhost:1880 → sağdaki 🐞 *debug* sekmesi. "Kafka'ya gönder" kutusunun altında yeşil sayaç artmalı.
- **Grafana:** http://localhost:3001 → "WBAN Canli Izleme" paneli açılır (değiştirmek istersen giriş: admin / admin).

Her şey çalışıyorsa demo'yu **Ctrl+C** ile durdur.

## Adım 5 – Cooja kodlarını güncelle

```bash
cd ~/contiki-ng/examples/wban-project
cp sensor-node.c sensor-node_eski.c
cp controller-node.c controller-node_eski.c
cp ~/wban-cloud/contiki/sensor-node.c ~/wban-cloud/contiki/controller-node.c .
make TARGET=cooja clean
```

Değişenler:
- Sensörler artık sabit değer yerine gerçekçi aralıkta dalgalanan değer gönderiyor. %3 ihtimalle anormal değer üretiyorlar, böylece alarm sistemi test edilebiliyor.
- Paket: `[düğüm, tip, değer_yüksek_bayt, değer_düşük_bayt]` (sıcaklık ×10 gönderiliyor: 365 = 36.5 °C).
- Hub her paketi hem okunabilir şekilde hem de `DATA,düğüm,tip,değer` biçiminde yazıyor.

## Adım 6 – Cooja'yı çalıştır ve dışarı aç

1. Cooja'yı her zamanki gibi aç ve `wban_sim.csc` dosyasını yükle (kodlar yeniden derlenir).
2. Üst menü **Tools → Serial Socket (SERVER)** → düğüm **15**'i seç → port **60001** → **Start**.
3. Simulation control penceresinde **Speed limit → 100%** seç (simülasyon gerçek zamanla aynı hızda aksın).
4. **Start**'a bas.

## Adım 7 – Gerçek köprüyü çalıştır

```bash
python3 ~/wban-cloud/bridge/cooja_bridge.py
```
`[COOJA] Serial Socket'e baglandi` ve ardından `[PUB] wban/...` satırlarını görmelisin. Grafana'da grafikler canlı akmaya başlar.

---

## Kapatma / yeniden açma

```bash
cd ~/wban-cloud
docker compose down        # durdur (veriler korunur)
docker compose up -d       # tekrar başlat
```

## Sorun giderme

| Belirti | Çözüm |
|---|---|
| `port 1883 is already allocated` | Bilgisayarda başka bir Mosquitto açık. Ubuntu'da: `sudo systemctl stop mosquitto && sudo systemctl disable mosquitto`. Windows'ta: *Hizmetler* → Mosquitto Broker → Durdur. |
| Node-RED'de "Kafka hazir degil" | 1 dk bekle, sonra `docker restart nodered`. |
| Grafana boş | Köprü çalışıyor mu? `docker logs spark` içinde `olcum yazildi` satırları var mı? |
| Köprü `Baglanti yok` diyor | Cooja'da Serial Socket **Start** edildi mi, port 60001 mi? |
