"""Figura de la respuesta del filtro Sallen-Key: atenuación medida con tonos frente al diseño y al ajuste."""
import numpy as np
from pathlib import Path
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
f_med = np.array([1, 2, 3, 4, 5, 7]) * 1e3
a_med = np.array([-1.45, -3.49, -6.80, -10.27, -13.53, -19.11])   # audios/capturas/resumen_tonos.md
def H(f, f0, Q): return 20 * np.log10(np.abs(1 / (1 - (f / f0) ** 2 + 1j * f / (f0 * Q))))
f = np.logspace(2, np.log10(8000), 400)
fig, ax = plt.subplots(figsize=(6, 3.6))
ax.semilogx(f, H(f, 2766, 0.732), color='#257de0', lw=2, label='Diseño (f0 = 2.77 kHz, Q = 0.73)')
ax.semilogx(f, H(f, 2460, 0.56), color='#f47230', lw=2, label='Ajuste (f0 = 2.46 kHz, Q = 0.56)')
ax.semilogx(f_med, a_med, 'o', ms=7, mfc='none', mew=2, color='#222222', label='Medida con tonos')
ax.axvline(4000, color='#999999', lw=1, ls='--'); ax.text(4100, -2, 'fs/2', color='#666666', fontsize=9)
ax.set_xlabel('Frecuencia (Hz)'); ax.set_ylabel('Atenuación (dB)'); ax.set_ylim(-25, 3)
ax.grid(alpha=.25, which='both'); ax.spines[['top', 'right']].set_visible(False); ax.legend(frameon=False, fontsize=9)
fig.tight_layout(); fig.savefig(Path(__file__).resolve().parent.parent / 'hardware' / 'respuesta_filtro.png', dpi=200)
