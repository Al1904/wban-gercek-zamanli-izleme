#include "contiki.h"
#include "net/netstack.h"
#include "net/nullnet/nullnet.h"
#include "sys/log.h"
#include <string.h>
#include <stdio.h>

#define LOG_MODULE "WBAN-Controller"
#define LOG_LEVEL LOG_LEVEL_INFO

static const char *tip_adi(uint8_t tip)
{
  switch(tip) {
  case 1: return "EKG";
  case 2: return "Nabiz";
  case 3: return "Sicaklik";
  case 4: return "Tansiyon";
  default: return "Bilinmiyor";
  }
}

/* Sensorlerden veri geldiginde calisan geri cagirim (callback) fonksiyonu */
static void input_callback(const void *data, uint16_t len,
                           const linkaddr_t *src, const linkaddr_t *dest)
{
  if(len == 4) {
    const uint8_t *d = (const uint8_t *)data;
    uint8_t dugum = d[0];
    uint8_t tip = d[1];
    uint16_t deger = ((uint16_t)d[2] << 8) | d[3];

    /* Insanin okuyacagi satir */
    LOG_INFO("Veri alindi | Dugum: %u | Tip: %s | Deger: %u\n", dugum, tip_adi(tip), deger);

    /* Makinenin (kopru betiginin) okuyacagi satir: DATA,dugum,tip,deger */
    printf("DATA,%u,%u,%u\n", dugum, tip, deger);
  } else {
    LOG_WARN("Bilinmeyen uzunlukta paket alindi (Boyut: %d)\n", len);
  }
}

PROCESS(controller_node_process, "WBAN Controller Node Process");
AUTOSTART_PROCESSES(&controller_node_process);

PROCESS_THREAD(controller_node_process, ev, data)
{
  PROCESS_BEGIN();

  LOG_INFO("WBAN Controller (Hub) baslatildi ve dinlemeye basladi\n");

  nullnet_set_input_callback(input_callback);

  while(1) {
    PROCESS_WAIT_EVENT();
  }

  PROCESS_END();
}
