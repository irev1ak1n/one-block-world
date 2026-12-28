"""Integration tests that run real Fabric servers (26.3, 1.21.1 or 1.20.1) with the packaged mod.

    python tools/integration.py <scenario> [<scenario> ...]
    python tools/integration.py all

OB_MC picks the Minecraft version (default 26.3). Build the jars first with gw.ps1 build dist.

Running servers means you accept the Minecraft EULA: set ACCEPT_MINECRAFT_EULA=true.
Results are written to test-results/integration-<version>.json.
"""
import hashlib
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import anvil
from harness import Bot, Server, ROOT, TARGET, VERSION, mod_jar, version_key, wait_until

JAR = mod_jar()
RESULTS_FILE = ROOT / "test-results" / f"integration-{VERSION}.json"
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

# every version gets its own folders and ports, so versions can be tested side by side
PORT_OFFSET = TARGET["index"] * 10


def start_server(name, mod=True, config=None, port=25599, clean=True, properties=None, seed="8675309"):
    server = Server(f"{name}-{VERSION}", JAR, port=port + PORT_OFFSET, mod=mod, properties=properties, seed=seed)
    server.setup(clean=clean, config=config)
    server.start()
    return server


# 1.20.1 has neither `tick` nor `execute if loaded`, and its item NBT says Count instead of count.
# Before 26.x, held items are in HandItems instead of equipment.
LEGACY_NBT = version_key(VERSION) < (1, 20, 5)
HAS_TICK = version_key(VERSION) >= (1, 20, 3)
HAND_ITEMS = version_key(VERSION) < (1, 21, 5)


def advance(server, ticks, timeout=600):
    """Runs the server for a number of ticks: fast with `tick sprint` where it exists, in real time otherwise."""
    if HAS_TICK:
        server.send(f"tick sprint {ticks}")
        server.wait_for(r"Sprint completed", timeout)
    else:
        time.sleep(ticks / 20)


def chunk_loaded(server, dim, x, z):
    if HAS_TICK:
        return "Test passed" in server.text(f"execute in {dim} if loaded {x} 0 {z}")
    # setblock refuses to touch an unloaded position, and 'keep' leaves air alone
    return "not loaded" not in server.text(f"execute in {dim} run setblock {x} 0 {z} minecraft:air keep")


def forceload(server, dim, x1, z1, x2, z2, timeout=900):
    """Loads the chunk rectangle (chunk coordinates, inclusive) and waits until every chunk is ready."""
    for tx in range(x1, x2 + 1, 16):
        for tz in range(z1, z2 + 1, 16):
            ex, ez = min(tx + 15, x2), min(tz + 15, z2)
            server.command(f"execute in {dim} run forceload add {tx * 16} {tz * 16} {ex * 16 + 15} {ez * 16 + 15}", 300)
    deadline = time.time() + timeout
    for cx in range(x1, x2 + 1):
        for cz in range(z1, z2 + 1):
            while not chunk_loaded(server, dim, cx * 16, cz * 16):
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


def entity_count(server, selector, dim=None):
    """Number of entities matching a selector, looked up in a dimension (default: the console's, the overworld)."""
    out = server.text(f"execute {'in ' + dim + ' ' if dim else ''}if entity {selector}")
    found = re.search(r"(?i)count: (\d+)", out)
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

            mod_starts = {k: normalized_starts(c) for k, c in modded[dim].items() if c.starts()}
            ref_starts = {k: normalized_starts(snapshots[dim][k]) for k in modded[dim]
                          if k in snapshots[dim] and snapshots[dim][k].starts()}
            names = sorted({n for s in mod_starts.values() for n in s})
            check(f"{dim.split(':')[1]}: structure starts and bounding boxes identical to vanilla",
                  mod_starts == ref_starts, f"{sum(len(s) for s in mod_starts.values())} starts: {names}")
        problems = log_problems(mod)
        check("no errors or exceptions in the server log", not problems, problems[:3])
        mod.stop()
    finally:
        mod.kill()


def normalized_starts(chunk):
    """Structure starts, except that a buried treasure's height is ignored: vanilla moves that piece down to the
    sea floor when it places it, and placing is exactly what this mod skips."""
    starts = chunk.starts()
    if "minecraft:buried_treasure" in starts:
        starts["minecraft:buried_treasure"] = [(b[0], 0, b[2], b[3], 0, b[5]) for b in starts["minecraft:buried_treasure"]]
    return starts


def player_pos(server, name):
    out = server.text(f"data get entity {name} Pos")
    found = re.search(r"\[(-?[\d.]+)d, (-?[\d.]+)d, (-?[\d.]+)d\]", out)
    return tuple(float(v) for v in found.groups()) if found else None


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
        advance(server, 3000, 300)
        time.sleep(1)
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


def total_items(bot):
    return sum(amount for _, _, amount in bot.state()["stacks"])


def names(bot):
    return sorted({name for _, name, _ in bot.state()["stacks"]})


FAST = '{"intervalSeconds": 2, "autoStart": false}'


def sc_distribution():
    """Commands, permissions, timing, independent players, join/leave, full inventories, dimensions, reload."""
    server = start_server("it-dist", config=FAST)
    try:
        wait_until(lambda: (server.world / "oneblock" / "state.json").exists(), 30, what="state file")
        out = server.text("oneblock status")
        check("status when stopped", "stopped" in out and "Item pool:" in out and "Interval: 2 s" in out, out)
        out = server.text("oneblock stop")
        check("stop when not running is refused", "not running" in out, out)
        out = server.text("oneblock overwrite diamond")
        check("overwrite with nobody online gives clear feedback", "No players are online" in out, out)
        out = server.text("oneblock start")
        check("start with nobody online works and says so", "No players were online" in out and "started" in out, out)
        out = server.text("oneblock start")
        check("second start is refused (no duplicate timers)", "already running" in out, out)
        out = server.text("oneblock stop")
        check("stop pauses", "paused" in out, out)

        alice = Bot("Alice", server)
        bob = Bot("Bob", server)
        time.sleep(2)
        check("no items while stopped", total_items(alice) == 0 and total_items(bob) == 0)
        commands = alice.state()["commands"]
        check("non-operator does not see /oneblock", "oneblock" not in commands, commands[:8])
        alice.call("chat", text="/oneblock start")
        time.sleep(2)
        check("non-operator cannot run /oneblock start", "stopped" in server.text("oneblock status"),
              alice.messages()[-2:])
        check("denied command gave Alice no items", total_items(alice) == 0)

        server.command("op Alice")
        time.sleep(1)
        alice.call("chat", text="/oneblock status")
        time.sleep(2)
        replies = alice.messages()
        check("operator can run /oneblock from a client", any("Distribution:" in m for m in replies), replies[-3:])

        for bad, expect in (("oneblock overwrite not_an_item", "Unknown item"), ("oneblock overwrite diamond Nobody", ""),
                            ("oneblock portalboost 0", ""), ("oneblock portalboost abc", ""), ("oneblock bogus", "")):
            out = server.text(bad)
            check(f"invalid input rejected: {bad}", "Unknown" in out or "Incorrect" in out or "must" in out or "No entity" in out
                  or "Expected" in out or "No player" in out, out)

        server.text("oneblock stop") if "running" in server.text("oneblock status") else None
        out = server.text("oneblock start")
        check("start teleports the online players", "Teleported 2" in out and "started" in out, out)
        t0 = time.time()
        wait_until(lambda: total_items(alice) >= 3 and total_items(bob) >= 3, 30, what="items")
        elapsed = time.time() - t0
        check("every player gets items on the interval (>=3 each within 30 s)", True, f"{elapsed:.1f}s")
        a_items, b_items = names(alice), names(bob)
        check("items are independent per player", a_items != b_items or total_items(alice) != total_items(bob),
              f"alice={a_items} bob={b_items}")
        out = server.text("oneblock status")
        check("status while running", "running" in out and "Next distribution: in" in out, out)

        # overwrite
        server.command("clear Alice")
        server.command("clear Bob")
        server.text("oneblock overwrite bedrock_does_not_exist")
        out = server.text("oneblock overwrite netherite_ingot Alice")
        check("overwrite accepted", "Alice will receive minecraft:netherite_ingot" in out, out)
        wait_until(lambda: alice.count("minecraft:netherite_ingot") == 1, 10, what="override")
        check("override delivered exactly once, to the target", alice.count("minecraft:netherite_ingot") == 1 and
              bob.count("minecraft:netherite_ingot") == 0)
        time.sleep(5)
        check("override is not repeated", alice.count("minecraft:netherite_ingot") == 1)

        # portal boost
        server.command("clear Alice")
        out = server.text("oneblock portalboost 3")
        check("portalboost accepted", "3" in out, out)
        wait_until(lambda: alice.count("minecraft:end_portal_frame") >= 3, 20, what="frames")
        time.sleep(5)
        check("portal boost gives exactly 3 frames", alice.count("minecraft:end_portal_frame") == 3 and
              bob.count("minecraft:end_portal_frame") == 3, (alice.count("minecraft:end_portal_frame"), bob.count("minecraft:end_portal_frame")))
        check("boost finished: status no longer lists it", "Portal boost" not in server.text("oneblock status"))

        # interval command
        cfg_file = server.dir / "config" / "oneblock.json"
        for bad in ("oneblock interval 0.1", "oneblock interval 100000", "oneblock interval abc"):
            out = server.text(bad)
            check(f"invalid interval rejected: {bad}", "Interval set" not in out and "Interval: 2 s" in server.text("oneblock status"), out)
        out = server.text("oneblock interval 1")
        check("interval command accepted", "Interval set to 1 s" in out, out)
        check("status shows the new interval", "Interval: 1 s" in server.text("oneblock status"))
        check("interval was saved to the config file", '"intervalSeconds": 1' in cfg_file.read_text(encoding="utf-8"),
              cfg_file.read_text(encoding="utf-8"))
        server.command("clear Alice")
        time.sleep(7)
        got = total_items(alice)
        check("items now arrive every second (>=5 in 7 s)", got >= 5, got)
        out = server.text("oneblock interval 2")
        check("interval can be set back", "Interval set to 2 s" in out and "Interval: 2 s" in server.text("oneblock status"), out)

        # leave / rejoin: no catch-up
        owned = total_items(bob)
        bob.quit()
        time.sleep(12)
        joined_at = time.time()
        bob = Bot("Bob", server)
        time.sleep(1)
        got = total_items(bob) - owned
        # a slow join (a loaded machine) lets normal 2 s cycles run meanwhile; a catch-up would be 6 items
        allowed = 1 + int((time.time() - joined_at) // 2)
        check("rejoin: no catch-up for the time spent offline (12 s = 6 cycles)", got <= allowed and got < 6,
              f"{got} new items on rejoin, {allowed} allowed for a {time.time() - joined_at:.1f} s join")
        carol = Bot("Carol", server)
        wait_until(lambda: total_items(carol) >= 2, 20, what="Carol items")
        check("player joining mid-run is included in later cycles", total_items(carol) >= 2, total_items(carol))
        carol.quit()

        # full inventory
        for slot in range(36):
            server.command(f"item replace entity Alice container.{slot} with cobblestone 64")
        time.sleep(1)
        stacks = len(alice.state()["stacks"])
        check("inventory filled with 36 stacks", stacks >= 36, stacks)
        server.command("gamemode spectator Bob")
        sp = state(server)["startPos"]
        server.command(f"fill {sp[0] - 3} {sp[1]} {sp[2] - 3} {sp[0] + 3} {sp[1]} {sp[2] + 3} stone keep")
        server.command("kill @e[type=item]")
        drops_before = entity_count(server, "@e[type=item]")
        time.sleep(9)
        drops_after = entity_count(server, "@e[type=item]")
        check("full inventory: items drop at the player's feet", drops_after >= 3, (drops_before, drops_after))
        check("full inventory: the inventory itself is unchanged", len(alice.state()["stacks"]) == stacks)
        server.command("gamemode survival Bob")

        # dimensions
        server.command("clear Alice")
        server.command("execute in minecraft:the_nether run setblock 0 99 0 stone")
        server.command("execute in minecraft:the_nether run tp Alice 0.5 100 0.5")
        time.sleep(2)
        check("player is in the nether", bot_dim(alice).endswith("the_nether"), bot_dim(alice))
        wait_until(lambda: total_items(alice) >= 2, 20, what="nether items")
        check("items are delivered in the nether", total_items(alice) >= 2, total_items(alice))

        # reload
        cfg = server.dir / "config" / "oneblock.json"
        cfg.write_text('{"intervalSeconds": 5}')
        out = server.text("oneblock reload")
        check("reload applies a changed interval", "reloaded" in out, out)
        check("status shows the new interval", "Interval: 5 s" in server.text("oneblock status"))
        cfg.write_text("{ this is not json")
        out = server.text("oneblock reload")
        check("reload with a broken file keeps the old settings", "not changed" in out and "Interval: 5 s" in server.text("oneblock status"), out)
        cfg.write_text('{"intervalSeconds": 5, "blacklist": ["minecraft:dirt"], "whitelist": ["minecraft:dirt", "minecraft:stone"]}')
        out = server.text("oneblock reload")
        out2 = server.text("oneblock status")
        check("reload with black/whitelist changes the pool", "Item pool: 1 items" in out2 or "Item pool: 1 item" in out2, out2)
        cfg.write_text(FAST)
        server.text("oneblock reload")

        # persistence
        server.text("oneblock portalboost 7")
        server.text("oneblock overwrite diamond_block Bob")
        alice.quit(); bob.quit()
        time.sleep(1)
        server.stop()
        saved = state(server)
        check("state saved: active, boost and overrides", saved["active"] and saved["portalBoostRemaining"] >= 1 and len(saved["overrides"]) == 1, saved)
        server.start()
        out = server.text("oneblock status")
        check("restart: distribution still running", "running" in out, out)
        check("restart: portal boost survived", "Portal boost" in out, out)
        problems = log_problems(server)
        check("no errors or exceptions in the server log", not problems, problems[:3])
        server.stop()
    finally:
        server.kill()


def build_portal(server, dim, x, y, z, axis="x"):
    """Obsidian frame 4 wide, 5 tall with its bottom-left corner at x,y,z. Returns the bottom inner block."""
    prefix = f"execute in {dim} run "
    server.command(prefix + f"fill {x} {y} {z} {x + 3} {y + 4} {z} obsidian")
    server.command(prefix + f"fill {x + 1} {y + 1} {z} {x + 2} {y + 3} {z} air")
    return (x + 1, y + 1, z)


def sc_nether():
    """Portal activation, arrival platform, empty surroundings, return trip, piglin barter, mob drops."""
    server = start_server("it-nether", properties={"allow-flight": "true"})
    try:
        wait_until(lambda: (server.world / "oneblock" / "state.json").exists(), 30, what="state file")
        bot = Bot("Alice", server)
        wait_until(lambda: bot.state()["chunksReceived"] > 20, 60, what="chunks")
        start = tuple(state(server)["startPos"])
        px, py, pz = start[0] - 2, start[1] + 1, start[2] + 3
        inner = build_portal(server, OVERWORLD, px, py, pz)
        server.command("give Alice flint_and_steel")
        time.sleep(1)
        bot.call("equip", item="flint_and_steel")
        bot.call("activate", pos=[inner[0], inner[1] - 1, inner[2]])
        wait_until(lambda: "Test passed" in server.text(f"execute if block {inner[0]} {inner[1]} {inner[2]} nether_portal"),
                   10, what="portal blocks")
        count = entity_count(server, "@e[type=player]")
        check("portal is lit by a real flint and steel use", True, f"nether_portal at {inner}")
        out = server.text(f"execute if block {inner[0] + 1} {inner[1] + 2} {inner[2]} nether_portal")
        check("whole 2x3 portal interior is filled", "Test passed" in out, out)

        server.command(f"tp Alice {inner[0] + 0.5} {inner[1]} {inner[2] + 0.5}")
        wait_until(lambda: bot_dim(bot).endswith("the_nether"), 30, what="nether travel")
        time.sleep(3)
        arrive = bot.state()["position"]
        note(f"arrived in the nether at {arrive}")
        check("portal travel works and the player stands in the nether", bot_dim(bot).endswith("the_nether"), bot_dim(bot))
        check("arrival: player is not falling into the void", arrive[1] > 40, arrive)
        time.sleep(3)
        again = bot.state()["position"]
        check("arrival: player stays put on the platform", abs(again[1] - arrive[1]) < 1.0, (arrive, again))

        cx, cz = int(arrive[0]) >> 4, int(arrive[2]) >> 4
        forceload(server, NETHER, cx - 3, cz - 3, cx + 3, cz + 3)
        save(server)
        chunks = read_dim(server, NETHER)
        near = {k: c for k, c in chunks.items() if abs(k[0] - cx) <= 2 and abs(k[1] - cz) <= 2}
        counts, positions = non_air(near)
        note(f"nether blocks around the arrival: {counts}")
        portal_blocks = counts.get("minecraft:nether_portal", 0)
        check("destination portal exists with portal blocks", portal_blocks >= 6, portal_blocks)
        check("destination frame is obsidian", counts.get("minecraft:obsidian", 0) >= 10, counts.get("minecraft:obsidian", 0))
        extra = {k: v for k, v in counts.items() if k not in ("minecraft:obsidian", "minecraft:nether_portal")}
        check("nothing else was generated around the arrival (minimal platform only)", not extra, extra)
        obs = positions.get("minecraft:obsidian", [])
        ys = sorted({p[1] for p in obs})
        note(f"obsidian y levels {ys}, count {len(obs)}")
        floor = [p for p in obs if p[1] == min(ys)]
        check("a safe platform of obsidian lies under the portal", len(floor) >= 6, len(floor))

        # leave the portal and return through it
        portals = positions["minecraft:nether_portal"]
        top = max(p[1] for p in portals)
        portal_columns = {(p[0], p[2]) for p in portals}
        spot = next(p for p in floor if (p[0], p[2]) not in portal_columns)
        server.command(f"execute in {NETHER} run tp Alice {spot[0] + 0.5} {spot[1] + 1} {spot[2] + 0.5}")
        time.sleep(2)
        px2, py2, pz2 = portals[0]
        server.command(f"execute in {NETHER} run tp Alice {px2 + 0.5} {py2} {pz2 + 0.5}")
        time.sleep(1)
        wait_until(lambda: bot_dim(bot).endswith("overworld"), 30, what="return trip")
        time.sleep(2)
        back = player_pos(server, "Alice")
        check("return trip: arrives back in the overworld at the original portal",
              abs(back[0] - (inner[0] + .5)) < 4 and abs(back[2] - (inner[2] + .5)) < 4, back)
        out = server.text(f"execute if block {inner[0]} {inner[1]} {inner[2]} nether_portal")
        check("return trip: the original portal is still there (no second portal built)", "Test passed" in out, out)

        # piglin barter and mob drops on the nether platform
        server.command(f"execute in {NETHER} run tp Alice {spot[0] + 0.5} {spot[1] + 1} {spot[2] + 0.5}")
        time.sleep(2)
        ax, ay, az = int(arrive[0]), int(arrive[1]), int(arrive[2])
        server.command(f"execute in {NETHER} run fill {ax - 6} {ay - 1} {az + 8} {ax + 6} {ay - 1} {az + 14} stone")
        server.command(f"execute in {NETHER} run summon piglin {ax} {ay} {az + 11} {{PersistenceRequired:1b,CanPickUpLoot:1b}}")
        server.command(f"execute in {NETHER} run summon item {ax} {ay + 1} {az + 12} {{Item:{{id:\"minecraft:gold_ingot\",{'Count:1b' if LEGACY_NBT else 'count:1'}}}}}")
        time.sleep(1)
        wait_until(lambda: entity_count(server, f"@e[type=piglin]", NETHER) == 1, 5, what="piglin")
        deadline = time.time() + 40
        bartered = False
        while time.time() < deadline:
            time.sleep(2)
            gold = entity_count(server, f"@e[type=item,nbt=!{{Item:{{id:\"minecraft:gold_ingot\"}}}}]", NETHER)
            held = server.text(f"execute in {NETHER} run data get entity @e[type=piglin,limit=1] {'HandItems' if HAND_ITEMS else 'equipment'}")
            in_hand = "id:" in held if HAND_ITEMS else "mainhand" in held
            if gold >= 1 or (in_hand and "gold_ingot" not in held):
                bartered = True
                break
        around = server.text(f"execute in {NETHER} run data get entity @e[type=item,limit=1]")
        brain = server.text(f"execute in {NETHER} run data get entity @e[type=piglin,limit=1]")
        check("piglin barters: the gold ingot was exchanged for another item", bartered,
              f"{held} | items: {around} | piglin: {brain[:900]}")

        server.command(f"execute in {NETHER} run kill @e[type=item]")
        for i in range(30):
            server.command(f"execute in {NETHER} run summon zombified_piglin {ax - 4 + i % 8} {ay} {az + 9 + i // 8} {{NoAI:1b}}")
        server.command(f"execute in {NETHER} run kill @e[type=zombified_piglin]")
        time.sleep(1)
        drops = entity_count(server, "@e[type=item]", NETHER)
        check("zombified piglins drop loot (rotten flesh, gold)", drops > 0, drops)
        problems = log_problems(server)
        check("no errors or exceptions in the server log", not problems, problems[:3])
        bot.quit()
        server.stop()
    finally:
        server.kill()


FORTRESS_MOBS = ["blaze", "wither_skeleton"]
NETHER_MOBS = ["blaze", "wither_skeleton", "zombified_piglin", "piglin", "ghast", "magma_cube", "enderman", "hoglin",
               "strider", "skeleton", "piglin_brute"]


def locate(server, dim, kind, what):
    out = server.text(f"execute in {dim} run locate {kind} {what}", 600)
    found = re.search(r"\[(-?\d+), (~|-?\d+), (-?\d+)\]", out)
    return (int(found.group(1)), None if found.group(2) == "~" else int(found.group(2)), int(found.group(3))) if found else None


def spawn_trial(server, bot, dim, platform, block, ticks=6000, area_types=NETHER_MOBS):
    """Fills the platform with a block, parks the player on a far away platform, runs time and counts mobs on it."""
    x1, y, z1, x2, z2 = platform
    px, pz = x2 + 40, z1
    forceload(server, dim, (x1 >> 4) - 1, (z1 >> 4) - 1, (px >> 4) + 1, (z2 >> 4) + 1)
    for biome in ("nether_wastes", "crimson_forest", "warped_forest", "soul_sand_valley", "basalt_deltas"):
        if "Test passed" in server.text(f"execute in {dim} if biome {(x1 + x2) // 2} {y + 1} {(z1 + z2) // 2} minecraft:{biome}"):
            note(f"biome at the {block} platform: {biome}")
    server.command(f"execute in {dim} run kill @e[type=!player]")
    server.command(f"execute in {dim} run fill {x1} {y} {z1} {x2} {y} {z2} {block}")
    server.command(f"execute in {dim} run fill {px - 3} {y} {pz - 3} {px + 3} {y} {pz + 3} obsidian")
    server.command("effect give Alice minecraft:resistance infinite 4 true")
    server.command("effect give Alice minecraft:fire_resistance infinite 0 true")
    server.command("effect give Alice minecraft:slow_falling infinite 0 true")
    tp_out = server.text(f"execute in {dim} run tp Alice {px + 0.5} {y + 1} {pz + 0.5}")
    if "Teleported" not in tp_out:
        note(f"teleport output: {tp_out}")
    time.sleep(3)
    area = f"x={x1},y={y + 1},z={z1},dx={x2 - x1},dy=6,dz={z2 - z1}"
    seen = {}
    for _ in range(max(1, ticks // 3000)):
        advance(server, 3000, 600)
        for name, n in entity_types_in(server, dim, area, area_types).items():
            seen[name] = max(seen.get(name, 0), n)
        everything = entity_count(server, f"@e[type=!player,type=!item,{area}]", dim)
        if everything:
            seen["(any entity)"] = max(seen.get("(any entity)", 0), everything)
    note(f"trial {block} at {platform}: player at {player_pos(server, 'Alice')}, entities in dimension {entity_count(server, '@e[type=!player]', dim)}")
    server.command(f"execute in {dim} run fill {x1} {y} {z1} {x2} {y} {z2} air")
    server.command(f"execute in {dim} run forceload remove all")
    return seen


def entity_types_in(server, dim, area, types):
    counts = {}
    for t in types:
        n = entity_count(server, f"@e[type={t},{area}]", dim)
        if n:
            counts[t] = n
    return counts


def sc_fortress():
    """Nether fortress structure starts without blocks: blazes and wither skeletons on player-built platforms."""
    server = start_server("it-fortress", properties={"allow-flight": "true"})
    try:
        wait_until(lambda: (server.world / "oneblock" / "state.json").exists(), 30, what="state file")
        bot = Bot("Alice", server)
        wait_until(lambda: bot.state()["chunksReceived"] > 20, 60, what="chunks")
        server.command("difficulty normal")
        server.command(f"execute in {NETHER} run setblock 0 100 0 obsidian")
        server.command(f"execute in {NETHER} run tp Alice 0.5 101 0.5")
        pos = locate(server, NETHER, "structure", "minecraft:fortress")
        check("/locate finds a Nether fortress in the void Nether", pos is not None, pos)
        if pos is None:
            return
        cx, cz = pos[0] >> 4, pos[2] >> 4
        forceload(server, NETHER, cx - 6, cz - 6, cx + 6, cz + 6)
        save(server)
        chunks = read_dim(server, NETHER)
        boxes = []
        for chunk in chunks.values():
            for name, pieces in chunk.starts().items():
                if name == "minecraft:fortress":
                    boxes.extend(pieces)
        boxes = sorted(set(boxes))
        note(f"fortress located at {pos}; {len(boxes)} pieces with bounding boxes in the saved chunks")
        check("fortress start with piece bounding boxes is stored in chunk data", len(boxes) > 5, len(boxes))
        counts, _ = non_air({k: c for k, c in chunks.items() if abs(k[0] - cx) <= 5 and abs(k[1] - cz) <= 5})
        check("no fortress blocks exist (no physical structure)", sum(counts.values()) <= 0 or set(counts) <= {"minecraft:obsidian"}, counts)

        big = max(boxes, key=lambda b: (b[3] - b[0] + 1) * (b[5] - b[2] + 1) if b[4] - b[1] >= 4 else 0)
        note(f"largest piece bounding box {big}")
        x1, y1, z1, x2, y2, z2 = big
        floor = y1 + 1
        platform = (x1, floor, z1, x2, z2)
        # control: same size platform in a Crimson forest (it has a rich ordinary spawn list), far from every piece
        w, d = x2 - x1, z2 - z1
        control = None
        crimson = locate(server, NETHER, "biome", "minecraft:crimson_forest")
        if crimson:
            ccx, ccz = crimson[0] >> 4, crimson[2] >> 4
            forceload(server, NETHER, ccx - 5, ccz - 5, ccx + 5, ccz + 5)
            cy = crimson[1] if crimson[1] is not None else floor
            for gx in range(crimson[0] - 70, crimson[0] + 70, 6):
                for gz in range(crimson[2] - 70, crimson[2] + 70, 6):
                    clear = all(gx + w < bx[0] - 8 or gx > bx[3] + 8 or gz + d < bx[2] - 8 or gz > bx[5] + 8 for bx in boxes)
                    spots = ((gx, gz), (gx + w, gz + d), (gx, gz + d), (gx + w, gz), (gx + w // 2, gz + d // 2))
                    if clear and all("Test passed" in server.text(f"execute in {NETHER} if biome {a_} {cy + 1} {b_} minecraft:crimson_forest")
                                     for a_, b_ in spots):
                        control = (gx, cy, gz, gx + w, gz + d)
                        break
                if control:
                    break
            server.command(f"execute in {NETHER} run forceload remove all")
        check("found a Crimson forest spot outside the fortress for the control", control is not None, control)
        if control is None:
            return

        cxm, czm = (x1 + x2) // 2, (z1 + z2) // 2
        for biome in ("nether_wastes", "crimson_forest", "warped_forest", "soul_sand_valley", "basalt_deltas"):
            if "Test passed" in server.text(f"execute in {NETHER} if biome {cxm} {floor + 1} {czm} minecraft:{biome}"):
                note(f"biome at the platform: {biome}")
        inside = spawn_trial(server, bot, NETHER, platform, "nether_bricks")
        note(f"nether bricks inside the fortress piece: {inside}")
        check("nether-brick platform inside a fortress piece: blazes or wither skeletons spawn",
              any(m in inside for m in FORTRESS_MOBS), inside)

        netherrack = spawn_trial(server, bot, NETHER, platform, "netherrack", ticks=12000)
        note(f"netherrack inside the same piece: {netherrack}")
        check("netherrack in the same piece also gives fortress mobs (the piece spawn override does not need nether bricks)", any(m in netherrack for m in FORTRESS_MOBS), netherrack)

        outside = spawn_trial(server, bot, NETHER, control, "nether_bricks")
        note(f"nether bricks far from any fortress: {outside}")
        check("control: nether bricks outside the fortress give no fortress mobs", not any(m in outside for m in FORTRESS_MOBS), outside)
        check("control: ordinary Crimson forest mobs do spawn on the same kind of platform", any(m in outside for m in ("zombified_piglin", "piglin", "hoglin")), outside)
        problems = log_problems(server)
        check("no errors or exceptions in the server log", not problems, problems[:3])
        bot.quit()
        server.stop()
    finally:
        server.kill()


ALLOWED = {
    "nether_wastes": {"ghast", "zombified_piglin", "magma_cube", "enderman", "piglin", "strider"},
    "crimson_forest": {"zombified_piglin", "hoglin", "piglin", "strider"},
    "warped_forest": {"enderman", "strider"},
    "soul_sand_valley": {"skeleton", "ghast", "enderman", "strider"},
    "basalt_deltas": {"ghast", "magma_cube", "strider"},
}


def sc_nether_biomes():
    """Each Nether biome keeps its own natural spawn list on a player-built platform."""
    server = start_server("it-biomes", properties={"allow-flight": "true"})
    try:
        wait_until(lambda: (server.world / "oneblock" / "state.json").exists(), 30, what="state file")
        bot = Bot("Alice", server)
        wait_until(lambda: bot.state()["chunksReceived"] > 20, 60, what="chunks")
        server.command("difficulty normal")
        server.command(f"execute in {NETHER} run setblock 0 100 0 obsidian")
        server.command(f"execute in {NETHER} run tp Alice 0.5 101 0.5")
        for biome, allowed in ALLOWED.items():
            where = locate(server, NETHER, "biome", f"minecraft:{biome}")
            if where is None:
                check(f"{biome}: located", False)
                continue
            cx, cz = where[0] >> 4, where[2] >> 4
            y = where[1] if where[1] is not None else 64
            forceload(server, NETHER, cx - 4, cz - 4, cx + 4, cz + 4)
            spot = None
            for gx in range(where[0] - 40, where[0] + 40, 6):
                for gz in range(where[2] - 40, where[2] + 40, 6):
                    pts = ((gx, gz), (gx + 18, gz + 18), (gx, gz + 18), (gx + 18, gz), (gx + 9, gz + 9))
                    if all("Test passed" in server.text(f"execute in {NETHER} if biome {a} {y + 1} {b} minecraft:{biome}") for a, b in pts):
                        spot = (gx, y, gz, gx + 18, gz + 18)
                        break
                if spot:
                    break
            server.command(f"execute in {NETHER} run forceload remove all")
            if spot is None:
                check(f"{biome}: found a big enough area", False, where)
                continue
            seen = spawn_trial(server, bot, NETHER, spot, "netherrack", ticks=9000, area_types=sorted(NETHER_MOBS))
            seen.pop("(any entity)", None)
            names = set(seen)
            note(f"{biome}: spawned {seen}")
            check(f"{biome}: only mobs from the vanilla list spawn", names <= allowed, f"{sorted(names)} vs {sorted(allowed)}")
            if biome not in ("warped_forest", "basalt_deltas"):
                check(f"{biome}: natural mobs do spawn", bool(names), seen)
        problems = log_problems(server)
        check("no errors or exceptions in the server log", not problems, problems[:3])
        bot.quit()
        server.stop()
    finally:
        server.kill()


def sc_end():
    """Collect frames and eyes through distribution, build the portal, fight set-up, dragon, kill, exit portal."""
    server = start_server("it-end", config='{"intervalSeconds": 1}', properties={"allow-flight": "true"})
    try:
        wait_until(lambda: (server.world / "oneblock" / "state.json").exists(), 30, what="state file")
        bot = Bot("Alice", server)
        wait_until(lambda: bot.state()["chunksReceived"] > 20, 60, what="chunks")
        server.command("difficulty normal")
        start = tuple(state(server)["startPos"])
        cx, cz = start[0] + 10, start[2]

        # frames and eyes come from the distribution commands only
        for _ in range(12):
            server.text("oneblock overwrite ender_eye Alice")
        server.text("oneblock portalboost 12")
        server.text("oneblock start")
        try:
            wait_until(lambda: bot.count("end_portal_frame") >= 12 and bot.count("ender_eye") >= 12, 60, what="12 frames and 12 eyes")
        except TimeoutError:
            note(f"inventory: {[x for x in bot.state()['stacks'] if x[1] in ('ender_eye', 'end_portal_frame')]}")
            raise
        server.text("oneblock stop")
        check("distribution delivered 12 End portal frames and 12 Eyes of Ender",
              bot.count("end_portal_frame") >= 12 and bot.count("ender_eye") >= 12,
              (bot.count("end_portal_frame"), bot.count("ender_eye")))

        # build the ring: frames face inward because the player looks outward from the centre
        server.command(f"fill {cx - 4} 64 {cz - 4} {cx + 4} 64 {cz + 4} stone")
        server.command(f"forceload add {cx - 8} {cz - 8} {cx + 8} {cz + 8}")
        server.command(f"tp Alice {cx + 0.5} 65 {cz + 0.5}")
        time.sleep(1)
        bot.call("equip", item="end_portal_frame")
        sides = [("north", 180, [(dx, -2) for dx in (-1, 0, 1)]), ("south", 0, [(dx, 2) for dx in (-1, 0, 1)]),
                 ("west", 90, [(-2, dz) for dz in (-1, 0, 1)]), ("east", -90, [(2, dz) for dz in (-1, 0, 1)])]
        frames = []
        for name, yaw, spots in sides:
            bot.call("look", yaw=yaw, pitch=30)
            time.sleep(0.3)
            for dx, dz in spots:
                bot.call("place", pos=[cx + dx, 64, cz + dz])
                frames.append((cx + dx, 65, cz + dz))
                time.sleep(0.3)
        time.sleep(1)
        placed = [f for f in frames if "Test passed" in server.text(f"execute if block {f[0]} {f[1]} {f[2]} end_portal_frame")]
        check("all 12 frames placed by the player", len(placed) == 12, len(placed))
        bot.call("equip", item="ender_eye")
        for f in frames:
            bot.call("activate", pos=list(f))
            time.sleep(0.3)
        time.sleep(1)
        filled = [f for f in frames if "Test passed" in server.text(f"execute if block {f[0]} {f[1]} {f[2]} end_portal_frame[eye=true]")]
        check("all 12 frames filled with Eyes of Ender", len(filled) == 12, len(filled))
        check("portal interior is active (9 end_portal blocks)",
              all("Test passed" in server.text(f"execute if block {cx + dx} 65 {cz + dz} end_portal") for dx in (-1, 0, 1) for dz in (-1, 0, 1)))

        # the player stands in the middle of the portal and falls into the End
        wait_until(lambda: bot_dim(bot).endswith("the_end"), 20, what="End travel")
        time.sleep(4)
        check("player entered the End through the portal", bot_dim(bot).endswith("the_end"), bot_dim(bot))
        pos = player_pos(server, "Alice")
        check("arrival: on the obsidian platform at the vanilla spawn point", pos is not None and abs(pos[0] - 100.5) < 1.5 and abs(pos[2] - 0.5) < 1.5, pos)
        check("arrival: not falling", pos is not None and pos[1] > 40, pos)

        forceload(server, END, -6, -6, 12, 6)
        save(server)
        chunks = read_dim(server, END)
        counts, positions = non_air(chunks)
        note(f"End blocks after arrival (chunks -6..12 x -6..6): {counts}")
        obs = positions.get("minecraft:obsidian", [])
        platform = [p for p in obs if 98 <= p[0] <= 102 and -2 <= p[2] <= 2]
        check("5x5 obsidian arrival platform, one block thick", len(platform) == 25 and len({p[1] for p in platform}) == 1, (len(platform), sorted({p[1] for p in platform})))
        note(f"platform y level {sorted({p[1] for p in platform})}")
        others = [p for p in obs if p not in platform]
        check("no other obsidian (no towers, no cages)", not others, others[:5])
        stones = positions.get("minecraft:end_stone", [])
        check("no End island: the only end stone is the fountain's own base", all(abs(p[0]) <= 4 and abs(p[2]) <= 4 for p in stones), len(stones))
        check("no crystals or cage blocks", entity_count(server, "@e[type=end_crystal]", END) == 0 and counts.get("minecraft:iron_bars", 0) == 0)
        bed = positions.get("minecraft:bedrock", [])
        note(f"bedrock at {sorted(bed)[:30]}")
        check("central exit portal fountain exists (bedrock)", len(bed) >= 10, len(bed))
        check("fountain is centred on x=0, z=0", all(abs(b[0]) <= 3 and abs(b[2]) <= 3 for b in bed), bed[:5])
        check("exactly one Ender Dragon", wait_until(lambda: entity_count(server, "@e[type=ender_dragon]", END) >= 1, 60, what="dragon") and
              entity_count(server, "@e[type=ender_dragon]", END) == 1, entity_count(server, "@e[type=ender_dragon]", END))

        # the fight itself
        def dragon_data(path):
            return server.text(f"execute in {END} run data get entity @e[type=ender_dragon,limit=1] {path}")

        def number(text):
            found = re.findall(r"(-?\d+(?:\.\d+)?)[dfLb]?\]?$", text.strip())
            return float(found[-1]) if found else None

        server.command(f"execute in {END} run effect give Alice minecraft:resistance 1000 3 true")
        phases, health_low = set(), 20.0
        hp_before = number(dragon_data("Health"))
        check("dragon has full health at the start", hp_before is not None and hp_before >= 199, hp_before)
        for _ in range(8):
            advance(server, 400, 300)
            phase = number(dragon_data("DragonPhase"))
            if phase is not None:
                phases.add(int(phase))
            hp = bot.state()["health"]
            health_low = min(health_low, hp)
            if hp <= 0:
                bot.call("respawn")
                break
        note(f"dragon phases seen: {sorted(phases)}; the player's lowest health: {health_low}")
        check("dragon moves through several phases", len(phases) >= 2, sorted(phases))
        if bot.state()["health"] <= 0 or not bot_dim(bot).endswith("the_end"):
            server.command(f"execute in {END} run tp Alice 100.5 49 0.5")
            time.sleep(2)
        out = server.text(f"execute in {END} run damage @e[type=ender_dragon,limit=1] 10 minecraft:player_attack by Alice")
        time.sleep(1)
        hp_after = number(dragon_data("Health"))
        check("dragon takes damage", hp_after is not None and hp_after < hp_before, (hp_before, hp_after, out))

        # freeze time, put a platform under the dragon so the XP orbs reach the player, then kill it
        if HAS_TICK:
            server.command("tick freeze")
        dpos = re.findall(r"-?\d+\.\d+", dragon_data("Pos"))
        dx, dy, dz = (float(v) for v in dpos[:3])
        plat = (int(dx) - 2, max(int(dy) - 4, 5), int(dz) - 2)
        server.command(f"execute in {END} run forceload add {plat[0]} {plat[2]} {plat[0] + 4} {plat[2] + 4}")
        time.sleep(1)
        server.command(f"execute in {END} run fill {plat[0]} {plat[1]} {plat[2]} {plat[0] + 4} {plat[1]} {plat[2] + 4} obsidian")
        server.command(f"execute in {END} run tp Alice {plat[0] + 2.5} {plat[1] + 1} {plat[2] + 2.5}")
        time.sleep(1)
        server.command(f"execute in {END} run effect give Alice minecraft:resistance 1000 4 true")
        if not HAS_TICK:
            # the dragon cannot be frozen here, so stand where it is at the moment it dies
            server.command(f"execute in {END} run effect give Alice minecraft:slow_falling 1000 0 true")
            server.command(f"execute in {END} as @e[type=ender_dragon,limit=1] at @s run tp Alice ~ ~3 ~")
        server.command(f"execute in {END} run data modify entity @e[type=ender_dragon,limit=1] Health set value 0f")
        if HAS_TICK:
            server.command("tick unfreeze")
            advance(server, 700, 300)
        else:
            # no tick freeze here. A dying dragon stays where it is and rises 0.1 blocks per tick while its XP
            # orbs appear, so keep the player right next to it for the length of the death animation.
            for _ in range(16):
                time.sleep(1)
                server.command(f"execute in {END} as Alice at @s run tp @s ~ ~2 ~")
        time.sleep(2)
        check("the dragon dies (death animation finishes and it is removed)", entity_count(server, "@e[type=ender_dragon]", END) == 0)
        xp_server = server.text("data get entity Alice XpLevel")
        check("player received experience from the dragon", number(xp_server) is not None and number(xp_server) > 0, xp_server)
        note(f"XP orbs still around: {entity_count(server, '@e[type=experience_orb]', END)}; server says: {xp_server}; bot level {bot.state()['xpLevel']}")
        save(server)
        counts, positions = non_air(read_dim(server, END))
        note(f"End blocks after the kill: { {k: v for k, v in counts.items() if k != 'minecraft:bedrock'} }")
        portal = positions.get("minecraft:end_portal", [])
        check("exit portal is active after the kill", len(portal) >= 9, len(portal))
        check("dragon egg appeared", counts.get("minecraft:dragon_egg", 0) == 1, counts.get("minecraft:dragon_egg", 0))

        # leave through the exit portal: credits (win game), then back in the Overworld
        if portal:
            px, py, pz = min(portal, key=lambda b: abs(b[0]) + abs(b[2]) + (b[1] < 60) * 100)
            server.command(f"execute in {END} run tp Alice {px + 0.5} {py} {pz + 0.5}")
            wait_until(lambda: bot.event_count("win_game") >= 1, 30, what="credits")
            check("the win-game (credits) screen is triggered by the exit portal", bot.event_count("win_game") >= 1)
            time.sleep(2)
            try:
                wait_until(lambda: bot_dim(bot).endswith("overworld"), 15, what="return to the Overworld")
            except TimeoutError:
                note("the client had to be told to leave the credits screen a second time")
                bot.call("respawn")
                wait_until(lambda: bot_dim(bot).endswith("overworld"), 30, what="return to the Overworld")
            check("after the credits the player is back in the Overworld", bot_dim(bot).endswith("overworld"), bot_dim(bot))
            after = player_pos(server, "Alice")
            check("returns to the world spawn area (vanilla respawn picks a solid column near the start)", after is not None and abs(after[0] - 24.5) < 15 and abs(after[2] - 88.5) < 15 and after[1] > 60, after)

        problems = log_problems(server)
        check("no errors or exceptions in the server log", not problems, problems[:3])
        bot.quit()
        server.stop()
    finally:
        server.kill()


SCENARIOS = {"generation": sc_generation, "overworld": sc_overworld, "distribution": sc_distribution, "nether": sc_nether, "fortress": sc_fortress, "nether_biomes": sc_nether_biomes, "end": sc_end}


def save_results(scenario):
    """Replaces the stored results of one scenario, so a crash later in a long run loses nothing."""
    RESULTS_FILE.parent.mkdir(exist_ok=True)
    existing = json.loads(RESULTS_FILE.read_text()) if RESULTS_FILE.exists() else []
    sha = hashlib.sha256(JAR.read_bytes()).hexdigest()
    fresh = [dict(r, jar=JAR.name, sha256=sha) for r in RESULTS if r["scenario"] == scenario]
    existing = [r for r in existing if r["scenario"] != scenario] + fresh
    RESULTS_FILE.write_text(json.dumps(existing, indent=1))


def main():
    if not JAR.exists():
        raise SystemExit(f"{JAR} is missing; run `.\\gw.ps1 build dist` first")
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
        save_results(name)
    failed = [r for r in RESULTS if not r["passed"]]
    print(f"{len(RESULTS) - len(failed)} passed, {len(failed)} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
