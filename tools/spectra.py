"""Numbers for the demo files, since nobody can listen: peak, RMS, share of energy by band, and the largest sample jump
against the usual one (clicks)."""
import wave
from pathlib import Path
import numpy as np

root = Path(__file__).resolve().parents[1]
for p in sorted((root / "build/demos").glob("*.wav")):
    w = wave.open(str(p))
    x = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2).astype(float) / 32768
    m = x.mean(axis=1)
    P = np.abs(np.fft.rfft(m)) ** 2
    f = np.fft.rfftfreq(len(m), 1 / 44100)
    bands = [(0, 120), (120, 500), (500, 2000), (2000, 6000), (6000, 22050)]
    share = " ".join("%3.0f%%" % (100 * P[(f >= a) & (f < b)].sum() / P.sum()) for a, b in bands)
    d = np.abs(np.diff(x[:, 0]))
    side = np.sqrt(np.mean((x[:, 0] - x[:, 1]) ** 2)) / (2 * np.sqrt(np.mean(m ** 2)) + 1e-9)
    print("%-16s peak %.2f  rms %.1f dB  <120/500/2k/6k/up: %s  side %.2f  jump %.1f x" % (
        p.name, np.abs(x).max(), 20 * np.log10(np.sqrt(np.mean(x ** 2))), share, side, d.max() / (np.percentile(d, 99.9) + 1e-9)))
