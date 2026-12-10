#!/usr/bin/env python3
"""Hari: slide figures for the PE design gap (Fix 3 = SEACACHE_LPT=6). Reads the result files directly."""
import math, re
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

R = Path(__file__).resolve().parent / "results"
FIG = R / "figures"
FIG.mkdir(exist_ok=True)
plt.rcParams.update({"font.size": 14, "axes.spines.top": False, "axes.spines.right": False})

def cyc(p):
    return int(re.search(r"event total cycle = (\d+)", p.read_text()).group(1))

# Figure 1: full PE time breakdown, FIFO baseline, all matrices
def breakdown(m):
    t = (R / "lb-fifo32-bd5c0de" / f"{m}.txt").read_text()
    b = re.search(r"busy = ([\d.]+)%, idle = ([\d.]+)%, blocked on C writeback = ([\d.]+)%, "
                  r"merge \(old formula, no PE timing\) = ([\d.]+)%", t)
    s = re.search(r"at tile barrier = ([\d.-]+)%, between tiles \(old-formula load/store\) = ([\d.-]+)%, "
                  r"blocked by concurrent-multiply limit = ([\d.-]+)%, waiting for data inside tiles = ([\d.-]+)%", t)
    busy, idle, wb, merge = map(float, b.groups())
    barrier, between, limit, data = map(float, s.groups())
    return [busy, barrier, between, limit, data, wb, merge]

parts = [("Busy", "#4fb594"), ("Idle: tile barrier", "#e8a838"), ("Idle: between tiles", "#e083ad"),
         ("Idle: blocked by writeback limit", "#e57b40"), ("Idle: waiting for data", "#3f7fd9"),
         ("Blocked on C writeback", "#3a8a2e"), ("Merge (old formula)", "#6a4fd8")]
base = R / "lb-fifo32-bd5c0de"
allm = [f.stem for f in base.glob("*.txt") if f.name != "RUN_INFO.txt"]
data1 = {m: breakdown(m) for m in allm}
order = sorted(allm, key=lambda m: -data1[m][3])
for m in order:
    print(f"{m:18s} busy {data1[m][0]:5.1f}%  limit {data1[m][3]:5.1f}%  data {data1[m][4]:5.1f}%")

fig, ax = plt.subplots(figsize=(13, 9))
for y, m in enumerate(order):
    left = 0
    for v, (name, col) in zip(data1[m], parts):
        ax.barh(y, v, left=left, color=col, height=0.5, edgecolor="white", linewidth=0.8)
        left += v
ax.set_yticks(range(len(order)))
ax.set_yticklabels(order)
ax.invert_yaxis()
ax.set_xlim(0, 100)
ax.set_xticks(range(0, 101, 10))
ax.set_xticklabels([f"{x}%" for x in range(0, 101, 10)])
ax.grid(axis="x", color="#e6e6e6", lw=0.8)
ax.set_axisbelow(True)
ax.set_xlabel(f"Share of PE time, baseline FIFO ({len(order)} matrices)")
ax.legend(handles=[Patch(color=c, label=n) for n, c in parts], loc="lower left",
          bbox_to_anchor=(0, 1.01), ncol=4, frameon=False, fontsize=12)
fig.tight_layout()
fig.savefig(FIG / "pe_problem.png", dpi=200, bbox_inches="tight")
plt.close(fig)

# Figure 2: Fix 3 geomean speedup over FIFO
mats = sorted(f.stem for f in (R / "lb-reserve32-c6c9d7f").glob("*.txt") if f.name != "RUN_INFO.txt")
bws = [("1x (real)", ""), ("2x", "-bw136"), ("4x", "-bw272")]
def sp(m, sfx):
    return cyc(R / f"lb-fifo32{sfx}-bd5c0de" / f"{m}.txt") / cyc(R / f"lb-reserve32{sfx}-c6c9d7f" / f"{m}.txt")
geo = [math.exp(sum(math.log(sp(m, s)) for m in mats) / len(mats)) for _, s in bws]
print(f"Geomean ({len(mats)} matrices):", " ".join(f"{v:.4f}x" for v in geo))

fig, ax = plt.subplots(figsize=(10, 6))
xs = range(len(bws))
ax.bar(xs, [v - 1 for v in geo], 0.5, bottom=1, color="#3f7fd9")
for x, v in zip(xs, geo):
    ax.text(x, v + 0.002, f"{v:.3f}x", ha="center", va="bottom", fontsize=16)
ax.axhline(1, color="#c2c2c2", lw=1)
ax.set_xticks(list(xs))
ax.set_xticklabels([f"{b}\nmemory bandwidth" for b, _ in bws])
ax.set_ylim(1, 1.10)
ax.set_ylabel("Geomean speedup over FIFO")
ax.set_title(f"Fix: fewest missing fibers first + reserved slots ({len(mats)} matrices)")
fig.tight_layout()
fig.savefig(FIG / "pe_fix3.png", dpi=200, bbox_inches="tight")
plt.close(fig)
print("figures written to", FIG)
