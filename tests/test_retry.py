import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ma_skip"))
import skip  # noqa: E402

try:
    from aiohttp import web
except ImportError:
    sys.exit("retry test needs aiohttp: pip install -r requirements.txt")

skip.RETRY_AFTER = (0.05,) * 4


def queue(item_id):
    return {"queue_id": "q", "display_name": "Fake", "state": "playing",
            "current_item": {"queue_item_id": item_id, "name": "Song (remix)"}}


async def attempts(ignored):
    """How many "next" commands are sent to a player that ignores the first few."""
    sent = 0

    async def handler(request):
        nonlocal sent
        ws = web.WebSocketResponse()
        await ws.prepare(request)
        await ws.send_json({"server": "fake"})
        current = "a"
        async for message in ws:
            data = json.loads(message.data)
            if data["command"] == "auth":
                await ws.send_json({"message_id": "auth", "result": {}})
                await ws.send_json({"event": "queue_updated", "data": queue("a")})
            elif data["command"] == "player_queues/next":
                sent += 1
                if sent > ignored:
                    current = "b-clean"
            else:
                reply = queue(current) if current == "a" else {"state": "playing", "current_item": {}}
                await ws.send_json({"message_id": data["message_id"], "result": reply})
        return ws

    app = web.Application()
    app.router.add_get("/ws", handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = runner.addresses[0][1]
    skipper = skip.Skipper(skip.load_pattern())
    client = asyncio.create_task(skip.run(skipper, f"http://127.0.0.1:{port}/ws", "t"))
    await asyncio.sleep(0.6)
    client.cancel()
    await runner.cleanup()
    return sent


async def main():
    song = {"state": "playing", "current_item": {"queue_item_id": "a"}}
    assert skip.after_skip(song, "a") == "stuck"
    assert skip.after_skip({**song, "state": "idle"}, "a") == "waiting"
    assert skip.after_skip(song, "b") == "moved"
    assert await attempts(0) == 1  # worked first time: no repeat
    assert await attempts(2) == 3  # ignored twice: third try moves it
    assert await attempts(99) == len(skip.RETRY_AFTER)  # gives up
    print("retry tests passed")


asyncio.run(main())
