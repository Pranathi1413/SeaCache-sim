#!/usr/bin/env python3
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import timedelta
from pathlib import Path


ROOT = Path(__file__).resolve().parent
BINARY = ROOT / "scache"  # Hari: set from --binary in main

QUICK_MATRICES = {
    "Hardesty2",
    "TSOPF_FS_b300_c3",
    "crankseg_2",
    "filter3D",
    "human_gene2",
    "p2p-Gnutella08",
    "p2p-Gnutella31",
    "pdb1HYS",
    "pwtk",
    "ship_001",
}


def run_matrix(matrix, config, destination):
    name = matrix.stem
    log = destination / (name + ".txt")
    with tempfile.TemporaryDirectory(prefix="scache-") as scratch:
        work = Path(scratch)
        config_path = work / "config.json"
        config_path.write_text(json.dumps(dict(config, outputDir=str(work) + "/")))
        started = time.monotonic()
        run = subprocess.run(
            [str(BINARY), name, name, str(config_path)],
            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        )
        elapsed = time.monotonic() - started
        runtime = str(timedelta(seconds=round(elapsed)))
        reports = sorted(work.glob("*.txt"))
        with log.open("xb") as output:
            for report in reports:
                with report.open("rb") as native_output:
                    shutil.copyfileobj(native_output, output)
            output.write(run.stdout)
            output.write(f"\nWall-clock runtime: {runtime}\n".encode("ascii"))

    if run.returncode:
        return f"simulator exited with status {run.returncode}"
    if not reports:
        return "simulator produced no report"
    return None


def main():
    global BINARY
    parser = argparse.ArgumentParser(description="Run SeaCache on every matrix in data/.")
    parser.add_argument("folder", help="new folder name under results/")
    parser.add_argument("--exclude", nargs="*", default=[],
                        help="matrix names to skip, e.g. --exclude IMDB web-Google")
    parser.add_argument("--config", default="config/config.json",
                        help="config file, relative to the repo (default: %(default)s)")
    parser.add_argument("--binary", default="scache",
                        help="simulator executable, relative to the repo (default: %(default)s)")
    parser.add_argument("--quick-matrices-only", action="store_true",
                        help="only run the fixed suite of quick matrices")
    parser.add_argument("-j", "--jobs", type=int, default=min(4, os.cpu_count() or 1),
                        help="maximum number of parallel runs (default: %(default)s)")
    args = parser.parse_args()
    if not args.folder or args.folder in (".", "..") or Path(args.folder).name != args.folder:
        parser.error("provide a single folder name under results/")
    if args.jobs < 1:
        parser.error("--jobs must be at least 1")

    matrices = sorted((ROOT / "data").glob("*.mtx"))
    destination = ROOT / "results" / args.folder
    try:
        if args.quick_matrices_only:
            matrices = [matrix for matrix in matrices if matrix.stem in QUICK_MATRICES]
        matrices = [matrix for matrix in matrices if matrix.stem not in args.exclude]
        BINARY = ROOT / args.binary
        if not os.access(BINARY, os.X_OK):
            parser.error(f"build the {args.binary} executable first")
        config = json.loads((ROOT / args.config).read_text())
        destination.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        parser.error(f"results folder already exists: {destination}")
    except (OSError, ValueError) as error:
        parser.error(str(error))

    # Hari: record exactly what produced these results
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True).stdout.strip()
    settings = {k: v for k, v in os.environ.items() if k.startswith("SEACACHE_")}
    (destination / "RUN_INFO.txt").write_text(
        f"commit: {commit}\nbinary: {args.binary}\nconfig: {args.config}\n"
        f"settings: {settings}\nmatrices: {[m.stem for m in matrices]}\n"
        f"config contents: {json.dumps(config)}\n")
    print(f"Running {len(matrices)} matrices. Output: {destination}", flush=True)
    failures = 0
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        jobs = {pool.submit(run_matrix, matrix, config, destination): matrix for matrix in matrices}
        for job in as_completed(jobs):
            name = jobs[job].stem
            try:
                error = job.result()
            except OSError as exc:
                error = str(exc)
            if error:
                failures += 1
                print(f"{name}: {error}", file=sys.stderr, flush=True)
            else:
                print(f"{name}: done", flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
