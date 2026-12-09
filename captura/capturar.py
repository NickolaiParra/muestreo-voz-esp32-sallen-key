"""Captura las muestras del ESP32-S3 y las guarda como WAV de 8 kHz.

Uso:  python capturar.py COM5 6 voz_con_filtro
      (puerto, segundos, nombre de salida sin extensión)
Genera nombre.wav (int16, 8 kHz), nombre.npy (códigos crudos de 12 bits)
y nombre.png (forma de onda y espectro).
"""
import sys, time, struct
import numpy as np
import serial
from scipy.io import wavfile
import matplotlib.pyplot as plt

puerto, segundos, nombre = sys.argv[1], float(sys.argv[2]), sys.argv[3]
FS = 8000

ser = serial.Serial(puerto, 921600, timeout=0.2)
time.sleep(0.5); ser.write(b'x'); time.sleep(0.2); ser.reset_input_buffer()
ser.write(b'g')
datos = bytearray(); t0 = time.time()
while time.time() - t0 < segundos + 0.5:
    datos += ser.read(4096)
ser.write(b'x'); time.sleep(0.2); ser.read(65536); ser.close()

# separar bloques: FF FF | t_us (u32) | n (u16) | n * u16
muestras, tiempos, i = [], [], 0
while i + 8 <= len(datos):
    if datos[i] == 0xFF and datos[i+1] == 0xFF:
        t_us, n = struct.unpack_from('<IH', datos, i + 2)
        fin = i + 8 + 2 * n
        if 0 < n <= 128 and fin <= len(datos):
            blk = np.frombuffer(bytes(datos[i+8:fin]), dtype='<u2')
            if blk.max() < 4096:
                muestras.append(blk); tiempos.append((t_us, n)); i = fin; continue
    i += 1
x = np.concatenate(muestras).astype(float)

# tasa real medida con los tiempos del ESP32
t = np.array([a for a, _ in tiempos], dtype=float); n_acum = np.cumsum([b for _, b in tiempos])
fs_real = (n_acum[-1] - n_acum[0]) / ((t[-1] - t[0]) * 1e-6)
print(f'muestras: {len(x)}   duración: {len(x)/FS:.2f} s   tasa real: {fs_real:.1f} Hz')
print(f'código mín: {x.min():.0f}   máx: {x.max():.0f}   media: {x.mean():.0f}   (rango útil 0 a 4095)')
if x.min() < 50 or x.max() > 4045:
    print('AVISO: la señal se recorta. Baja el volumen del PC.')

np.save(nombre + '.npy', x.astype(np.uint16))
y = x - x.mean(); y = 0.9 * y / np.max(np.abs(y))
wavfile.write(nombre + '.wav', FS, (y * 32767).astype(np.int16))

X = np.abs(np.fft.rfft(y * np.hanning(len(y)))); f = np.fft.rfftfreq(len(y), 1 / FS)
XdB = 20 * np.log10(X / X.max() + 1e-12)
print(f'pico del espectro: {f[np.argmax(X)]:.0f} Hz')
fig, ax = plt.subplots(2, 1, figsize=(10, 6))
ax[0].plot(np.arange(len(x[:400])) / FS * 1e3, x[:400]); ax[0].set_xlabel('t (ms)'); ax[0].set_ylabel('código ADC')
ax[1].plot(f, XdB); ax[1].set_xlabel('f (Hz)'); ax[1].set_ylabel('dB'); ax[1].set_ylim(-80, 3); ax[1].grid(alpha=.3)
fig.suptitle(nombre); fig.tight_layout(); fig.savefig(nombre + '.png', dpi=120)
print('guardado:', nombre + '.wav', nombre + '.npy', nombre + '.png')
