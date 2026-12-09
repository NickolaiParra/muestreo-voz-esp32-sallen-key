"""Genera tonos de prueba a 48 kHz para reproducir desde el PC hacia el circuito."""
import numpy as np
from scipy.io import wavfile
FS, DUR = 48000, 10
t = np.arange(FS * DUR) / FS
for f in (1000, 2000, 3000, 4000, 5000, 7000):
    y = 0.5 * np.sin(2 * np.pi * f * t)
    wavfile.write(f'tono_{f}Hz.wav', FS, (y * 32767).astype(np.int16))
    print(f'tono_{f}Hz.wav')
