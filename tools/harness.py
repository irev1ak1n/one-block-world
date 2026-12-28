"""Test harness: real Fabric dedicated servers for Minecraft 26.3, 1.21.1 and 1.20.1 and protocol-level clients.

The version comes from the OB_MC environment variable (default 26.3).

Running servers means you accept the Minecraft EULA (https://aka.ms/MinecraftEULA).
Set ACCEPT_MINECRAFT_EULA=true to confirm.
"""
import functools
import json
import os
import queue
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVERS = ROOT / "test-servers"
CACHE = SERVERS / "cache"
LOADER = "0.20.1"
# The mineflayer name of the closest protocol it knows, for versions it does not list itself.
CLIENT_NAMES = {"1.20": "1.20.1", "1.20.3": "1.20.4", "1.20.5": "1.20.6", "1.21": "1.21.1", "1.21.2": "1.21.3",
                "1.21.7": "1.21.8", "1.21.10": "1.21.9"}


def _targets():
    table = json.loads((ROOT / "versions.json").read_text(encoding="utf-8"))
    return {mc: {"java": row["java"], "api": row["fabricApi"], "client": "java" if mc == "26.3" else "node",
                 "clientName": CLIENT_NAMES.get(mc, mc), "index": index}
            for index, (mc, row) in enumerate(table.items())}


TARGETS = _targets()
VERSION = os.environ.get("OB_MC", "26.3")
if VERSION not in TARGETS:
    raise SystemExit(f"unsupported OB_MC={VERSION}; use one of {', '.join(TARGETS)}")
TARGET = TARGETS[VERSION]
FABRIC_API = TARGET["api"]


def version_key(version):
    return tuple(int(part) for part in version.split("."))


def mod_jar(version=None):
    """The jar to test for a version: dist/jars.json (written by tools/package.py) says which shared jar covers it."""
    version = version or VERSION
    listing = ROOT / "dist" / "jars.json"
    if listing.exists():
        name = json.loads(listing.read_text(encoding="utf-8")).get(version)
        if name:
            return ROOT / "dist" / name
    return ROOT / "dist" / f"oneblock-1.0.0+mc{version}.jar"
CLASSES = CACHE / "protocol-client-classes"


def jdk25():
    return java_home(25)


@functools.lru_cache(maxsize=None)
def java_home(major):
    """Home of a JDK with the given major version: OB_JDK<major>, JAVA_HOME, or a path from gradle.properties."""
    candidates = [os.environ.get(f"OB_JDK{major}"), os.environ.get("JAVA_HOME")]
    match = re.search(r"installations\.paths=(\S+)", (ROOT / "gradle.properties").read_text())
    if match:
        candidates += match[1].split(",")
    for home in candidates:
        release = Path(home) / "release" if home else None
        if release and release.exists() and f'JAVA_VERSION="{major}' in release.read_text(errors="replace"):
            return Path(home)
    raise SystemExit(f"Java {major} not found; set OB_JDK{major}")


def link_tree(source, target):
    def link(src, dst):
        try:
            os.link(src, dst)
        except OSError:
            shutil.copy2(src, dst)
    shutil.copytree(source, target, copy_function=link, dirs_exist_ok=True)


class Server:
    def __init__(self, name, mod_jar, port=25599, seed="8675309", properties=None, memory="2G", mod=True,
                 jvm_args=None):
        self.jvm_args = list(jvm_args or [])
        self.dir = SERVERS / name
        self.mod_jar = Path(mod_jar)
        self.mod = mod
        self.port = port
        self.seed = seed
        self.properties = properties or {}
        self.memory = memory
        self.process = None
        self.lines = []
        self._queue = queue.Queue()
        self._marker = 0

    @property
    def world(self):
        return self.dir / "world"

    def setup(self, clean=True, config=None):
        if os.environ.get("ACCEPT_MINECRAFT_EULA") != "true":
            raise SystemExit("Set ACCEPT_MINECRAFT_EULA=true if you accept https://aka.ms/MinecraftEULA")
        if clean and self.dir.exists():
            shutil.rmtree(self.dir)
        (self.dir / "mods").mkdir(parents=True, exist_ok=True)
        (self.dir / "config").mkdir(exist_ok=True)
        for name in (".fabric", "libraries", "versions"):
            cached = CACHE / f"runtime-{VERSION}" / name
            if cached.exists() and not (self.dir / name).exists():
                link_tree(cached, self.dir / name)
        shutil.copy(CACHE / f"fabric-server-{VERSION}-{LOADER}.jar", self.dir / "server.jar")
        self.set_mod(self.mod)
        (self.dir / "eula.txt").write_text("eula=true\n")
        properties = {
            "online-mode": "false",
            "white-list": "false",
            "server-ip": "127.0.0.1",
            "server-port": str(self.port),
            "level-seed": self.seed,
            "view-distance": "6",
            "simulation-distance": "6",
            "spawn-protection": "0",
            "max-tick-time": "-1",
            "gamemode": "survival",
            "enable-command-block": "false",
            "sync-chunk-writes": "true",
            "pause-when-empty-seconds": "-1",
        }
        properties.update(self.properties)
        (self.dir / "server.properties").write_text("".join(f"{k}={v}\n" for k, v in properties.items()))
        if config is not None:
            (self.dir / "config" / "oneblock.json").write_text(config, encoding="utf-8")
        return self

    def set_mod(self, with_mod):
        mods = self.dir / "mods"
        for old in mods.glob("*.jar"):
            old.unlink()
        shutil.copy(CACHE / f"fabric-api-{FABRIC_API}.jar", mods)
        if with_mod:
            shutil.copy(self.mod_jar, mods)

    def start(self, timeout=420):
        command = [str(java_home(TARGET["java"]) / "bin" / "java.exe"), f"-Xms{self.memory}", f"-Xmx{self.memory}",
                   *self.jvm_args, "-jar", "server.jar", "nogui"]
        self.lines = []
        self._queue = queue.Queue()
        self.process = subprocess.Popen(command, cwd=self.dir, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        threading.Thread(target=self._pump, args=(self.process,), daemon=True).start()
        self.wait_for(r"Done \([\d.,]+s\)!", timeout)
        return self

    def _pump(self, process):
        for line in process.stdout:
            line = line.rstrip("\n")
            self.lines.append(line)
            self._queue.put(line)
        self._queue.put(None)

    def wait_for(self, pattern, timeout=120):
        regex = re.compile(pattern)
        deadline = time.time() + timeout
        while True:
            try:
                line = self._queue.get(timeout=max(0.1, deadline - time.time()))
            except queue.Empty:
                line = ""
            if line is None:
                raise RuntimeError("server exited:\n" + "\n".join(self.lines[-60:]))
            if regex.search(line):
                return line
            if time.time() > deadline:
                raise TimeoutError(f"no line matched {pattern!r}:\n" + "\n".join(self.lines[-40:]))

    def send(self, command):
        self.process.stdin.write(command + "\n")
        self.process.stdin.flush()

    def command(self, command, timeout=120):
        """Runs a console command and returns the log lines it produced."""
        self._marker += 1
        marker = f"__marker{self._marker}__"
        start = len(self.lines)
        self.send(command)
        self.send(f"say {marker}")
        self.wait_for(marker, timeout)
        output = []
        for line in self.lines[start:]:
            if marker in line:
                break
            output.append(re.sub(r"^\[[^\]]*\] \[[^\]]*\]:\s*", "", line))
        return output

    def text(self, command, timeout=120):
        return "\n".join(self.command(command, timeout))

    def stop(self, timeout=240):
        if self.process and self.process.poll() is None:
            try:
                self.send("stop")
            except OSError:
                pass
            self.process.wait(timeout)
        time.sleep(0.5)

    def kill(self):
        if self.process and self.process.poll() is None:
            self.process.kill()
            self.process.wait(60)
        time.sleep(0.5)

    def log_text(self):
        return "\n".join(self.lines)

    def alive(self):
        return self.process is not None and self.process.poll() is None


def bot_command(name, port):
    """Command line of the protocol client; the Java one is compiled on first use."""
    if TARGET["client"] == "node":
        return ["node", str(ROOT / "tools" / "bot" / "client.js"), name, TARGET["clientName"], str(port)]
    source = ROOT / "tools" / "protocol-client" / "ObClient.java"
    compiled = CLASSES / "ObClient.class"
    classpath = (CACHE / "mcpl-classpath.txt").read_text().strip()
    if not compiled.exists() or compiled.stat().st_mtime < source.stat().st_mtime:
        CLASSES.mkdir(parents=True, exist_ok=True)
        done = subprocess.run([str(jdk25() / "bin" / "javac.exe"), "-nowarn", "-cp", classpath, "-d", str(CLASSES),
                               str(source)], capture_output=True, text=True)
        if done.returncode:
            raise RuntimeError(done.stderr[-3000:])
    return [str(jdk25() / "bin" / "java.exe"), "-Xmx256m", "-cp", f"{CLASSES};{classpath}", "ObClient", name,
            str(port), str(CACHE / f"protocol-names-{VERSION}.tsv")]


class Bot:
    """A real protocol-level client. It joins like a vanilla client, receives chunks, items and chat."""

    def __init__(self, name, server, timeout=120):
        self.name = name
        self.events = []
        self._replies = queue.Queue()
        self._next = 0
        self._spawned = threading.Event()
        self.ended = threading.Event()
        self.process = subprocess.Popen(bot_command(name, server.port), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
        threading.Thread(target=self._pump, daemon=True).start()
        if not self._spawned.wait(timeout):
            self.kill()
            raise RuntimeError(f"bot {name} did not spawn: {self.events[-10:]}")

    def _pump(self):
        for line in self.process.stdout:
            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                self.events.append({"event": "log", "text": line.rstrip()})
                continue
            if "id" in message:
                self._replies.put(message)
            else:
                self.events.append(message)
                if message.get("event") == "spawn":
                    self._spawned.set()
        self.ended.set()

    def call(self, op, timeout=60, **arguments):
        self._next += 1
        request = {"id": self._next, "op": op, **arguments}
        self.process.stdin.write(json.dumps(request) + "\n")
        self.process.stdin.flush()
        deadline = time.time() + timeout
        while True:
            reply = self._replies.get(timeout=max(0.1, deadline - time.time()))
            if reply["id"] == self._next:
                if "error" in reply:
                    raise RuntimeError(f"{op}: {reply['error']}")
                return reply["result"]

    def state(self):
        return self.call("state")

    def block(self, pos):
        return self.call("block", pos=list(pos))

    def blocks(self, positions):
        return self.call("blocks", positions=[list(p) for p in positions])

    def items(self):
        return self.state()["items"]

    def count(self, item):
        short = item.replace("minecraft:", "")
        return sum(amount for _, name, amount in self.state()["stacks"] if name.replace("minecraft:", "") == short)

    def event_count(self, name):
        return sum(1 for e in self.events if e.get("event") == name)

    def messages(self):
        return [e["text"] for e in self.events if e.get("event") == "message"]

    def quit(self):
        if not self.ended.is_set():
            try:
                self.call("quit", timeout=10)
            except Exception:
                pass
        self.ended.wait(15)
        self.kill()

    def kill(self):
        if self.process.poll() is None:
            self.process.kill()


def wait_until(predicate, timeout=60, interval=0.5, what="condition"):
    deadline = time.time() + timeout
    while time.time() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(interval)
    raise TimeoutError(f"timed out waiting for {what}")
