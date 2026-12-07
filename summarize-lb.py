#!/usr/bin/env python3
"""Hari: summarize the LB-SeaCache runs (results/lb-<variant>-<commit>/) into one markdown report."""
import math, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COMMIT = sys.argv[1]
ABLATION = sys.argv[2] if len(sys.argv) > 2 else None  # commit of the ablation runs, optional
BASELINE_DIR = ROOT / "results" / "explorer-full-2cbc793"
BASE_OF = {
    "fifo32": "fifo32", "lpt32": "fifo32", "spt32": "fifo32", "fifo64": "fifo32", "lpt64": "fifo32",
    "fifo32-bw136": "fifo32-bw136", "lpt32-bw136": "fifo32-bw136",
    "fifo32-bw272": "fifo32-bw272", "lpt32-bw272": "fifo32-bw272",
}
VARIANTS = list(BASE_OF)

def parse(path):
    t = path.read_text()
    def g(p):
        m = re.search(p, t)
        if m is None:
            raise ValueError(f"{path}: missing {p}")
        return m
    r = {"cycles": int(g(r"event total cycle = (\d+)").group(1)),
         "hit": float(g(r"hitrate = ([\d.]+)").group(1))}
    m = g(r"event multiply cycle = (\d+) \((\d+) tiles\)")
    r["mult"], r["tiles"] = int(m.group(1)), int(m.group(2))
    b = g(r"busy = ([\d.]+)%, idle = ([\d.]+)%, blocked on C writeback = ([\d.]+)%, "
          r"merge \(old formula, no PE timing\) = ([\d.]+)%")
    r["busy"], r["idle"], r["wb"], r["merge"] = map(float, b.groups())
    s = g(r"at tile barrier = ([\d.-]+)%, between tiles \(old-formula load/store\) = ([\d.-]+)%, "
          r"blocked by concurrent-multiply limit = ([\d.-]+)%, waiting for data inside tiles = ([\d.-]+)%")
    r["barrier"], r["between"], r["limit"], r["data"] = map(float, s.groups())
    return r

data = {}
for v in VARIANTS:
    d = ROOT / "results" / f"lb-{v}-{COMMIT}"
    if d.is_dir():
        data[v] = {f.stem: parse(f) for f in sorted(d.glob("*.txt")) if f.name != "RUN_INFO.txt"}
if "fifo32" not in data:
    sys.exit("fifo32 results not found yet")
mats = sorted(data["fifo32"])
ABL_BASE = {"rows32": "fifo32", "fibers32": "fifo32",
            "rows32-bw136": "fifo32-bw136", "fibers32-bw136": "fifo32-bw136"}
if ABLATION:
    for v, b in ABL_BASE.items():
        d = ROOT / "results" / f"lb-{v}-{ABLATION}"
        if d.is_dir():
            runs = {f.stem: parse(f) for f in sorted(d.glob("*.txt")) if f.name != "RUN_INFO.txt"}
            if all(m in runs for m in mats):
                data[v] = runs
                BASE_OF[v] = b
out = [f"# LB-SeaCache results (commit {COMMIT})", "",
       f"Variants found: {', '.join(data)}", f"Matrices: {len(mats)} (IMDB and web-Google excluded)", ""]

out += ["## 1. Sanity check: fifo32 vs original Explorer baseline (must match)", "",
        "| Matrix | Baseline cycles | fifo32 cycles | Match |", "|---|---|---|---|"]
for m in mats:
    b = int(re.search(r"event total cycle = (\d+)", (BASELINE_DIR / f"{m}.txt").read_text()).group(1))
    c = data["fifo32"][m]["cycles"]
    out.append(f"| {m} | {b} | {c} | {'yes' if b == c else 'NO'} |")

out += ["", "## 2. Where PE time goes (fifo32, % of total PE time)", "",
        "| Matrix | Tiles | Busy | Idle: barrier | Idle: between tiles | Idle: blocked by limit | "
        "Idle: waiting for data | Blocked on C writeback | Merge (not simulated) |",
        "|---|---|---|---|---|---|---|---|---|"]
for m in mats:
    r = data["fifo32"][m]
    out.append(f"| {m} | {r['tiles']} | {r['busy']} | {r['barrier']} | {r['between']} | {r['limit']} | "
               f"{r['data']} | {r['wb']} | {r['merge']} |")

def change(v, m):
    return 100.0 * (data[v][m]["cycles"] - data[BASE_OF[v]][m]["cycles"]) / data[BASE_OF[v]][m]["cycles"]

def geomean_speedup(v):
    logs = [math.log(data[BASE_OF[v]][m]["cycles"] / data[v][m]["cycles"]) for m in mats]
    return math.exp(sum(logs) / len(logs))

shown = [v for v in VARIANTS if v in data and BASE_OF[v] in data and v != BASE_OF[v]]
out += ["", "## 3. Cycle change vs baseline (negative = faster). bw runs vs same-bandwidth fifo32", "",
        "| Matrix | " + " | ".join(shown) + " |", "|---|" + "---|" * len(shown)]
for m in mats:
    out.append(f"| {m} | " + " | ".join(f"{change(v, m):+.2f}%" for v in shown) + " |")
out.append("| **Geomean speedup** | " + " | ".join(f"**{geomean_speedup(v):.4f}x**" for v in shown) + " |")

hv = [v for v in ("fifo32", "lpt32", "spt32", "fifo64", "lpt64") if v in data]
out += ["", "## 4. Hit rate", "", "| Matrix | " + " | ".join(hv) + " |", "|---|" + "---|" * len(hv)]
for m in mats:
    out.append(f"| {m} | " + " | ".join(f"{data[v][m]['hit']:.4f}" for v in hv) + " |")

bws = [(68, "fifo32", "lpt32"), (136, "fifo32-bw136", "lpt32-bw136"), (272, "fifo32-bw272", "lpt32-bw272")]
bws = [x for x in bws if x[1] in data and x[2] in data]
if bws:
    out += ["", "## 5. Bandwidth sweep: barrier idle (FIFO) and LPT cycle change", "",
            "| Matrix | " + " | ".join(f"barrier @{bw} | LPT @{bw}" for bw, _, _ in bws) + " |",
            "|---|" + "---|---|" * len(bws)]
    for m in mats:
        cells = [f"{data[f][m]['barrier']}% | {change(l, m):+.2f}%" for _, f, l in bws]
        out.append(f"| {m} | " + " | ".join(cells) + " |")

abl_cols = [("lpt32", "full LPT @68"), ("rows32", "rows only @68"), ("fibers32", "fibers only @68"),
            ("lpt32-bw136", "full LPT @136"), ("rows32-bw136", "rows only @136"),
            ("fibers32-bw136", "fibers only @136")]
abl_cols = [(v, n) for v, n in abl_cols if v in data and BASE_OF[v] in data]
if ABLATION and len(abl_cols) > 2:
    out += ["", "## 6. Ablation: which half of LPT gives the gain (cycle change vs same-bandwidth fifo32)", "",
            "| Matrix | " + " | ".join(n for _, n in abl_cols) + " |", "|---|" + "---|" * len(abl_cols)]
    for m in mats:
        out.append(f"| {m} | " + " | ".join(f"{change(v, m):+.2f}%" for v, _ in abl_cols) + " |")
    out.append("| **Geomean speedup** | " + " | ".join(f"**{geomean_speedup(v):.4f}x**" for v, _ in abl_cols) + " |")

report = "\n".join(out) + "\n"
(ROOT / "results" / f"LB-SUMMARY-{COMMIT}.md").write_text(report)
print(report)
