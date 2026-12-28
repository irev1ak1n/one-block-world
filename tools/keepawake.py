"""Stops Windows from idle-sleeping until a given local time (default: 16:10 on the deadline day).

  python tools/keepawake.py [HH:MM]

It does not stop a closed lid or an explicit Sleep, and it ends when the process is killed or the time is reached.
"""
import ctypes
import datetime as dt
import sys
import time

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001


def main():
    text = sys.argv[1] if len(sys.argv) > 1 else "16:10"
    hour, minute = map(int, text.split(":"))
    until = dt.datetime.now().replace(hour=hour, minute=minute, second=0, microsecond=0)
    while dt.datetime.now() < until:
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
        time.sleep(30)
    ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)


if __name__ == "__main__":
    main()
