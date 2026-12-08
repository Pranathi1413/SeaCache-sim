# Original SeaCache (c7d082e) vs our main (event-driven, 2cbc793)

Original = `total cycle` (analytical). main = `event total cycle` (event-driven). Same matrices, tiles and config.

| Matrix | Original cycles | main cycles | Change | Original hit rate | main hit rate | Hit rate change |
|---|---|---|---|---|---|---|
| Hardesty2 | 40013659 | 42800838 | +6.97% | 0.9480 | 0.9182 | -2.98 pts |
| IMDB | 104684110 | 140034934 | +33.77% | 0.9651 | 0.9650 | -0.01 pts |
| TSOPF_FS_b300_c3 | 26187207 | 28681297 | +9.52% | 0.9865 | 0.9830 | -0.35 pts |
| amazon0601 | 17124198 | 24133302 | +40.93% | 0.8897 | 0.8864 | -0.34 pts |
| crankseg_2 | 52160826 | 52712441 | +1.06% | 0.8012 | 0.8484 | +4.72 pts |
| filter3D | 4148508 | 4430956 | +6.81% | 0.8255 | 0.7154 | -11.01 pts |
| human_gene2 | 574852477 | 943486402 | +64.13% | 0.9951 | 0.9944 | -0.07 pts |
| mycielskian14 | 41742355 | 103934657 | +148.99% | 0.8748 | 0.9407 | +6.59 pts |
| mycielskian16 | 1113468613 | 3057523915 | +174.59% | 0.9867 | 0.9712 | -1.55 pts |
| p2p-Gnutella08 | 44579 | 48991 | +9.90% | 0.7834 | 0.7744 | -0.90 pts |
| p2p-Gnutella31 | 277696 | 308291 | +11.02% | 0.7275 | 0.7112 | -1.64 pts |
| pdb1HYS | 7624096 | 7922447 | +3.91% | 0.9567 | 0.9619 | +0.51 pts |
| pwtk | 11754780 | 10584711 | -9.95% | 0.9261 | 0.8715 | -5.46 pts |
| roadNet-TX | 3595379 | 5566557 | +54.83% | 0.6137 | 0.5288 | -8.49 pts |
| ship_001 | 9411659 | 10966751 | +16.52% | 0.9364 | 0.9347 | -0.17 pts |
| vsp | 23655574 | 24849237 | +5.05% | 0.9655 | 0.9651 | -0.03 pts |

Geomean of main / original cycles over 16 matrices: **1.2887x** (above 1 = main takes more cycles)
