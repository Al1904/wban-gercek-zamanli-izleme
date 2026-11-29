#!/usr/bin/env python3
"""
Cooja -> MQTT koprusu

Cooja'daki hub (15 numarali dugum) her paket aldiginda su satiri yazar:
    DATA,<dugum>,<tip>,<deger>
Bu betik o satirlari Cooja'nin "Serial Socket (SERVER)" portundan okur,
JSON'a cevirir ve Mosquitto'ya (MQTT) yayinlar.

Kullanim:
    python3 cooja_bridge.py            # Cooja'ya baglan (localhost:60001)
    python3 cooja_bridge.py --demo     # Cooja olmadan sahte veri uret (test icin)
"""
import argparse
import json
import random
import re
import socket
import time

import paho.mqtt.client as mqtt

SENSORLER = {
    1: ("ekg", "EKG", ""),
    2: ("nabiz", "Nabiz", "bpm"),
    3: ("sicaklik", "Sicaklik", "C"),
    4: ("tansiyon", "Tansiyon", "mmHg"),
}
SATIR = re.compile(r"DATA,(\d+),(\d+),(\d+)")


def mqtt_baglan(host, port):
    try:  # paho-mqtt 2.x
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="cooja-bridge")
    except AttributeError:  # paho-mqtt 1.x
        client = mqtt.Client(client_id="cooja-bridge")
    while True:
        try:
            client.connect(host, port, keepalive=30)
            client.loop_start()
            print(f"[MQTT] Mosquitto'ya baglandi: {host}:{port}")
            return client
        except OSError as e:
            print(f"[MQTT] Baglanamadi ({e}), 3 sn sonra tekrar...")
            time.sleep(3)


def yayinla(client, dugum, tip, ham_deger):
    if tip not in SENSORLER:
        return
    kod, ad, birim = SENSORLER[tip]
    deger = ham_deger / 10.0 if kod == "sicaklik" else float(ham_deger)
    mesaj = {
        "node": dugum,
        "type": tip,
        "sensor": kod,
        "name": ad,
        "value": deger,
        "unit": birim,
        "ts": int(time.time() * 1000),
    }
    konu = f"wban/{kod}/{dugum}"
    client.publish(konu, json.dumps(mesaj), qos=0)
    print(f"[PUB] {konu} -> {mesaj['value']} {birim}")


def cooja_dinle(client, host, port):
    while True:
        try:
            with socket.create_connection((host, port), timeout=10) as s:
                s.settimeout(None)
                print(f"[COOJA] Serial Socket'e baglandi: {host}:{port}")
                tampon = b""
                while True:
                    veri = s.recv(4096)
                    if not veri:
                        raise ConnectionError("Cooja baglantiyi kapatti")
                    tampon += veri
                    while b"\n" in tampon:
                        satir, tampon = tampon.split(b"\n", 1)
                        m = SATIR.search(satir.decode(errors="ignore"))
                        if m:
                            yayinla(client, int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except (OSError, ConnectionError) as e:
            print(f"[COOJA] Baglanti yok ({e}). Cooja'da Serial Socket baslatildi mi? 3 sn sonra tekrar...")
            time.sleep(3)


def demo(client):
    """Cooja olmadan ayni formatta sahte veri uretir."""
    dugumler = {1: 1, 2: 1, 3: 1, 5: 2, 6: 2, 7: 3, 8: 3, 9: 3,
                10: 4, 11: 4, 12: 4, 13: 4, 14: 4}
    araliklar = {1: (90, 100, 125, 140), 2: (70, 85, 110, 130),
                 3: (360, 372, 382, 392), 4: (110, 130, 145, 160)}
    print("[DEMO] Sahte veri uretiliyor (Ctrl+C ile durdur)")
    while True:
        for dugum, tip in dugumler.items():
            a, b, c, d = araliklar[tip]
            deger = random.randint(c, d) if random.random() < 0.03 else random.randint(a, b)
            yayinla(client, dugum, tip, deger)
        time.sleep(3)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cooja-host", default="localhost")
    p.add_argument("--cooja-port", type=int, default=60001)
    p.add_argument("--mqtt-host", default="localhost")
    p.add_argument("--mqtt-port", type=int, default=1883)
    p.add_argument("--demo", action="store_true")
    args = p.parse_args()

    c = mqtt_baglan(args.mqtt_host, args.mqtt_port)
    try:
        if args.demo:
            demo(c)
        else:
            cooja_dinle(c, args.cooja_host, args.cooja_port)
    except KeyboardInterrupt:
        print("\nDurduruldu.")
