#include "contiki.h"
#include "net/netstack.h"
#include "net/nullnet/nullnet.h"
#include "net/linkaddr.h"
#include "sys/log.h"
#include "lib/random.h"
#include <string.h>
#include <stdio.h>

#define LOG_MODULE "WBAN-Sensor"
#define LOG_LEVEL LOG_LEVEL_INFO

/* Sensor tipleri (pakette 2. bayt) */
#define TIP_EKG      1
#define TIP_NABIZ    2
#define TIP_SICAKLIK 3
#define TIP_TANSIYON 4

PROCESS(sensor_node_process, "WBAN Sensor Node Process");
AUTOSTART_PROCESSES(&sensor_node_process);


/* [min, max] araliginda rastgele sayi */
static uint16_t
rastgele(uint16_t min, uint16_t max)
{
  return min + (random_rand() % (max - min + 1));
}

/* %3 ihtimalle "anormal" deger uret (alarm testi icin) */
static int
anormal_mi(void)
{
  return (random_rand() % 100) < 3;
}

PROCESS_THREAD(sensor_node_process, ev, data)
{
  static struct etimer periodic_timer;
  static uint8_t packet[4];
  static uint16_t dugum_id;
  uint8_t tip;
  uint16_t deger;

  PROCESS_BEGIN();

  /* nullnet derlemesinde Contiki'nin node_id degiskeni 0 kaliyor.
     Cooja dugum numarasini link-katmani adresinin ilk iki baytina yazar,
     bu yuzden dugum numarasini oradan okuyoruz. */
  dugum_id = linkaddr_node_addr.u8[0] | ((uint16_t)linkaddr_node_addr.u8[1] << 8);


  LOG_INFO("Sensor baslatildi. Node ID: %d\n", dugum_id);

  etimer_set(&periodic_timer, CLOCK_SECOND * 3);

  while(1) {
    PROCESS_WAIT_EVENT_UNTIL(etimer_expired(&periodic_timer));

    if(dugum_id >= 1 && dugum_id <= 3) {
      tip = TIP_EKG;
      deger = anormal_mi() ? rastgele(125, 140) : rastgele(90, 100);
      LOG_INFO("EKG Verisi gonderiliyor [Gogus] (ID: %d) | Deger: %u\n", dugum_id, deger);
    } else if(dugum_id >= 4 && dugum_id <= 6) {
      tip = TIP_NABIZ;
      deger = anormal_mi() ? rastgele(110, 130) : rastgele(70, 85);
      LOG_INFO("Nabiz Verisi gonderiliyor [Bilek] (ID: %d) | Deger: %u bpm\n", dugum_id, deger);
    } else if(dugum_id >= 7 && dugum_id <= 9) {
      tip = TIP_SICAKLIK;
      /* Sicaklik x10 olarak gonderilir: 365 = 36.5 C */
      deger = anormal_mi() ? rastgele(382, 392) : rastgele(360, 372);
      LOG_INFO("Sicaklik Verisi gonderiliyor [Alin/Govde] (ID: %d) | Deger: %u.%u C\n",
               dugum_id, deger / 10, deger % 10);
    } else {
      tip = TIP_TANSIYON;
      deger = anormal_mi() ? rastgele(145, 160) : rastgele(110, 130);
      LOG_INFO("Tansiyon Verisi gonderiliyor [Kol] (ID: %d) | Deger: %u mmHg\n", dugum_id, deger);
    }

    /* Paket: [dugum_id, tip, deger_yuksek_bayt, deger_dusuk_bayt] */
    packet[0] = (uint8_t)dugum_id;
    packet[1] = tip;
    packet[2] = (uint8_t)(deger >> 8);
    packet[3] = (uint8_t)(deger & 0xff);

    nullnet_buf = packet;
    nullnet_len = sizeof(packet);

    /* Yayin (broadcast): tek atlamali yildiz agda hub tum paketleri duyar */
    NETSTACK_NETWORK.output(NULL);

    etimer_reset(&periodic_timer);
  }

  PROCESS_END();
}
