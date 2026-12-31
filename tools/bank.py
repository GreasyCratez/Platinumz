"""Platinumz's 128 factory programs -> src/pl_bank.h. Names and settings are our own.

    python tools/bank.py

The order is permanent once released (parts 2 to 4 of a saved project point at a program's number). Levels are set by
measurement: tools/bank_levels.json (tools/level.py) holds the trim each program needs, added to its Prog Level.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import params as P  # noqa: E402

BANK = []                        # (category, name, settings)
CAT = 0


def cat(name):
    global CAT
    CAT = P.CATS.index(name)


def prog(name, *dicts, **kw):
    s = {}
    for d in dicts:
        s.update(d)
    s.update(kw)
    BANK.append((CAT, name, s))


# ---- building blocks ----------------------------------------------------------------------------------------------------
def osc(n, wave, level=80, **kw):
    d = {"o%d_wave" % n: wave, "o%d_level" % n: level}
    for k, v in kw.items():
        d["o%d_%s" % (n, k)] = v
    return d


def amp(n, a=0, d=60, s=100, r=30):
    return {"o%d_aa" % n: a, "o%d_ad" % n: d, "o%d_as" % n: s, "o%d_ar" % n: r}


def filt(n, cut, res=0, eg=0, a=0, d=50, s=50, r=30, key=30, vel=20):
    return {"o%d_cut" % n: cut, "o%d_res" % n: res, "o%d_feg" % n: eg, "o%d_fa" % n: a, "o%d_fd" % n: d,
            "o%d_fs" % n: s, "o%d_fr" % n: r, "o%d_key" % n: key, "o%d_fvel" % n: vel}


def env(a=0, d=60, s=100, r=30, both=True):
    d_ = amp(1, a, d, s, r)
    if both:
        d_.update(amp(2, a, d, s, r))
    return d_


def fx(n, type_, time=50, tone=50, depth=50, mix=50):
    x = "i%d" % n
    return {x + "type": type_, x + "time": time, x + "tone": tone, x + "depth": depth, x + "mix": mix}


def rev(type_="Hall", send=15, time=45, tone=50):
    return {"rvtype": type_, "rvsend": send, "rvtime": time, "rvtone": tone}


def mod(type_="Chorus", send=30, time=35, depth=40):
    return {"m1type": type_, "m1send": send, "m1time": time, "m1depth": depth}


def eq(lo=0, mid=0, freq=1200, hi=0):
    return {"eqlo": lo, "eqmid": mid, "eqfreq": freq, "eqhi": hi}


def part(n, name, level=70, **kw):
    d = {"p%d_prog" % n: name, "p%d_level" % n: level}
    for k, v in kw.items():
        d["p%d_%s" % (n, k)] = v
    return d


def arp(a="Up", rate="1/16", gate=60, oct=1, swing=50, b=None, brate="1/8", bgate=70, boct=1, latch=0):
    d = {"arpon": 1, "a_pat": a, "a_rate": rate, "a_gate": gate, "a_oct": oct, "a_swing": swing, "latch": latch}
    if b:
        d.update({"b_pat": b, "b_rate": brate, "b_gate": bgate, "b_oct": boct})
    return d


PIANO = dict(env(0, 92, 0, 52), **{"o1_avel": 75})
EP = dict(env(0, 90, 0, 50), **{"o1_avel": 72})
STR = env(20, 60, 100, 58)
PAD = env(55, 70, 100, 76)
BRS = env(12, 72, 82, 40)
BASS = env(0, 82, 40, 30)
PLK = env(0, 76, 0, 66)
BELL = env(0, 90, 0, 80)
DRUM = dict(env(0, 60, 100, 82), **{"o1_avel": 65, "o1_key": 0, "o1_fvel": 0, "rvtype": "Room", "rvsend": 10})

# ---- keys ----------------------------------------------------------------------------------------------------------------
cat("Keys")
prog("Platinum Grand", PIANO, osc(1, "Grand mp", 84, hi="Grand ff", vsw=92), rev("Hall", 20), eq(0, -1, 500, 2))
prog("Bright Ballroom", PIANO, osc(1, "Grand ff", 80), filt(1, 9000, vel=60), rev("Hall", 30, 60), eq(-1, 0, 1200, 3))
prog("Velvet Upright", PIANO, osc(1, "Felt Piano", 86), rev("Room", 18), eq(1, 0, 1200, -1))
prog("Uptown House", PIANO, osc(1, "House Piano", 84), fx(1, "Compressor", 35, 55, 45, 100), rev("Plate", 16), eq(-2, 2, 2500, 3))
prog("Tine Evening", EP, osc(1, "Tine EP mp", 86, hi="Tine EP ff", vsw=100), fx(1, "Chorus", 28, 40, 45, 55), rev("Hall", 16))
prog("Tine Barker", EP, osc(1, "Tine EP ff", 82), fx(1, "Overdrive", 30, 45, 30, 45), fx(2, "Trem / Pan", 55, 100, 55, 100), rev("Room", 14))
prog("Reed Lounge", EP, osc(1, "Reed EP", 84), fx(1, "Trem / Pan", 58, 0, 45, 100), rev("Plate", 18))
prog("Digi Tines", EP, osc(1, "Digi EP", 80), osc(2, "Tine EP mp", 45), amp(2, 0, 88, 0, 50), mod("Chorus", 45), rev("Hall", 22))
prog("Glass Keys", EP, osc(1, "Digi EP", 75), osc(2, "Glass Bell", 40, oct=1), amp(2, 0, 80, 0, 60), mod("Chorus", 35), rev("Hall", 28))
prog("Piano & Strings", PIANO, osc(1, "Grand mp", 84, hi="Grand ff", vsw=92), part(2, "Silk Ensemble", 52), rev("Hall", 26))
prog("Organ Ping", env(0, 60, 100, 26), osc(1, "Organ Click", 80), fx(1, "Rotary", 70, 50, 55, 100), rev("Room", 14))
prog("Sunday Drawbars", env(4, 60, 100, 30), osc(1, "Organ Full", 74), fx(1, "Rotary", 25, 55, 60, 100), rev("Hall", 22))
prog("Jazz Manual", env(0, 60, 100, 26), osc(1, "Organ Jazz", 82), fx(1, "Overdrive", 25, 60, 22, 40), fx(2, "Rotary", 25, 50, 50, 100))
prog("Musette Box", env(14, 60, 100, 34), osc(1, "Squeeze Box", 80), osc(2, "Squeeze Box", 60, fine=11), rev("Room", 20))

# ---- clav and pluck -------------------------------------------------------------------------------------------------------
cat("Clav & Pluck")
prog("Snap Clav", env(0, 80, 0, 24), osc(1, "Clav mp", 84, hi="Clav ff", vsw=88), fx(1, "Compressor", 30, 60, 40, 100), eq(-2, 2, 2200, 4))
prog("Wah Clav", env(0, 80, 0, 24), osc(1, "Clav ff", 82), filt(1, 900, 62, 48, 0, 56, 10, 30, 40, 50), fx(1, "Phaser", 45, 60, 60, 50))
prog("Courtly Quills", env(0, 84, 0, 40), osc(1, "Harpsi", 82), rev("Hall", 24), eq(-1, 0, 1200, 2))
prog("Glass Pluck", PLK, osc(1, "Glass Pluck", 84), mod("Echo", 26, 55, 45), rev("Plate", 24))
prog("Ice Droplet", PLK, osc(1, "Glass Pluck", 70), osc(2, "Crystal", 45, oct=1), amp(2, 0, 70, 0, 60), mod("Ping Pong", 30, 60, 50), rev("Hall", 30))
prog("Digi Koto", PLK, osc(1, "Digi Pluck", 72), osc(2, "Koto", 58), amp(2, 0, 76, 0, 60), rev("Plate", 22))
prog("Soft Nylon Keys", PLK, osc(1, "Nylon Synth", 86), mod("Chorus", 28), rev("Room", 22))
prog("Court Pizz", env(0, 74, 0, 55), osc(1, "Pizz Strings", 86), rev("Hall", 30), eq(0, 1, 900, 1))
prog("Pluck Machine", PLK, osc(1, "Digi Pluck", 80), filt(1, 2600, 34, 40, 0, 52, 0, 40), mod("Ping Pong", 28, 70, 45),
     arp("Glass Eights", "1/16", 55, 2), rev("Plate", 20))
prog("Harp of Glass", PLK, osc(1, "Harp", 82), osc(2, "Glass Pluck", 40, oct=1), amp(2, 0, 74, 0, 66), rev("Hall", 32, 60))

# ---- bells and mallets ------------------------------------------------------------------------------------------------------
cat("Bell & Mallet")
prog("Soft Bell", BELL, osc(1, "Soft Bell", 84), mod("Chorus", 22), rev("Hall", 30))
prog("Crystal Carillon", BELL, osc(1, "Glass Bell", 76), osc(2, "Crystal", 45), amp(2, 0, 80, 0, 74), rev("Hall", 36, 62))
prog("Tine Chimes", BELL, osc(1, "Tine Bell", 84), mod("Ping Pong", 26, 62, 42), rev("Plate", 24))
prog("Temple Chime", BELL, osc(1, "FM Chime", 80), rev("Hall", 36, 70))
prog("Rosewood Marimba", BELL, osc(1, "Marimba", 88), rev("Room", 24))
prog("Bright Bones", BELL, osc(1, "Xylophone", 82), rev("Room", 20), eq(-2, 0, 1200, 2))
prog("Slow Fan Vibes", env(0, 92, 0, 64), osc(1, "Vibes", 84), fx(1, "Trem / Pan", 62, 100, 45, 100), rev("Hall", 26))
prog("Celesta Room", BELL, osc(1, "Celeste", 84), rev("Room", 24))
prog("Thumb Tines", BELL, osc(1, "Kalimba", 86), mod("Echo", 20, 55, 35), rev("Plate", 20))
prog("Little Wind-Up", BELL, osc(1, "Music Box", 80), rev("Plate", 28))
prog("Island Pans", BELL, osc(1, "Steel Drum", 84), mod("Chorus", 25), rev("Room", 24))
prog("Bronze Garden", BELL, osc(1, "Bronze Pots", 72), osc(2, "Wine Glass", 38, oct=1), amp(2, 45, 80, 60, 80), rev("Hall", 34, 66))

# ---- strings -----------------------------------------------------------------------------------------------------------------
cat("Strings")
prog("Silk Ensemble", STR, osc(1, "Strings mf", 78, hi="Strings ff", vsw=104, pan=-18), osc(2, "Violins", 38, pan=22),
     filt(1, 9000, vel=35), mod("Ensemble", 14, 30, 30), rev("Hall", 30, 56))
prog("Short Bows", env(0, 74, 0, 44), osc(1, "Staccato Str", 90), filt(1, 11000, vel=45), rev("Hall", 26, 50), eq(1, 1, 2500, 2))
prog("Marcato Drive", env(0, 66, 90, 42), osc(1, "Marcato Str", 86), osc(2, "Cellos", 46, oct=-1), rev("Hall", 24), eq(0, 1, 2000, 1))
prog("Cinema Violins", env(34, 60, 100, 66), osc(1, "Violins", 80, pan=-20), osc(2, "Violins", 55, fine=9, pan=24), rev("Hall", 40, 66))
prog("Low Cellos", env(24, 60, 100, 56), osc(1, "Cellos", 84), filt(1, 5200, vel=40), rev("Hall", 26))
prog("Tremble Section", STR, osc(1, "Tremolo Str", 82), rev("Hall", 34, 62))
prog("Lone Fiddle", env(16, 60, 100, 44), osc(1, "Solo Violin", 80), {"mode": "Legato", "glide": 45, "l1depth": 16, "l1delay": 350},
     rev("Hall", 30))
prog("Analog Strings", env(40, 70, 100, 68), osc(1, "Synth Strings", 74, pan=-25), osc(2, "PWM Ensemble", 42, pan=25),
     filt(1, 7000, 8), mod("Ensemble", 40, 30, 45), rev("Plate", 22))
prog("Pizz Parade", env(0, 74, 0, 55), osc(1, "Pizz Strings", 82), arp("Waltz Roll", "1/8", 60, 2), rev("Hall", 28))
prog("Octave Bows", env(14, 60, 100, 55), osc(1, "Strings ff", 70), osc(2, "Strings mf", 62, oct=1), rev("Hall", 34, 60), eq(0, 0, 1200, 2))
prog("Stab Section", env(0, 68, 0, 40), osc(1, "Staccato Str", 82), osc(2, "Stab Brass", 52), rev("Hall", 24), eq(1, 2, 2200, 2))

# ---- brass and wind ------------------------------------------------------------------------------------------------------------
cat("Brass & Wind")
prog("Section Gold Room", BRS, osc(1, "Brass mf", 80, hi="Brass ff", vsw=96, pan=-15), osc(2, "Trombones", 46, oct=-1, pan=20),
     filt(1, 7000, 0, 25, 8, 58, 45, 30, 30, 45), rev("Hall", 22))
prog("Punch Brass", env(0, 70, 0, 36), osc(1, "Stab Brass", 88), osc(2, "Synth Brass", 36), amp(2, 0, 62, 0, 36),
     fx(1, "Compressor", 30, 55, 45, 100), rev("Plate", 18), eq(1, 2, 2600, 3))
prog("Royal Horns", env(18, 70, 90, 50), osc(1, "Soft Horns", 84), filt(1, 3600, 0, 20, 30, 60, 60, 40), rev("Hall", 34, 60))
prog("Bone Section", BRS, osc(1, "Trombones", 84), filt(1, 5200, 0, 18, 10, 55, 40, 30), rev("Hall", 24))
prog("Bright Bugle", BRS, osc(1, "Trumpet", 80), {"mode": "Legato", "glide": 20, "l1depth": 12, "l1delay": 400}, rev("Hall", 26))
prog("Cup Mute", BRS, osc(1, "Mute Trumpet", 82), {"mode": "Mono", "l1depth": 9, "l1delay": 450}, rev("Room", 22))
prog("Polysynth Brass", env(10, 74, 80, 44), osc(1, "Synth Brass", 74, pan=-20), osc(2, "Synth Brass", 56, fine=8, pan=22),
     filt(1, 1500, 18, 55, 22, 66, 42, 40, 40, 45), filt(2, 1500, 18, 55, 22, 66, 42, 40, 40, 45), mod("Chorus", 24))
prog("Night Sax", env(8, 70, 92, 36), osc(1, "Sax", 82), {"mode": "Legato", "glide": 28, "l1depth": 14, "l1delay": 380}, rev("Plate", 24))
prog("Silver Flute", env(12, 70, 100, 40), osc(1, "Flute", 82), {"l1depth": 11, "l1delay": 450}, rev("Hall", 28))
prog("Reed Pipes", env(4, 70, 100, 40), osc(1, "Pan Pipes", 74), osc(2, "Chiff", 30, key=60), amp(2, 0, 50, 0, 30), rev("Hall", 36, 62))
prog("Bamboo Mist", env(14, 70, 100, 56), osc(1, "Shakuhachi", 80), {"mode": "Legato", "glide": 60, "l1depth": 18, "l1delay": 500},
     mod("Echo", 24, 62, 40), rev("Hall", 34, 68))
prog("Chamber Winds", env(14, 70, 100, 42), osc(1, "Clarinet", 70, pan=-20), osc(2, "Oboe", 48, pan=25), rev("Hall", 30))

# ---- synth leads ----------------------------------------------------------------------------------------------------------------
cat("Synth Lead")
LEAD = env(2, 70, 90, 32)
prog("Platinum Saw", LEAD, osc(1, "Saw", 66, pan=-12), osc(2, "Saw", 66, fine=12, pan=12), filt(1, 6500, 20, 20, 0, 60, 40),
     filt(2, 6500, 20, 20, 0, 60, 40), mod("Echo", 22, 55, 40), rev("Plate", 14))
prog("Hollow Square", LEAD, osc(1, "Square", 62), osc(2, "Pulse 25", 36, oct=1), {"mode": "Legato", "glide": 40, "l1depth": 14, "l1delay": 300},
     mod("Ping Pong", 22, 55, 40))
prog("Sync Siren", LEAD, osc(1, "Sync Wave", 66, peg=12, pegt=52), filt(1, 7000, 28, 30, 0, 62, 30), {"mode": "Mono", "glide": 25},
     fx(1, "Overdrive", 30, 60, 35, 50), mod("Echo", 24, 60, 40))
prog("Tall Supersaw", env(4, 70, 90, 44), osc(1, "Super Saw", 72), osc(2, "Super Saw", 40, oct=1), rev("Plate", 24), mod("Chorus", 20),
     eq(1, 0, 1200, 2))
prog("Whistle Mono", LEAD, osc(1, "Sine", 72, oct=1), osc(2, "Triangle", 26, oct=1), {"mode": "Legato", "glide": 70, "l1depth": 22, "l1delay": 260},
     rev("Hall", 28))
prog("Ten Percent", LEAD, osc(1, "Pulse 10", 62), osc(2, "Pulse 10", 48, fine=-10), filt(1, 4800, 26, 34, 0, 56, 20), {"mode": "Mono"},
     mod("Echo", 20, 50, 40))
prog("Digital Edge", LEAD, osc(1, "Digital 1", 64), osc(2, "Digital 2", 40, semi=7), filt(1, 8000, 14), mod("Chorus", 34), rev("Plate", 14))
prog("Talking Lead", LEAD, osc(1, "Formant Wave", 70), filt(1, 2400, 48, 42, 8, 62, 30), {"mode": "Legato", "glide": 30},
     fx(1, "Phaser", 40, 55, 55, 40))
prog("Lead Overdriven", env(0, 80, 70, 36), osc(1, "Lead Gtr", 80), {"mode": "Legato", "glide": 24, "l1depth": 16, "l1delay": 320},
     mod("Echo", 24, 55, 38), rev("Plate", 16))
prog("Acid Ribbon", env(0, 66, 40, 24), osc(1, "Saw", 72), filt(1, 420, 78, 62, 0, 54, 6, 30, 30, 50), {"mode": "Legato", "glide": 45},
     fx(1, "Overdrive", 35, 50, 45, 60), arp("Acid Line", "1/16", 55, 1))
prog("Trance Gate", env(0, 70, 80, 36), osc(1, "Super Saw", 74), filt(1, 5200, 22, 20, 0, 54, 30), arp("Trance Gate", "1/16", 60, 1),
     mod("Ping Pong", 28, 55, 45), rev("Plate", 18))

# ---- bass ------------------------------------------------------------------------------------------------------------------------
cat("Bass")
B = dict(BASS, **{"mode": "Mono", "rvsend": 0})
prog("Deep Finger", B, osc(1, "Finger Bass", 90), fx(1, "Compressor", 35, 50, 45, 100), eq(-1, 3, 900, 1))
prog("Picked Edge", B, osc(1, "Pick Bass", 88), fx(1, "Compressor", 30, 55, 40, 100), eq(1, 2, 1800, 1))
prog("Thumb & Pull", B, osc(1, "Slap Bass", 86), fx(1, "Compressor", 28, 55, 50, 100), eq(2, -3, 500, 3))
prog("Smooth Fretless", B, osc(1, "Fretless", 88), {"mode": "Legato", "glide": 55, "l1depth": 9, "l1delay": 420}, mod("Chorus", 30))
prog("Wood Upright", B, osc(1, "Upright", 90), rev("Room", 14), eq(1, 0, 800, -1))
prog("Saw Floor", B, osc(1, "Saw Bass", 76), osc(2, "Sub Bass", 60, oct=-1), filt(1, 700, 26, 38, 0, 54, 10, 30, 30, 40))
prog("Square Cellar", B, osc(1, "Square Bass", 76), filt(1, 900, 20, 30, 0, 56, 20), {"mode": "Legato", "glide": 30})
prog("Rubber FM", B, osc(1, "FM Bass", 86), fx(1, "Compressor", 25, 55, 35, 100))
prog("Night Sub", env(2, 80, 80, 36), osc(1, "Sub Bass", 88), {"mode": "Legato", "glide": 45, "rvsend": 0})
prog("Resonant Knee", B, osc(1, "Reso Bass", 70), filt(1, 520, 68, 52, 0, 52, 8, 30, 35, 60), {"mode": "Legato", "glide": 20})
prog("Club Octaves", B, osc(1, "Saw Bass", 70), osc(2, "Square Bass", 45, oct=1), filt(1, 1300, 24, 36, 0, 52, 0),
     arp("Octave Bass", "1/16", 55, 1), fx(1, "Compressor", 25, 55, 40, 100))
prog("Electro Step", B, osc(1, "Square Bass", 72), osc(2, "Saw Bass", 48, fine=9), filt(1, 800, 40, 44, 0, 50, 0),
     arp("Electro Bass", "1/16", 55, 1, swing=54), fx(1, "Overdrive", 25, 45, 30, 40))
prog("Walking Wood", B, osc(1, "Upright", 90), arp("Walking", "1/8", 80, 1), rev("Room", 16))
prog("Bass & Tines", B, osc(1, "Finger Bass", 88), {"p1_hi": 54, "mode": "Poly"}, part(2, "Tine Evening", 82, lo=55, arp="Off"), rev("Room", 12))

# ---- synth pads -------------------------------------------------------------------------------------------------------------------
cat("Synth Pad")
prog("Warm Blanket", PAD, osc(1, "Warm Pad", 76, pan=-20), osc(2, "Synth Strings", 40, fine=7, pan=22), mod("Chorus", 36), rev("Hall", 32, 66), eq(-1, 1, 2500, 5))
prog("Glass Horizon", PAD, osc(1, "Glass Pad", 72), osc(2, "Air Choir", 34), mod("Ping Pong", 18, 62, 45), rev("Hall", 38, 68))
prog("Breathing Room", PAD, osc(1, "Breath Pad", 76), {"l2sync": "1/1", "l2filt": 22}, filt(1, 3800, 12), rev("Hall", 36, 64))
prog("Rising Tide", PAD, osc(1, "Sweep Pad", 74), filt(1, 900, 40, 52, 82, 82, 40, 70), mod("Ensemble", 20), rev("Hall", 34, 70))
prog("Midnight Floor", PAD, osc(1, "Dark Pad", 80), osc(2, "Sine", 30, oct=-1), rev("Hall", 30, 66))
prog("Halo Field", PAD, osc(1, "Halo Pad", 74), osc(2, "Crystal", 24, oct=1), amp(2, 0, 90, 0, 80), rev("Hall", 42, 74))
prog("Iron Cloud", PAD, osc(1, "Metal Pad", 68), filt(1, 2400, 24, 30, 70, 80, 40, 70), fx(1, "Phaser", 22, 55, 60, 50), rev("Plate", 30))
prog("Slow Motion", PAD, osc(1, "PWM Ensemble", 70), filt(1, 2600, 18), {"l2rate": 0.18, "l2filt": 30, "l2pan": 40}, rev("Hall", 30))
prog("Soft Saw Choir", PAD, osc(1, "Soft Saw", 60, fine=-7), osc(2, "Choir Ooh", 56), filt(1, 2400, 10), mod("Ensemble", 30), rev("Hall", 34))
prog("Dust and Air", PAD, osc(1, "Warm Pad", 68), osc(2, "Vinyl Dust", 40), {"o2_key": 0}, fx(1, "Lo-Fi", 70, 45, 20, 45), rev("Plate", 28))
prog("Gate Garden", env(2, 70, 90, 46), osc(1, "Glass Pad", 72), osc(2, "Super Saw", 30), filt(1, 4200, 16),
     arp("Trance Gate", "1/16", 75, 1), mod("Ping Pong", 30, 60, 50), rev("Hall", 28))
prog("Pad & Bell", PAD, osc(1, "Warm Pad", 74), part(2, "Soft Bell", 52), mod("Chorus", 24), rev("Hall", 36, 64))
prog("Wind Over Steel", PAD, osc(1, "Metal Pad", 44), osc(2, "Wind", 46), {"o2_key": 0}, filt(1, 3200, 30, 22, 80, 80, 50, 70), rev("Hall", 44, 78))

# ---- choir and voice ---------------------------------------------------------------------------------------------------------------
cat("Choir & Vox")
CH = env(30, 70, 100, 68)
prog("Cathedral Aah", CH, osc(1, "Choir Aah", 80), rev("Hall", 42, 70))
prog("Soft Ooh", CH, osc(1, "Choir Ooh", 84), mod("Chorus", 18), rev("Hall", 34, 62))
prog("Bright Eee", CH, osc(1, "Choir Eee", 70), osc(2, "Choir Aah", 45), rev("Plate", 30))
prog("Low Hum", CH, osc(1, "Men Hmm", 86), rev("Hall", 28))
prog("Angel Air", PAD, osc(1, "Air Choir", 80), osc(2, "Glass Pad", 26, oct=1), rev("Hall", 44, 74))
prog("Machine Vox", env(4, 70, 90, 40), osc(1, "Vox Synth", 78), filt(1, 4200, 28, 28, 10, 62, 40), mod("Ensemble", 30), rev("Plate", 20))
prog("Full Voices", CH, osc(1, "Choir Aah", 72, pan=-20), osc(2, "Men Hmm", 60, pan=20), part(2, "Silk Ensemble", 36), rev("Hall", 38, 66))
prog("Vox Pulse", env(0, 68, 0, 40), osc(1, "Vox Synth", 80), arp("Pulse Chord", "1/8", 50, 1), mod("Ping Pong", 24, 55, 45), rev("Hall", 24))

# ---- guitar ----------------------------------------------------------------------------------------------------------------------------
cat("Guitar")
GT = env(0, 86, 0, 40)
prog("Nylon Serenade", GT, osc(1, "Nylon Gtr", 86), rev("Room", 24))
prog("Steel Campfire", GT, osc(1, "Steel Gtr", 84), rev("Room", 20), eq(-1, 0, 1200, 2))
prog("Twelve Shine", GT, osc(1, "Steel Gtr", 76, pan=-25), osc(2, "Steel Gtr", 52, oct=1, fine=6, pan=28), mod("Chorus", 24), rev("Plate", 20))
prog("Clean Chorus", GT, osc(1, "Clean Gtr", 84), mod("Chorus", 55, 30, 50), rev("Hall", 18))
prog("Muted Chank", env(0, 72, 0, 24), osc(1, "Mute Gtr", 90), fx(1, "Compressor", 30, 55, 40, 100), fx(2, "Phaser", 35, 40, 40, 30))
prog("Sitar Drone", GT, osc(1, "Sitar", 80), rev("Hall", 26))
prog("Strum Pattern", GT, osc(1, "Nylon Gtr", 84), arp("Strum Down", "1/16", 90, 1, swing=56), rev("Room", 22))
prog("Glass Guitar", GT, osc(1, "Clean Gtr", 70), osc(2, "Glass Pluck", 36, oct=1), amp(2, 0, 70, 0, 60), mod("Ping Pong", 26, 62, 46), rev("Hall", 24))

# ---- hits and effects --------------------------------------------------------------------------------------------------------------------
cat("Hits & FX")
HIT = env(0, 60, 100, 56)
prog("Grand Orchestra Hit", HIT, osc(1, "Orch Hit", 86), {"o1_key": 0}, rev("Hall", 26))
prog("Falling Horns", HIT, osc(1, "Brass Fall", 84), rev("Hall", 24))
prog("Floor Stab", HIT, osc(1, "Dance Stab", 86), mod("Ping Pong", 30, 55, 45), rev("Plate", 18))
prog("Warehouse Chord", HIT, osc(1, "Rave Chord", 82), filt(1, 3600, 36, 36, 0, 60, 30), mod("Echo", 26, 55, 45), rev("Plate", 16))
prog("Sky Fall", HIT, osc(1, "Impact", 84), osc(2, "Reverse Cym", 50), {"o1_key": 0}, rev("Hall", 40, 74))
prog("Up We Go", env(10, 60, 100, 60), osc(1, "Riser", 82), {"o1_key": 100}, mod("Ping Pong", 24, 60, 45), rev("Hall", 30))

# ---- drums ------------------------------------------------------------------------------------------------------------------------------------
cat("Drums")
prog("Studio Dry Kit", DRUM, osc(1, "Kit Studio", 92), fx(1, "Compressor", 28, 55, 35, 100))
prog("Tight Pop Kit", DRUM, osc(1, "Kit Tight", 92), fx(1, "Compressor", 25, 60, 45, 100), eq(1, 0, 1200, 3))
prog("Street Kit", DRUM, osc(1, "Kit Street", 92), fx(1, "Compressor", 30, 55, 45, 100), eq(-1, -1, 600, 4))
prog("Club Kit", DRUM, osc(1, "Kit Club", 90), eq(1, 0, 1200, 1))
prog("Boom Box Kit", DRUM, osc(1, "Kit Boom", 92), eq(2, 0, 1200, 1))
prog("Hand Drums", DRUM, osc(1, "Kit Hands", 92), rev("Room", 22))
prog("Dusty Kit", DRUM, osc(1, "Kit Studio", 90), fx(1, "Lo-Fi", 62, 55, 30, 100), fx(2, "Compressor", 30, 50, 50, 100))
prog("Stadium Gate Kit", DRUM, osc(1, "Kit Tight", 88), rev("Gated Verb", 45, 55))
prog("Layered Club Kit", DRUM, osc(1, "Kit Club", 82), osc(2, "Kit Street", 56), fx(1, "Compressor", 28, 55, 45, 100))


# ---- out ------------------------------------------------------------------------------------------------------------------------------------------
# the dark and gated ones need their oscillators full up to reach the others' loudness
for _c, _name, _s in BANK:
    if _name in ("Acid Ribbon", "Trance Gate", "Saw Floor", "Square Cellar", "Resonant Knee", "Electro Step", "Gate Garden"):
        for _o in (1, 2):
            if _s.get("o%d_level" % _o, 0) > 0:
                _s["o%d_level" % _o] = 100
        _s.setdefault("i2type", "Compressor")
        _s.update({"i2time": 30, "i2tone": 75, "i2depth": 45, "i2mix": 100})
    if _name == "Sitar Drone":
        _s.update({"i1type": "Compressor", "i1time": 18, "i1tone": 55, "i1depth": 85, "i1mix": 100})
    if _name in ("Bass & Tines", "Trance Gate"):
        _s.update({"i1type": "Compressor", "i1time": 10, "i1tone": 30, "i1depth": 70, "i1mix": 100})
    if _name == "Snap Clav":
        _s.update({"i1type": "Compressor", "i1time": 12, "i1tone": 55, "i1depth": 85, "i1mix": 100})


def cstr(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def write():
    assert len(BANK) == 128, len(BANK)
    names = [b[1] for b in BANK]
    assert len(set(names)) == 128
    levels = {}
    f = HERE / "bank_levels.json"
    if f.exists():
        levels = json.loads(f.read_text(encoding="utf-8"))
    out = ["// written by tools/bank.py: do not edit", "#pragma once", '#include "pl_params.h"', "namespace pl {",
           "struct Set { short id; float v; };", "struct Program { const char* name; const Set* set; int count; };"]
    for n, (c, name, s) in enumerate(BANK):
        s = dict(s)
        s["program"], s["category"] = n, c
        s["plevel"] = max(-24.0, min(12.0, s.get("plevel", 0) + levels.get(name, 0.0)))
        rows = []
        for key, v in s.items():
            i = P.index(key)
            kind, choices = P.P[i][2], P.P[i][7]
            if key in ("p2_prog", "p3_prog", "p4_prog") and isinstance(v, str):
                v = names.index(v) + 1
            elif choices and isinstance(v, str):
                v = choices.index(v)
            assert P.P[i][3] <= v <= P.P[i][4], (name, key, v)
            rows.append((i, float(v)))
        out.append("static const Set kSet%d[] = {%s};" % (n, ", ".join("{%d, %.3ff}" % r for r in sorted(rows))))
    out.append("static const Program kPrograms[] = {")
    for n, (c, name, s) in enumerate(BANK):
        out.append("    {%s, kSet%d, int(sizeof kSet%d / sizeof(Set))}," % (cstr(name), n, n))
    out.append("};")
    first = [next(n for n, b in enumerate(BANK) if b[0] == c) for c in range(len(P.CATS))]
    out.append("static const int kCatFirst[] = {%s};" % ", ".join(map(str, first)))
    out += ["} // namespace pl", ""]
    (HERE.parent / "src/pl_bank.h").write_text("\n".join(out), encoding="utf-8")
    print("128 programs")


if __name__ == "__main__":
    write()
