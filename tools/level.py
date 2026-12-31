"""Levels the programs: measures each with tests/probe.cpp (weighted loudness of a phrase) and writes the trim it needs to
tools/bank_levels.json, then rebuilds src/pl_bank.h.  python tools/level.py [rounds]"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
TARGET = -20.0                     # dB, weighted, the loudest 400 ms
PEAK = 0.87


def measure():
    r = subprocess.run([sys.executable, str(HERE / "probe.py"), "levels"], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stdout[-2000:] + r.stderr[-2000:])
    rows = [l.split("\t") for l in r.stdout.splitlines() if l.count("\t") == 4]
    return [(name, float(db), float(pk), int(cat)) for _, name, db, pk, cat in rows]


def main():
    f = HERE / "bank_levels.json"
    for _ in range(int(sys.argv[1]) if len(sys.argv) > 1 else 0):
        levels = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        import math
        for name, db, pk, cat in measure():
            step = TARGET - db
            step = min(step, 20 * math.log10(PEAK / max(pk, 1e-3)))
            levels[name] = round(max(-20.0, min(12.0, levels.get(name, 0.0) + step)), 2)
        f.write_text(json.dumps(levels, indent=0), encoding="utf-8")
        subprocess.run([sys.executable, str(HERE / "bank.py")], check=True)
    rows = measure()
    d = sorted(rows, key=lambda x: x[1])
    print("loudness: %.1f .. %.1f dB, median %.1f; highest peak %.2f" % (d[0][1], d[-1][1], d[len(d) // 2][1], max(r[2] for r in rows)))
    off = [(n, l, p) for n, l, p, c in rows if abs(l - TARGET) > 2.5]
    print("%d programs more than 2.5 dB from %.0f:" % (len(off), TARGET), off[:30])
    (ROOT / "build/levels.tsv").write_text("".join("%s\t%.2f\t%.3f\n" % r[:3] for r in rows), encoding="utf-8")


if __name__ == "__main__":
    main()
