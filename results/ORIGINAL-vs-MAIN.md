# Original SeaCache vs our event-driven simulator (main)

## Setup

- Same 16 matrices (web-Google excluded), same tiling input, same config (2 MB cache, memory bandwidth 68, 32 PEs, 32 SRAM banks)
- Original: the SeaCache authors' code, commit c7d082e. It reproduces the team's recorded filter3D result exactly (4,148,508 cycles, hit rate 0.825524)
- Ours: main @ 2cbc793, event-driven. Both run on Explorer
- Metric: the original prints `total cycle` (tile-level formula), ours prints `event total cycle` (event-driven clock)

## Summary

- Our simulator takes more cycles on **15 of 16** matrices. Geomean (ours / original) = **1.289x**
- Single-tile matrices (9): geomean 1.059x, range -10.0% to +16.5%
- Multi-tile matrices (7): geomean 1.658x, range +5.0% to +174.6%
- Hit rate changes by 2 points or less on 10 of 16 matrices

## Figure 1: cycle change per matrix

![Cycle change per matrix](figures/fig1_cycle_change.png)

**What it shows.** Our simulator takes more cycles on 15 of 16 matrices. Single-tile matrices change modestly; multi-tile matrices change much more.

**Why.** The original computes each tile's time with a formula that assumes compute, SRAM and DRAM overlap perfectly, and treats DRAM as one shared pool with no queueing. Our simulator runs a clock and simulates every request: four DRAM channels with bounded queues, PEs that wait for their fibers, and at most 32 rows in progress at once (writeback slots). The waiting that the formula leaves out shows up as extra cycles. This is the cost of realism, and it is what made the bottlenecks behind the three design gaps visible.

Only pwtk (-10.0%) runs faster in our simulator. We have not investigated why.

## Figure 2: total cycles, both simulators

![Total cycles](figures/fig2_cycles_both.png)

**What it shows.** The two baselines side by side, on a log scale since cycles range from about 44,579 to 3,057,523,915. Both simulators rank the matrices by cost in nearly the same order (Spearman rank correlation 0.991), so the realism changes how expensive each matrix is, not which matrices are expensive.

## Figure 3: hit rate, both simulators

![Hit rate](figures/fig3_hitrate.png)

**What it shows.** Most matrices move by 2 points or less (10 of 16). Largest drops: filter3D (-11.0 pts), roadNet-TX (-8.5 pts), pwtk (-5.5 pts). Largest rises: mycielskian14 (+6.6 pts), crankseg_2 (+4.7 pts).

**Why it can differ.** (1) The two count hits differently: in our simulator, a request for a fiber that is already on its way from DRAM counts as neither a hit nor a miss. (2) In our simulator, requests reach the cache in a different order and at different times (queueing, writeback slots), which changes what is in the cache and how the adaptive prefetch size moves. So part of the hit rate change comes from the definition, not only from behavior.

## Figure 4: cycle change vs number of tiles

![Cycle change vs tiles](figures/fig4_change_vs_tiles.png)

**What it shows.** All 9 single-tile matrices stay between -10.0% and +16.5%, while 6 of 7 multi-tile matrices rise by more than that. Among multi-tile matrices, the size of the gap does not follow the tile count closely. For example, mycielskian14 has only 8 tiles but rises +149.0%.

**Likely reason (not measured directly).** Every tile in our simulator starts with empty DRAM queues and a prefetch window that has to fill, and ends with a drain: the last rows, the last DRAM writes, and the tile barrier. The original's per-tile formula charges neither, so a single-tile run pays this once while a multi-tile run pays it every tile. Tile count alone does not explain the size of the gap, so other per-matrix effects (such as queueing and writeback slots) also contribute.
vsp is the exception: 43.8% of its cycles in our simulator are the merge phase, which both simulators still compute with the same old formula, so the two agree on that part.

## Full table

| Matrix | Tiles | Original cycles | Our cycles | Change | Original hit rate | Our hit rate | Hit rate change |
|---|---|---|---|---|---|---|---|
| amazon0601 | 32 | 17,124,198 | 24,133,302 | +40.93% | 0.8897 | 0.8864 | -0.34 pts |
| crankseg_2 | 1 | 52,160,826 | 52,712,441 | +1.06% | 0.8012 | 0.8484 | +4.72 pts |
| filter3D | 1 | 4,148,508 | 4,430,956 | +6.81% | 0.8255 | 0.7154 | -11.01 pts |
| Hardesty2 | 1 | 40,013,659 | 42,800,838 | +6.97% | 0.9480 | 0.9182 | -2.98 pts |
| human_gene2 | 256 | 574,852,477 | 943,486,402 | +64.13% | 0.9951 | 0.9944 | -0.07 pts |
| IMDB | 128 | 104,684,110 | 140,034,934 | +33.77% | 0.9651 | 0.9650 | -0.01 pts |
| mycielskian14 | 8 | 41,742,355 | 103,934,657 | +148.99% | 0.8748 | 0.9407 | +6.59 pts |
| mycielskian16 | 1024 | 1,113,468,613 | 3,057,523,915 | +174.59% | 0.9867 | 0.9712 | -1.55 pts |
| p2p-Gnutella08 | 1 | 44,579 | 48,991 | +9.90% | 0.7834 | 0.7744 | -0.90 pts |
| p2p-Gnutella31 | 1 | 277,696 | 308,291 | +11.02% | 0.7275 | 0.7112 | -1.64 pts |
| pdb1HYS | 1 | 7,624,096 | 7,922,447 | +3.91% | 0.9567 | 0.9619 | +0.51 pts |
| pwtk | 1 | 11,754,780 | 10,584,711 | -9.95% | 0.9261 | 0.8715 | -5.46 pts |
| roadNet-TX | 2 | 3,595,379 | 5,566,557 | +54.83% | 0.6137 | 0.5288 | -8.49 pts |
| ship_001 | 1 | 9,411,659 | 10,966,751 | +16.52% | 0.9364 | 0.9347 | -0.17 pts |
| TSOPF_FS_b300_c3 | 1 | 26,187,207 | 28,681,297 | +9.52% | 0.9865 | 0.9830 | -0.35 pts |
| vsp | 32 | 23,655,574 | 24,849,237 | +5.05% | 0.9655 | 0.9651 | -0.03 pts |

Figures and this report are generated by `plot-original-vs-main.py` from the result files.
