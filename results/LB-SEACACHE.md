# LB-SeaCache: PE idleness design gap (Hari)

Branch `hari/pe-load-balancing`, based on `main` @ 5b9fa54 (simulator code = 2cbc793).
All runs on Explorer, 15 matrices (IMDB and web-Google excluded).

## What this branch adds
- **PE time breakdown** (output line `PE time breakdown`): busy, idle, blocked on C writeback, merge (old formula, no PE timing), unaccounted (about 0)
- **Idle split** (output line `idle split`): at tile barrier, between tiles (old-formula load/store), blocked by concurrent-multiply limit, waiting for data inside tiles
- **Dispatch order switch** `SEACACHE_LPT`: unset or 0 = FIFO (baseline), 1 = LPT (waiting row with most ready work first + longest ready fiber first), 2 = SPT (control, opposite order), 3 = rows only, 4 = fibers only
- **`SEACACHE_MAX_MULT`**: concurrent-multiply limit (writeback registers), default 32
- **Runner options**: `--exclude`, `--config`, `--binary`, plus `RUN_INFO.txt` in every results folder
- **Configs**: `config/config_bw136.json`, `config/config_bw272.json` (2x and 4x memory bandwidth)
- **`summarize-lb.py`**: builds `results/LB-SUMMARY-bd5c0de.md` (all tables)

With no switches set, results are identical to the baseline (checked on all 15 matrices).

## How to reproduce

    g++ -O3 -march=native src/*.cpp -o scache
    SEACACHE_LPT=1 ./run-all-matrices.py my-run --exclude IMDB web-Google -j 4
    python3 summarize-lb.py bd5c0de 50d2fbe

## Key results
- **Tile barrier idle is small**: 0 to 1.4% of PE time on 13 of 15 matrices (amazon0601 15.3%, roadNet-TX 11.4%)
- **Main idle causes**: blocked by the concurrent-multiply limit (filter3D 82.8%, Hardesty2 71.1%, p2p-Gnutella ~60%, roadNet-TX 45.5%) and waiting for data (42 to 62% on crankseg_2, human_gene2, pdb1HYS, pwtk, ship_001, TSOPF_FS_b300_c3)
- **LPT at 1x bandwidth**: Hardesty2 -6.19%, filter3D -5.70%, others within 0.6%. Geomean speedup 1.0089x. SPT control 0.9974x. Limit 64 alone 1.0092x. LPT + limit 64 1.0108x
- **Bandwidth sweep (Hardesty2)**: FIFO 42.80M, 37.74M, 38.10M cycles at 1x, 2x, 4x (stops scaling). LPT 40.15M, 24.20M, 23.17M (1.56x and 1.64x faster than FIFO at 2x and 4x)
- **Ablation**: rows only gives the full gain (geomean 1.0087x at 1x, 1.0347x at 2x). Fibers only gives none (0.9999x, 0.9996x). The gain comes from choosing which waiting row starts when a writeback slot frees, not from per-PE load balancing

Full tables: `results/LB-SUMMARY-bd5c0de.md`

## Follow-up: better row admission (commit c6c9d7f)
- `SEACACHE_LPT=5`: when a writeback slot frees, start the waiting row with the fewest fibers still missing (ties: most ready work)
- `SEACACHE_LPT=6`: mode 5 plus the last `SEACACHE_RESERVE` slots (default 8) only go to rows whose fibers have all arrived
- Quick matrices, geomean speedup over FIFO at 1x / 2x / 4x bandwidth: LPT 1.0127 / 1.0507 / 1.0570, mode 5 1.0155 / 1.0612 / 1.0775, mode 6 1.0153 / 1.0616 / 1.0859
- Hardesty2 with mode 6: 1.07x / 1.63x / 1.79x (LPT: 1.07x / 1.56x / 1.64x). filter3D at 4x: -17.8% (LPT: -5.2%)
- Results: `results/lb-fewest32*-c6c9d7f`, `results/lb-reserve32*-c6c9d7f`
