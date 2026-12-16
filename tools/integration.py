"""Integration tests that run real Minecraft 26.3 Fabric servers with the built mod.

    python tools/integration.py <scenario> [<scenario> ...]
    python tools/integration.py all

Running servers means you accept the Minecraft EULA: set ACCEPT_MINECRAFT_EULA=true.
Results are appended to test-results/integration-26.3.json.
"""
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import anvil
from harness import Bot, Server, ROOT, wait_until

JAR = Path(sys.argv[0]).resolve().parent.parent / "mod" / "build" / "libs" / "oneblock-1.0.0.jar"
RESULTS_FILE = ROOT / "test-results" / "integration-26.3.json"
OVERWORLD, NETHER, END = "minecraft:overworld", "minecraft:the_nether", "minecraft:the_end"

RESULTS = []
CURRENT = {"scenario": ""}


def check(name, ok, detail=""):
    RESULTS.append({"scenario": CURRENT["scenario"], "check": name, "passed": bool(ok), "detail": str(detail)})
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" - {detail}" if detail != "" else ""), flush=True)
    return ok


def note(text):
    print(f"  [info] {text}", flush=True)
    RESULTS.append({"scenario": CURRENT["scenario"], "check": "info", "passed": True, "detail": text})


def jar_path():
    return JAR


# ---------------------------------------------------------------- server helpers

def start_server(name, mod=True, config=None, port=25599, clean=True, properties=None, seed="8675309"):
    server = Server(name, JAR, port=port, mod=mod, properties=properties, seed=seed)
    server.setup(clean=clean, config=config)
    server.start()
    return server


def forceload(server, dim, x1, z1, x2, z2, timeout=900):
    """Loads the chunk rectangle (chunk coordinates, inclusive) and waits until every chunk is ready."""
    for tx in range(x1, x2 + 1, 16):
        for tz in range(z1, z2 + 1, 16):
            ex, ez = min(tx + 15, x2), min(tz + 15, z2)
            server.command(f"execute in {dim} run forceload add {tx * 16} {tz * 16} {ex * 16 + 15} {ez * 16 + 15}", 300)
    deadline = time.time() + timeout
    for cx in range(x1, x2 + 1):
        for cz in range(z1, z2 + 1):
            while "Test passed" not in server.text(f"execute in {dim} if loaded {cx * 16} 0 {cz * 16}"):
                if time.time() > deadline:
                    raise TimeoutError(f"chunk {cx},{cz} in {dim} did not load")
                time.sleep(0.5)


def unload(server, dim):
    server.command(f"execute in {dim} run forceload remove all")


def save(server):
    server.command("save-all flush", 300)
    time.sleep(1)


def read_dim(server, dim):
    return anvil.read_world(server.world, dim)


def non_air(chunks):
    """Counts of every non-air block across the chunks."""
    counts = {}
    positions = {}
    for chunk in chunks.values():
        for pos, name in chunk.blocks():
            if name != "minecraft:air":
                counts[name] = counts.get(name, 0) + 1
                positions.setdefault(name, []).append(pos)
    return counts, positions


def state(server):
    return json.loads((server.world / "oneblock" / "state.json").read_text())


def log_problems(server):
    """Exceptions and errors in the server log that are not known noise."""
    noise = ("Perflib", "Unable to locate English counter", "Failed to get system info", "Unsafe", "joml",
             "Process Loads", "Process Virtual", "Process Resident", "Failed to verify authentication",
             "Failed to fetch", "sun.misc", "oshi", "Win32Exception", "jna")
    bad = []
    for line in server.lines:
        if any(n in line for n in noise):
            continue
        if re.search(r"/(ERROR|FATAL)\]", line) or "Exception" in line or "Caused by" in line:
            bad.append(line)
    return bad


def entity_count(server, selector):
    """Number of entities matching a selector."""
    out = server.text(f"execute if entity {selector}")
    found = re.search(r"Count: (\d+)", out)
    return int(found.group(1)) if found else 0


def entity_types(server, area, types):
    """Counts per entity type for the given types inside the selector arguments of an area."""
    counts = {}
    for t in types:
        n = entity_count(server, f"@e[type={t},{area}]")
        if n:
            counts[t] = n
    return counts


HOSTILE = ["zombie", "skeleton", "creeper", "spider", "enderman", "witch", "slime", "zombie_villager", "drowned",
           "husk", "stray", "bogged", "cave_spider", "phantom", "pillager"]


# ---------------------------------------------------------------- scenarios

def sc_generation():
    """Void worlds: emptiness, biome distribution and structure starts against an unmodded server."""
    radius = 7
    box = (-radius, -radius, radius, radius)
    snapshots = {}

    van = start_server("it-gen-vanilla", mod=False, port=25598)
    try:
        for dim in (OVERWORLD, NETHER, END):
            forceload(van, dim, *box)
        save(van)
        for dim in (OVERWORLD, NETHER, END):
            snapshots[dim] = read_dim(van, dim)
        van.stop()
    finally:
        van.kill()
    note("reference chunks: " + ", ".join(f"{d.split(':')[1]}={len(c)}" for d, c in snapshots.items()))

    mod = start_server("it-gen-mod", mod=True)
    try:
        started = wait_until(lambda: (mod.world / "oneblock" / "state.json").exists(), 30, what="state file")
        check("state file written after first start", started)
        for dim in (OVERWORLD, NETHER, END):
            forceload(mod, dim, *box)
        save(mod)
        modded = {dim: read_dim(mod, dim) for dim in (OVERWORLD, NETHER, END)}
        info = state(mod)
        start = tuple(info["startPos"]) if info.get("startPos") else None
        check("start position recorded", start is not None, start)

        counts, positions = non_air(modded[OVERWORLD])
        check("overworld: exactly one non-air block in the loaded area", sum(counts.values()) == 1, counts)
        check("overworld: that block is a grass block at the recorded start position",
              counts.get("minecraft:grass_block") == 1 and positions.get("minecraft:grass_block", [None])[0] == start,
              positions)
        vanilla_counts, _ = non_air(snapshots[OVERWORLD])
        check("reference overworld really has terrain", sum(vanilla_counts.values()) > 100000, sum(vanilla_counts.values()))

        counts, _ = non_air(modded[NETHER])
        check("nether: no blocks at all (no terrain, lava, bedrock or structures)", sum(counts.values()) == 0, counts)
        vanilla_counts, _ = non_air(snapshots[NETHER])
        check("reference nether really has terrain", sum(vanilla_counts.values()) > 100000, sum(vanilla_counts.values()))

        counts, _ = non_air(modded[END])
        check("end: no blocks before anyone arrives (no island, towers or crystals' bedrock)", sum(counts.values()) == 0, counts)
        vanilla_counts, _ = non_air(snapshots[END])
        check("reference end really has an island", sum(vanilla_counts.values()) > 10000, sum(vanilla_counts.values()))

        for dim in (OVERWORLD, NETHER, END):
            compared = mismatched = 0
            shared = 0
            for key, chunk in modded[dim].items():
                reference = snapshots[dim].get(key)
                if reference is None:
                    continue
                shared += 1
                for y, biomes in chunk.biomes.items():
                    if y in reference.biomes:
                        compared += 1
                        if reference.biomes[y] != biomes:
                            mismatched += 1
            check(f"{dim.split(':')[1]}: biomes identical to vanilla", compared > 0 and mismatched == 0,
                  f"{compared} sections in {shared} chunks compared, {mismatched} differ")

            mod_starts = {k: c.starts() for k, c in modded[dim].items() if c.starts()}
            ref_starts = {k: snapshots[dim][k].starts() for k in modded[dim] if k in snapshots[dim] and snapshots[dim][k].starts()}
            names = sorted({n for s in mod_starts.values() for n in s})
            check(f"{dim.split(':')[1]}: structure starts and bounding boxes identical to vanilla",
                  mod_starts == ref_starts, f"{sum(len(s) for s in mod_starts.values())} starts: {names}")
        problems = log_problems(mod)
        check("no errors or exceptions in the server log", not problems, problems[:3])
        mod.stop()
    finally:
        mod.kill()


def bot_dim(bot):
    return bot.state()["dimension"]


def sc_overworld():
    """Single start block, first join, reconnect, death and respawn, restart persistence, mob spawning."""
    server = start_server("it-overworld")
    try:
        wait_until(lambda: (server.world / "oneblock" / "state.json").exists(), 30, what="state file")
        start = tuple(state(server)["startPos"])
        bot = Bot("Alice", server)
        wait_until(lambda: bot.state()["chunksReceived"] > 20, 60, what="chunks")
        info = bot.state()
        check("first join: survival mode", info["gameMode"] == "SURVIVAL", info["gameMode"])
        x, y, z = info["position"]
        check("first join: standing on the start block",
              abs(x - (start[0] + .5)) < 1.5 and abs(z - (start[2] + .5)) < 1.5 and abs(y - (start[1] + 1)) < 1.5,
              f"{info['position']} start={start}")
        check("first join: start block is grass", bot.block(start)["name"] == "grass_block", bot.block(start))
        check("player recorded as known", len(state(server)["knownPlayers"]) == 1, state(server)["knownPlayers"])

        server.command("tp Alice 40.5 200 120.5")
        time.sleep(1)
        bot.quit()
        bot = Bot("Alice", server)
        time.sleep(2)
        y2 = bot.state()["position"]
        check("reconnect: not teleported back to the start block", y2[1] > 100 and abs(y2[0] - 40.5) < 3, y2)
        check("reconnect: start block not placed again or moved", state(server)["startPos"] == list(start))

        server.command("tp Alice %s 66 %s" % (start[0] + .5, start[2] + .5))
        time.sleep(1)
        server.command("kill Alice")
        time.sleep(1)
        bot.call("respawn")
        wait_until(lambda: bot.state()["health"] > 0 and bot.state()["position"][1] < 70, 30, what="respawn")
        time.sleep(1)
        r = bot.state()["position"]
        check("death: respawns on the start block (vanilla respawn)",
              abs(r[0] - (start[0] + .5)) < 2 and abs(r[2] - (start[2] + .5)) < 2 and r[1] > start[1], r)
        bot.quit()

        # mob spawning on a player-built platform, 40+ blocks from the player
        bot = Bot("Alice", server)
        time.sleep(2)
        server.command("difficulty normal")
        sx, sz = start[0] + 40, start[2] - 16
        server.command(f"fill {sx} {start[1]} {sz} {sx + 32} {start[1]} {sz + 32} stone")
        server.command("time set midnight")
        server.command("tick sprint 3000", 300)
        time.sleep(8)
        area = f"x={sx},y={start[1] + 1},z={sz},dx=32,dy=6,dz=32"
        mobs = entity_types(server, area, HOSTILE)
        total = entity_count(server, f"@e[type=!player,type=!item,type=!experience_orb,{area}]")
        note(f"hostile mobs on the platform: {mobs}; all non-item entities: {total}")
        check("natural hostile mobs spawn on a player-built platform in the void", sum(mobs.values()) > 0, mobs)
        removed = server.text(f"setblock {start[0]} {start[1]} {start[2]} air")
        check("start block removed by an operator", "Changed the block" in removed, removed)
        bot.quit()

        # restart persistence
        server.stop()
        server.start()
        wait_until(lambda: "Done" in server.log_text(), 5)
        forceload(server, OVERWORLD, 0, 4, 3, 7)
        out = server.text(f"execute if block {start[0]} {start[1]} {start[2]} air")
        check("restart: removed start block is not regenerated", "Test passed" in out, out)
        check("restart: start position unchanged", state(server)["startPos"] == list(start))
        problems = log_problems(server)
        check("no errors or exceptions in the server log", not problems, problems[:3])
        server.stop()
    finally:
        server.kill()


SCENARIOS = {"generation": sc_generation, "overworld": sc_overworld}


def main():
    wanted = sys.argv[1:] or ["all"]
    names = list(SCENARIOS) if wanted == ["all"] else wanted
    for name in names:
        CURRENT["scenario"] = name
        print(f"== {name}", flush=True)
        started = time.time()
        try:
            SCENARIOS[name]()
        except Exception as error:  # a crash in a scenario is a failed check, not a silent pass
            import traceback
            traceback.print_exc()
            check("scenario completed without an unexpected error", False, repr(error))
        print(f"== {name} finished in {time.time() - started:.0f}s", flush=True)
    RESULTS_FILE.parent.mkdir(exist_ok=True)
    existing = json.loads(RESULTS_FILE.read_text()) if RESULTS_FILE.exists() else []
    existing = [r for r in existing if r["scenario"] not in names] + RESULTS
    RESULTS_FILE.write_text(json.dumps(existing, indent=1))
    failed = [r for r in RESULTS if not r["passed"]]
    print(f"{len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
