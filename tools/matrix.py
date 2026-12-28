"""Runs integration scenarios across Minecraft versions and keeps one result file per scenario and version.

    python tools/matrix.py distribution 1.20 1.21.5 26.3      # scenario, then versions (all of versions.json if none)
    python tools/matrix.py all --jobs 2 1.21.11

Takes the shared heavy-server lock for the whole run. Results: test-results/matrix/<scenario>-<version>.json and a
one-line summary per run in test-results/matrix/summary.tsv.
"""
import argparse
import concurrent.futures
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "test-results" / "matrix"


def run(scenario, version):
    started = time.time()
    env = dict(os.environ, OB_MC=version, ACCEPT_MINECRAFT_EULA="true")
    log = ROOT / "tmp" / f"it-{scenario}-{version}.log"
    with open(log, "w", encoding="utf-8") as handle:
        code = subprocess.run([sys.executable, "tools/integration.py", scenario], cwd=ROOT, env=env,
                              stdout=handle, stderr=subprocess.STDOUT).returncode
    text = log.read_text(encoding="utf-8", errors="replace")
    passed = failed = None
    for line in reversed(text.splitlines()):
        if " passed, " in line and line.strip().endswith("failed"):
            parts = line.split()
            passed, failed = int(parts[0]), int(parts[2])
            break
    source = ROOT / "test-results" / f"integration-{version}.json"
    if source.exists():
        shutil.copy(source, OUT / f"{scenario}-{version}.json")
    row = f"{version}\t{scenario}\t{passed}\t{failed}\t{code}\t{int(time.time() - started)}s"
    with open(OUT / "summary.tsv", "a", encoding="utf-8") as handle:
        handle.write(row + "\n")
    print(row, flush=True)
    return version, passed, failed, code


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("scenario")
    parser.add_argument("versions", nargs="*")
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    versions = args.versions or list(json.loads((ROOT / "versions.json").read_text(encoding="utf-8")))
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        results = list(pool.map(lambda v: run(args.scenario, v), versions))
    bad = [r for r in results if r[2] != 0 or r[3] != 0]
    print("done;", "all passed" if not bad else f"problems: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
