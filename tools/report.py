"""Summary of docs/content_report.tsv: the worst tuning, loop seams, level drift and steps between neighbouring zones."""
import csv, collections
from pathlib import Path
r = list(csv.DictReader(open(Path(__file__).resolve().parents[1] / "docs/content_report.tsv"), delimiter="\t"))
for k, n in (("cents", 20), ("click", 8), ("drift_dB", 14)):
    v = sorted((x for x in r if x[k]), key=lambda x: -abs(float(x[k])))
    a = [abs(float(x[k])) for x in v]
    print("== %s: %d measured, median %.3f, 95%% %.3f, worst %.3f" % (k, len(v), a[len(a) // 2], a[len(a) // 20], a[0]))
    print("   " + "; ".join("%s %s %s" % (x["sound"], x["note"], x[k]) for x in v[:n]))
g = collections.defaultdict(list)
for x in r:
    if not x["sound"].startswith("Kit"):
        g[x["sound"]].append(float(x["rms_dB"]))
d = sorted(((round(max(abs(a - b) for a, b in zip(v, v[1:])), 1), k) for k, v in g.items() if len(v) > 1), reverse=True)
print("== level step between neighbouring zones (rms of the loop / whole):", d[:14])
