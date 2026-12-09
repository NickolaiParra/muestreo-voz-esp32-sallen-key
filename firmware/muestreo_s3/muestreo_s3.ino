// Muestreo de voz a 8 kHz con el ADC1 del ESP32-S3 (GPIO1 = ADC1_CH0).
// El ADC trabaja en modo continuo: el reloj del propio ADC fija la tasa de 8 kHz
// sin depender del software. Las muestras se envían al PC por USB.
//
// Protocolo:
//   PC -> ESP: 'g' empieza a enviar   'x' se detiene
//   ESP -> PC: bloques  FF FF | t_us (uint32) | n (uint16) | n muestras uint16 (12 bits)
//   Todo en little endian. t_us es el instante del bloque y sirve para medir la tasa real.

#include "esp_adc/adc_continuous.h"
#include "esp_timer.h"

#define FS_HZ      8000
#define FRAME_BYTES 256              // 64 resultados de 4 bytes
static adc_continuous_handle_t adc;
static uint8_t  crudo[FRAME_BYTES];
static uint16_t muestras[FRAME_BYTES / SOC_ADC_DIGI_RESULT_BYTES];
static bool enviando = false;
static volatile uint32_t desbordes = 0;

static bool IRAM_ATTR al_desbordar(adc_continuous_handle_t, const adc_continuous_evt_data_t*, void*) {
  desbordes++;
  return false;
}

void iniciarADC() {
  adc_continuous_handle_cfg_t hcfg = {};
  hcfg.max_store_buf_size = 8192;
  hcfg.conv_frame_size = FRAME_BYTES;
  ESP_ERROR_CHECK(adc_continuous_new_handle(&hcfg, &adc));

  adc_digi_pattern_config_t patron = {};
  patron.atten = ADC_ATTEN_DB_12;          // rango de unos 0 a 3.1 V
  patron.channel = ADC_CHANNEL_0;          // GPIO1
  patron.unit = ADC_UNIT_1;
  patron.bit_width = SOC_ADC_DIGI_MAX_BITWIDTH;  // 12 bits

  adc_continuous_config_t cfg = {};
  cfg.pattern_num = 1;
  cfg.adc_pattern = &patron;
  cfg.sample_freq_hz = FS_HZ;
  cfg.conv_mode = ADC_CONV_SINGLE_UNIT_1;
  cfg.format = ADC_DIGI_OUTPUT_FORMAT_TYPE2;
  ESP_ERROR_CHECK(adc_continuous_config(adc, &cfg));

  adc_continuous_evt_cbs_t cbs = {};
  cbs.on_pool_ovf = al_desbordar;
  ESP_ERROR_CHECK(adc_continuous_register_event_callbacks(adc, &cbs, NULL));
}

void setup() {
  Serial.setTxBufferSize(16384);
  Serial.begin(921600);   // por USB nativo la velocidad no importa, se deja por claridad
  iniciarADC();
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == 'g' && !enviando) { desbordes = 0; adc_continuous_start(adc); enviando = true; }
    if (c == 'x' && enviando)  { adc_continuous_stop(adc); enviando = false; }
    if (c == '?') { Serial.printf("\nOK fs=%d desbordes=%lu\n", FS_HZ, (unsigned long)desbordes); }
  }
  if (!enviando) { delay(5); return; }

  uint32_t leidos = 0;
  if (adc_continuous_read(adc, crudo, FRAME_BYTES, &leidos, 50) != ESP_OK) return;
  uint32_t t_us = (uint32_t)esp_timer_get_time();
  uint16_t n = 0;
  for (uint32_t i = 0; i < leidos; i += SOC_ADC_DIGI_RESULT_BYTES) {
    adc_digi_output_data_t* r = (adc_digi_output_data_t*)&crudo[i];
    if (r->type2.unit == 0 && r->type2.channel == ADC_CHANNEL_0) muestras[n++] = r->type2.data;
  }
  if (n == 0) return;
  uint8_t cab[8] = {0xFF, 0xFF,
                    (uint8_t)t_us, (uint8_t)(t_us >> 8), (uint8_t)(t_us >> 16), (uint8_t)(t_us >> 24),
                    (uint8_t)n, (uint8_t)(n >> 8)};
  Serial.write(cab, 8);
  Serial.write((uint8_t*)muestras, n * 2);
}
