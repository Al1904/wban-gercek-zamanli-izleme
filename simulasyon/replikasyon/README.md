# Referans çalışmanın yeniden kurulan senaryoları

Bu senaryolar Contiki-NG'nin standart `examples/rpl-udp` örneği (udp-server: kök düğüm, udp-client: sensör düğümleri)
kullanılarak Cooja'da kurulmuştur. Simülasyon dosyaları kaynak kodları
`[CONFIG_DIR]/contiki-ng/examples/rpl-udp/` altında arar; dosyaları ev klasörüne (`~`) koyup Cooja'dan açın. Ağ yığını: 6LoWPAN + RPL Lite + CSMA, düğüm tipi: Sky.

- `proje-24.csc`: 24 sensör + 1 kök düğüm (25)
- 36 düğümlü senaryo: `proje-24.csc` dosyasına rastgele konumlu 12 istemci eklenerek oluşturuldu. Bu senaryonun simülasyon dosyası
  korunamamıştır; ölçüm kaydı `../../dataset/rep36.txt` dosyasındadır. Yeniden oluşturmak için `proje-24.csc` açılıp
  Motes → Add motes ile istemci tipinden 12 düğüm (Random positioning) eklenebilir. Düğüm konumları rastgele olduğundan
  sonuçlar kayıttakinden bir miktar farklı çıkabilir.
- `proje-48.csc`: 36 düğümlü senaryoya rastgele konumlu 12 istemci daha eklenerek oluşturuldu (48 sensör + 1 kök)

Çalıştırma: Cooja'da dosyayı açın, hızı Unlimited yapın, simülasyon zamanı 10:00'ı geçince durdurun,
Mote output → File → Save to file ile kaydı alın. Analiz için: `../../analiz/replikasyon_analiz.py`
