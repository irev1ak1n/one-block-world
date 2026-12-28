"""Long item-distribution soak on real servers.

  python tools/soak.py all [--minutes 120]        one worker per version, all three at the same time
  OB_MC=1.20.1 python tools/soak.py run ...       one worker (used by `all`)

Each worker starts a fresh server with the release jar from dist/ and a 0.5 s interval, connects one bot, waits
for the shared go file, then runs `oneblock start` and lets the server draw items for exactly the requested time.
The server runs with -Doneblock.drawLog=true, which makes OneBlock log every draw (time, tick, player, item,
source, outcome) and the item pool. Nothing is accelerated and no command hands out items: the bot's inventory is
emptied with /clear every 10 s so that every draw goes through the normal inventory path.

Running servers means you accept the Minecraft EULA. Set ACCEPT_MINECRAFT_EULA=true to confirm.
"""
import argparse
import ctypes
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness  # noqa: E402

ROOT = harness.ROOT
OUT = ROOT / "test-results" / "soak"
PORTS = {"26.3": 25650, "1.21.1": 25651, "1.20.1": 25652}
DRAW = re.compile(r"draw (\d+) (\d+) (\S+) (\S+) (\S+) (\S+)\s*$")
POOL = re.compile(r"\bpool (\d+) (\d+) (\S+)\s*$")
REGISTERED = re.compile(r"\bregistered (\S+)\s*$")
CLEAR_EVERY = 10
SAMPLE_EVERY = 30


def keep_awake():
    # ES_CONTINUOUS | ES_SYSTEM_REQUIRED
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)


def free_memory_mb():
    class Status(ctypes.Structure):
        _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                    ("avail", ctypes.c_ulonglong), ("totalPage", ctypes.c_ulonglong), ("availPage", ctypes.c_ulonglong),
                    ("totalVirt", ctypes.c_ulonglong), ("availVirt", ctypes.c_ulonglong),
                    ("ext", ctypes.c_ulonglong)]
    status = Status()
    status.length = ctypes.sizeof(Status)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
    return status.avail // (1024 * 1024)


def rss_mb(pid):
    done = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], capture_output=True, text=True)
    match = re.search(r'"([\d.,]+) K"\s*$', done.stdout.strip())
    return int(match[1].replace(",", "").replace(".", "")) // 1024 if match else None


def heap_mb(pid):
    jcmd = harness.java_home(harness.TARGET["java"]) / "bin" / "jcmd.exe"
    if not jcmd.exists():
        return None
    done = subprocess.run([str(jcmd), str(pid), "GC.heap_info"], capture_output=True, text=True, timeout=30)
    match = re.search(r"total (?:reserved \d+K, committed )?(\d+)K, used (\d+)K", done.stdout)
    return {"total": int(match[1]) // 1024, "used": int(match[2]) // 1024} if match else None


def run(args):
    version = harness.VERSION
    out = OUT / version
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("*"):
        old.unlink()

    jar = ROOT / "dist" / f"oneblock-1.0.0+mc{version}.jar"
    server = harness.Server(f"soak-{version}", jar, port=PORTS[version], memory="1536M",
                            properties={"difficulty": "peaceful"}, jvm_args=["-Doneblock.drawLog=true"])
    server.setup(clean=True, config='{"intervalSeconds": 0.5, "autoStart": false}')
    server.start()
    bot = harness.Bot("SoakBot", server)
    print(f"READY {version}", flush=True)
    go = Path(args.go_file)
    while not go.exists():
        time.sleep(0.2)

    draws_file = (out / "draws.tsv").open("w", encoding="utf-8")
    clears_file = (out / "clears.tsv").open("w", encoding="utf-8")
    metrics_file = (out / "metrics.jsonl").open("w", encoding="utf-8")
    draws_file.write("epoch_ms\ttick\tplayer\titem\tsource\toutcome\n")
    clears_file.write("epoch_ms\tremoved\n")
    flushed = 0
    pool_written = False
    problems = []
    removed_total = 0
    clears = 0

    def flush_lines():
        nonlocal flushed, pool_written
        lines = server.lines
        for line in lines[flushed:]:
            match = DRAW.search(line)
            if match:
                draws_file.write("\t".join(match.groups()) + "\n")
            elif not pool_written and POOL.search(line):
                (out / "pool.txt").write_text(" ".join(POOL.search(line).groups()), encoding="utf-8")
                pool_written = True
            elif REGISTERED.search(line) and not (out / "registered.txt").exists():
                (out / "registered.txt").write_text(REGISTERED.search(line)[1], encoding="utf-8")
        flushed = len(lines)
        draws_file.flush()

    started_before = time.time()
    reply = server.text("oneblock start")
    started_after = time.time()
    if "started" not in reply:
        problems.append(f"start reply: {reply}")
    start_clock = time.monotonic()
    end_clock = start_clock + args.seconds
    next_clear = start_clock + CLEAR_EVERY
    next_sample = start_clock + SAMPLE_EVERY
    print(f"STARTED {version}", flush=True)

    last_report = 0
    while True:
        now = time.monotonic()
        if now >= end_clock:
            break
        if not server.alive():
            problems.append("server process exited during the run")
            break
        if bot.ended.is_set():
            problems.append("bot disconnected during the run")
            break
        wake = min(next_clear, next_sample, end_clock)
        if wake > now:
            time.sleep(min(wake - now, 0.5))
            continue
        if now >= next_clear and now < end_clock:
            out_text = server.text("clear SoakBot", timeout=60)
            match = re.search(r"Removed (\d+) item", out_text)
            removed = int(match[1]) if match else 0
            if not match and "No items" not in out_text:
                problems.append(f"unexpected /clear reply: {out_text[:120]}")
            removed_total += removed
            clears += 1
            clears_file.write(f"{int(time.time() * 1000)}\t{removed}\n")
            clears_file.flush()
            next_clear += CLEAR_EVERY
        if now >= next_sample and now < end_clock:
            sample = {"t": round(now - start_clock, 1), "epoch_ms": int(time.time() * 1000),
                      "free_mb": free_memory_mb(), "server_rss_mb": rss_mb(server.process.pid),
                      "bot_rss_mb": rss_mb(bot.process.pid), "draw_lines": flushed,
                      "cant_keep_up": sum(1 for l in server.lines if "Can't keep up" in l)}
            try:
                sample["heap"] = heap_mb(server.process.pid)
            except Exception as error:  # noqa: BLE001
                sample["heap"] = None
                sample["heap_error"] = str(error)[:80]
            try:
                sample["bot_inventory_items"] = sum(n for _, _, n in bot.state()["stacks"])
            except Exception as error:  # noqa: BLE001
                problems.append(f"bot state failed at {sample['t']}s: {error}")
            metrics_file.write(json.dumps(sample) + "\n")
            metrics_file.flush()
            flush_lines()
            next_sample += SAMPLE_EVERY
            if now - last_report >= 300:
                last_report = now
                print(f"PROGRESS {version} {sample['t']:.0f}s draws={flushed} rss={sample['server_rss_mb']}MB "
                      f"free={sample['free_mb']}MB", flush=True)

    stop_before = time.time()
    stop_reply = server.text("oneblock stop")
    stop_after = time.time()
    time.sleep(1)
    status_text = server.text("oneblock status")
    final_clear = server.text("clear SoakBot")
    match = re.search(r"Removed (\d+) item", final_clear)
    removed_total += int(match[1]) if match else 0
    flush_lines()
    draws_file.close()
    clears_file.close()
    metrics_file.close()

    log_copy = server.dir / "logs" / "latest.log"
    if log_copy.exists():
        (out / "latest.log").write_text(log_copy.read_text(encoding="utf-8", errors="replace"), encoding="utf-8")
    summary = {
        "version": version, "jar": jar.name, "requested_seconds": args.seconds,
        "start_epoch_ms": [int(started_before * 1000), int(started_after * 1000)],
        "stop_epoch_ms": [int(stop_before * 1000), int(stop_after * 1000)],
        "measured_seconds": round(stop_before - started_after, 3),
        "monotonic_seconds": round(time.monotonic() - start_clock, 3),
        "start_reply": reply, "stop_reply": stop_reply, "status_after": status_text,
        "removed_by_clear": removed_total, "clear_commands": clears, "problems": problems,
        "server_alive_at_end": server.alive(), "bot_connected_at_end": not bot.ended.is_set(),
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    bot.quit()
    server.stop()
    print(f"DONE {version} {json.dumps(summary)}", flush=True)


COORD_DIRS = [ROOT / "tmp" / "coord", Path(r"D:\random-chunk-world\tmp\coord")]


def marker(name, **data):
    """Writes a progress marker file other sessions can read. Only into coord folders that already exist."""
    data["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    for folder in COORD_DIRS:
        if folder == COORD_DIRS[0] or folder.exists():
            folder.mkdir(parents=True, exist_ok=True)
            (folder / name).write_text(json.dumps(data, indent=2), encoding="utf-8")


def run_all(args):
    OUT.mkdir(parents=True, exist_ok=True)
    marker("oneblock-testing.started", note="OneBlock 2 h item-distribution soak running; 3 servers",
           minutes=args.seconds / 60)
    go = OUT / "go"
    if go.exists():
        go.unlink()
    keep_awake()
    workers = {}
    for version in harness.TARGETS:
        env = dict(os.environ, OB_MC=version, PYTHONUNBUFFERED="1")
        workers[version] = subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), "run", "--seconds", str(args.seconds), "--go-file", str(go)],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    ready = set()
    logs = {v: (OUT / f"worker-{v}.log").open("w", encoding="utf-8") for v in workers}
    import threading
    lock = threading.Lock()

    def pump(version, process):
        for line in process.stdout:
            logs[version].write(line)
            logs[version].flush()
            if line.startswith("READY"):
                with lock:
                    ready.add(version)
            if line.startswith(("STARTED", "PROGRESS", "DONE")):
                print(line.rstrip()[:200], flush=True)

    threads = [threading.Thread(target=pump, args=(v, p), daemon=True) for v, p in workers.items()]
    for thread in threads:
        thread.start()
    deadline = time.time() + 900
    while len(ready) < len(workers):
        if time.time() > deadline or any(p.poll() is not None for p in workers.values()):
            for p in workers.values():
                p.kill()
            raise SystemExit("a worker did not become ready")
        time.sleep(1)
    print("all ready, starting", flush=True)
    go.write_text(str(time.time()))
    for process in workers.values():
        process.wait()
    for thread in threads:
        thread.join(5)
    results = {v: p.returncode for v, p in workers.items()}
    summaries = {}
    for version in workers:
        path = OUT / version / "summary.json"
        summaries[version] = json.loads(path.read_text()) if path.exists() else None
    clean = all(code == 0 and s and not s["problems"] for code, s in zip(results.values(), summaries.values()))
    marker("oneblock-testing.done", note="OneBlock heavy server testing finished; all test servers are stopped",
           clean=clean, exit_codes=results,
           measured_seconds={v: s and s["measured_seconds"] for v, s in summaries.items()})
    print("all workers finished", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["run", "all"])
    parser.add_argument("--minutes", type=float, default=120)
    parser.add_argument("--seconds", type=float, default=None)
    parser.add_argument("--go-file", default=str(OUT / "go"))
    parsed = parser.parse_args()
    if parsed.seconds is None:
        parsed.seconds = parsed.minutes * 60
    (run if parsed.mode == "run" else run_all)(parsed)
