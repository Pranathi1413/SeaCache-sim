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

QUICK_MATRICES = (
    "p2p-Gnutella08",
    "p2p-Gnutella31",
    "filter3D",
    "pdb1HYS",
    "mycielskian14",
    "ship_001",
    "vsp",
    "pwtk",
    "crankseg_2",
    "TSOPF_FS_b300_c3",
    "Hardesty2",
    "amazon0601",
    "human_gene2",
    "roadNet-TX",
    "mycielskian16",
)


def run_matrix(matrix, config, destination):
    name = matrix.stem
    log = destination / (name + ".txt")
    with tempfile.TemporaryDirectory(prefix="scache-") as scratch:
        work = Path(scratch)
        config_path = work / "config.json"
        config_path.write_text(json.dumps(dict(config, outputDir=str(work) + "/")))
        started = time.monotonic()
        run = subprocess.run(
            [str(ROOT / "scache"), name, name, str(config_path)],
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
    parser = argparse.ArgumentParser(description="Run SeaCache on every matrix in data/.")
    parser.add_argument("folder", help="new folder name under results/")
    parser.add_argument("--quick-matrices-only", action="store_true",
                        help="only run the fixed suite of quick matrices")
    parser.add_argument("--dram-queue-policy", help="override dramQueuePolicy for this run")
    parser.add_argument("--resume", action="store_true",
                        help="continue a run with the same settings, skipping completed reports")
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
            matrices = [ROOT / "data" / (name + ".mtx") for name in QUICK_MATRICES]
        if not os.access(ROOT / "scache", os.X_OK):
            parser.error("build the scache executable first")
        config = json.loads((ROOT / "config/config.json").read_text())
        if args.dram_queue_policy is not None:
            config["dramQueuePolicy"] = args.dram_queue_policy
        destination.mkdir(parents=True, exist_ok=args.resume)
        if args.resume:
            pending = []
            for matrix in matrices:
                report = destination / (matrix.stem + ".txt")
                if report.exists():
                    text = report.read_text()
                    if "event total cycle = " in text and text.rstrip().splitlines()[-1].startswith("Wall-clock runtime:"):
                        continue
                    parser.error(f"incomplete report in {destination}: {report.name}")
                pending.append(matrix)
            matrices = pending
    except FileExistsError:
        parser.error(f"results folder already exists: {destination}")
    except (OSError, ValueError) as error:
        parser.error(str(error))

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
