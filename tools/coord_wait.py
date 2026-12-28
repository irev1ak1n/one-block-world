"""Waits for Random Chunk World to finish its compatibility development, then exits.

It watches the marker files in D:\\random-chunk-world\\tmp\\coord (written by that project's tools/coord.py):
phase1.done, or status.json with phase "phase1-done" or later. The exit code says why it stopped:

  0  the marker appeared (it also writes tmp/coord/oneblock-compat.go)
  2  the hard deadline in phase1.started passed (plus a grace period) without the marker

Run it in the background; whoever started it is told when it exits.
"""
import json
import sys
import time
from pathlib import Path

RCW = Path(r"D:\random-chunk-world\tmp\coord")
MINE = Path(__file__).resolve().parent.parent / "tmp" / "coord"
POLL = 30
GRACE_MINUTES = 15


def read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def finished():
    if (RCW / "phase1.done").exists():
        return "phase1.done"
    status = read(RCW / "status.json")
    phase = (status or {}).get("phase", "")
    if phase.startswith(("phase1-done", "phase2")):
        return f"status.json phase={phase}"
    return None


def past_deadline():
    started = read(RCW / "phase1.started")
    if not started or "hardDeadline" not in started:
        return False
    deadline = time.mktime(time.strptime(started["hardDeadline"], "%Y-%m-%d %H:%M"))
    return time.time() > deadline + GRACE_MINUTES * 60


def main():
    MINE.mkdir(parents=True, exist_ok=True)
    (MINE / "oneblock-compat.waiting").write_text(
        json.dumps({"since": time.strftime("%Y-%m-%d %H:%M:%S"), "waitingFor": str(RCW / "phase1.done")}, indent=2),
        encoding="utf-8")
    while True:
        reason = finished()
        if reason:
            outcome = {"reason": reason, "time": time.strftime("%Y-%m-%d %H:%M:%S")}
            (MINE / "oneblock-compat.go").write_text(json.dumps(outcome, indent=2), encoding="utf-8")
            print("GO", json.dumps(outcome), flush=True)
            return 0
        if past_deadline():
            outcome = {"reason": "random-chunk-world hard deadline passed without a done marker",
                       "time": time.strftime("%Y-%m-%d %H:%M:%S")}
            (MINE / "oneblock-compat.deadline").write_text(json.dumps(outcome, indent=2), encoding="utf-8")
            print("DEADLINE", json.dumps(outcome), flush=True)
            return 2
        time.sleep(POLL)


if __name__ == "__main__":
    sys.exit(main())
