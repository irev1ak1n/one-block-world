"""Waits until the OneBlock compatibility expansion may start, then exits.

Random Chunk World writes its markers into D:\\random-chunk-world\\tmp\\coord (its tools/coord.py): phase1.started,
phase1.done and status.json. This waits for the first of:

  0  GO: phase1.done exists, or status.json says phase1-done or a later phase
  2  GO (late): that project's phase 1 started more than 4.5 h + 10 min ago and never reported done
  3  GO (idle): it did not start within 60 minutes after OneBlock's own heavy testing finished
  4  GO (clock): it is 10:45 or later

Every exit writes tmp/coord/oneblock-compat.go with the reason. Whoever started it is told when it exits.
"""
import datetime as dt
import json
import sys
import time
from pathlib import Path

RCW = Path(r"D:\random-chunk-world\tmp\coord")
MINE = Path(__file__).resolve().parent.parent / "tmp" / "coord"
POLL = 20
LATEST_START = dt.datetime(2026, 12, 28, 10, 45)


def read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def parse_time(text):
    for form in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return dt.datetime.strptime(text, form)
        except ValueError:
            pass
    return dt.datetime.now()


def decide():
    status = read(RCW / "status.json") or {}
    phase = str(status.get("phase", ""))
    if (RCW / "phase1.done").exists() or phase.startswith(("phase1-done", "phase2", "validation")):
        return 0, f"random-chunk-world compatibility expansion finished ({'phase1.done' if (RCW / 'phase1.done').exists() else 'status ' + phase})"
    started = read(RCW / "phase1.started")
    if started and "started" in started:
        begin = parse_time(started["started"])
        if dt.datetime.now() > begin + dt.timedelta(hours=4.5, minutes=10):
            return 2, f"random-chunk-world phase 1 started {started['started']} and did not finish in 4.5 h"
    elif (MINE / "oneblock-testing.done").exists():
        finished = (MINE / "oneblock-testing.done").stat().st_mtime
        if time.time() > finished + 60 * 60:
            return 3, "random-chunk-world did not start within 60 minutes of OneBlock's testing finishing"
    if dt.datetime.now() >= LATEST_START:
        return 4, "it is 10:45 or later"
    return None


def main():
    MINE.mkdir(parents=True, exist_ok=True)
    (MINE / "oneblock-compat.waiting").write_text(
        json.dumps({"since": time.strftime("%Y-%m-%d %H:%M:%S"), "waitingFor": str(RCW / "phase1.done")}, indent=2),
        encoding="utf-8")
    while True:
        try:
            verdict = decide()
        except Exception as error:
            print("check failed, retrying:", error, flush=True)
            verdict = None
        if verdict:
            code, reason = verdict
            outcome = {"code": code, "reason": reason, "time": time.strftime("%Y-%m-%d %H:%M:%S")}
            (MINE / "oneblock-compat.go").write_text(json.dumps(outcome, indent=2), encoding="utf-8")
            print("GO", json.dumps(outcome), flush=True)
            return code
        time.sleep(POLL)


if __name__ == "__main__":
    sys.exit(main())
