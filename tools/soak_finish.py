"""Waits for the soak to finish, then analyses it and commits and pushes the results.

Start it detached next to the soak. It needs no agent: when tmp/coord/oneblock-testing.done appears it runs
tools/soak_analyze.py, writes docs/soak-report.md (auto-generated tables), and commits and pushes the report,
the analysis and the raw per-version data (not the server logs).
"""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DONE = ROOT / "tmp" / "coord" / "oneblock-testing.done"
REPORT = ROOT / "docs" / "soak-report.md"


def run(*command):
    done = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    print(" ".join(command), "->", done.returncode, (done.stdout + done.stderr)[-300:], flush=True)
    return done.returncode


def main():
    while not DONE.exists():
        time.sleep(30)
    time.sleep(20)
    if REPORT.exists() and "Written by hand" in REPORT.read_text(encoding="utf-8"):
        print("report already written by hand; only committing the data", flush=True)
    else:
        if run(sys.executable, "tools/soak_analyze.py", str(REPORT)):
            return 1
    run("git", "add", "docs/soak-report.md", "test-results")
    run("git", "commit", "-m", "Add two-hour item distribution soak results")
    run("git", "push", "origin", "main")
    return 0


if __name__ == "__main__":
    sys.exit(main())
