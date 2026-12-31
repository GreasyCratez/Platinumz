"""Builds Platinumz's sample ROM: Content/platinumz.rom, Content/CREDITS.txt, docs/content_report.tsv.

    python tools/make_content.py            build (renders are kept in build/romsrc and reused)
    python tools/make_content.py --fresh    render again
    python tools/make_content.py --only Saw,Grand     a quick look at some sounds (writes no ROM)

Every recorded note is a render of one of GreasyCratez's own instruments (all computed, nothing sampled, MIT); everything
else is made here from numbers. No recordings by anyone else and nothing from any maker's instrument.

File (little endian): "PLR1", u32 sounds, u32 zones, u32 samples.
  sound: u32 first zone, u32 zones, u32 flags (1 drum kit)
  zone : f32 root (MIDI note heard at the stored rate), f32 rate, u32 start, u32 length, u32 loop start (0 = plays once),
         u8 low key, u8 high key, u8 choke group, u8 spare
  then i16 samples; GUARD samples before and after every zone (after a loop: its beginning again).
"""
import json
import math
import shutil
import struct
import subprocess
import sys
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from ms_list import MS  # noqa: E402

ROOT = HERE.parent
SDK = ROOT.parents[1]
WORK = ROOT / "build/romsrc"
SR, RATE, DRATE, GUARD = 44100, 32000, 44100, 16
FRESH = "--fresh" in sys.argv
ONLY = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None
EXE = ".exe" if sys.platform == "win32" else ""
TAU = 2 * np.pi


def hz(note):
    return 440.0 * 2 ** ((note - 69) / 12)


def midi(f):
    return 69 + 12 * math.log2(f / 440.0)


def rng(*k):
    return np.random.default_rng([2026] + [int(v) & 0xFFFFFFFF for v in k])


# ---- renders of our own instruments -------------------------------------------------------------------------------------
DRY_WORDS = ["Room", "Echo", "Reverb", "Hall", "Chorus", "Phaser", "Tremolo", "Rotary Mix", "Delay", "Rev Mix", "Vibrato", "Hiss",
             "Dust", "Hum", "Tape Drive", "Old Tape", "Human", "Humanize", "Key Noise", "Damper Noise", "Pickup Noise", "Jack Noise",
             "Lo-Fi", "Halo Width"]
DRY_KEEP = ["Room Size", "Room Damp", "Room Air", "Room Kind", "Room Walls", "Room Tone", "Reverb Size", "Reverb Damp", "Reverb Mod",
            "Hall Size", "Hall Damp", "Hall Air", "Echo Time", "Echo Repeat", "Echo Repeats", "Echo Tone", "Delay Time",
            "Delay Repeat", "Delay Tone", "Chorus Rate", "Chorus Depth", "Phaser Rate", "Phaser Depth", "Phaser Peak",
            "Tremolo Type", "Tremolo Rate", "Tremolo Shape", "Chorus Type", "Vibrato Rate", "Vibrato Delay", "Vibrato Air"]
_info = {}


def info(plugin):
    """Its parameters and programs, and a private copy of its library (so another session can rebuild it meanwhile)."""
    if plugin not in _info:
        lib = WORK / "lib" / (plugin + ".dll")
        js = WORK / "lib" / (plugin + ".json")
        src = ROOT.parent / plugin / "build"
        if not lib.exists():
            lib.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(next(q for q in (src / "native").iterdir() if q.suffix in (".dll", ".so", ".dylib")), lib)
            shutil.copy(src / "params.json", js)
        _info[plugin] = (lib, json.loads(js.read_text(encoding="utf-8")))
    return _info[plugin]


def render_path(plugin, program, note, vel, hold, secs):
    return WORK / ("%s_%s_%d_%d_%g_%g.wav" % (plugin, program.replace(" ", "").replace("'", ""), note, vel, hold, secs))


def render(job):
    plugin, program, note, vel, hold, secs = job
    p = render_path(*job)
    if FRESH or not p.exists():
        lib, d = info(plugin)
        args = [str(SDK / ".sdk-tools" / ("host_sim" + EXE)), str(lib), "render", "--out", str(p), "--program",
                str(d["programs"].index(program)), "--notes", "0.05:%d:%d:%g" % (note, vel, hold), "--seconds", "%g" % secs,
                "--24bit", "--stopped"]
        for q in d["params"]:
            if q["name"] == "Play" and "Notes" in (q.get("choices") or []):
                args += ["--set", "Play=Notes"]
            if q["name"] == "Song" and "Off" in (q.get("choices") or []):
                args += ["--set", "Song=Off"]
            n = q["name"]
            if not q.get("choices") and n not in DRY_KEEP and (n in DRY_WORDS):
                args += ["--set", n + "=0"]
        r = subprocess.run(args, capture_output=True, text=True)
        if r.returncode or not p.exists():
            raise SystemExit("%s: %s %s" % (job, r.stdout[-600:], r.stderr[-600:]))
    with wave.open(str(p)) as w:
        n, ch, sw = w.getnframes(), w.getnchannels(), w.getsampwidth()
        raw = np.frombuffer(w.readframes(n), np.uint8).reshape(-1, sw)
    a = np.zeros((len(raw), 4), np.uint8)
    a[:, 4 - sw:] = raw
    x = a.view("<i4").reshape(-1, ch).astype(np.float64) / 2 ** 31
    if ch > 1:
        # the louder side plus a little of the other: summing wide stereo would comb it
        e = (x * x).sum(axis=0)
        k = int(np.argmax(e))
        return 0.8 * x[:, k] + 0.2 * x[:, 1 - k]
    return x[:, 0]


# ---- tools --------------------------------------------------------------------------------------------------------------
def resample(x, ratio):
    """x read `ratio` samples at a time, band-limited (windowed sinc, 48 points)."""
    n = max(1, int(len(x) / ratio) - 2)
    pos = np.arange(n) * ratio
    i = pos.astype(int)
    f = pos - i
    cut = min(1.0, 1.0 / ratio) * 0.95
    pad = np.concatenate([np.zeros(24), x, np.zeros(60)])
    out = np.zeros(n)
    for k in range(-23, 25):
        t = k - f
        out += pad[i + 24 + k] * np.sinc(cut * t) * cut * np.cos(np.pi * t / 49.0) ** 2
    return out


def level_of(x, rate, ms):
    n = max(1, int(rate * ms / 1000))
    c = np.concatenate([[0], np.cumsum(x * x)])
    i = np.arange(len(x))
    a, b = np.maximum(0, i - n // 2), np.minimum(len(x), i + n // 2 + 1)
    return np.sqrt((c[b] - c[a]) / (b - a) + 1e-20)


def find_hz(x, rate, guess):
    """The pitch near `guess` (within 70 cents): (Hz, 1 if a clear line stands there else 0). The centre of gravity of the
    strongest of the first four harmonics' lines, so a chorused note reads as its middle."""
    n = min(len(x), 1 << 15)
    N = 1 << 18
    P = np.abs(np.fft.rfft((x[:n] - x[:n].mean()) * np.hanning(n), N)) ** 2
    df = rate / N
    found = []
    for h in range(1, 5):
        lo = int(h * guess * 2 ** (-0.7 / 12) / df)
        hi = int(h * guess * 2 ** (0.7 / 12) / df) + 2
        if hi >= len(P) - 1:
            break
        band = P[lo:hi]
        found.append((float(band.max()), h, lo, band))
    if not found:
        return guess, 0.0
    best = max(f[0] for f in found)
    top, h, lo, band = next(f for f in found if f[0] >= 0.2 * best)
    w = np.where(band > 0.08 * top, band, 0.0)
    f = float(np.sum((np.arange(len(band)) + lo) * w) / np.sum(w)) * df / h
    around = np.median(P[max(1, int(0.5 * guess / df)): min(len(P), int(6 * guess / df))])
    return f, 1.0 if top > 30 * around else 0.0


def fade_in(x, n=24):
    x = x.copy()
    x[:n] *= np.sin(np.linspace(0, np.pi / 2, n)) ** 2
    return x


def fade_out(x, n):
    x = x.copy()
    n = min(n, len(x))
    x[-n:] *= np.cos(np.linspace(0, np.pi / 2, n)) ** 2
    return x


def lowpass(x, f0, rate, order=2):
    X = np.fft.rfft(x, len(x) + 4096)
    f = np.fft.rfftfreq(len(x) + 4096, 1.0 / rate)
    return np.fft.irfft(X / np.sqrt(1 + (f / f0) ** (2 * order)))[: len(x)]


def highpass(x, f0, rate, order=2):
    X = np.fft.rfft(x, len(x) + 4096)
    f = np.fft.rfftfreq(len(x) + 4096, 1.0 / rate)
    r = (f / f0) ** order
    return np.fft.irfft(X * r / np.sqrt(1 + r * r))[: len(x)]


def noise(n, lo, hi, seed, rate=None):
    rate = rate or RATE
    X = np.fft.rfft(rng(seed).standard_normal(n))
    f = np.fft.rfftfreq(n, 1.0 / rate)
    y = np.fft.irfft(X / np.sqrt(1 + (lo / np.maximum(f, 1)) ** 6) / np.sqrt(1 + (f / hi) ** 8), n)
    return y / (np.abs(y).max() + 1e-12)


class Zone:
    def __init__(self, x, root, loop=0, rate=None, lo=0, hi=127, choke=0, note=None, sure=1.0):
        rate = rate or RATE
        self.x, self.root, self.loop, self.rate, self.lo, self.hi, self.choke = x, root, loop, rate, lo, hi, choke
        self.note, self.sure = note if note is not None else int(round(root)), sure
        self.struck = False


def normalise(z, db=-18.0):
    """Every zone at one loudness: the loudest 0.3 s at `db`, peak under 0.9."""
    lv = level_of(z.x, z.rate, 300)
    if z.loop:
        ref = math.sqrt(np.mean(z.x[z.loop:] ** 2) + 1e-20)
        early = math.sqrt(np.mean(z.x[: z.loop] ** 2) + 1e-20) if z.loop > 0.05 * z.rate else ref
        ref = max(ref, 0.6 * early)                          # struck sounds: the start counts
    else:
        ref = lv.max()
    if z.struck:
        ref = lv.max()
    g = 10 ** (db / 20) / (ref + 1e-12)
    z.x = z.x * min(g, 0.89 / (np.abs(z.x).max() + 1e-12))


# ---- loops from renders -------------------------------------------------------------------------------------------------
def loop_render(y, note, length, bed=False):
    """Attack and then a loop: resampled a hair so the loop is a whole number of periods in an even number of samples; the
    fading inside the loop taken out; its end cross-faded into what comes before its start."""
    guess = hz(note)
    look = y[int(min(0.25, 0.4 * length) * SR):]
    f, sure = find_hz(look, SR, guess)
    f_heard = f
    if sure < 0.6 or abs(1200 * math.log2(f / guess)) > 45:  # bars and bells: believe the key
        f = guess
    want = 1.1 if bed else 0.36
    n_per = max(1, int(round(want * f)))
    L = int(round(n_per * RATE / f))
    L += L & 1
    exact = L / n_per                                        # samples a period at 32 kHz
    z = resample(y, (SR / f) / exact)
    root = midi(RATE / exact)
    ls = int(length * RATE) & ~1
    need = ls + L + GUARD
    if len(z) < need:
        z = np.concatenate([z, np.zeros(need - len(z))])
    X = min(L, ls - 64) if not bed else min(int(0.6 * L), ls - 64)
    a1 = math.sqrt(np.mean(z[ls:ls + L // 2] ** 2) + 1e-14)
    a2 = math.sqrt(np.mean(z[ls + L // 2:ls + L] ** 2) + 1e-14)
    k = max(-32.0 / L, min(32.0 / L, math.log(a1 / a2) / (L / 2)))
    n = np.arange(ls - X, ls + L)
    flat = z[ls - X: ls + L] * np.exp(k * (n - ls))
    body, before = flat[X:].copy(), flat[:X]
    t = (np.arange(X) + 0.5) / X
    a, b = body[L - X:], before
    r = float(np.dot(a, b) / (math.sqrt(np.dot(a, a) * np.dot(b, b)) + 1e-12))
    g = 1 / np.sqrt(np.maximum((1 - t) ** 2 + t ** 2 + 2 * max(-0.3, r) * t * (1 - t), 0.25))
    body[L - X:] = (a * (1 - t) + b * t) * g
    out = np.concatenate([z[:ls], body])
    return Zone(fade_in(out), root, loop=ls, note=note, sure=sure if f == f_heard else 0.0)


def onset(x, rate):
    lv = level_of(x, rate, 1.5)
    return max(0, int(np.argmax(lv > 0.02 * lv.max())) - int(0.0015 * rate))


def one_shot(y, note, secs, rate=None):
    rate = rate or RATE
    z = resample(y, SR / rate)[: int(secs * rate)]
    lv = level_of(z, rate, 10)
    alive = np.nonzero(lv > 0.003 * lv.max())[0]
    z = z[: alive[-1] + 100] if len(alive) else z
    f, sure = find_hz(z[int(0.02 * rate):], rate, hz(note))
    root = midi(f) if sure > 0.8 and abs(1200 * math.log2(f / hz(note))) < 30 else float(note)
    return Zone(fade_out(fade_in(z, 8), min(len(z) // 3, int(0.06 * rate))), root, note=note, sure=sure)


def render_zone(o, note):
    secs = o["len"]
    shot = o.get("shot", False)
    total = secs + (0.4 if shot else 1.8)
    y = render((o["plugin"], o["program"], note, o.get("vel", 100), total + 0.1, total + 0.3))
    y = y[onset(y, SR):]
    if np.abs(y).max() < 1e-4:
        raise SystemExit("silent render: %s %s %d" % (o["plugin"], o["program"], note))
    z = one_shot(y, note, secs) if shot else loop_render(y, note, secs, o.get("bed", False))
    z.struck = True                                          # one loudness by the loudest moment, however fast it dies
    return z


# ---- loops built in the frequency domain ---------------------------------------------------------------------------------
def spread(L, f0, amps, bw_cents, seed, top=14500.0):
    """A spectrum of L/2+1 bins: every harmonic a Gaussian band of bins with random phases. irfft gives L samples that repeat
    by themselves (the PADsynth idea, written here). bw 0 = one bin a harmonic."""
    r = rng(seed, L)
    S = np.zeros(L // 2 + 1)
    k0 = f0 * L / RATE
    for h, a in enumerate(amps, 1):
        c = k0 * h
        if c * RATE / L > top or a <= 0:
            continue
        s = c * (2 ** (bw_cents / 1200) - 1) / 2
        if s < 0.35:
            S[int(round(c))] += a
            continue
        lo, hi = max(1, int(c - 3 * s)), min(L // 2, int(c + 3 * s) + 2)
        g = np.exp(-0.5 * ((np.arange(lo, hi) - c) / s) ** 2)
        S[lo:hi] += a * g / math.sqrt(np.sum(g * g))
    return S * np.exp(1j * r.uniform(0, TAU, len(S)))


def formants(f, peaks):
    out = np.zeros_like(f)
    for centre, width, gain in peaks:
        out += gain / (1 + ((f - centre) / width) ** 2)
    return out


VOWELS = {
    "aah": [(730, 90, 1.0), (1090, 110, 0.55), (2440, 170, 0.25), (3400, 250, 0.12)],
    "ooh": [(340, 60, 1.0), (870, 100, 0.20), (2240, 180, 0.04)],
    "eee": [(290, 60, 1.0), (2250, 160, 0.42), (3010, 220, 0.25)],
    "hmm": [(260, 60, 1.0), (1000, 160, 0.06), (2200, 300, 0.02)],
    "air": [(700, 220, 0.8), (1200, 300, 0.6), (2600, 500, 0.45), (4500, 1200, 0.3)],
}


def partials(tone, f0):
    """Harmonic amplitudes of a tone at this pitch."""
    h = np.arange(1, int(min(14000.0 / f0, 220)) + 1, dtype=float)
    f = h * f0
    if tone in ("strings", "strings_f", "violins", "cellos"):
        a = h ** -(1.05 if tone == "strings" else 0.85)
        body = {"strings": [(300, 160, 1.1), (1100, 500, 0.7), (2700, 900, 0.6)],
                "strings_f": [(320, 180, 1.0), (1400, 700, 0.9), (3100, 1200, 0.9)],
                "violins": [(290, 90, 0.8), (980, 260, 0.9), (2900, 800, 1.0)],
                "cellos": [(110, 60, 1.0), (260, 110, 0.9), (700, 250, 0.6), (1800, 600, 0.35)]}[tone]
        a *= (0.35 + formants(f, body)) / (1 + (f / (5200 if tone != "strings" else 4200)) ** 2)
    elif tone == "synthstr":
        a = h ** -1.0 / (1 + (f / 5500) ** 2)
    elif tone in ("brass", "brass_f", "bone", "trumpet", "horn"):
        centre, top, p = {"brass": (900, 3200, 0.55), "brass_f": (1500, 5200, 0.4), "bone": (600, 2600, 0.5),
                          "trumpet": (1400, 4800, 0.45), "horn": (450, 1500, 0.8)}[tone]
        a = h ** -p / (1 + (f / top) ** 3) * (0.3 + formants(f, [(centre, centre * 0.55, 1.0)]))
    elif tone == "mute":
        a = h ** -0.6 / (1 + (f / 5000) ** 4) * (0.08 + formants(f, [(1800, 260, 1.0), (3300, 400, 0.6)]))
    elif tone == "synthbrass":
        a = h ** -1.0 / (1 + (f / 3800) ** 4)
    elif tone == "clarinet":
        a = h ** -0.9 * np.where(h % 2 == 1, 1.0, 0.08 + 0.3 * (f > 1800)) / (1 + (f / 3200) ** 4)
    elif tone == "oboe":
        a = h ** -0.55 * (0.12 + formants(f, [(1150, 260, 1.0), (2900, 420, 0.55)])) / (1 + (f / 5500) ** 4)
    elif tone in VOWELS:
        a = h ** -0.9 * (0.015 + formants(f, VOWELS[tone]))
    elif tone == "vox":
        a = h ** -0.8 * (0.05 + formants(f, [(520, 90, 1.0), (1500, 130, 0.8), (2900, 250, 0.5)]))
    elif tone == "warm":
        a = h ** -1.3 / (1 + (f / 2200) ** 2)
    elif tone == "glasspad":
        a = np.zeros_like(h)
        for k, v in ((1, 1.0), (2, 0.35), (3, 0.06), (4, 0.28), (7, 0.16), (9, 0.05), (11, 0.09), (16, 0.04)):
            if k <= len(a):
                a[k - 1] = v
    elif tone == "breathpad":
        a = h ** -1.6
    elif tone == "sweep":
        a = h ** -0.8 / (1 + (f / 6000) ** 2)
    elif tone == "dark":
        a = h ** -1.5 / (1 + (f / 900) ** 2)
    elif tone == "halo":
        a = h ** -1.2 * (0.2 + formants(f, [(620, 120, 0.8), (2400, 300, 0.7), (5200, 700, 0.35)]))
    elif tone == "metal":
        a = h ** -0.7 * (0.05 + (np.isin(h, [1, 3, 5, 8, 13, 21, 34]))) / (1 + (f / 8000) ** 2)
    elif tone in ("supersaw", "pwm"):
        a = h ** -1.0
    else:
        raise SystemExit("tone " + tone)
    return a


def pad_zone(o, note):
    f0 = hz(note)
    L = int(o["len"] * RATE) & ~3
    k = max(1, round(f0 * L / RATE))
    f0 = k * RATE / L                                        # the pitch the loop really holds
    tone, seed = o["tone"], note * 131 + sum(map(ord, o["tone"]))
    amps = partials(tone, f0)
    if tone == "supersaw":                                   # seven saws, each a whole number of cycles in the loop
        r = rng(seed)
        x = np.zeros(L)
        t = np.arange(L) / L
        for d, g in zip((-11.6, -6.9, -2.3, 0, 2.3, 6.8, 11.9), (0.6, 0.7, 0.8, 1.0, 0.8, 0.7, 0.6)):
            kk = max(1, round(k * 2 ** (d * o["bw"] / 26 / 1200)))
            S = np.zeros(L // 2 + 1, complex)
            ph = r.uniform(0, TAU)
            h = np.arange(1, int(min(14500 * L / RATE / kk, len(amps))) + 1)
            S[h * kk] = g / h * np.exp(1j * h * ph)
            x += np.fft.irfft(S, L)
    elif tone == "pwm":
        t = np.arange(L) / L
        x = np.zeros(L)
        for det, rate_c, ph in ((0, 1, 0.0), (1, 2, 0.37), (-1, 3, 0.71)):
            kk = max(1, k + det * max(1, round(k * 0.004)))
            saw = lambda p: sum(np.sin(TAU * h * p) / h for h in range(1, int(min(14000 * L / RATE / kk, 80)) + 1))
            phase = kk * t + ph
            x += saw(phase) - saw(phase + 0.5 + 0.38 * np.sin(TAU * (rate_c * t + ph)))
    else:
        x = np.fft.irfft(spread(L, f0, amps, o["bw"], seed), L)
        if o.get("move"):                                    # a resonance that goes up and down once a loop
            y = np.fft.irfft(spread(L, f0, amps * (1 + 0), o["bw"], seed + 1), L)
            bright = np.fft.irfft(spread(L, f0, amps * (0.1 + formants(np.arange(1, len(amps) + 1) * f0, [(3200, 500, 3.0)])), o["bw"], seed + 2), L)
            w = 0.5 - 0.5 * np.cos(TAU * np.arange(L) / L)
            x = x * np.sqrt(1 - w) + bright * np.sqrt(w) * np.sqrt(np.mean(x * x) / (np.mean(bright * bright) + 1e-12)) + 0 * y
    if not o.get("flat"):                                    # slow swells of level taken partly out (still periodic)
        E = np.fft.rfft(x * x)
        cut = max(3, int(round(2.5 * L / RATE)))
        E[cut:] = 0
        E[1:cut] *= 0.5 + 0.5 * np.cos(np.pi * np.arange(1, cut) / cut)
        env = np.fft.irfft(E, L)
        x = x * (np.maximum(env, 0.08 * np.mean(x * x)) / np.mean(x * x)) ** -0.4
    x /= math.sqrt(np.mean(x * x)) + 1e-12
    if o.get("breath"):
        air = np.fft.irfft(np.fft.rfft(rng(seed + 9).standard_normal(L)) * (formants(np.fft.rfftfreq(L, 1 / RATE),
                           [(f0 * 2, f0 * 0.3, 1.0), (f0 * 4, f0 * 0.6, 0.6), (2600, 1200, 0.5), (6500, 2500, 0.3)])), L)
        x += o["breath"] * air / (math.sqrt(np.mean(air * air)) + 1e-12)
    if o.get("trem"):
        n = round(o["trem"] * L / RATE)
        x *= 0.62 + 0.38 * np.abs(np.sin(np.pi * n * np.arange(L) / L + 0.3 * np.sin(TAU * 3 * np.arange(L) / L)))
    # the attack, out of the loop's own tail, so it runs into the loop without a seam
    A = max(64, int(o["a"] * RATE * 1.3)) & ~1
    A = min(A, L - 64)
    lead = x[L - A:].copy()
    t = np.arange(A) / RATE
    env = np.clip(t / max(o["a"], 0.001), 0, 1) ** 1.3
    env[A - 32:] = 1.0
    if o.get("swell"):                                       # brass: dull at first, then opens
        dull = lowpass(np.concatenate([x[L - A:], x[:64]]), max(500, f0 * 2), RATE)[:A]
        w = np.clip((t - 0.004) / o["swell"], 0, 1)
        w[A - 64:] = np.maximum(w[A - 64:], np.linspace(w[A - 64], 1, 64))
        lead = dull * (1 - w) + lead * w
    if o.get("bite"):                                        # bow scratch / lip noise
        nz = noise(A, max(600, f0 * 2), 7000, seed + 5) * np.exp(-t / max(0.012, o["a"] * 0.7))
        nz[A - 64:] *= np.linspace(1, 0, 64)
        lead = lead + o["bite"] * 0.9 * nz
    lead *= env
    out = np.concatenate([fade_in(lead), x])
    if o.get("shot"):
        n = np.arange(len(out)) / RATE
        out = out * np.where(n < o["a"] + 0.05, 1.0, np.exp(-(n - o["a"] - 0.05) / (o["shot"] * 0.28)))
        out = fade_out(out[: int((o["shot"] + 0.12) * RATE)], 600)
        return Zone(out, midi(f0), note=note)
    return Zone(out, midi(f0), loop=A, note=note)


# ---- single cycles -------------------------------------------------------------------------------------------------------
def wave_amps(shape, n):
    """(sine amplitude, cosine amplitude) of harmonics 1..n."""
    h = np.arange(1, n + 1, dtype=float)
    s, c = np.zeros(n), np.zeros(n)
    if shape in ("saw", "sawbass"):
        s = 1 / h
        if shape == "sawbass":
            s *= 1 + 0.6 * np.exp(-((h - 3) / 2.0) ** 2)
    elif shape in ("square", "sqbass"):
        s = np.where(h % 2 == 1, 1 / h, 0)
        if shape == "sqbass":
            s[0] *= 1.3
    elif shape.startswith("pulse"):
        d = 0.25 if shape == "pulse25" else 0.10
        s = (1 - np.cos(TAU * h * d)) / h
        c = np.sin(TAU * h * d) / h
    elif shape == "tri":
        s = np.where(h % 2 == 1, (-1) ** ((h - 1) // 2) / h ** 2, 0)
    elif shape == "sine":
        s[0] = 1
    elif shape == "softsaw":
        s = 1 / h ** 1.5
    elif shape == "sub":
        s[0] = 1.0
        if n > 2:
            s[1], s[2] = 0.18, 0.08
    elif shape == "reso":
        s = 1 / h * (1 + 4 * np.exp(-((h - 9) / 2.2) ** 2)) / (1 + (h / 16.0) ** 4)
    elif shape == "digi1":
        r = rng(11)
        s = np.where(h <= 40, r.uniform(0, 1, n) ** 3 / h ** 0.6, 0)
        s[0] = 1
    elif shape == "digi2":
        for k, v in ((1, 1.0), (5, 0.7), (6, 0.55), (11, 0.4), (13, 0.3), (19, 0.2), (27, 0.1)):
            if k <= n:
                s[k - 1] = v
    elif shape == "formant":
        s = (0.2 + formants(h, [(6, 1.5, 1.0), (14, 2.0, 0.6)])) / h
    elif shape == "organ":
        for k, v in ((1, 1.0), (2, 0.8), (3, 0.55), (4, 0.6), (6, 0.35), (8, 0.3), (10, 0.12), (12, 0.14), (16, 0.2)):
            if k <= n:
                s[k - 1] = v
    elif shape == "sync":
        t = np.arange(4096) / 4096
        X = np.fft.rfft(1 - 2 * np.mod(t * 3.37, 1.0))
        m = min(n, 2000)
        s[:m] = -X.imag[1:m + 1] / 2048
        c[:m] = X.real[1:m + 1] / 2048
    else:
        raise SystemExit("shape " + shape)
    return s, c


def wave_zone(o, note):
    """Four periods, each the same whole number of samples: the loop is exact and the root says the true pitch."""
    P = max(8, int(round(RATE / hz(note))))
    n = max(1, min((P - 1) // 2, int(14500 * P / RATE)))
    s, c = wave_amps(o["shape"], n)
    t = np.arange(P) / P
    one = np.zeros(P)
    for k in range(n):
        if s[k] or c[k]:
            one += s[k] * np.sin(TAU * (k + 1) * t) + c[k] * np.cos(TAU * (k + 1) * t)
    x = np.tile(one, 40 * 4 // 4)
    L = P * 4
    while L < 512:
        L *= 2
    x = np.resize(one, 4 * P + L)
    return Zone(x, midi(RATE / P), loop=4 * P, note=note)


# ---- struck and plucked, made from numbers --------------------------------------------------------------------------------
BELLS = {
    # (ratio, level, seconds to fall to 1/e)
    "soft": [(1, 1, 0.9), (2.0, 0.28, 0.55), (3.01, 0.12, 0.35), (4.17, 0.07, 0.2), (5.43, 0.05, 0.12)],
    "glass": [(1, 1, 0.8), (2.32, 0.55, 0.45), (4.25, 0.34, 0.28), (6.63, 0.2, 0.16), (9.38, 0.1, 0.09), (1.003, 0.6, 0.7)],
    "crystal": [(1, 0.8, 0.7), (3.0, 0.5, 0.3), (5.02, 0.4, 0.22), (8.0, 0.25, 0.14), (11.1, 0.15, 0.08), (2.004, 0.3, 0.5)],
    "tine": [(1, 1, 0.8), (6.27, 0.35, 0.09), (2.76, 0.12, 0.2), (1.002, 0.4, 0.6), (13.3, 0.1, 0.04)],
    "chime": [(0.5, 0.35, 1.1), (1, 1, 0.9), (1.19, 0.5, 0.7), (1.5, 0.3, 0.55), (2.0, 0.55, 0.5), (2.74, 0.3, 0.3), (3.76, 0.2, 0.2), (5.1, 0.12, 0.12)],
}


def bell_zone(o, note):
    f = hz(note)
    secs = o["secs"] * (1.0 if note < 72 else 0.75)
    n = int(secs * RATE)
    t = np.arange(n) / RATE
    x = np.zeros(n)
    r = rng(note, len(o["tone"]))
    scale = min(1.3, (440 / f) ** 0.2)
    for ratio, a, d in BELLS[o["tone"]]:
        if f * ratio < 14500:
            x += a * np.sin(TAU * f * ratio * t + r.uniform(0, 0.5)) * np.exp(-t / (d * scale))
    k = int(0.006 * RATE)
    x[:k] += 0.35 * noise(k, 2500, 12000, note) * np.exp(-np.arange(k) / (0.0012 * RATE))
    return Zone(fade_out(fade_in(x, 24), n // 5), float(note), note=note)


def pluck_zone(o, note):
    f = hz(note)
    tone = o["tone"]
    secs = o["secs"] * min(1.2, (220 / f) ** 0.15)
    n = int(secs * RATE)
    t = np.arange(n) / RATE
    r = rng(note, len(tone), 5)
    x = np.zeros(n)
    top = min(int(14000 / f), 60)
    for h in range(1, top + 1):
        if tone == "glass":
            a = (1.0 if h in (1, 2) else 0.5 if h in (3, 5) else 0.9 / h) * (h ** -0.25)
            d = secs * 0.33 / h ** 0.6
        elif tone == "digi":
            a = abs(math.sin(math.pi * h * 0.18)) / h ** 0.7
            d = secs * 0.3 / h ** 0.5
        elif tone == "soft":
            a = abs(math.sin(math.pi * h * 0.28)) / h ** 1.35
            d = secs * 0.35 / h ** 0.7
        else:                                                # pizzicato section: short, woody, several players
            a = h ** -1.0 * (0.35 + float(formants(np.array([h * f]), [(300, 180, 1.0), (1100, 500, 0.7), (2600, 900, 0.5)])[0]))
            d = 0.16 / h ** 0.55
        players = (-7, 0, 6) if tone == "pizz" else (-3.0, 3.0) if tone == "glass" else (0,)
        for c in players:
            fh = f * h * 2 ** (c / 1200) * math.sqrt(1 + 4e-5 * h * h)
            late = r.uniform(0, 0.012) if tone == "pizz" else 0.0
            tt = np.maximum(t - late, 0)
            x += a * np.sin(TAU * fh * tt + (r.uniform(0, TAU) if tone == "pizz" else 0)) * np.exp(-tt / d) * (t >= late) / len(players)
    k = int(0.008 * RATE)
    x[:k] += (0.5 if tone != "soft" else 0.2) * noise(k, 1500, 9000, note + 3) * np.exp(-np.arange(k) / (0.0016 * RATE))
    return Zone(fade_out(fade_in(x, 24 if tone != "pizz" else 60), n // 4), float(note), note=note)


# ---- one-offs ------------------------------------------------------------------------------------------------------------
def saw_bl(f, t, ph=0.0):
    out = np.zeros(len(t))
    for h in range(1, int(min(13000 / f, 60)) + 1):
        out += np.sin(TAU * h * (f * t + ph)) / h
    return out


def made(o, bank):
    """-> zones"""
    f = o["f"]

    def key(x, note=60.0, loop=0, rate=None):
        z = Zone(x, note, loop=loop, rate=rate, note=int(note))
        normalise(z)
        return [z]

    def periodic(x):                                         # noise built by FFT repeats by itself
        return np.concatenate([x[-64:], x]), 64

    if f == "noise":
        x, ls = periodic(noise(2 * RATE, 40, 15000, 22))
        return key(x, loop=ls)
    if f == "wind":
        n = 4 * RATE
        t = np.arange(n) / n
        a, b = noise(n, 250, 700, 23), noise(n, 900, 1800, 24)
        w = 0.5 + 0.5 * np.sin(TAU * t)
        x, ls = periodic(a * (1 - 0.6 * w) + b * w * 0.7)
        return key(x, loop=ls)
    if f == "vinyl":
        n = 3 * RATE
        r = rng(25)
        x = noise(n, 200, 4000, 26) * 0.06
        for at in r.integers(0, n - 80, 90):
            x[at:at + 60] += r.uniform(0.1, 0.8) * noise(60, 1500, 11000, int(at)) * np.exp(-np.arange(60) / 9)
        x, ls = periodic(x)
        return key(x, loop=ls)
    if f == "hammer":
        n = int(0.09 * RATE)
        t = np.arange(n) / RATE
        x = noise(n, 90, 2500, 27) * np.exp(-t / 0.008) + 0.6 * np.sin(TAU * 140 * t) * np.exp(-t / 0.02)
        return key(fade_out(fade_in(x, 8), 500))
    if f == "chiff":
        n = int(0.2 * RATE)
        t = np.arange(n) / RATE
        x = noise(n, 900, 5000, 28) * (1 - np.exp(-t / 0.008)) * np.exp(-t / 0.045)
        return key(fade_out(x, 800))
    if f == "pick":
        n = int(0.05 * RATE)
        t = np.arange(n) / RATE
        x = noise(n, 2000, 11000, 29) * np.exp(-t / 0.004) + 0.4 * np.sin(TAU * 2300 * t) * np.exp(-t / 0.006)
        return key(fade_out(fade_in(x, 4), 200))
    if f == "impact":
        n = int(1.8 * RATE)
        t = np.arange(n) / RATE
        x = (np.sin(TAU * (38 * t + 6 * (1 - np.exp(-t * 14)))) * np.exp(-t / 0.5)
             + 0.7 * noise(n, 40, 900, 30) * np.exp(-t / 0.22) + 0.35 * noise(n, 2000, 11000, 31) * np.exp(-t / 0.09))
        return key(fade_out(fade_in(np.tanh(1.6 * x), 8), n // 5))
    if f == "riser":
        n = int(2.0 * RATE)
        t = np.arange(n) / RATE
        bands = [noise(n, c * 0.7, c * 1.4, 32 + i) for i, c in enumerate((300, 800, 2000, 5000, 9000))]
        pos = t / t[-1] * 4
        x = sum(b * np.clip(1 - np.abs(pos - i), 0, 1) for i, b in enumerate(bands))
        sweep = 200 * 2 ** (t / t[-1] * 4)
        ph = np.cumsum(sweep) / RATE
        x = x * 0.8 + 0.25 * np.sin(TAU * ph)
        return key(fade_out(x * (t / t[-1]) ** 1.5, 500))
    if f == "revcym":
        n = int(1.6 * RATE)
        x = cymbal(n, RATE, 340, 0.55, 33)
        return key(fade_out(fade_in(x[::-1].copy(), 600), 300))
    if f in ("orchhit", "stab", "rave", "brassfall"):
        n = int((1.3 if f != "stab" else 0.55) * RATE)
        t = np.arange(n) / RATE
        r = rng(34, len(f))
        x = np.zeros(n)
        chord = {"orchhit": [36, 48, 55, 60, 64, 67, 72, 79], "stab": [48, 60, 63, 67, 70], "rave": [48, 60, 63, 67, 72],
                 "brassfall": [55, 60, 64, 67]}[f]
        for note in chord:
            for c in (-9, 0, 8):
                fr = hz(note) * 2 ** (c / 1200)
                if f == "brassfall":
                    pitch = fr * 2 ** (-np.maximum(0, t - 0.3) ** 1.6 * 1.1)
                    ph = np.cumsum(pitch) / RATE
                    x += sum(np.sin(TAU * h * ph + r.uniform(0, TAU)) / h ** 0.8 for h in range(1, int(min(6000 / fr, 24)) + 1))
                else:
                    x += saw_bl(fr, t, r.uniform())
        x /= np.abs(x).max()
        if f == "orchhit":
            x = 0.8 * lowpass(x, 3500, RATE) + 0.35 * x
            x += 0.5 * noise(n, 150, 6000, 35) * np.exp(-t / 0.06) + 0.8 * np.sin(TAU * 62 * t) * np.exp(-t / 0.12)
            x *= (1 - np.exp(-t / 0.004)) * np.exp(-np.maximum(0, t - 0.22) / 0.22)
        elif f == "stab":
            x = lowpass(x, 4200, RATE) * (1 - np.exp(-t / 0.002)) * np.exp(-t / 0.13)
        elif f == "rave":
            x = lowpass(x, 6000, RATE) * (1 - np.exp(-t / 0.006)) * np.exp(-np.maximum(0, t - 0.3) / 0.25)
        else:
            x = lowpass(x, 4000, RATE) * (1 - np.exp(-t / 0.02)) * np.exp(-np.maximum(0, t - 0.45) / 0.22)
        return key(fade_out(x, n // 6))
    if f in ("fmep", "fmbass"):
        out = []
        for note in range(o["lo"], o["hi"] + 1, o["step"]):
            L = int(0.5 * RATE)
            P = RATE / hz(note)
            cycles = max(1, round(0.45 * RATE / P))
            L = int(round(cycles * P)) & ~1
            fr = cycles * RATE / L
            a = int(o["len"] * RATE) & ~1
            n = a + L
            t = (np.arange(n) - a) / RATE
            since = np.arange(n) / RATE
            if f == "fmep":
                idx = 0.25 + 1.6 * np.exp(-since / 0.45) * min(1.0, (330 / fr) ** 0.5)
                idx[a:] = idx[a]
                x = np.sin(TAU * fr * t + idx * np.sin(TAU * fr * t))
                x += 0.22 * np.sin(TAU * fr * t + 0.9 * np.sin(TAU * 14 * fr * t)) * np.exp(-since / 0.07) * (14 * fr < 15000)
                amp = 0.45 + 0.55 * np.exp(-since / 0.6)
            else:
                idx = 0.5 + 2.6 * np.exp(-since / 0.09)
                idx[a:] = idx[a]
                x = np.sin(TAU * fr * t + idx * np.sin(TAU * fr * t) + 0.4 * np.sin(TAU * 2 * fr * t) * np.exp(-since / 0.05))
                amp = 0.6 + 0.4 * np.exp(-since / 0.25)
            amp[a - 32:] = amp[a - 32]
            z = Zone(fade_in(x * amp), midi(fr), loop=a, note=note)
            normalise(z)
            out.append(z)
        return split_keys(out)
    raise SystemExit("made " + f)


# ---- drums ---------------------------------------------------------------------------------------------------------------
def cymbal(n, rate, base, decay, seed):
    t = np.arange(n) / rate
    r = rng(seed)
    x = np.zeros(n)
    for _ in range(46):
        fr = base * r.uniform(1.0, 26.0)
        if fr < rate * 0.45:
            x += np.sin(TAU * fr * t + r.uniform(0, TAU)) * np.exp(-t / (decay * r.uniform(0.4, 1.3))) * r.uniform(0.3, 1)
    x = x / 14 + noise(n, 5000, 17000, seed + 1, rate) * np.exp(-t / (decay * 0.8))
    return highpass(x, 2500, rate)


def drum(kit, pad):
    """One hit of an acoustic-like or street kit, 44.1 kHz."""
    R_ = DRATE
    tight, street = kit == "tight", kit == "street"
    seed = 100 + pad + (40 if tight else 80 if street else 0)

    def T(secs):
        return np.arange(int(secs * R_)) / R_

    def nz(t, lo, hi, s=0):
        return noise(len(t), lo, hi, seed + s, R_)

    def mem(t, f0, drop, dtime, modes):
        ph = f0 * t + f0 * drop * dtime * (1 - np.exp(-t / dtime))
        return sum(a * np.sin(TAU * r * ph) * np.exp(-t / d) for r, a, d in modes)

    if pad == 0:                                             # kick
        if street:
            t = T(0.75)
            x = mem(t, 44, 3.2, 0.022, [(1, 1, 0.30)]) + 0.25 * nz(t, 800, 6000) * np.exp(-t / 0.004)
            x = np.tanh(2.0 * x)
        elif tight:
            t = T(0.28)
            x = mem(t, 62, 2.4, 0.016, [(1, 1, 0.09), (1.6, 0.25, 0.04)]) + 0.5 * nz(t, 1500, 7000) * np.exp(-t / 0.003)
        else:
            t = T(0.45)
            x = mem(t, 54, 1.6, 0.02, [(1, 1, 0.15), (1.59, 0.3, 0.06), (2.3, 0.15, 0.035)]) + 0.45 * nz(t, 900, 5000) * np.exp(-t / 0.005)
    elif pad == 1:                                           # side stick
        t = T(0.12)
        x = mem(t, 395, 0, 1, [(1, 0.6, 0.018), (2.21, 1, 0.012), (4.3, 0.7, 0.008)]) + 0.5 * nz(t, 2000, 9000) * np.exp(-t / 0.004)
    elif pad in (2, 4):                                      # snare, second snare
        hi = pad == 4
        t = T(0.20 if tight else 0.34)
        f0 = (225 if tight else 186) * (1.22 if hi else 1)
        if street:
            f0 = 210 * (1.3 if hi else 1)
        x = mem(t, f0, 0.25, 0.012, [(1, 0.8, 0.07), (1.62, 0.45, 0.05), (2.29, 0.2, 0.035)])
        wires = nz(t, 1400, 11000) * np.exp(-t / (0.055 if tight else 0.10)) + 0.4 * nz(t, 4000, 15000, 1) * np.exp(-t / 0.035)
        x = x + (1.5 if street else 1.1) * wires + 0.7 * nz(t, 600, 12000, 2) * np.exp(-t / 0.004)
        x = np.tanh(1.4 * x)
    elif pad == 3:                                           # clap
        t = T(0.32)
        env = np.zeros(len(t))
        for at in (0.0, 0.009, 0.019, 0.029):
            env += np.where(t >= at, np.exp(-np.maximum(t - at, 0) / 0.0045), 0)
        env += np.where(t >= 0.029, 0.55 * np.exp(-np.maximum(t - 0.029, 0) / (0.05 if tight else 0.09)), 0)
        x = nz(t, 850, 3600 if not street else 5200) * env
    elif pad in (5, 7, 9, 11, 12):                           # toms, low to high
        f0 = {5: 78, 7: 98, 9: 122, 11: 152, 12: 190}[pad] * (1.1 if tight else 1)
        t = T(0.5 if not tight else 0.3)
        x = mem(t, f0, 0.35, 0.03, [(1, 1, 0.16), (1.59, 0.4, 0.09), (2.14, 0.2, 0.06)]) + 0.3 * nz(t, 300, 6000) * np.exp(-t / 0.008)
        if tight:
            x *= np.exp(-t / 0.12)
    elif pad in (6, 8, 10):                                  # hats: closed, pedal, open
        dec = {6: 0.028, 8: 0.045, 10: 0.32}[pad] * (0.7 if tight else 1)
        t = T(dec * 5)
        x = cymbal(len(t), R_, 310 if not street else 420, dec, 7 + (3 if tight else 9 if street else 0))
        if pad == 8:
            x += 0.4 * nz(t, 1000, 6000) * np.exp(-t / 0.006)
    elif pad == 13:                                          # crash
        t = T(1.6)
        x = cymbal(len(t), R_, 260 if not tight else 330, 0.45, 61 + seed)
    elif pad == 14:                                          # shaker
        t = T(0.16)
        x = nz(t, 5000, 13000) * (1 - np.exp(-t / 0.018)) * np.exp(-t / 0.04)
    else:                                                    # ride
        t = T(1.2)
        x = 0.45 * cymbal(len(t), R_, 180, 0.4, 71 + seed) + mem(t, 512, 0, 1, [(1, 0.25, 0.4), (1.52, 0.2, 0.3), (2.67, 0.12, 0.2)])
    x = fade_out(fade_in(x, 6), max(64, len(x) // 6))
    return x


KIT_DB = [-14, -18, -12, -13, -13, -15, -19, -15, -21, -15, -18, -15, -15, -17, -23, -19]


def kit(o):
    zones = []
    name = o["kit"]
    for pad in range(16):
        if name in ("studio", "tight", "street"):
            x = drum(name, pad)
        else:
            y = render(("Machinez", name, 36 + pad, 112, 1.2, 1.6))
            y = y[onset(y, SR):]
            lv = level_of(y, SR, 8)
            alive = np.nonzero(lv > 0.004 * lv.max())[0]
            y = y[: min(len(y), (alive[-1] if len(alive) else len(y)) + 200, int(1.1 * SR))]
            x = fade_out(fade_in(y, 8), max(64, len(y) // 5))
        z = Zone(x, 36.0 + pad, rate=DRATE, lo=36 + pad, hi=36 + pad, choke=1 if pad in (6, 8, 10) else 0, note=36 + pad)
        # by kind of drum: loud kick and snare, quiet hats
        lv = level_of(z.x, z.rate, 50).max()
        z.x = z.x * min(10 ** (KIT_DB[pad] / 20) / (lv + 1e-12), 0.89 / (np.abs(z.x).max() + 1e-12))
        zones.append(z)
    # keys outside the pads play the same kit an octave (16 keys) up or down
    zones[0].lo, zones[-1].hi = 36, 51
    return zones


def split_keys(zones):
    for i, z in enumerate(zones):
        z.lo = 0 if i == 0 else zones[i - 1].hi + 1
        z.hi = 127 if i == len(zones) - 1 else (z.note + zones[i + 1].note) // 2
    return zones


# ---- build ----------------------------------------------------------------------------------------------------------------
def build(entry, bank):
    global RATE
    name, kind, o = entry
    RATE = o.get("sr", 32000)
    if kind == "kit":
        return kit(o)
    if kind == "made":
        return made(o, bank)
    notes = list(range(o["lo"], o["hi"] + 1, o["step"]))
    if o["hi"] - notes[-1] > o["step"] // 2:
        notes.append(o["hi"])
    fn = {"render": render_zone, "pad": pad_zone, "wave": wave_zone, "bell": bell_zone, "pluck": pluck_zone}[kind]
    zones = [fn(o, n) for n in notes]
    for z in zones:
        if kind == "render":                                 # what it really plays: the root says so, and it is in tune
            c = check(z)[0]
            if c is not None and abs(c) < 70:
                z.root += c / 100.0
        normalise(z)
    return split_keys(zones)


def check(z):
    global RATE
    """(cents off, loop click against the loop's own steps, level drift in the loop dB)"""
    cents = click = drift = None
    if z.sure > 0.5 and z.rate != DRATE:
        seg = z.x[z.loop:] if z.loop else z.x[int(0.01 * z.rate):]
        if z.loop:
            seg = np.resize(seg, max(len(seg), 1 << 14))
        f, sure = find_hz(seg, z.rate, hz(z.root))
        if sure > 0.7:
            cents = 1200 * math.log2(f / hz(z.root))
    if z.loop:
        body = z.x[z.loop:]
        # what leads into the loop's start and into its end must be the same, or the jump back is heard
        click = float(np.max(np.abs(z.x[z.loop - 8:z.loop] - z.x[-8:])) / (np.abs(body).max() + 1e-9))
        h = len(body) // 2
        if len(body) > 4000:
            drift = 20 * math.log10((math.sqrt(np.mean(body[h:] ** 2)) + 1e-9) / (math.sqrt(np.mean(body[:h] ** 2)) + 1e-9))
    return cents, click, drift


def write_rom(bank):
    sounds, zones, data, at = [], [], [], 0
    for (name, kind, o), zs in zip(MS, bank):
        sounds.append(struct.pack("<III", len(zones), len(zs), 1 if kind == "kit" else 0))
        for z in zs:
            x = np.round(np.clip(z.x, -1, 1) * 32767).astype("<i2")
            if z.loop and (len(x) - z.loop) & 1:
                raise SystemExit(name + ": odd loop")
            tail = np.resize(x[z.loop:], GUARD) if z.loop else np.zeros(GUARD, "<i2")
            data += [np.zeros(GUARD, "<i2"), x, tail]
            zones.append(struct.pack("<ffIII4B", z.root, z.rate, at + GUARD, len(x), z.loop, z.lo, z.hi, z.choke, 0))
            at += len(x) + 2 * GUARD
    path = ROOT / "Content/platinumz.rom"
    with open(path, "wb") as f:
        f.write(b"PLR1" + struct.pack("<III", len(sounds), len(zones), at))
        f.write(b"".join(sounds) + b"".join(zones))
        for d in data:
            f.write(d.tobytes())
    return path, len(zones), at


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    wanted = [e for e in MS if not ONLY or any(e[0].startswith(n) for n in ONLY)]
    # the renders first, two at a time
    jobs = []
    for name, kind, o in wanted:
        if kind == "render":
            notes = list(range(o["lo"], o["hi"] + 1, o["step"]))
            if o["hi"] - notes[-1] > o["step"] // 2:
                notes.append(o["hi"])
            total = o["len"] + (0.4 if o.get("shot") else 1.8)
            jobs += [(o["plugin"], o["program"], n, o.get("vel", 100), total + 0.1, total + 0.3) for n in notes]
        if kind == "kit" and o["kit"] not in ("studio", "tight", "street"):
            jobs += [("Machinez", o["kit"], 36 + p, 112, 1.2, 1.6) for p in range(16)]
    for p in {j[0] for j in jobs}:
        info(p)
    print("%d renders" % len(jobs), flush=True)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(render, jobs))
    bank, lines = [], ["sound\tnote\troot\tkeys\tseconds\tloop_s\tcents\tclick\tdrift_dB\trms_dB\tpeak"]
    for e in wanted:
        zs = build(e, bank)
        bank.append(zs)
        for z in zs:
            c, k, d = check(z)
            body = z.x[z.loop:] if z.loop else z.x
            lines.append("%s\t%d\t%.2f\t%d-%d\t%.2f\t%.2f\t%s\t%s\t%s\t%.1f\t%.2f" % (
                e[0], z.note, z.root, z.lo, z.hi, len(z.x) / z.rate, (len(z.x) - z.loop) / z.rate if z.loop else 0,
                "" if c is None else "%.1f" % c, "" if k is None else "%.2f" % k, "" if d is None else "%.2f" % d,
                20 * math.log10(level_of(z.x, z.rate, 300).max() + 1e-9), np.abs(z.x).max()))
        print("%-14s %2d zones %6.0f KB" % (e[0], len(zs), sum(len(z.x) for z in zs) * 2 / 1024), flush=True)
    total = sum(len(z.x) for zs in bank for z in zs)
    print("samples %d = %.1f MB" % (total, total * 2 / 1048576))
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs/content_report.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if ONLY:
        return
    path, nz, n = write_rom(bank)
    print("%s: %d sounds, %d zones, %.2f MB" % (path.name, len(bank), nz, path.stat().st_size / 1048576))
    cred = ["Platinumz sample ROM (c) 2026 GreasyCratez, MIT licence like the rest of the plugin.",
            "Each sound is a render of one of GreasyCratez's own instruments (nothing in them is sampled) or is computed by",
            "tools/make_content.py. There are no recordings by anyone else and nothing from any other maker's instrument.", ""]
    for name, kind, o in MS:
        if kind == "render":
            src = '%s "%s"' % (o["plugin"], o["program"])
        elif kind == "kit" and o["kit"] not in ("studio", "tight", "street"):
            src = 'Machinez "%s"' % o["kit"]
        else:
            src = "computed in tools/make_content.py"
        cred.append("%-14s %s" % (name, src))
    (ROOT / "Content/CREDITS.txt").write_text("\n".join(cred) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
