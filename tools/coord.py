"""Coordination markers between the OneBlock and Random Chunk World sessions, plus the OneBlock deadlines.

Marker files live in D:\\one-block-world\\tmp\\coord and are mirrored to D:\\random-chunk-world\\tmp\\coord when that
folder exists. Only new files are written there, never that project's own markers.

  python tools/coord.py status
  python tools/coord.py beat "what is happening"       heartbeat, call at least every 15 minutes while working
  python tools/coord.py start-dev | dev-done | start-validation | validation-done | final-done
  python tools/coord.py heavy-acquire <owner> | heavy-release | heavy-check

Schedule (all times local, Eastern): hard deadline 16:00, packaging and reporting from 15:30, validation at most
1.5 h and over by 15:30, development at most 4.5 h and over in time for that validation.
"""
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MINE = ROOT / "tmp" / "coord"
RCW = Path(r"D:\random-chunk-world\tmp\coord")
HEAVY = RCW / "heavy-server.lock"

DEADLINE = dt.datetime(2026, 12, 28, 16, 0)
PACKAGING_START = DEADLINE - dt.timedelta(minutes=30)
DEV_MAX = dt.timedelta(hours=4.5)
VALIDATION_MAX = dt.timedelta(hours=1.5)


def stamp(when=None):
    return (when or dt.datetime.now()).strftime("%Y-%m-%d %H:%M:%S")


def write(name, **data):
    data["updated"] = stamp()
    for folder in (MINE, RCW):
        if folder == MINE or folder.exists():
            folder.mkdir(parents=True, exist_ok=True)
            (folder / name).write_text(json.dumps(data, indent=2), encoding="utf-8")


def read(name):
    try:
        return json.loads((MINE / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def deadlines(dev_start):
    """Latest end of development and of validation for a development that starts at dev_start."""
    validation_start_latest = PACKAGING_START - VALIDATION_MAX
    dev_end = min(dev_start + DEV_MAX, validation_start_latest)
    return dev_end, PACKAGING_START


def beat(note=""):
    (MINE).mkdir(parents=True, exist_ok=True)
    (MINE / "oneblock-heartbeat.json").write_text(
        json.dumps({"updated": stamp(), "epoch": time.time(), "note": note}, indent=2), encoding="utf-8")


def heartbeat_age_minutes():
    data = read("oneblock-heartbeat.json")
    return (time.time() - data["epoch"]) / 60 if data else None


def start_dev():
    now = dt.datetime.now()
    dev_end, validation_end = deadlines(now)
    write("oneblock-compat.started", started=stamp(now), devDeadline=stamp(dev_end),
          validationDeadline=stamp(validation_end), hardDeadline=stamp(DEADLINE),
          note="OneBlock compatibility expansion running; light builds only until validation")
    write("oneblock-status.json", phase="compat-dev", started=stamp(now), devDeadline=stamp(dev_end))
    beat("compat development started")
    print("dev deadline", stamp(dev_end), "validation deadline", stamp(validation_end))


def phase_done(name, **extra):
    write(f"{name}.done", finished=stamp(), **extra)
    write("oneblock-status.json", phase=f"{name}-done", finished=stamp())
    beat(f"{name} done")


def start_validation():
    now = dt.datetime.now()
    write("oneblock-validation.started", started=stamp(now),
          deadline=stamp(min(now + VALIDATION_MAX, PACKAGING_START)),
          note="OneBlock gameplay validation: heavy server tests, one server at a time")
    write("oneblock-status.json", phase="validation", started=stamp(now))
    beat("validation started")


def heavy_acquire(owner):
    """Creates the shared lock, or reports who holds it. A lock older than 45 minutes without a refresh is stale."""
    HEAVY.parent.mkdir(parents=True, exist_ok=True)
    if HEAVY.exists() and time.time() - HEAVY.stat().st_mtime > 45 * 60:
        HEAVY.unlink()
    try:
        fd = os.open(HEAVY, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return False, HEAVY.read_text(encoding="utf-8", errors="replace")
    with os.fdopen(fd, "w") as file:
        json.dump({"owner": owner, "since": stamp(), "pid": os.getpid()}, file)
    return True, ""


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else "status"
    if command == "beat":
        beat(" ".join(sys.argv[2:]))
    elif command == "start-dev":
        start_dev()
    elif command == "dev-done":
        phase_done("oneblock-compat", note="development finished")
    elif command == "start-validation":
        start_validation()
    elif command == "validation-done":
        phase_done("oneblock-validation")
    elif command == "final-done":
        phase_done("oneblock-final", note="packaged, documented, committed and reported")
    elif command == "heavy-acquire":
        ok, holder = heavy_acquire(sys.argv[2] if len(sys.argv) > 2 else "oneblock")
        print("acquired" if ok else f"held: {holder}")
        sys.exit(0 if ok else 1)
    elif command == "heavy-release":
        HEAVY.unlink(missing_ok=True)
    elif command == "heavy-check":
        print(HEAVY.read_text(encoding="utf-8") if HEAVY.exists() else "free")
    else:
        print("now", stamp())
        for folder in (MINE, RCW):
            print(folder)
            for item in sorted(folder.glob("*")) if folder.exists() else []:
                print("  ", item.name, stamp(dt.datetime.fromtimestamp(item.stat().st_mtime)))
        age = heartbeat_age_minutes()
        print("heartbeat age (min):", None if age is None else round(age, 1))


if __name__ == "__main__":
    main()
