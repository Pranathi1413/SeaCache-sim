# Explorer baseline (main @ 2cbc793)

New baseline from now on. Run on Explorer with `--quick-matrices-only`.
Full simulator output for each matrix is in `<matrix>.txt` in this folder.

## New baseline

| Matrix | Event cycles | Hit rate | PE busy % | PE idle % | DRAM busy % (avg) | Avg latency A | Avg latency B | Avg latency C | B hits | B misses | B merged | DRAM queue waits | Prefetch size at end |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Hardesty2 | 42800838 | 0.918202 | 20.0 | 78.2 | 93.4 | 3923.4 | 3552.3 | 3988.8 | 1717153 | 713300 | 1590273 | 187920 | 5308 |
| TSOPF_FS_b300_c3 | 28681297 | 0.983003 | 51.2 | 48.7 | 31.2 | 1332.0 | 1024.6 | 1461.6 | 6447773 | 101339 | 29431 | 1532 | 4423 |
| crankseg_2 | 52712441 | 0.848422 | 37.6 | 62.4 | 73.4 | 920.0 | 1693.0 | 1120.7 | 5136124 | 1245839 | 724274 | 0 | 1843 |
| filter3D | 4430956 | 0.715403 | 13.8 | 83.7 | 99.4 | 1815.8 | 1195.1 | 1895.7 | 611796 | 348678 | 446320 | 87616 | 15850 |
| human_gene2 | 943486402 | 0.994395 | 27.9 | 62.3 | 16.1 | 311.6 | 831.4 | 747.3 | 143538549 | 1020481 | 57066 | 131 | 3686 |
| p2p-Gnutella08 | 48991 | 0.774366 | 6.0 | 90.7 | 90.8 | 1397.6 | 195.9 | 1671.4 | 17984 | 2375 | 417 | 2178 | 15850 |
| p2p-Gnutella31 | 308291 | 0.711193 | 5.5 | 92.4 | 95.9 | 866.5 | 126.4 | 919.0 | 129752 | 17675 | 464 | 15788 | 39441 |
| pdb1HYS | 7922447 | 0.961882 | 47.4 | 52.6 | 56.5 | 302.6 | 980.6 | 394.4 | 2013294 | 93932 | 83236 | 0 | 3686 |
| pwtk | 10584711 | 0.871489 | 46.0 | 54.0 | 99.2 | 810.4 | 512.3 | 787.0 | 2949080 | 441615 | 2535296 | 0 | 3686 |
| ship_001 | 10966751 | 0.934667 | 42.3 | 57.7 | 58.8 | 390.4 | 1385.1 | 497.5 | 2035542 | 162704 | 141251 | 0 | 3686 |
| amazon0601 | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |
| IMDB | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |
| mycielskian14 | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |
| mycielskian16 | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |
| roadNet-TX | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |
| vsp | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |
| web-Google | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending | pending |

## Comparison with results/first-test-after-sim-fixes (same commit)

| Matrix | Event cycles (earlier) | Event cycles (Explorer) | Diff % | Hit rate (earlier) | Hit rate (Explorer) | PE busy % (earlier) | PE busy % (Explorer) |
|---|---|---|---|---|---|---|---|
| Hardesty2 | 42039286 | 42800838 | 1.812 | 0.915566 | 0.918202 | 20.4 | 20.0 |
| TSOPF_FS_b300_c3 | 28717490 | 28681297 | -0.126 | 0.982795 | 0.983003 | 51.2 | 51.2 |
| crankseg_2 | 49066254 | 52712441 | 7.431 | 0.847392 | 0.848422 | 40.4 | 37.6 |
| filter3D | 4430300 | 4430956 | 0.015 | 0.713800 | 0.715403 | 13.8 | 13.8 |
| human_gene2 | 943499878 | 943486402 | -0.001 | 0.994398 | 0.994395 | 27.9 | 27.9 |
| p2p-Gnutella08 | 48999 | 48991 | -0.016 | 0.774800 | 0.774366 | 6.0 | 6.0 |
| p2p-Gnutella31 | 308287 | 308291 | 0.001 | 0.711277 | 0.711193 | 5.5 | 5.5 |
| pdb1HYS | 7921285 | 7922447 | 0.015 | 0.961858 | 0.961882 | 47.4 | 47.4 |
| pwtk | 10585675 | 10584711 | -0.009 | 0.871085 | 0.871489 | 46.0 | 46.0 |
| ship_001 | 10966765 | 10966751 | -0.000 | 0.934669 | 0.934667 | 42.3 | 42.3 |
| amazon0601 | | pending | | | pending | | pending |
| IMDB | | pending | | | pending | | pending |
| mycielskian14 | | pending | | | pending | | pending |
| mycielskian16 | | pending | | | pending | | pending |
| roadNet-TX | | pending | | | pending | | pending |
| vsp | | pending | | | pending | | pending |
| web-Google | | pending | | | pending | | pending |
