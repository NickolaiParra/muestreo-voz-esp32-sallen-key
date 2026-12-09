"""Cadena completa de comunicación digital para las cuatro señales de voz a 8 kHz.

Ramas:
  SW con filtro  : Butterworth digital de 2.º orden (fc = 3 kHz, causal) + 1 de cada 6 muestras
  SW sin filtro  : diezmado directo x[::6]
  HW con filtro  : captura del ESP32-S3 tras el Sallen-Key (audios/capturas/voz/voz_con_filtro.npy)
  HW sin filtro  : captura del ESP32-S3 en el nodo A    (audios/capturas/voz/voz_sin_filtro.npy)
  HW con filtro EQ y HW sin filtro EQ : las mismas capturas con el ecualizador de la cadena de
                   reproducción (sección 3a), aplicado antes de la alineación de retardo y ganancia.

Cadena común (n = 4 y 8 bits): cuantización uniforme midrise en [-1, 1] -> bits en binario
natural -> polar ±A (A = 1, Eb = 1) -> AWGN -> umbral 0 -> decodificación -> reconstrucción a
48 kHz por retención de orden cero (ZOH) y por interpolación lineal.

Uso:  python procesamiento/cadena.py   (lee y escribe con rutas relativas a la raíz del repositorio)
Salidas: tablas en resultados/, figuras en resultados/figuras/ y audios en audios/reconstruidas/.
"""
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.signal import (butter, lfilter, resample, resample_poly, correlate, welch, spectrogram,
                          csd, coherence, fftconvolve)
from scipy.special import erfc
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

RAIZ = Path(__file__).resolve().parent.parent          # raíz del repositorio
VOZ = RAIZ / 'audios' / 'voz_48k.wav'
HW = RAIZ / 'audios' / 'capturas' / 'voz'
BARRIDO = RAIZ / 'audios' / 'barrido'    # barrido_48k.wav y su captura en el nodo A
SAL = RAIZ / 'resultados'
FIG = SAL / 'figuras'
REC = RAIZ / 'audios' / 'reconstruidas'
for _d in (SAL, FIG, REC): _d.mkdir(parents=True, exist_ok=True)

FS48, FS8, M = 48000, 8000, 6
FS_ESP = 8012.8                     # tasa real medida del ADC del ESP32-S3
EBN0_DB = np.arange(0, 11)          # 0 a 10 dB en pasos de 1 dB
BITS = (4, 8)
MIN_ERR, MAX_REAL = 100, 100        # realizaciones: hasta 100 errores o 100 realizaciones
SEMILLA = 2026

# Colores fijos por señal (paleta categórica en orden fijo) y estilo de figuras
# Las dos variantes ecualizadas van al final para que las cuatro señales originales conserven
# su índice en la semilla del generador y sus resultados no dependan del ecualizador.
ORIGINALES = ['SW con filtro', 'SW sin filtro', 'HW con filtro', 'HW sin filtro']
NOMBRES = ORIGINALES + ['HW con filtro EQ', 'HW sin filtro EQ']
COLOR = dict(zip(NOMBRES, ['#257de0', '#f47230', '#00b894', '#f2a600', '#00b894', '#f2a600']))
LINEA = {k: ('--' if k.endswith('EQ') else '-') for k in NOMBRES}
# Ecualizador: banda permitida, coherencia mínima, regularización y número de coeficientes
EQ_BANDA = (80, 3900)
EQ_COH_MIN = 0.9
EQ_LAMBDA = 0.03
EQ_TAPS = 1025
plt.rcParams.update({'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.grid': True, 'grid.alpha': 0.25, 'lines.linewidth': 2,
                     'axes.formatter.use_locale': False})


def ber_teorica(ebn0_db):
    """Pb = Q(sqrt(2 Eb/N0)) para señalización polar con detector de umbral."""
    g = 10 ** (np.asarray(ebn0_db) / 10)
    return 0.5 * erfc(np.sqrt(g))


def retardo(a, b, max_lag=None):
    """Retardo (en muestras) que hay que aplicar a 'a' para alinearla con 'b', y el signo."""
    c = correlate(a, b, mode='full', method='fft')
    lags = np.arange(-len(b) + 1, len(a))
    if max_lag is not None:
        m = np.abs(lags) <= max_lag
        c, lags = c[m], lags[m]
    i = np.argmax(np.abs(c))
    return lags[i], np.sign(c[i])


def desplazar(x, d, n):
    """Devuelve x[d : d+n] rellenando con ceros fuera de rango."""
    y = np.zeros(n)
    i0, i1 = max(d, 0), min(d + n, len(x))
    if i1 > i0:
        y[i0 - d:i1 - d] = x[i0:i1]
    return y


# ---------------------------------------------------------------- 1. referencia a 48 kHz
fs, x = wavfile.read(VOZ)
assert fs == FS48, f'la grabación debe estar a 48 kHz y está a {fs}'
x = x.astype(float)
if x.ndim > 1:
    x = x.mean(axis=1)
x -= x.mean()
x /= np.max(np.abs(x))
N8 = len(x) // M                    # muestras a 8 kHz
N48 = N8 * M
ref48 = x[:N48]
ref8_ideal = resample_poly(x, 1, M)[:N8]   # solo para alinear las capturas del ESP32
print(f'referencia: {len(x)} muestras a 48 kHz ({len(x)/FS48:.2f} s) -> {N8} muestras a 8 kHz')

# ---------------------------------------------------------------- 2. rama software
b, a = butter(2, 3000, fs=FS48)
senales = {
    'SW con filtro': lfilter(b, a, x)[::M][:N8],
    'SW sin filtro': x[::M][:N8],
}

# ---------------------------------------------------------------- 3a. ecualizador de la reproducción
# Se diseña solo con el barrido, que es independiente de la voz. El barrido de 48 kHz se reprodujo
# por la misma salida de audio y se capturó en el nodo A (sin el filtro Sallen-Key). Así el
# ecualizador compensa la cadena PC -> jack -> acople -> divisor -> ADC y deja intacto el filtro.
#  1. Se busca la tasa efectiva del barrido igual que con la voz y se alinea con la referencia
#     limitada en banda a 8 kHz.
#  2. H(f) = Sxy/Sxx (Welch, 2048 puntos, resolución de 3.9 Hz) y la coherencia de cada frecuencia.
#  3. División espectral regularizada: G(f) = H*(f) / (|H(f)|^2 + lambda), con H normalizada a
#     ganancia 1 entre 800 y 1200 Hz y lambda = 0.03 (limita la ganancia a unos +9 dB).
#  4. G se usa solo entre 80 Hz y 3.9 kHz y donde la coherencia es al menos 0.9. Fuera de eso
#     G = 0, porque allí la medición no es confiable (por debajo de unos 85 Hz y por encima de
#     unos 3.5 kHz la coherencia del barrido cae).
#  5. FIR de 1025 coeficientes por transformada inversa, centrado y con ventana de Hann. Su
#     retardo de 512 muestras lo absorbe la alineación posterior.
def respuesta_reproduccion():
    fs, xb = wavfile.read(BARRIDO / 'barrido_48k.wav')
    xb = xb.astype(float)
    xb = (xb.mean(axis=1) if xb.ndim > 1 else xb) / np.max(np.abs(xb))
    xb8 = resample_poly(xb, 1, M)
    hb = np.load(BARRIDO / 'barrido_sin_filtro.npy').astype(float)
    hb -= hb.mean()
    mejor = (-1, None, None)
    for fs_p in np.arange(8011.0, 8015.01, 0.05):
        y = resample(hb, int(round(len(hb) * FS8 / fs_p)))
        c = correlate(y, xb8, mode='valid', method='fft')
        i = np.argmax(np.abs(c))
        rho = abs(c[i]) / np.sqrt(np.dot(xb8, xb8) * np.dot(y[i:i + len(xb8)], y[i:i + len(xb8)]))
        if rho > mejor[0]:
            mejor = (rho, fs_p, y[i:i + len(xb8)])
    rho, fs_b, y = mejor
    f, Sxy = csd(xb8, y, FS8, nperseg=2048)
    _, Sxx = welch(xb8, FS8, nperseg=2048)
    _, coh = coherence(xb8, y, FS8, nperseg=2048)
    return f, Sxy / Sxx, coh, fs_b, rho


f_eq, H_rep, coh_rep, fs_barrido, rho_barrido = respuesta_reproduccion()
H_rep = H_rep / np.median(np.abs(H_rep[(f_eq > 800) & (f_eq < 1200)]))
valida = (f_eq >= EQ_BANDA[0]) & (f_eq <= EQ_BANDA[1]) & (coh_rep >= EQ_COH_MIN)
G_eq = np.where(valida, np.conj(H_rep) / (np.abs(H_rep) ** 2 + EQ_LAMBDA), 0)
g_eq = np.roll(np.fft.irfft(G_eq), EQ_TAPS // 2)[:EQ_TAPS] * np.hanning(EQ_TAPS)
banda_eq = (float(f_eq[valida].min()), float(f_eq[valida].max()))
print(f'barrido: tasa efectiva {fs_barrido:.2f} Hz, correlación {rho_barrido:.3f}; '
      f'ecualizador entre {banda_eq[0]:.0f} y {banda_eq[1]:.0f} Hz')

# ---------------------------------------------------------------- 3. rama hardware
info_hw = {}


def alinear(h):
    """Alinea una captura ya remuestreada a 8 kHz: retardo, signo y ganancia por mínimos cuadrados."""
    d, s = retardo(h, ref8_ideal)
    seg = s * desplazar(h, d, N8)
    g = np.dot(seg, ref8_ideal) / np.dot(seg, seg)
    return d, s, seg, g


for nombre, archivo in [('HW con filtro', 'voz_con_filtro.npy'), ('HW sin filtro', 'voz_sin_filtro.npy')]:
    h = np.load(HW / archivo).astype(float)
    h -= h.mean()
    # El ESP32 midió 8012.8 Hz con su propio reloj, pero el reloj de la tarjeta de sonido del PC
    # también se desvía unos cientos de ppm. Por eso se busca la tasa efectiva (alrededor de
    # 8012.8 Hz) que maximiza la correlación con la referencia y se remuestrea a 8000 Hz exactos.
    fs_ef, mejor = FS_ESP, -1
    for paso, ancho in [(0.1, 4.0), (0.01, 0.15)]:
        for fs_p in np.arange(fs_ef - ancho, fs_ef + ancho + paso / 2, paso):
            y = resample(h, int(round(len(h) * FS8 / fs_p)))
            d, _ = retardo(y, ref8_ideal)
            seg = desplazar(y, d, N8)
            rho = abs(np.dot(seg, ref8_ideal)) / np.sqrt(np.dot(seg, seg) * np.dot(ref8_ideal, ref8_ideal))
            if rho > mejor:
                mejor, fs_mejor = rho, fs_p
        fs_ef = fs_mejor
    h = resample(h, int(round(len(h) * FS8 / fs_ef)))
    # variante ecualizada: el ecualizador va antes de la alineación de retardo y ganancia
    de, se, sege, ge = alinear(fftconvolve(h, g_eq))
    senales[nombre + ' EQ'] = ge * sege
    snr_eq = 10 * np.log10(np.sum(ref8_ideal ** 2) / np.sum((ref8_ideal - ge * sege) ** 2))
    info_hw[nombre + ' EQ'] = dict(fs_efectiva_Hz=round(float(fs_ef), 3), correlacion=round(float(mejor), 4),
                                   inicio_s=de / FS8, signo=int(se), deriva_muestras='',
                                   SNR_8k_ganancia_retardo_dB=round(float(snr_eq), 2), SNR_8k_FIR_optimo_dB='')
    d, s = retardo(h, ref8_ideal)
    seg = s * desplazar(h, d, N8)
    # comprobación de deriva de reloj: retardo en la primera y la segunda mitad
    mitad = N8 // 2
    d1, _ = retardo(seg[:mitad], ref8_ideal[:mitad], 20)
    d2, _ = retardo(seg[mitad:], ref8_ideal[mitad:], 20)
    g = np.dot(seg, ref8_ideal) / np.dot(seg, seg)   # ganancia por mínimos cuadrados
    senales[nombre] = g * seg
    # Diagnóstico (no se usa en la cadena): SNR a 8 kHz frente a la referencia con solo
    # ganancia y retardo, y con el mejor filtro FIR lineal de 129 coeficientes. Si la segunda es
    # mucho mayor, el error viene de la respuesta en frecuencia de la cadena de reproducción.
    snr_gd = 10 * np.log10(np.sum(ref8_ideal ** 2) / np.sum((ref8_ideal - g * seg) ** 2))
    X = np.stack([np.roll(seg, k) for k in range(-64, 65)], axis=1)
    w = np.linalg.lstsq(X, ref8_ideal, rcond=None)[0]
    snr_fir = 10 * np.log10(np.sum(ref8_ideal ** 2) / np.sum((ref8_ideal - X @ w) ** 2))
    info_hw[nombre] = dict(fs_efectiva_Hz=round(float(fs_ef), 3), correlacion=round(float(mejor), 4),
                           inicio_s=d / FS8, signo=int(s), deriva_muestras=int(d2 - d1),
                           SNR_8k_ganancia_retardo_dB=round(float(snr_gd), 2),
                           SNR_8k_FIR_optimo_dB=round(float(snr_fir), 2))
    print(f"{nombre}: tasa efectiva {fs_ef:.2f} Hz (correlación {mejor:.3f}), "
          f"voz desde {d/FS8:.3f} s de la captura, signo {int(s):+d}, "
          f'retardo 1.a mitad {d1} / 2.a mitad {d2} muestras')

for k in [k for k in info_hw if k.endswith('EQ')]:   # las filas EQ van al final de la tabla
    info_hw[k] = info_hw.pop(k)

# normalización a pico 1 de las seis señales
for k in senales:
    senales[k] = senales[k] / np.max(np.abs(senales[k]))
senales = {k: senales[k] for k in NOMBRES}


# ---------------------------------------------------------------- 4. cadena común
def cuantizar(s, n):
    L = 2 ** n
    delta = 2 / L
    idx = np.clip(np.floor((s + 1) / delta), 0, L - 1).astype(np.int64)
    return idx, -1 + (idx + 0.5) * delta


def a_bits(idx, n):
    return ((idx[:, None] >> np.arange(n - 1, -1, -1)) & 1).astype(np.int8).ravel()


def de_bits(bits, n):
    return (bits.reshape(-1, n).astype(np.int64) << np.arange(n - 1, -1, -1)).sum(axis=1)


def reconstruir(xq, metodo):
    if metodo == 'ZOH':
        return np.repeat(xq, M)
    t = np.arange(N48) / M
    return np.interp(t, np.arange(len(xq)), xq)


RECON = ('ZOH', 'lineal')
P_REF = np.mean(ref48 ** 2)

# Retardo y ganancia de cada reconstrucción frente a la referencia, medidos una vez sin ruido
# de canal (con la señal cuantizada a 8 bits) y aplicados igual a todas las realizaciones.
ajuste = {}
for nombre, s in senales.items():
    _, xq = cuantizar(s, 8)
    for r in RECON:
        y = reconstruir(xq, r)
        d, _ = retardo(y, ref48, max_lag=60)
        y = desplazar(y, d, N48)
        ajuste[nombre, r] = (d, np.dot(y, ref48) / np.dot(y, y))


def comparar(y, nombre, r):
    d, g = ajuste[nombre, r]
    e = ref48 - g * desplazar(y, d, N48)
    mse = np.mean(e ** 2)
    return mse


filas, filas_q = [], []
audios = {}
for nombre, s in senales.items():
    for n in BITS:
        idx, xq = cuantizar(s, n)
        bits = a_bits(idx, n)
        sim = 2.0 * bits - 1.0                      # polar: 1 -> +A, 0 -> -A con A = 1, Eb = A^2 Tb = 1
        # SNR de cuantización: medida frente a la ecuación (1) con mp = 1
        snrq_med = 10 * np.log10(np.mean(s ** 2) / np.mean((s - xq) ** 2))
        snrq_teo = 10 * np.log10(3 * 2 ** (2 * n) * np.mean(s ** 2) / 1 ** 2)
        fq = dict(senal=nombre, n=n, potencia_m2=np.mean(s ** 2), SNRq_teorica_dB=snrq_teo,
                  SNRq_medida_dB=snrq_med)
        for r in RECON:   # reconstrucción sin errores de canal (cota superior)
            mse = comparar(reconstruir(xq, r), nombre, r)
            fq[f'SNR_sin_canal_{r}_dB'] = 10 * np.log10(P_REF / mse)
        filas_q.append(fq)

        for e_db in EBN0_DB:
            rng = np.random.default_rng([SEMILLA, NOMBRES.index(nombre), n, int(e_db)])
            sigma = np.sqrt(1 / (2 * 10 ** (e_db / 10)))     # sigma = sqrt(N0/2) con Eb = 1
            errores = total = real = 0
            mse_acum = {r: 0.0 for r in RECON}
            while real < MAX_REAL and (errores < MIN_ERR or real == 0):
                rx = sim + sigma * rng.standard_normal(sim.size)
                bits_rx = (rx > 0).astype(np.int8)
                errores += int(np.count_nonzero(bits_rx != bits))
                total += bits.size
                real += 1
                xr = -1 + (de_bits(bits_rx, n) + 0.5) * (2 / 2 ** n)
                for r in RECON:
                    y = reconstruir(xr, r)
                    mse_acum[r] += comparar(y, nombre, r)
                    if real == 1 and r == 'lineal' and ((n == 8 and e_db == 10) or (n == 4 and e_db == 4)):
                        d, g = ajuste[nombre, r]
                        audios[nombre, n, e_db] = g * desplazar(y, d, N48)
            for r in RECON:
                mse = mse_acum[r] / real
                filas.append(dict(senal=nombre, n=n, EbN0_dB=int(e_db), reconstruccion=r,
                                  BER=errores / total, BER_teorica=float(ber_teorica(e_db)),
                                  errores=errores, bits=total, realizaciones=real,
                                  MSE=mse, SNR_dB=10 * np.log10(P_REF / mse)))
        print(f'{nombre}, {n} bits: listo')


# ---------------------------------------------------------------- 5. tablas
def guardar_csv(ruta, filas):
    cols = list(filas[0].keys())
    with open(ruta, 'w', encoding='utf-8') as f:
        f.write(','.join(cols) + '\n')
        for fi in filas:
            f.write(','.join(f'{fi[c]:.6g}' if isinstance(fi[c], float) else str(fi[c]) for c in cols) + '\n')


guardar_csv(SAL / 'metricas.csv', filas)
guardar_csv(SAL / 'snr_cuantizacion.csv', filas_q)
guardar_csv(SAL / 'alineacion_hw.csv', [dict(senal=k, **v) for k, v in info_hw.items()])


def fila(nombre, n, e, r):
    return next(f for f in filas if f['senal'] == nombre and f['n'] == n and f['EbN0_dB'] == e and f['reconstruccion'] == r)


# ---------------------------------------------------------------- 6. figuras
# BER
fig, ax = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
eb_fino = np.linspace(0, 10, 200)
for j, n in enumerate(BITS):
    ax[j].semilogy(eb_fino, ber_teorica(eb_fino), color='#555555', lw=1.5, label='Teórica Q(√(2Eb/N0))')
    for k, nombre in enumerate(NOMBRES):
        ber = [fila(nombre, n, e, 'ZOH')['BER'] for e in EBN0_DB]
        ax[j].semilogy(EBN0_DB + (k - 2.5) * 0.05, ber, 's' if nombre.endswith('EQ') else 'o', ms=6,
                       mfc='none', mew=1.8, color=COLOR[nombre], label=nombre)
    ax[j].set_title(f'{n} bits')
    ax[j].set_xlabel('Eb/N0 (dB)')
ax[0].set_ylabel('BER')
ax[1].legend(frameon=False)
fig.suptitle('Tasa de error de bit medida y teórica')
fig.tight_layout(); fig.savefig(FIG / 'ber.png', dpi=200); plt.close(fig)

# SNR y MSE
for metrica, etiqueta, log in [('SNR_dB', 'SNR (dB)', False), ('MSE', 'MSE', True)]:
    fig, ax = plt.subplots(2, 2, figsize=(11, 7.5), sharex=True, sharey='row' if not log else True)
    for i, n in enumerate(BITS):
        for j, r in enumerate(RECON):
            for nombre in NOMBRES:
                v = [fila(nombre, n, e, r)[metrica] for e in EBN0_DB]
                ax[i, j].plot(EBN0_DB, v, LINEA[nombre], marker='o', ms=4, color=COLOR[nombre], label=nombre)
            if log:
                ax[i, j].set_yscale('log')
            ax[i, j].set_title(f'{n} bits, reconstrucción {"ZOH" if r == "ZOH" else "lineal"}')
            ax[i, j].set_ylabel(etiqueta)
            if i == 1:
                ax[i, j].set_xlabel('Eb/N0 (dB)')
    ax[0, 1].legend(frameon=False)
    fig.suptitle(f'{etiqueta.split(" ")[0]} de la señal reconstruida frente a la grabación original')
    fig.tight_layout(); fig.savefig(FIG / ('snr.png' if metrica == 'SNR_dB' else 'mse.png'), dpi=200); plt.close(fig)

# Espectros (densidad espectral de Welch) de las cuatro señales originales de 8 kHz
fig, ax = plt.subplots(figsize=(10, 4.5))
for nombre in ORIGINALES:
    f, P = welch(senales[nombre], FS8, nperseg=1024)
    ax.plot(f, 10 * np.log10(P + 1e-15), color=COLOR[nombre], label=nombre)
ax.set_xlabel('Frecuencia (Hz)'); ax.set_ylabel('Densidad espectral (dB/Hz)')
ax.set_xlim(0, 4000); ax.legend(frameon=False)
ax.set_title('Espectro de las cuatro señales a 8 kHz')
fig.tight_layout(); fig.savefig(FIG / 'espectros.png', dpi=200); plt.close(fig)

# Espectrogramas 2x2
fig, ax = plt.subplots(2, 2, figsize=(11, 7), sharex=True, sharey=True)
for k, nombre in enumerate(ORIGINALES):
    f, t, S = spectrogram(senales[nombre], FS8, nperseg=256, noverlap=192)
    im = ax.flat[k].pcolormesh(t, f, 10 * np.log10(S + 1e-12), shading='auto', cmap='magma', vmin=-110, vmax=-30)
    ax.flat[k].set_title(nombre); ax.flat[k].grid(False)
for a_ in ax[1]: a_.set_xlabel('Tiempo (s)')
for a_ in ax[:, 0]: a_.set_ylabel('Frecuencia (Hz)')
fig.colorbar(im, ax=ax, label='dB')
fig.suptitle('Espectrogramas de las cuatro señales a 8 kHz')
fig.savefig(FIG / 'espectrogramas.png', dpi=200); plt.close(fig)

# Ecualizador: respuesta medida de la reproducción y respuesta del ecualizador
fig, ax = plt.subplots(2, 1, figsize=(9, 5.5), sharex=True)
m = (f_eq >= 40) & (f_eq <= 3950)
Gf = np.fft.rfft(g_eq, 8192); fg = np.fft.rfftfreq(8192, 1 / FS8); mg = (fg >= 40) & (fg <= 3950)
ax[0].semilogx(f_eq[m], 20 * np.log10(np.abs(H_rep[m])), color='#257de0', lw=1.5, label='Reproducción |H|')
ax[0].semilogx(fg[mg], 20 * np.log10(np.abs(Gf[mg]) + 1e-6), color='#f47230', lw=1.5, label='Ecualizador |G|')
ax[0].set_ylim(-30, 15); ax[0].set_ylabel('Magnitud (dB)'); ax[0].legend(frameon=False)
for a_ in ax:
    a_.axvspan(banda_eq[0], banda_eq[1], color='#999999', alpha=0.08)
ax[1].semilogx(f_eq[m], coh_rep[m], color='#555555', lw=1.2)
ax[1].axhline(EQ_COH_MIN, color='#555555', ls=':', lw=1)
ax[1].set_ylabel('Coherencia del barrido'); ax[1].set_xlabel('Frecuencia (Hz)')
fig.suptitle(f'Ecualizador de la reproducción (banda útil {banda_eq[0]:.0f} a {banda_eq[1]:.0f} Hz)')
fig.tight_layout(); fig.savefig(FIG / 'ecualizador.png', dpi=200); plt.close(fig)
np.save(SAL / 'ecualizador_fir.npy', g_eq)

# ---------------------------------------------------------------- 7. audios para escucha
corto = {'SW con filtro': 'sw_con_filtro', 'SW sin filtro': 'sw_sin_filtro',
         'HW con filtro': 'hw_con_filtro', 'HW sin filtro': 'hw_sin_filtro',
         'HW con filtro EQ': 'hw_con_filtro_eq', 'HW sin filtro EQ': 'hw_sin_filtro_eq'}
for (nombre, n, e), y in audios.items():
    y = np.clip(y, -1, 1)
    wavfile.write(REC / f'{corto[nombre]}_{n}bits_{e}dB_lineal.wav', FS48, (0.9 * y * 32767).astype(np.int16))
wavfile.write(REC / 'referencia_48k.wav', FS48, (0.9 * ref48 * 32767).astype(np.int16))
for nombre in NOMBRES:
    wavfile.write(REC / f'{corto[nombre]}_8k.wav', FS8, (0.9 * senales[nombre] * 32767).astype(np.int16))

# ---------------------------------------------------------------- 8. resumen en consola
print('\nSNR de cuantización (dB): teórica / medida')
for fq in filas_q:
    print(f"  {fq['senal']:14s} {fq['n']} bits: {fq['SNRq_teorica_dB']:6.2f} / {fq['SNRq_medida_dB']:6.2f}")
print('\nBER (ZOH) a 0, 4, 8 y 10 dB')
for nombre in NOMBRES:
    for n in BITS:
        print(f'  {nombre:14s} {n} bits: ' + '  '.join(f"{fila(nombre, n, e, 'ZOH')['BER']:.3e}" for e in (0, 4, 8, 10)))
print('  teórica           : ' + '  '.join(f'{ber_teorica(e):.3e}' for e in (0, 4, 8, 10)))
print('\nSNR a 10 dB (ZOH / lineal)')
for nombre in NOMBRES:
    for n in BITS:
        print(f"  {nombre:14s} {n} bits: {fila(nombre, n, 10, 'ZOH')['SNR_dB']:6.2f} / {fila(nombre, n, 10, 'lineal')['SNR_dB']:6.2f}")
