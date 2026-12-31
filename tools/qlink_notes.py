"""Turns every Q-Linked parameter of the real library while keys are played (the shared qlink_check plays no notes):
    python tools/qlink_notes.py          (after tools/build_all.py)"""
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SDK = HERE.parents[1]
sys.path.insert(0, str(HERE / "tools"))
from params import IDS, P  # noqa: E402

exe = HERE / "build" / "tmp" / "qlink_notes.exe"
zig = next((SDK / ".sdk-tools" / "zigenv").rglob("zig.exe"))
subprocess.run([str(zig), "c++", "-O2", "-std=c++17", "-I", str(SDK / "framework"), str(HERE / "tools/qlink_notes.cpp"), "-o", str(exe)], check=True)
used = sorted({v for page in json.loads((HERE / "skins/Q-Links.json").read_text(encoding="utf-8"))["Screen Mode Q-Links"]["map"]
               for v in page["Q-Links"].values() if v >= 0})


def norm(name, value):
    i, _, _, lo, hi = IDS.index(name), None, None, P[IDS.index(name)][3], P[IDS.index(name)][4]
    return "%d=%.5f" % (i, (value - lo) / (hi - lo))


def setup(name):
    """What has to be set before this control can be heard."""
    s = []
    if name.startswith("o2_") or name == "sw2":
        s += [("o2_level", 80)]
    if name.startswith(("o1_", "o2_")) and name[3:] in ("vsw",):
        s += [(name[:3] + "hi", 90)]
    if name[:3] in ("p2_", "p3_", "p4_"):
        s += [(name[:3] + "prog", 30)]
    if name.startswith(("a_", "p1_arp", "p2_arp", "latch")) or name.startswith("b_") or name in ("arpon", "p3_arp", "p4_arp"):
        s += [("arpon", 1)] if name != "arpon" else []
    if name.startswith("b_") or name.startswith("p1_arp"):
        s += [("p1_arp", 2)] if name != "p1_arp" else []
    if name.startswith("l1"):
        s += [("l1depth", 60)] if name != "l1depth" else []
    if name.startswith("l2"):
        s += [("l2filt", 80), ("o1_cut", 900)] if name != "l2filt" else [("o1_cut", 900)]
    if name[:3] in ("o1_", "o2_") and name[3:] in ("res", "feg", "key", "fvel", "fa", "fd", "fs", "fr", "ftype", "hpf"):
        c = name[:3]
        s += [(c + "cut", 900)]
        if name[3:] in ("fa", "fd", "fs", "fr"):
            s += [(c + "feg", 80)]
        if name[3:] == "hpf":
            s += [(c + "ftype", 1)]
    if name in ("b_swing", "b_oct"):
        s += [("b_pat", 0)]                  # "Walking" holds over its off steps and is 16 long: swing and octaves do not show
    if name[3:] == "pegt":
        s += [(name[:3] + "peg", 12)]
    for n in ("1", "2"):
        if name.startswith("i" + n) and name != "i%stype" % n:
            s += [("i%stype" % n, 5 if name.endswith("time") else 14)]
    if name.startswith("m1") and name != "m1type":
        s += [("m1type", 1 if name != "m1time" else 4)] + ([("m1send", 70)] if name != "m1send" else [])
    if name == "m1type":
        s += [("m1send", 70)]
    if name.startswith("rv"):
        s += [("rvsend", 60)] if name != "rvsend" else []
    if name == "eqfreq":
        s += [("eqmid", 9)]
    if name == "ribdest":
        s += [("ribbon", 70)]
    out = []
    for n, v in s:
        out += ["--set", norm(n, v)]
    return out


def one(p):
    r = subprocess.run([str(exe), str(HERE / "build/native/platinumz.dll")] + setup(IDS[p]) + [str(p)], capture_output=True, text=True)
    lines = [s for s in r.stdout.splitlines() if not s.startswith("repeat")]
    print(("\n".join(lines) if lines else "LOOK  param %d: no answer (exit %d)" % (p, r.returncode)) + "  [%s]" % IDS[p], flush=True)
    return r.returncode != 0


with ThreadPoolExecutor(1) as pool:
    bad = sum(pool.map(one, used))
print("%d controls turned, %d to look at" % (len(used), bad))
