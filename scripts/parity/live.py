#!/usr/bin/env python3
"""Puts the demo dashboard in the states a screenshot needs (failed, waiting for
approval, running, finishing while the app is open) and holds them.
Run with the demo Hermes' Python. Usage: live.py SCRIPT.json BASE_URL USER PASSWORD"""
import asyncio, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app-store"))
from seed_demo import Gateway


async def main(path, base, user, password):
    async with Gateway(base, user, password) as gw:
        for chat in json.loads(Path(path).read_text())["parity_live"]:
            sid = (await gw.rpc("session.create", {"cols": 96, "source": "desktop"}))["session_id"]
            await gw.run_turns(sid, chat["turns"][:-1])
            await gw.run_turns(sid, chat["turns"][-1:], wait=False)
            print("live:", chat["title"], flush=True)
        await asyncio.sleep(3600)


asyncio.run(main(*sys.argv[1:5]))
