# muestreo-voz-esp32-sallen-key

Comparación de la digitalización de voz a 8 kHz por hardware (ESP32-S3 + filtro antialiasing Sallen-Key) y por software (Butterworth en Python) con PCM, canal AWGN y medición de BER, SNR y MSE.

Proyecto final de Teoría de la Información. Universidad Nacional de Colombia. Profesora María del Pilar Salamanca.

**Integrantes:** Carlos Daniel Albarracín Cruz, David Nickolai Parra Ariza y Heric Francisco Vargas Cabiativa.

![Montaje](hardware/montaje.png)

## Idea

Una grabación de voz a 48 kHz se lleva a 8 kHz por dos caminos:

- **Software:** filtro Butterworth digital de 2.º orden (fc = 3 kHz) y diezmado por 6. También sin filtro (`x[::6]`).
- **Hardware:** el PC reproduce la voz por la salida de audio y el ESP32-S3 la muestrea a 8 kHz con su ADC. Un jumper elige si el ADC lee la salida del filtro Sallen-Key o la señal sin filtrar.

Las cuatro señales pasan por la misma cadena: cuantización PCM de 4 y 8 bits → modulación polar → canal AWGN (Eb/N0 de 0 a 10 dB) → detección por umbral → reconstrucción a 48 kHz por retención de orden cero (ZOH) y por interpolación lineal.

![Diagrama de bloques](resultados/figuras/diagrama_bloques.png)

## Estructura

```
firmware/muestreo_s3/      Firmware del ESP32-S3 (Arduino IDE con el núcleo ESP32 3.x / ESP-IDF 5)
captura/                   Scripts del PC para generar tonos y capturar por USB
procesamiento/             Cadena de comunicación digital y figura del filtro
hardware/                  Esquema del circuito, foto del montaje y respuesta del filtro
audios/
  voz_48k.wav              Voz de referencia (48 kHz, 5.06 s)
  tonos_generados/         Tonos de 1 a 7 kHz que se reprodujeron
  capturas/voz/            Voz capturada por el ESP32-S3 con y sin filtro (.wav, .npy crudo y .png)
  capturas/tonos_*/        Tonos capturados con y sin filtro + resumen_tonos.md
  barrido/                 Barrido de frecuencia y su captura (para el ecualizador)
  reconstruidas/           Salidas de la cadena: señales a 8 kHz y reconstrucciones a 48 kHz
resultados/                Tablas (metricas.csv y otras), resumen_python.md y figuras/
```

Los `.npy` guardan los códigos crudos de 12 bits del ADC. Los `.wav` de las capturas están normalizados para escucharlos.

## Hardware

| Elemento | Valor |
|---|---|
| Microcontrolador | ESP32-S3 Mini. ADC1_CH0 (GPIO1) |
| Acople de entrada | Cin = 1 µF |
| Polarización (nodo A) | Divisor 10 kΩ / 10 kΩ desde 3.3 V (≈ 1.65 V) |
| Filtro | Sallen-Key pasa bajos de ganancia unitaria con LM358 a 5 V |
| Resistencias | R1 = 3.3 kΩ y R2 = 4.56 kΩ (medida) |
| Condensadores | C1 = 22 nF (a la salida) y C2 = 10 nF (a tierra) |
| Diseño | f0 ≈ 2.77 kHz y Q ≈ 0.73 |
| Ajuste con tonos | f0 ≈ 2.46 kHz y Q ≈ 0.56 (−3 dB cerca de 1.85 kHz) |
| Tasa real de muestreo | 8012.8 Hz |

![Esquema](hardware/esquema_circuito.png)

La entrada es un cable de audio cortado conectado a la salida de audífonos del PC. El GPIO1 va al pin 1 del LM358 para la captura con filtro o al nodo A para la captura sin filtro.

## Cómo reproducirlo

Requisitos en el PC: Python 3 con `numpy`, `scipy`, `matplotlib`, `pyserial` y `sounddevice` (este último solo para `capturar_voz.py`). Para regenerar el esquema hace falta `schemdraw`.

1. **Firmware.** Abrir `firmware/muestreo_s3/muestreo_s3.ino` en Arduino IDE con el núcleo ESP32 3.x y la placa ESP32S3 Dev Module con *USB CDC On Boot* activado. El PC envía `g` para empezar a recibir muestras y `x` para detenerse.
2. **Tonos.** `python captura/generar_tonos.py` crea los tonos de 48 kHz. Con el tono sonando se captura con `python captura/capturar.py COM4 6 con_filtro_1000Hz` (puerto, segundos y nombre).
3. **Voz.** `python captura/capturar_voz.py audios/voz_48k.wav voz_con_filtro` empieza a capturar, reproduce la voz por la salida elegida y verifica que la frase quedó completa. El puerto (`COM4`) y la salida de audio están fijos al inicio del script.
4. **Respuesta de la reproducción.** `python captura/medir_respuesta.py audios/barrido/barrido_48k.wav audios/barrido/barrido_sin_filtro.npy salida` estima H(f) de la cadena PC → jack → nodo A → ADC.
5. **Cadena completa.** `python procesamiento/cadena.py` lee la voz y las capturas de `audios/` y escribe las tablas y figuras en `resultados/` y los audios en `audios/reconstruidas/`. Usa la semilla fija 2026 y tarda menos de un minuto.

## Resultados principales

- **Aliasing visible en hardware.** Sin filtro un tono de 5 kHz aparece en 3013 Hz y uno de 7 kHz en 1013 Hz. El filtro los atenúa 13.5 dB y 19.1 dB.
- **BER.** Las seis señales siguen la curva teórica Q(√(2Eb/N0)) de la modulación polar.
- **Cuantización.** Pasar de 4 a 8 bits sube la SNR de cuantización unos 25 dB.
- **SNR frente al original (8 bits, Eb/N0 = 10 dB, ZOH / lineal):**

| Señal | SNR (dB) |
|---|---|
| Software con filtro | 13.07 / 14.21 |
| Software sin filtro | 12.19 / 14.46 |
| Hardware con filtro | 1.92 / 1.97 |
| Hardware sin filtro | 1.74 / 1.85 |
| Hardware con filtro + ecualizador | 6.85 / 7.11 |
| Hardware sin filtro + ecualizador | 6.02 / 6.48 |

La rama de hardware pierde sobre todo por la salida de audio del PC: desfasa mucho las frecuencias bajas, donde está casi la mitad de la energía de la voz. Un ecualizador diseñado solo con el barrido recupera unos 5 dB.

**Conclusión.** El software da mayor fidelidad cuando la voz ya está digitalizada. Cuando la señal llega en analógico, como en un sistema embebido, el filtro antialiasing en hardware es la única opción y cumple su función.

Detalles en [resultados/resumen_python.md](resultados/resumen_python.md) y [audios/capturas/resumen_tonos.md](audios/capturas/resumen_tonos.md).
