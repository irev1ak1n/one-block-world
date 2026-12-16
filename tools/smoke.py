"""Starts a server with the mod and a bot, prints what happens. Quick sanity check."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from harness import Server, Bot, ROOT

jar = ROOT / "mod" / "build" / "libs" / "oneblock-1.0.0.jar"
server = Server("smoke", jar).setup()
try:
    server.start()
    print("started")
    print("\n".join(l for l in server.lines if "OneBlock" in l or "ERROR" in l or "WARN" in l)[:3000])
    bot = Bot("Alice", server)
    time.sleep(3)
    print(bot.state())
    print(server.text("oneblock status"))
    bot.quit()
finally:
    server.stop() if server.alive() else None
