# Prueba con tonos: filtro antialiasing + ESP32-S3

**Fecha:** 2026-12-08

**Montaje**
- **Placa y puerto:** ESP32-S3 en COM4. Firmware `muestreo_s3.ino` con ADC1_CH0 (GPIO1) en modo continuo.
- **Tasa de muestreo:** 8000 Hz nominal, **8012.8 Hz** medidos con las marcas de tiempo del ESP32 (+0.16 %).
- **Fuente:** salida de audífonos del PC, con el mismo volumen en las dos series. Cada tono es una senoidal de 10 s (`tonos_generados/tono_<f>Hz.wav`) y se capturan unos 4.5 s.
- **Con filtro:** GPIO1 al pin 1 del LM358, la salida del Sallen-Key.
- **Sin filtro:** GPIO1 al nodo A, la entrada del filtro.
- **Filtro:** R1 = 3.3 kΩ, R2 = 4.56 kΩ, C1 = 22 nF, C2 = 10 nF, con el LM358 como seguidor.
- **Polarización:** media de unos 1938 códigos (≈ 1.65 V). Sin sonido, la señal varía entre 1877 y 2006 códigos.
- **Recorte:** ninguna captura se recortó.

**Método.** La amplitud de cada tono se mide en códigos ADC, a partir del pico de la FFT con ventana de Hann. El pico se busca en la frecuencia del tono o en la de su alias. La atenuación es 20·log10(con filtro / sin filtro). Al dividir así se cancela la respuesta propia de la tarjeta de audio.

## Resultados

| Tono | Pico observado | Amplitud sin filtro (códigos) | Amplitud con filtro (códigos) | Atenuación medida (dB) | Teoría (dB) | Diferencia (dB) |
|---|---|---|---|---|---|---|
| 1 kHz | 1000 Hz | 551.5 | 466.8 | -1.45 | 0.0 | -1.45 |
| 2 kHz | 2000 Hz | 490.8 | 328.5 | -3.49 | -0.8 | -2.69 |
| 3 kHz | 3000 Hz | 562.9 | 257.4 | -6.80 | -3.5 | -3.30 |
| 4 kHz | 4000 Hz | 573.8 | 175.9 | -10.27 | -7.1 | -3.17 |
| 5 kHz | **3013 Hz (alias)** | 543.7 | 114.5 | -13.53 | -10.5 | -3.03 |
| 7 kHz | **1013 Hz (alias)** | 599.6 | 66.4 | -19.11 | -16.1 | -3.01 |

Los alias caen donde se espera: fs - f = 8012.8 - 5000 = 3012.8 Hz y 8012.8 - 7000 = 1012.8 Hz. `capturar.py` dibuja el eje con fs = 8000 y por eso los muestra como 3008 Hz y 1011 Hz.

## Interpretación

- **Aliasing:** se ve claramente. Sin filtro, los tonos de 5 kHz y 7 kHz llegan casi con la misma amplitud que los tonos reales y aparecen en 3 kHz y 1 kHz, donde ya no se distinguen de una señal verdadera. Con filtro bajan 13.5 dB y 19.1 dB.
- **Forma de la curva:** coincide con la de un pasa-bajos de 2.º orden, pero el filtro real atenúa unos 1.5 a 3.3 dB más que el cálculo teórico.
- **Parámetros ajustados:** un ajuste de segundo orden a los seis puntos da f0 ≈ 2.46 kHz y Q ≈ 0.56, con un error menor que 0.6 dB. Los valores de diseño eran f0 = 2.77 kHz y Q = 0.73. La frecuencia de corte a -3 dB queda en unos **1.85 kHz**, cuando el diseño daba 2.86 kHz.
- **Causa probable:** la tolerancia de los condensadores, que en los cerámicos suele ser de ±10 % a ±20 % y varía con el voltaje en los X7R. Si C2 midiera unos 15 nF y C1 unos 19 nF, se explicaría casi todo el desvío. Conviene medirlos con el capacímetro si el multímetro lo tiene.
- **Efecto en la voz:** la banda telefónica llega hasta 3.4 kHz. Con este filtro, 3 kHz baja unos 6.8 dB, así que la voz sonará algo más opaca que con el filtro ideal. A cambio, el rechazo de alias es mejor.

## Voz (`voz_48k.wav`, 5.06 s, 48 kHz)

La voz se reprodujo por la salida Realtek del jack con el mismo volumen que los tonos. Primero arranca la captura y, cuando ya llegan muestras, se esperan 2 s, se reproduce la voz y se capturan 2 s más. Con una correlación cruzada contra `voz_48k.wav`, diezmada a 8 kHz, se comprobó que la frase completa quedó dentro: de 2.77 s a 7.83 s sin filtro y de 2.75 s a 7.80 s con filtro, en capturas de unos 9.7 s. No hubo recorte: los códigos fueron de 1149 a 2871 sin filtro y de 1225 a 2775 con filtro. Los archivos están en `voz/` (`voz_sin_filtro.*` y `voz_con_filtro.*`).

| Banda | Energía con filtro frente a sin filtro |
|---|---|
| 100 a 1000 Hz | -0.1 dB |
| 1 a 2 kHz | -2.2 dB |
| 2 a 3 kHz | -6.1 dB |
| 3 a 3.5 kHz | -8.8 dB |
| 3.5 a 4 kHz | -9.2 dB |

Sin filtro, la banda de 3 a 4 kHz mezcla la voz real con los alias del contenido entre 4 y 5 kHz. Con filtro, esa banda baja entre 8 y 9 dB.

## Archivos

- `tonos_generados/`: los tonos de prueba a 48 kHz (`tono_<f>Hz.wav`).
- `tonos_con_filtro/` y `tonos_sin_filtro/`: las capturas de cada tono a 8 kHz (`.wav`, `.npy` y `.png`).
- `voz/`: las capturas de voz por las dos vías.
- `_diagnostico/`: pruebas de conexión y capturas fallidas de cuando el jumper hacía falso contacto, y las primeras capturas de voz (`*_incompleta`), a las que les faltaba el inicio de la frase porque la reproducción empezó antes que la captura. No se usan en los resultados.
