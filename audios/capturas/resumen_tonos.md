# Respuesta del filtro con tonos y captura de voz

Este documento resume las capturas de `audios/capturas/`. Todas se tomaron con el firmware `firmware/muestreo_s3/muestreo_s3.ino` y la salida de audífonos del PC con el mismo volumen.

## Montaje de la prueba

- **Muestreo:** ADC1_CH0 (GPIO1) del ESP32-S3 en modo continuo. Tasa nominal de 8000 Hz y **8012.8 Hz** medidos con las marcas de tiempo del ESP32 (+0.16 %).
- **Con filtro:** GPIO1 al pin 1 del LM358 (salida del Sallen-Key).
- **Sin filtro:** GPIO1 al nodo A (entrada del filtro).
- **Filtro:** R1 = 3.3 kΩ, R2 = 4.56 kΩ, C1 = 22 nF y C2 = 10 nF con el LM358 como seguidor.
- **Polarización:** media de unos 1938 códigos (≈ 1.65 V). Sin sonido la señal varía entre 1877 y 2006 códigos.
- **Tonos:** senoidales de 10 s (`audios/tonos_generados/tono_<f>Hz.wav`) de las que se capturan unos 4.5 s. Ninguna captura se recortó.

**Método.** La amplitud de cada tono se mide en códigos ADC con el pico de la FFT con ventana de Hann. El pico se busca en la frecuencia del tono o en la de su alias. La atenuación es 20·log10(con filtro / sin filtro). Al dividir así se cancela la respuesta de la tarjeta de audio.

## Resultados con tonos

| Tono | Pico observado | Amplitud sin filtro (códigos) | Amplitud con filtro (códigos) | Atenuación medida (dB) | Teoría (dB) | Diferencia (dB) |
|---|---|---|---|---|---|---|
| 1 kHz | 1000 Hz | 551.5 | 466.8 | -1.45 | 0.0 | -1.45 |
| 2 kHz | 2000 Hz | 490.8 | 328.5 | -3.49 | -0.8 | -2.69 |
| 3 kHz | 3000 Hz | 562.9 | 257.4 | -6.80 | -3.5 | -3.30 |
| 4 kHz | 4000 Hz | 573.8 | 175.9 | -10.27 | -7.1 | -3.17 |
| 5 kHz | **3013 Hz (alias)** | 543.7 | 114.5 | -13.53 | -10.5 | -3.03 |
| 7 kHz | **1013 Hz (alias)** | 599.6 | 66.4 | -19.11 | -16.1 | -3.01 |

Los alias caen donde se espera: fs − f = 8012.8 − 5000 = 3012.8 Hz y 8012.8 − 7000 = 1012.8 Hz. Las figuras `.png` de cada captura usan fs = 8000 en el eje y por eso los muestran en 3008 Hz y 1011 Hz.

## Interpretación

- **Aliasing:** sin filtro los tonos de 5 y 7 kHz llegan casi con la misma amplitud que los tonos reales y aparecen en 3 kHz y 1 kHz donde no se distinguen de una señal verdadera. Con filtro bajan 13.5 dB y 19.1 dB.
- **Forma de la curva:** es la de un pasa bajos de 2.º orden pero el filtro real atenúa entre 1.5 y 3.3 dB más que el diseño.
- **Parámetros ajustados:** un ajuste de segundo orden a los seis puntos da f0 ≈ 2.46 kHz y Q ≈ 0.56 con un error menor que 0.6 dB. Los valores de diseño eran f0 = 2.77 kHz y Q = 0.73. El corte a −3 dB queda en unos **1.85 kHz** frente a 2.86 kHz de diseño.
- **Causa probable:** la tolerancia de los condensadores cerámicos (±10 % a ±20 %). C1 y C2 no se midieron. La tolerancia explica el desplazamiento de f0 pero no del todo el valor de Q.
- **Efecto en la voz:** la banda telefónica llega hasta 3.4 kHz y en 3 kHz el filtro atenúa unos 6.8 dB. La voz filtrada suena algo más opaca que con el filtro ideal y a cambio el rechazo de alias es mayor.

## Voz (`audios/voz_48k.wav`, 5.06 s, 48 kHz)

La captura empieza primero. Cuando ya llegan muestras se esperan 2 s, se reproduce la voz y se capturan 2 s más (`captura/capturar_voz.py`). Una correlación cruzada con la voz diezmada a 8 kHz confirma que la frase completa quedó dentro: de 2.77 s a 7.83 s sin filtro y de 2.75 s a 7.80 s con filtro. No hubo recorte: los códigos fueron de 1149 a 2871 sin filtro y de 1225 a 2775 con filtro.

| Banda | Energía con filtro frente a sin filtro |
|---|---|
| 100 a 1000 Hz | -0.1 dB |
| 1 a 2 kHz | -2.2 dB |
| 2 a 3 kHz | -6.1 dB |
| 3 a 3.5 kHz | -8.8 dB |
| 3.5 a 4 kHz | -9.2 dB |

Sin filtro la banda de 3 a 4 kHz mezcla la voz real con los alias del contenido entre 4 y 5 kHz. Con filtro esa banda baja entre 8 y 9 dB.

## Archivos

- `tonos_con_filtro/` y `tonos_sin_filtro/`: captura de cada tono a 8 kHz. El `.npy` tiene los códigos crudos de 12 bits, el `.wav` la señal normalizada y el `.png` la forma de onda y el espectro.
- `voz/`: las capturas de voz con filtro y sin filtro en los mismos tres formatos.
- Los tonos reproducidos están en `audios/tonos_generados/`.
