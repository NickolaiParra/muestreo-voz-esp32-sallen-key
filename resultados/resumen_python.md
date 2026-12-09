# Cadena de comunicación digital en Python: resultados

El script es `procesamiento/cadena.py` y se corre con `python procesamiento/cadena.py` desde la raíz del repositorio. Usa la semilla fija 2026, así que los resultados se pueden reproducir.

**Señales comparadas**
- **SW con filtro:** Butterworth digital de 2.º orden con fc = 3 kHz, aplicado de forma causal, y luego una de cada seis muestras.
- **SW sin filtro:** diezmado directo, `x[::6]`.
- **HW con filtro:** captura del ESP32-S3 a la salida del Sallen-Key.
- **HW sin filtro:** captura del ESP32-S3 en el nodo A.
- **HW con filtro EQ y HW sin filtro EQ:** las mismas dos capturas con el ecualizador de la reproducción, aplicado antes de alinear retardo y ganancia. Las cuatro señales originales no cambiaron y dan los mismos números que antes.

**Parámetros de la cadena**
- Referencia: `voz_48k.wav` de 5.06 s, sin componente continua y con el pico normalizado a 1. A 8 kHz da 40 456 muestras.
- Cuantización midrise en [-1, 1] con 4 y 8 bits.
- Señalización polar con A = 1 y Eb = 1, canal AWGN y umbral en 0.
- Reconstrucción a 48 kHz por ZOH y por interpolación lineal.
- Eb/N0 de 0 a 10 dB. En cada punto se repiten realizaciones hasta llegar a 100 errores o a 100 realizaciones.

## SNR de cuantización sin ruido de canal

La teoría es la ecuación (1) de la propuesta, SNRq = 3·2^(2n)·⟨m²⟩/mp², con mp = 1.

| Señal | ⟨m²⟩ | 4 bits teórica | 4 bits medida | 8 bits teórica | 8 bits medida | Mejora medida de 4 a 8 bits |
|---|---|---|---|---|---|---|
| SW con filtro | 0.0195 | 11.75 dB | 10.04 dB | 35.84 dB | 35.53 dB | 25.5 dB |
| SW sin filtro | 0.0193 | 11.70 dB | 10.35 dB | 35.78 dB | 35.50 dB | 25.1 dB |
| HW con filtro | 0.0199 | 11.85 dB | 10.74 dB | 35.93 dB | 35.96 dB | 25.2 dB |
| HW sin filtro | 0.0176 | 11.30 dB | 10.60 dB | 35.38 dB | 35.36 dB | 24.8 dB |
| HW con filtro EQ | 0.0198 | 11.82 dB | 10.42 dB | 35.90 dB | 35.90 dB | 25.5 dB |
| HW sin filtro EQ | 0.0169 | 11.12 dB | 10.28 dB | 35.20 dB | 35.24 dB | 25.0 dB |

## BER medida frente a la teórica (reconstrucción ZOH; la BER no depende de la reconstrucción)

| Señal | n | 0 dB | 4 dB | 8 dB | 10 dB |
|---|---|---|---|---|---|
| SW con filtro | 4 | 7.96e-2 | 1.24e-2 | 2.10e-4 | 4.51e-6 |
| SW con filtro | 8 | 7.87e-2 | 1.26e-2 | 1.95e-4 | 3.77e-6 |
| SW sin filtro | 4 | 7.93e-2 | 1.22e-2 | 2.10e-4 | 2.97e-6 |
| SW sin filtro | 8 | 7.83e-2 | 1.24e-2 | 1.89e-4 | 4.16e-6 |
| HW con filtro | 4 | 7.83e-2 | 1.25e-2 | 2.12e-4 | 3.89e-6 |
| HW con filtro | 8 | 7.96e-2 | 1.21e-2 | 1.90e-4 | 3.96e-6 |
| HW sin filtro | 4 | 7.86e-2 | 1.28e-2 | 2.01e-4 | 4.39e-6 |
| HW sin filtro | 8 | 7.89e-2 | 1.25e-2 | 1.98e-4 | 4.35e-6 |
| HW con filtro EQ | 4 | 7.90e-2 | 1.24e-2 | 1.75e-4 | 2.66e-6 |
| HW con filtro EQ | 8 | 7.92e-2 | 1.25e-2 | 1.81e-4 | 4.12e-6 |
| HW sin filtro EQ | 4 | 7.94e-2 | 1.21e-2 | 2.35e-4 | 3.52e-6 |
| HW sin filtro EQ | 8 | 7.87e-2 | 1.23e-2 | 1.89e-4 | 3.51e-6 |
| **Teórica Q(√(2Eb/N0))** | | **7.87e-2** | **1.25e-2** | **1.91e-4** | **3.87e-6** |

Con 4 bits a 10 dB se alcanzó el tope de 100 realizaciones, que son 16.2 millones de bits, con entre 48 y 73 errores. En ese punto la BER tiene una incertidumbre de alrededor de ±15 %. En los demás puntos se llegó a 100 errores o más.

## SNR de la señal reconstruida frente a la grabación original de 48 kHz, a Eb/N0 = 10 dB

| Señal | 4 bits, ZOH | 4 bits, lineal | 8 bits, ZOH | 8 bits, lineal |
|---|---|---|---|---|
| SW con filtro | 8.52 dB | 9.67 dB | 13.07 dB | 14.21 dB |
| SW sin filtro | 8.22 dB | 9.70 dB | 12.19 dB | 14.46 dB |
| HW con filtro | 1.69 dB | 1.79 dB | 1.92 dB | 1.97 dB |
| HW sin filtro | 1.52 dB | 1.67 dB | 1.74 dB | 1.85 dB |
| HW con filtro EQ | 5.36 dB | 5.85 dB | 6.85 dB | 7.11 dB |
| HW sin filtro EQ | 4.72 dB | 5.35 dB | 6.02 dB | 6.48 dB |

Las curvas completas están en `snr.png` y `mse.png`, y todos los valores en `metricas.csv`.

## Interpretación

- **BER:** sigue la curva teórica Q(√(2Eb/N0)) en las 16 combinaciones de señal, n y reconstrucción, dentro de la dispersión estadística. Confirma que la probabilidad de error depende solo de Eb/N0 y no del contenido de los bits ni de cómo se digitalizó la voz.
- **SNRq:** pasar de 4 a 8 bits mejora la SNRq medida entre 24.8 y 25.5 dB, cerca de los 24 dB teóricos. Con 8 bits la ecuación (1) acierta dentro de 0.3 dB. Con 4 bits la medida queda entre 0.7 y 1.7 dB por debajo, porque la voz pasa mucho tiempo cerca de cero. Allí el error de un cuantizador midrise ya no es uniforme en ±Δ/2 y su potencia supera Δ²/12.
- **Ruido de canal frente a cuantización:** por debajo de unos 4 dB, los errores de canal dominan la SNR reconstruida. Un error en el bit más significativo produce un salto de media escala. Desde unos 8 dB la SNR se aplana en el valor sin canal, que depende de la cuantización, del filtrado o aliasing y de la reconstrucción. La interpolación lineal supera a la ZOH en 1 a 2 dB en la rama de software.
- **Rama de software, con filtro frente a sin filtro:** la SNR frente al original es parecida, entre 12 y 14 dB con 8 bits. El filtro quita el contenido por encima de 3 kHz y además introduce fase. Sin filtro ese contenido se pliega dentro de la banda, como alias. En `espectros.png` y en los espectrogramas se ve que sin filtro sube la energía entre 3 y 4 kHz en los tramos de s y ch, y que con filtro esa banda baja.
- **Rama de hardware:** la SNR frente al original queda en unos 2 dB. Las capturas sí contienen la voz: la estructura de armónicos y formantes se ve en los espectrogramas y la BER es idéntica. Lo que baja la SNR es que el método solo corrige ganancia y retardo. Ese ajuste no compensa la respuesta en frecuencia y en fase de la cadena de reproducción: la tarjeta de sonido, el condensador de acople de 1 µF y el divisor. Esto pesa mucho porque casi la mitad de la energía de esta grabación está por debajo de 300 Hz. Además, el ruido del ADC del ESP32 queda unos 10 dB por debajo de la voz entre 1 y 4 kHz.
- **Diagnóstico de la rama de hardware:** si en lugar de solo ganancia y retardo se ajusta un filtro FIR lineal óptimo de 129 coeficientes, la SNR a 8 kHz pasa de 2.0 a 12.4 dB con filtro y de 1.8 a 10.4 dB sin filtro (`alineacion_hw.csv`). El error dominante es entonces lineal, es decir, ecualizable, y no del muestreo. Para comparar las ramas de igual a igual habría que ecualizar la reproducción o medir su respuesta con un barrido.

## Ecualizador de la rama de hardware

El ecualizador se diseñó solo con el barrido de `audios/barrido`, sin usar la voz. El barrido se reprodujo por la misma salida de audio y se capturó en el nodo A, así que compensa la cadena de reproducción y deja intacto el filtro Sallen-Key.

1. Se buscó la tasa efectiva del barrido (8011.70 Hz, correlación 0.482) y se alineó con la referencia limitada en banda a 8 kHz.
2. Se estimó H(f) = Sxy/Sxx con Welch de 2048 puntos, que da 3.9 Hz de resolución, y la coherencia por frecuencia. H se normalizó a ganancia 1 entre 800 y 1200 Hz.
3. División espectral regularizada: G(f) = H*(f) / (|H(f)|² + λ) con λ = 0.03.
4. G se usó solo entre 80 Hz y 3.9 kHz y donde la coherencia del barrido es al menos 0.9. Fuera de eso G = 0. La banda útil resultó de **86 Hz a 3.5 kHz**: por debajo de unos 85 Hz hay un hueco de coherencia cerca de 78 Hz, y por encima de 3.5 kHz la coherencia cae a casi cero.
5. FIR de 1025 coeficientes por transformada inversa, centrado y con ventana de Hann. Su retardo lo absorbe la alineación.

La figura es `ecualizador.png` y los coeficientes están en `ecualizador_fir.npy`. Con solo ganancia y retardo, la SNR a 8 kHz frente a la referencia pasó de 2.01 a 7.56 dB con filtro y de 1.81 a 6.59 dB sin filtro (`alineacion_hw.csv`). Con 8 bits, interpolación lineal y Eb/N0 = 10 dB la SNR frente al original de 48 kHz pasó de 1.97 a 7.11 dB con filtro y de 1.85 a 6.48 dB sin filtro. Queda por debajo de la rama de software, que llega a 14.2 y 14.5 dB, y por debajo del FIR óptimo ajustado sobre la voz, que llega a 12.4 y 10.4 dB a 8 kHz. Esa diferencia restante puede venir de que el barrido y la voz se capturaron en momentos distintos, del contenido fuera de 86 Hz a 3.5 kHz que el ecualizador anula y del ruido del ADC.

La BER de las variantes ecualizadas también sigue la curva teórica, porque solo depende de Eb/N0.

## Decisiones tomadas

- **Tasa de muestreo del ESP32:** el ESP32 midió 8012.8 Hz con su propio reloj. Antes de remuestrear a 8000 Hz exactos se buscó la tasa efectiva que maximiza la correlación con la referencia, y salió 8012.7 Hz con filtro y 8012.9 Hz sin filtro. Con esas tasas el retardo es el mismo en la primera y la segunda mitad de la señal, así que no queda deriva de reloj.
- **Alineación del hardware:** las capturas se alinearon contra la referencia limitada en banda por `resample_poly`. Las dos salieron con signo -1, porque la cadena de reproducción invierte la polaridad, y se corrigieron.
- **Comparación con el original:** antes de comparar con el original de 48 kHz, cada señal reconstruida se alineó con un retardo y una ganancia por mínimos cuadrados. Ambos se calculan una sola vez por señal y reconstrucción, sin ruido de canal, y se aplican igual a todas las realizaciones. Sin ese ajuste de ganancia, la normalización a pico 1 de cada señal penalizaría de forma arbitraria a las señales filtradas.
- **Promedios:** la SNR por punto se calcula a partir del MSE promediado sobre las realizaciones.

## Archivos

- **Figuras (en `resultados/figuras`):** `ber.png`, `snr.png` y `mse.png` (con las seis señales; las ecualizadas en línea discontinua), `espectros.png` y `espectrogramas.png` (las cuatro originales) y `ecualizador.png`.
- **Tablas:** `metricas.csv` (BER, errores, bits, realizaciones, MSE y SNR por señal, n, Eb/N0 y reconstrucción), `snr_cuantizacion.csv` y `alineacion_hw.csv`.
- **Audios de escucha a 48 kHz con interpolación lineal (en `audios/reconstruidas`):** `*_8bits_10dB_lineal.wav` y `*_4bits_4dB_lineal.wav`.
- **Otros audios:** las seis señales a 8 kHz (`*_8k.wav`) y `referencia_48k.wav`.
- **Consola:** `salida_consola.txt`.
