# Uso: python medir_respuesta.py <barrido_48k.wav> <captura.npy> <prefijo_salida>
# Estima la respuesta H(f) de la cadena de reproducción (PC -> jack -> acople -> nodo A -> ADC)
import numpy as np, sys
from scipy.io import wavfile
from scipy.signal import resample, resample_poly, correlate, csd, welch, coherence
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
fs48, x = wavfile.read(sys.argv[1]); x = x.astype(float); x /= np.abs(x).max()
x8 = resample_poly(x, 1, 6)
h = np.load(sys.argv[2]).astype(float); h -= h.mean()
best = (-1, None)
for fs in np.arange(8011.0, 8015.01, 0.05):
    y = resample(h, int(round(len(h) * 8000 / fs)))
    c = correlate(y, x8, mode='valid', method='fft'); i = np.argmax(np.abs(c))
    rho = abs(c[i]) / np.sqrt(np.dot(x8, x8) * np.dot(y[i:i+len(x8)], y[i:i+len(x8)]))
    if rho > best[0]: best = (rho, fs, i, y)
rho, fs, i, y = best
y = y[i:i+len(x8)] / 2048 * 1.0   # códigos -> fracción de media escala
f, Pxy = csd(x8, y, 8000, nperseg=1024); _, Pxx = welch(x8, 8000, nperseg=1024)
_, C = coherence(x8, y, 8000, nperseg=1024)
H = Pxy / Pxx
m = (f >= 100) & (f <= 3700)
H0 = np.median(np.abs(H[(f > 800) & (f < 1200)]))
mag = 20 * np.log10(np.abs(H) / H0); fase = np.degrees(np.unwrap(np.angle(H)))
# quitar el retardo puro (pendiente lineal de la fase entre 300 y 3000 Hz)
mm = (f > 300) & (f < 3000); p = np.polyfit(f[mm], fase[mm], 1); fase_res = fase - np.polyval(p, f)
print(f'tasa efectiva {fs:.2f} Hz  correlación {rho:.3f}  retardo puro {-p[0]/360*1e3:.3f} ms')
for fr in (60, 100, 200, 300, 500, 1000, 2000, 3000, 3500):
    k = np.argmin(abs(f - fr)); print(fr, f'{mag[k]:.2f} dB', f'{fase_res[k]:.1f}°', f'coh {C[k]:.3f}')
out = sys.argv[3]
with open(out + '.csv', 'w', encoding='utf-8') as fo:
    fo.write('f_Hz,magnitud_dB,fase_sin_retardo_grados,coherencia\n')
    for k in np.where(m)[0]: fo.write(f'{f[k]:.2f},{mag[k]:.3f},{fase_res[k]:.2f},{C[k]:.4f}\n')
fig, ax = plt.subplots(2, 1, figsize=(8, 5.5), sharex=True)
ax[0].semilogx(f[m], mag[m], color='#257de0', lw=2); ax[0].set_ylabel('Magnitud (dB, 0 dB en 1 kHz)'); ax[0].grid(alpha=.25, which='both')
ax[1].semilogx(f[m], fase_res[m], color='#257de0', lw=2); ax[1].set_ylabel('Fase sin retardo (°)'); ax[1].set_xlabel('Frecuencia (Hz)'); ax[1].grid(alpha=.25, which='both')
for a in ax: a.spines[['top', 'right']].set_visible(False)
fig.suptitle('Respuesta de la cadena de reproducción (nodo A, de 100 Hz a 3.7 kHz)')
fig.tight_layout(); fig.savefig(out + '.png', dpi=200)
