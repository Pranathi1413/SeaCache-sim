#!/usr/bin/env python3
"""Hari: original SeaCache vs our main (event-driven) baseline, cycles and hit rate."""
import math, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ORIG = ROOT / "results" / "original-c7d082e"
MAIN = ROOT / "results" / "explorer-full-2cbc793"

def get(path, pattern):
    m = re.search(pattern, path.read_text(), re.M)
    if m is None:
        raise ValueError(f"{path}: missing {pattern}")
    return m.group(1)

mats = sorted(f.stem for f in ORIG.glob("*.txt") if f.name != "RUN_INFO.txt")
out = ["# Original SeaCache (c7d082e) vs our main (event-driven, 2cbc793)", "",
       "Original = `total cycle` (analytical). main = `event total cycle` (event-driven). Same matrices, tiles and config.", "",
       "| Matrix | Original cycles | main cycles | Change | Original hit rate | main hit rate | Hit rate change |",
       "|---|---|---|---|---|---|---|"]
logs = []
for m in mats:
    oc = int(get(ORIG / f"{m}.txt", r"^total cycle = (\d+)"))
    mc = int(get(MAIN / f"{m}.txt", r"event total cycle = (\d+)"))
    oh = float(get(ORIG / f"{m}.txt", r"hitrate = ([\d.]+)"))
    mh = float(get(MAIN / f"{m}.txt", r"hitrate = ([\d.]+)"))
    logs.append(math.log(mc / oc))
    out.append(f"| {m} | {oc} | {mc} | {100 * (mc - oc) / oc:+.2f}% | {oh:.4f} | {mh:.4f} | {100 * (mh - oh):+.2f} pts |")
out += ["", f"Geomean of main / original cycles over {len(mats)} matrices: **{math.exp(sum(logs) / len(logs)):.4f}x** "
        "(above 1 = main takes more cycles)"]
report = "\n".join(out) + "\n"
(ROOT / "results" / "ORIGINAL-vs-MAIN.md").write_text(report)
print(report)
