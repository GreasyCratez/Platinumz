"""Platinumz's parameters: the one list, written to src/pl_params.h. Ids, order and choices are permanent once released.

    python tools/params.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from ms_list import MS  # noqa: E402

WAVES = [m[0] for m in MS]
CATS = ["Keys", "Clav & Pluck", "Bell & Mallet", "Strings", "Brass & Wind", "Synth Lead", "Bass", "Synth Pad", "Choir & Vox",
        "Guitar", "Hits & FX", "Drums"]
FILTERS = ["Low Pass 24", "LP12 + HP12"]
MODES = ["Poly", "Mono", "Legato"]
LFO_SHAPES = ["Triangle", "Sine", "Saw Up", "Saw Down", "Square", "Random"]
SYNCS = ["Off", "4/1", "2/1", "1/1", "1/2", "1/4", "1/8 D", "1/8", "1/8 T", "1/16"]
ARPSEL = ["Off", "A", "B"]
BUS = ["Effects", "Dry"]
RATES = ["1/4", "1/8", "1/8 T", "1/16", "1/16 T", "1/32"]
RIBDEST = ["Filter", "Pitch", "Volume"]
# names of the arpeggiator's patterns: src/pl_arp.h holds the steps, in the same order
PATTERNS = ["Up", "Down", "Up Down", "As Played", "Random", "Glass Eights", "Bounce", "Three Step", "Octave Jump", "Harp Roll",
            "Stab Syncop", "Off Beats", "Charleston", "Dembow", "Trap Keys", "Two Step", "Funk Clav", "Skank", "Ballad Arp",
            "Waltz Roll", "Gallop", "Trance Gate", "Acid Line", "Electro Bass", "Octave Bass", "Walking", "Strum Down",
            "Pluck Melody", "Call Answer", "Triplet Fall", "Pulse Chord", "Sparse Bells"]
FX_TYPES = ["Off", "Hall", "Room", "Plate", "Gated Verb", "Echo", "Ping Pong", "Chorus", "Ensemble", "Flanger", "Phaser",
            "Trem / Pan", "Rotary", "Exciter", "Overdrive", "Ring Mod", "Compressor", "Lo-Fi"]
INSERTS = FX_TYPES                                           # both inserts take any type
MFX = ["Off", "Chorus", "Ensemble", "Flanger", "Echo", "Ping Pong", "Phaser"]
REVERBS = ["Off", "Room", "Plate", "Hall", "Gated Verb"]

P = []                                                       # (id, name, kind, lo, hi, default, unit, choices)


def F(i, name, lo, hi, d, unit="", log=False):
    P.append((i, name, "log" if log else "float", lo, hi, d, unit, None))


def I(i, name, lo, hi, d, unit=""):
    P.append((i, name, "int", lo, hi, d, unit, None))


def C(i, name, choices, d=0):
    P.append((i, name, "choice", 0, len(choices) - 1, d, "", choices))


def B(i, name, d=0):
    P.append((i, name, "bool", 0, 1, d, "", None))


F("volume", "Volume", -40, 12, 0, "dB")
I("program", "Program", 0, 127, 0)
C("category", "Category", CATS)
# ---- the program being edited (and, through its table, the tones of parts 2 to 4)
F("plevel", "Prog Level", -24, 12, 0, "dB")
I("octave", "Octave", -3, 3, 0)
C("mode", "Voice Mode", MODES)
F("glide", "Glide", 0, 1000, 0, "ms")
I("bend", "Bend Range", 0, 12, 2, "st")
for n in (1, 2):
    o = "o%d_" % n
    O = "Osc%d " % n
    C(o + "wave", O + "Wave", WAVES, 0 if n == 1 else WAVES.index("Strings mf"))
    C(o + "hi", O + "Hi Wave", ["Same"] + WAVES)
    I(o + "vsw", O + "Vel Switch", 1, 127, 100)
    F(o + "level", O + "Level", 0, 100, 80 if n == 1 else 0, "%")
    I(o + "oct", O + "Octave", -3, 3, 0)
    I(o + "semi", O + "Semi", -12, 12, 0, "st")
    I(o + "fine", O + "Fine", -50, 50, 0, "ct")
    F(o + "delay", O + "Delay", 0, 2000, 0, "ms")
    I(o + "pan", O + "Pan", -100, 100, 0)
    C(o + "ftype", O + "Filter", FILTERS)
    F(o + "cut", O + "Cutoff", 30, 20000, 20000, "Hz", log=True)
    F(o + "res", O + "Reso", 0, 100, 0, "%")
    F(o + "hpf", O + "Low Cut", 20, 8000, 20, "Hz", log=True)
    I(o + "feg", O + "EG Amount", -100, 100, 0)
    I(o + "key", O + "Key Track", 0, 100, 30, "%")
    I(o + "fvel", O + "Vel>Filter", 0, 100, 20, "%")
    F(o + "fa", O + "F Attack", 0, 100, 0, "%")
    F(o + "fd", O + "F Decay", 0, 100, 50, "%")
    F(o + "fs", O + "F Sustain", 0, 100, 50, "%")
    F(o + "fr", O + "F Release", 0, 100, 30, "%")
    F(o + "aa", O + "Attack", 0, 100, 0, "%")
    F(o + "ad", O + "Decay", 0, 100, 60, "%")
    F(o + "as", O + "Sustain", 0, 100, 100, "%")
    F(o + "ar", O + "Release", 0, 100, 30, "%")
    I(o + "avel", O + "Vel>Level", 0, 100, 60, "%")
    I(o + "peg", O + "Pitch EG", -24, 24, 0, "st")
    F(o + "pegt", O + "Pitch Time", 0, 100, 25, "%")
F("l1rate", "Vib Rate", 0.1, 20, 5.5, "Hz", log=True)
C("l1shape", "Vib Shape", LFO_SHAPES)
F("l1delay", "Vib Delay", 0, 3000, 0, "ms")
F("l1depth", "Vib Depth", 0, 100, 0, "%")
F("wheelvib", "Wheel Vib", 0, 100, 40, "%")
F("l2rate", "LFO2 Rate", 0.05, 20, 3, "Hz", log=True)
C("l2shape", "LFO2 Shape", LFO_SHAPES)
C("l2sync", "LFO2 Sync", SYNCS)
I("l2filt", "LFO2>Filter", -100, 100, 0)
F("l2amp", "LFO2>Level", 0, 100, 0, "%")
F("l2pan", "LFO2>Pan", 0, 100, 0, "%")
I("press", "Press>Filter", -100, 100, 25)
# ---- effects of the program
for n in (1, 2):
    x = "i%d" % n
    X = "Insert%d " % n
    C(x + "type", X + "Type", INSERTS)
    F(x + "time", X + "Time", 0, 100, 50, "%")
    F(x + "tone", X + "Tone", 0, 100, 50, "%")
    F(x + "depth", X + "Depth", 0, 100, 50, "%")
    F(x + "mix", X + "Mix", 0, 100, 50, "%")
C("m1type", "Master Mod", MFX)
F("m1time", "Mod Time", 0, 100, 35, "%")
F("m1depth", "Mod Depth", 0, 100, 40, "%")
F("m1send", "Mod Send", 0, 100, 0, "%")
C("rvtype", "Reverb Type", REVERBS, 3)
F("rvtime", "Reverb Time", 0, 100, 45, "%")
F("rvtone", "Reverb Tone", 0, 100, 50, "%")
F("rvsend", "Reverb Send", 0, 100, 15, "%")
F("eqlo", "EQ Low", -12, 12, 0, "dB")
F("eqmid", "EQ Mid", -12, 12, 0, "dB")
F("eqfreq", "EQ Mid Freq", 200, 8000, 1200, "Hz", log=True)
F("eqhi", "EQ High", -12, 12, 0, "dB")
PROGRAM_END = len(P)                                         # a program sets everything above; below is the player's own
# ---- real-time controls
I("rtcut", "RT Cutoff", -100, 100, 0)
I("rtres", "RT Resonance", -100, 100, 0)
I("rteg", "RT EG Int", -100, 100, 0)
I("rtrel", "RT Release", -100, 100, 0)
I("ribbon", "Ribbon", -100, 100, 0)
C("ribdest", "Ribbon To", RIBDEST)
B("sw1", "SW1 Oct Up")
B("sw2", "SW2 Osc2 Off")
I("transpose", "Transpose", -12, 12, 0, "st")
I("tune", "Master Tune", -50, 50, 0, "ct")
# ---- combination (part 1 is the program above)
NOTE_LO, NOTE_HI = 0, 127


def part(n):
    p = "p%d_" % n
    N = "P%d " % n
    if n > 1:
        I(p + "prog", N + "Program", 0, 128, 0)
    F(p + "level", N + "Level", 0, 100, 80, "%")
    I(p + "pan", N + "Pan", -100, 100, 0)
    if n > 1:
        I(p + "trans", N + "Transpose", -36, 36, 0, "st")
    I(p + "lo", N + "Key Low", 0, 127, 0)
    I(p + "hi", N + "Key High", 0, 127, 127)
    I(p + "vlo", N + "Vel Low", 1, 127, 1)
    I(p + "vhi", N + "Vel High", 1, 127, 127)
    C(p + "arp", N + "Arp", ARPSEL, 1 if n == 1 else 0)
    C(p + "bus", N + "Output", BUS)


for n in (1, 2, 3, 4):
    part(n)
# ---- arpeggiators
B("arpon", "Arpeggiator")
B("latch", "Arp Latch")
for s, S, pat, rate in (("a", "A ", 5, 3), ("b", "B ", 25, 1)):
    C(s + "_pat", S + "Pattern", PATTERNS, pat)
    C(s + "_rate", S + "Speed", RATES, rate)
    F(s + "_gate", S + "Gate", 5, 100, 70, "%")
    I(s + "_vel", S + "Velocity", 0, 127, 0)
    I(s + "_oct", S + "Octaves", 1, 4, 1)
    I(s + "_swing", S + "Swing", 50, 75, 50, "%")

IDS = [p[0] for p in P]
assert len(IDS) == len(set(IDS)), "two parameters with one id"


def index(i):
    return IDS.index(i)


def cstr(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def write():
    out = ["// written by tools/params.py: do not edit", "#pragma once", '#include "mpc_plugin.h"', "namespace pl {", "enum Id {"]
    out += ["    k_%s," % i for i in IDS]
    out += ["    Count", "};", "constexpr int kProgramParams = %d;" % PROGRAM_END, "constexpr int kNumWaves = %d;" % len(WAVES),
            "constexpr int kNumCats = %d;" % len(CATS)]
    lists = {}
    for p in P:
        if p[7] is not None and tuple(p[7]) not in lists:
            lists[tuple(p[7])] = "kList%d" % len(lists)
    for k, v in lists.items():
        out.append("static const char* const %s[] = {%s};" % (v, ", ".join(cstr(x) for x in k)))
    out += ["struct Def { const char* id; const char* name; char kind; float lo, hi, def; const char* unit; const char* const* list; int n; };",
            "static const Def kDefs[] = {"]
    for i, name, kind, lo, hi, d, unit, ch in P:
        k = {"float": "f", "log": "l", "int": "i", "choice": "c", "bool": "b"}[kind]
        out.append("    {%s, %s, '%s', %sf, %sf, %sf, %s, %s, %d}," % (
            cstr(i), cstr(name), k, float(lo), float(hi), float(d), cstr(unit),
            lists[tuple(ch)] if ch else "nullptr", len(ch) if ch else 0))
    out += ["};", "} // namespace pl", ""]
    (HERE.parent / "src/pl_params.h").write_text("\n".join(out), encoding="utf-8")
    print("%d parameters, %d of them in a program" % (len(P), PROGRAM_END))


if __name__ == "__main__":
    write()
