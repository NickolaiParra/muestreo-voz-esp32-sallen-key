# Uso: python capturar_voz.py <voz.wav> <nombre_salida>
# Empieza a capturar, espera los primeros bloques, deja 2 s de margen, reproduce la voz y captura 2 s más.
# PUERTO y SALIDA_AUDIO se ajustan al equipo (aquí COM4 y los altavoces Realtek del PC usado).
import sys, time, struct, threading
import numpy as np, serial, sounddevice as sd
from scipy.io import wavfile
from scipy.signal import resample_poly, correlate
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
PUERTO = 'COM4'
SALIDA_AUDIO = "Altavoces (Realtek(R) Audio)"
sd.default.device = (None, [d["name"] for d in sd.query_devices()].index(SALIDA_AUDIO))
FS = 8000; wav, nombre = sys.argv[1], sys.argv[2]
fsv, v = wavfile.read(wav); dur = len(v) / fsv
ser = serial.Serial(PUERTO, 921600, timeout=0.2)
time.sleep(0.3); ser.write(b'x'); time.sleep(0.2); ser.reset_input_buffer(); ser.write(b'g')
datos = bytearray()
while len(datos) < 2000: datos += ser.read(4096)          # ya llegan muestras
t0 = time.time()
while time.time() - t0 < 2.0: datos += ser.read(4096)     # margen previo
sd.play(v, fsv); t1 = time.time()
while time.time() - t1 < dur + 2.0: datos += ser.read(4096)
ser.write(b'x'); time.sleep(0.2); ser.read(65536); ser.close()
muestras, tiempos, i = [], [], 0
while i + 8 <= len(datos):
    if datos[i] == 0xFF and datos[i+1] == 0xFF:
        t_us, n = struct.unpack_from('<IH', datos, i + 2); fin = i + 8 + 2 * n
        if 0 < n <= 128 and fin <= len(datos):
            blk = np.frombuffer(bytes(datos[i+8:fin]), dtype='<u2')
            if blk.max() < 4096: muestras.append(blk); tiempos.append((t_us, n)); i = fin; continue
    i += 1
x = np.concatenate(muestras).astype(float)
t = np.array([a for a, _ in tiempos], float); na = np.cumsum([b for _, b in tiempos])
print(f'muestras {len(x)}  duración {len(x)/FS:.2f} s  tasa real {(na[-1]-na[0])/((t[-1]-t[0])*1e-6):.1f} Hz  códigos {x.min():.0f}-{x.max():.0f}')
np.save(nombre + '.npy', x.astype(np.uint16))
y = x - x.mean(); y = 0.9 * y / np.max(np.abs(y))
wavfile.write(nombre + '.wav', FS, (y * 32767).astype(np.int16))
# verificación: correlación con la voz original diezmada a 8 kHz
r = resample_poly(v.astype(float), 1, fsv // FS); r -= r.mean()
c = correlate(y, r, mode='full', method='fft'); lag = np.argmax(np.abs(c)) - (len(r) - 1)
ini, fin_ = lag / FS, (lag + len(r)) / FS
print(f'voz dentro de la captura: {ini:.2f} s a {fin_:.2f} s (captura {len(y)/FS:.2f} s)  {"COMPLETA" if ini > 0.5 and fin_ < len(y)/FS - 0.5 else "INCOMPLETA"}')
X = np.abs(np.fft.rfft(y * np.hanning(len(y)))); f = np.fft.rfftfreq(len(y), 1 / FS)
fig, ax = plt.subplots(2, 1, figsize=(10, 6))
ax[0].plot(np.arange(len(x)) / FS, x); ax[0].axvspan(ini, fin_, alpha=.15); ax[0].set_xlabel('t (s)'); ax[0].set_ylabel('código ADC')
ax[1].plot(f, 20*np.log10(X/X.max()+1e-12)); ax[1].set_xlabel('f (Hz)'); ax[1].set_ylabel('dB'); ax[1].set_ylim(-80, 3); ax[1].grid(alpha=.3)
fig.suptitle(nombre); fig.tight_layout(); fig.savefig(nombre + '.png', dpi=120)
