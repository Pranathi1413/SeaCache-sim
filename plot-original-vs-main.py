#!/usr/bin/env python3
"""Hari: figures + written report, original SeaCache (c7d082e) vs our main (event-driven, 2cbc793).
Reads the result files directly. Writes results/figures/*.png and results/ORIGINAL-vs-MAIN.md."""
import math
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

ROOT = Path(__file__).resolve().parent
ORIG = ROOT / "results" / "original-c7d082e"
MAIN = ROOT / "results" / "explorer-full-2cbc793"
FIG = ROOT / "results" / "figures"
FIG.mkdir(exist_ok=True)
BLUE, GRAY, AXIS = "#257de0", "#888780", "#c2c2c2"
plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titlesize": 14})


def get(path, pattern, cast):
    m = re.search(pattern, path.read_text(), re.M)
    if m is None:
        raise ValueError(f"{path}: missing {pattern}")
    return cast(m.group(1))


rows = []
for f in sorted(ORIG.glob("*.txt"), key=lambda p: p.stem.lower()):
    if f.name == "RUN_INFO.txt":
        continue
    mf = MAIN / f.name
    r = {"name": f.stem,
         "oc": get(f, r"^total cycle = (\d+)", int),
         "mc": get(mf, r"event total cycle = (\d+)", int),
         "oh": get(f, r"hitrate = ([\d.]+)", float),
         "mh": get(mf, r"hitrate = ([\d.]+)", float),
         "tiles": get(mf, r"event multiply cycle = \d+ \((\d+) tiles\)", int),
         "merge": get(mf, r"merge = (\d+) \(old formula\)", int)}
    r["chg"] = 100.0 * (r["mc"] - r["oc"]) / r["oc"]
    r["dh"] = 100.0 * (r["mh"] - r["oh"])
    r["multi"] = r["tiles"] > 1
    rows.append(r)

single = [r for r in rows if not r["multi"]]
multi = [r for r in rows if r["multi"]]


def geomean(rs):
    return math.exp(sum(math.log(r["mc"] / r["oc"]) for r in rs) / len(rs))


def label(r):
    return f"{r['name']} ({r['tiles']} tiles)" if r["multi"] else r["name"]


def ranks(values):
    order = sorted(range(len(values)), key=lambda i: values[i])
    out = [0] * len(values)
    for rank, i in enumerate(order):
        out[i] = rank
    return out


n = len(rows)
ro, rm = ranks([r["oc"] for r in rows]), ranks([r["mc"] for r in rows])
spearman = 1 - 6 * sum((a - b) ** 2 for a, b in zip(ro, rm)) / (n * (n * n - 1))

# Figure 1: cycle change per matrix
s = sorted(rows, key=lambda r: r["chg"])
fig, ax = plt.subplots(figsize=(10, 7.5))
bars = ax.barh([label(r) for r in s], [r["chg"] for r in s],
               color=[BLUE if r["multi"] else GRAY for r in s], height=0.65)
for b, r in zip(bars, s):
    if r["multi"]:
        b.set_hatch("//")
        b.set_edgecolor("white")
        b.set_linewidth(0)
    ax.text(max(r["chg"], 0) + 2, b.get_y() + b.get_height() / 2,
            f"{r['chg']:+.1f}%", va="center", ha="left", fontsize=10)
ax.axvline(0, color=AXIS, lw=1)
ax.set_xlim(min(r["chg"] for r in rows) - 15, max(r["chg"] for r in rows) + 25)
ax.set_xlabel("Change in total cycles, our simulator vs original (%)")
ax.set_title("Cycle change per matrix: our event-driven simulator vs original SeaCache")
ax.legend(handles=[Patch(facecolor=BLUE, hatch="//", edgecolor="white", label="Multi-tile matrix"),
                   Patch(facecolor=GRAY, label="Single-tile matrix")], loc="lower right", frameon=False)
fig.tight_layout()
fig.savefig(FIG / "fig1_cycle_change.png", dpi=200)
plt.close(fig)

# Figure 2: total cycles, both simulators (log scale)
x = range(n)
w = 0.4
fig, ax = plt.subplots(figsize=(12, 6))
ax.bar([i - w / 2 for i in x], [r["oc"] for r in rows], w, color=GRAY, label="Original SeaCache")
ax.bar([i + w / 2 for i in x], [r["mc"] for r in rows], w, color=BLUE, hatch="//", edgecolor="white",
       linewidth=0, label="Our simulator (main)")
ax.set_yscale("log")
ax.set_xticks(list(x))
ax.set_xticklabels([r["name"] for r in rows], rotation=45, ha="right")
ax.set_ylabel("Total cycles (log scale)")
ax.set_title("Total cycles per matrix, both simulators")
ax.legend(loc="upper left", frameon=False)
fig.tight_layout()
fig.savefig(FIG / "fig2_cycles_both.png", dpi=200)
plt.close(fig)

# Figure 3: hit rate, both simulators (dot plot)
fig, ax = plt.subplots(figsize=(9, 7.5))
for i, r in enumerate(rows):
    ax.plot([r["oh"], r["mh"]], [i, i], color=AXIS, lw=2, zorder=1)
    ax.scatter(r["oh"], i, color=GRAY, marker="o", s=60, zorder=2)
    ax.scatter(r["mh"], i, color=BLUE, marker="s", s=60, zorder=3)
ax.set_yticks(list(x))
ax.set_yticklabels([r["name"] for r in rows])
ax.invert_yaxis()
ax.set_xlabel("Cache hit rate")
ax.set_title("Hit rate per matrix: original (circle) vs our simulator (square)")
ax.legend(handles=[Line2D([], [], color=GRAY, marker="o", ls="", markersize=8, label="Original SeaCache"),
                   Line2D([], [], color=BLUE, marker="s", ls="", markersize=8, label="Our simulator (main)")],
          loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=2, frameon=False)
fig.tight_layout()
fig.savefig(FIG / "fig3_hitrate.png", dpi=200, bbox_inches="tight")
plt.close(fig)

# Figure 4: cycle change vs number of tiles
fig, ax = plt.subplots(figsize=(9, 6))
ax.scatter([r["tiles"] for r in single], [r["chg"] for r in single], color=GRAY, marker="o", s=60,
           label="Single-tile matrix")
ax.scatter([r["tiles"] for r in multi], [r["chg"] for r in multi], color=BLUE, marker="s", s=70,
           label="Multi-tile matrix")
for r in multi:
    right_edge = r["tiles"] >= 512
    ax.annotate(r["name"], (r["tiles"], r["chg"]), xytext=(-8 if right_edge else 8, 4),
                textcoords="offset points", ha="right" if right_edge else "left", fontsize=10)
lo, hi = min(r["chg"] for r in single), max(r["chg"] for r in single)
ax.annotate(f"{len(single)} single-tile matrices\n{lo:+.0f}% to {hi:+.0f}%", (1, hi), xytext=(12, 18),
            textcoords="offset points", fontsize=10)
ax.axhline(0, color=AXIS, lw=1)
ax.set_xscale("log", base=2)
ticks = sorted({r["tiles"] for r in rows})
ax.set_xticks(ticks)
ax.set_xticklabels([str(t) for t in ticks])
ax.minorticks_off()
ax.set_xlabel("Number of tiles (log scale)")
ax.set_ylabel("Cycle change, our simulator vs original (%)")
ax.set_title("Multi-tile matrices show the biggest gaps")
ax.legend(loc="upper left", frameon=False)
fig.tight_layout()
fig.savefig(FIG / "fig4_change_vs_tiles.png", dpi=200)
plt.close(fig)

# Report
n_slower = sum(r["chg"] > 0 for r in rows)
n_hit2 = sum(abs(r["dh"]) <= 2 for r in rows)
n_multi_big = sum(r["chg"] > max(x["chg"] for x in single) for r in multi)
m14 = next((r for r in rows if r["name"] == "mycielskian14"), None)
m14_note = (f" For example, mycielskian14 has only {m14['tiles']} tiles but rises {m14['chg']:+.1f}%." if m14 else "")
drops = sorted(rows, key=lambda r: r["dh"])[:3]
rises = sorted(rows, key=lambda r: -r["dh"])[:2]
faster = [r for r in rows if r["chg"] < 0]
vsp = next((r for r in rows if r["name"] == "vsp"), None)


def fmt_list(rs, key, unit):
    return ", ".join(f"{r['name']} ({r[key]:+.1f}{unit})" for r in rs)


L = ["# Original SeaCache vs our event-driven simulator (main)", "",
     "## Setup", "",
     f"- Same {n} matrices (web-Google excluded), same tiling input, same config (2 MB cache, memory bandwidth 68, 32 PEs, 32 SRAM banks)",
     "- Original: the SeaCache authors' code, commit c7d082e. It reproduces the team's recorded filter3D result exactly (4,148,508 cycles, hit rate 0.825524)",
     "- Ours: main @ 2cbc793, event-driven. Both run on Explorer",
     "- Metric: the original prints `total cycle` (tile-level formula), ours prints `event total cycle` (event-driven clock)", "",
     "## Summary", "",
     f"- Our simulator takes more cycles on **{n_slower} of {n}** matrices. Geomean (ours / original) = **{geomean(rows):.3f}x**",
     f"- Single-tile matrices ({len(single)}): geomean {geomean(single):.3f}x, range {lo:+.1f}% to {hi:+.1f}%",
     f"- Multi-tile matrices ({len(multi)}): geomean {geomean(multi):.3f}x, range {min(r['chg'] for r in multi):+.1f}% to {max(r['chg'] for r in multi):+.1f}%",
     f"- Hit rate changes by 2 points or less on {n_hit2} of {n} matrices", "",
     "## Figure 1: cycle change per matrix", "",
     "![Cycle change per matrix](figures/fig1_cycle_change.png)", "",
     f"**What it shows.** Our simulator takes more cycles on {n_slower} of {n} matrices. Single-tile matrices change modestly; multi-tile matrices change much more.", "",
     "**Why.** The original computes each tile's time with a formula that assumes compute, SRAM and DRAM overlap perfectly, and treats DRAM as one shared pool with no queueing. "
     "Our simulator runs a clock and simulates every request: four DRAM channels with bounded queues, PEs that wait for their fibers, "
     "and at most 32 rows in progress at once (writeback slots). The waiting that the formula leaves out shows up as extra cycles. "
     "This is the cost of realism, and it is what made the bottlenecks behind the three design gaps visible.", ""]
if faster:
    L += [f"Only {fmt_list(faster, 'chg', '%')} runs faster in our simulator. We have not investigated why.", ""]
L += ["## Figure 2: total cycles, both simulators", "",
      "![Total cycles](figures/fig2_cycles_both.png)", "",
      f"**What it shows.** The two baselines side by side, on a log scale since cycles range from about {min(r['oc'] for r in rows):,} to {max(r['mc'] for r in rows):,}. "
      f"Both simulators rank the matrices by cost in nearly the same order (Spearman rank correlation {spearman:.3f}), so the realism changes how expensive each matrix is, not which matrices are expensive.", "",
      "## Figure 3: hit rate, both simulators", "",
      "![Hit rate](figures/fig3_hitrate.png)", "",
      f"**What it shows.** Most matrices move by 2 points or less ({n_hit2} of {n}). Largest drops: {fmt_list(drops, 'dh', ' pts')}. Largest rises: {fmt_list(rises, 'dh', ' pts')}.", "",
      "**Why it can differ.** (1) The two count hits differently: in our simulator, a request for a fiber that is already on its way from DRAM counts as neither a hit nor a miss. "
      "(2) In our simulator, requests reach the cache in a different order and at different times (queueing, writeback slots), which changes what is in the cache and how the adaptive prefetch size moves. "
      "So part of the hit rate change comes from the definition, not only from behavior.", "",
      "## Figure 4: cycle change vs number of tiles", "",
      "![Cycle change vs tiles](figures/fig4_change_vs_tiles.png)", "",
      f"**What it shows.** All {len(single)} single-tile matrices stay between {lo:+.1f}% and {hi:+.1f}%, while {n_multi_big} of {len(multi)} multi-tile matrices rise by more than that. "
      f"Among multi-tile matrices, the size of the gap does not follow the tile count closely.{m14_note}", "",
      "**Likely reason (not measured directly).** Every tile in our simulator starts with empty DRAM queues and a prefetch window that has to fill, and ends with a drain: the last rows, the last DRAM writes, and the tile barrier. "
      "The original's per-tile formula charges neither, so a single-tile run pays this once while a multi-tile run pays it every tile. "
      "Tile count alone does not explain the size of the gap, so other per-matrix effects (such as queueing and writeback slots) also contribute."]
if vsp:
    L += [f"vsp is the exception: {100.0 * vsp['merge'] / vsp['mc']:.1f}% of its cycles in our simulator are the merge phase, "
          "which both simulators still compute with the same old formula, so the two agree on that part."]
L += ["", "## Full table", "",
      "| Matrix | Tiles | Original cycles | Our cycles | Change | Original hit rate | Our hit rate | Hit rate change |",
      "|---|---|---|---|---|---|---|---|"]
for r in rows:
    L.append(f"| {r['name']} | {r['tiles']} | {r['oc']:,} | {r['mc']:,} | {r['chg']:+.2f}% | {r['oh']:.4f} | {r['mh']:.4f} | {r['dh']:+.2f} pts |")
L += ["", "Figures and this report are generated by `plot-original-vs-main.py` from the result files."]
(ROOT / "results" / "ORIGINAL-vs-MAIN.md").write_text("\n".join(L) + "\n")
print("\n".join(L[:20]))
print(f"\nfigures written to {FIG}")
