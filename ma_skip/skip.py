"""Skip unofficial versions (remix, lofi, mashup...) on every Music Assistant player."""

import asyncio
import json
import logging
import os
import re
import sys
import time
from collections import defaultdict, deque
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_URL = "http://127.0.0.1:8095"
MAX_SKIPS_PER_MINUTE = 10  # stops a runaway if a whole playlist matches
# Seconds to wait after each try before checking that the player moved. "next" does nothing,
# without an error, while the song is the last one queued (more get added a little later), and a
# player that is still loading can ignore it.
RETRY_AFTER = (6, 6, 10, 20, 30, 30)

log = logging.getLogger("ma-skip")


def read_lines(path):
    """Non-empty lines of a file, without # comments. A missing file has none."""
    if not path.is_file():
        return []
    lines = [l.strip() for l in path.read_text(encoding="utf-8-sig").splitlines()]
    return [l for l in lines if l and not l.startswith("#")]


def load_settings(env=None):
    """Merge Home Assistant add-on options, environment variables and the config folder."""
    env = os.environ if env is None else env
    options_file = Path(env.get("OPTIONS_FILE", "/data/options.json"))
    options = json.loads(options_file.read_text(encoding="utf-8")) if options_file.is_file() else {}
    config = Path(env.get("CONFIG_DIR", HERE.parent / "config"))
    token = (options.get("token") or env.get("MA_TOKEN") or "").strip()
    token_file = config / "token"
    if not token and token_file.is_file():
        token = token_file.read_text(encoding="utf-8").strip()
    words = read_lines(config / "my-words.txt") + env.get("EXTRA_WORDS", "").split(",")
    remove = read_lines(config / "remove-words.txt") + env.get("REMOVE_WORDS", "").split(",")
    url = options.get("url") or env.get("MA_URL") or DEFAULT_URL
    return {"url": url.rstrip("/") + "/ws", "token": token, "words": words, "remove": remove,
            "chosen": options.get("words")}


def load_pattern(words=(), remove=(), builtin=HERE / "words.txt", chosen=None):
    """Built-in patterns (words.txt), minus the removed ones, plus your own plain words.

    "chosen" is the add-on's editable list. It starts with every built-in word, so a built-in
    pattern stays on only while a word in the list matches it; other entries are your own.
    """
    patterns = read_lines(builtin)
    words = [w.strip() for w in words if w.strip()]
    if chosen is not None:
        chosen = [" ".join(w.split()) for w in chosen if w.strip()]
        is_builtin = lambda w: any(re.fullmatch(p, w, re.IGNORECASE) for p in patterns)
        words = [w for w in chosen if not is_builtin(w)] + words
        patterns = [p for p in patterns
                    if any(re.fullmatch(p, w, re.IGNORECASE) for w in chosen)]
    for gone in (" ".join(w.split()) for w in remove if w.strip()):
        # "lofi" removes the built-in pattern that would match it, and your own same word
        hits = [p for p in patterns if re.fullmatch(p, gone, re.IGNORECASE)]
        own = [w for w in words if w.casefold() == gone.casefold()]
        patterns = [p for p in patterns if p not in hits]
        words = [w for w in words if w not in own]
        if not hits and not own:
            log.warning("remove word '%s' is not in the list", gone)
    for word in words:
        if word.startswith("re:"):
            patterns.append(word[3:])
        else:
            patterns.append(r"\s+".join(map(re.escape, word.split())))
    if not patterns:
        log.warning("every word is removed, nothing will be skipped")
        return re.compile(r"(?!)")
    # not \b: it fails on words ending in a vowel sign, as in Hindi
    return re.compile(r"(?<!\w)(?:" + "|".join(patterns) + r")(?!\w)", re.IGNORECASE)


def match(pattern, item):
    """Return the matching word for a queue item, or None. Radio is never skipped."""
    media = item.get("media_item") or {}
    if (media.get("media_type") or item.get("media_type")) == "radio":
        return None
    album = media.get("album") or {}
    for text in (item.get("name"), media.get("name"), media.get("version"), album.get("name")):
        found = pattern.search(text or "")
        if found:
            return found.group(0)
    return None


class Skipper:
    """Skips a matching song every time the queue reaches it, unless you picked it yourself.

    Music Assistant reports a play request in progress while you click a song or press play.
    Normal playback, next and previous change the song without one.
    """

    def __init__(self, pattern):
        self.pattern = pattern
        self.current = {}  # queue_id -> item id
        self.busy = {}  # queue_id -> was a play request running at the last update
        self.settled = set()  # queue ids whose current song is already picked or skipped
        self.arrival = defaultdict(int)  # queue_id -> counts song changes
        self.times = defaultdict(deque)

    def should_skip(self, queue, now=None):
        item = queue.get("current_item")
        if not item:
            return None
        qid, iid = queue["queue_id"], item["queue_item_id"]
        busy = bool((queue.get("extra_attributes") or {}).get("play_action_in_progress"))
        was_busy, self.busy[qid] = self.busy.get(qid, False), busy
        if self.current.get(qid) != iid:
            self.current[qid] = iid
            self.arrival[qid] += 1
            if busy or was_busy:  # you picked it: let it play
                self.settled.add(qid)
                word = match(self.pattern, item)
                if word:
                    log.info("playing what you picked: %s", item.get("name"))
            else:
                self.settled.discard(qid)
        if qid in self.settled or queue.get("state") != "playing":
            return None
        word = match(self.pattern, item)
        if not word:
            return None
        now = time.monotonic() if now is None else now
        recent = self.times[qid]
        while recent and now - recent[0] > 60:
            recent.popleft()
        if len(recent) >= MAX_SKIPS_PER_MINUTE:
            return None
        recent.append(now)
        self.settled.add(qid)
        return word


def after_skip(queue, item_id):
    """What became of a skip: "moved", "stuck" (still playing it) or "waiting" (same song, not
    playing, so still loading or paused: look again later, but send nothing)."""
    item = (queue or {}).get("current_item") or {}
    if item.get("queue_item_id") != item_id:
        return "moved"
    return "stuck" if queue.get("state") == "playing" else "waiting"


async def run(skipper, url, token):
    import aiohttp

    async with aiohttp.ClientSession() as session:
        async with session.ws_connect(url, heartbeat=30, max_msg_size=0) as ws:
            await ws.receive_json()  # server info
            await ws.send_json({"command": "auth", "message_id": "auth", "args": {"token": token}})
            number = 0
            checks = {}  # message_id -> (queue_id, item_id, attempt, title)
            tasks = set()

            async def check_later(message_id, queue_id, delay):
                await asyncio.sleep(delay)
                if not ws.closed:
                    await ws.send_json({"command": "player_queues/get", "message_id": message_id,
                                        "args": {"queue_id": queue_id}})

            async def skip(queue_id, item_id, attempt, title, send=True):
                nonlocal number
                number += 1
                if send:
                    await ws.send_json({"command": "player_queues/next", "message_id": f"next{number}",
                                        "args": {"queue_id": queue_id}})
                checks[f"check{number}"] = (queue_id, item_id, attempt, title, skipper.arrival[queue_id])
                task = asyncio.create_task(check_later(f"check{number}", queue_id, RETRY_AFTER[attempt - 1]))
                tasks.add(task)
                task.add_done_callback(tasks.discard)

            try:
                async for message in ws:
                    if message.type != aiohttp.WSMsgType.TEXT:
                        break
                    data = json.loads(message.data)
                    if data.get("error_code") is not None:
                        if data.get("message_id") == "auth":
                            raise PermissionError(data.get("details") or "token rejected")
                        log.warning("server error: %s", data.get("details"))
                        continue
                    if data.get("message_id") == "auth":
                        log.info("connected, watching all players")
                        continue
                    if data.get("message_id") in checks:
                        queue_id, item_id, attempt, title, arrival = checks.pop(data["message_id"])
                        result = after_skip(data.get("result"), item_id)
                        if result != "moved" and arrival != skipper.arrival[queue_id]:
                            continue  # it has come round again since, handled there
                        if result == "moved":
                            now = (data.get("result") or {}).get("current_item") or {}
                            log.info("now on: %s", now.get("name"))
                            continue
                        if attempt >= len(RETRY_AFTER):
                            log.warning("player did not skip after %s tries: %s", attempt, title)
                            continue
                        if result == "stuck":
                            log.info("player did not move, skipping again: %s", title)
                        await skip(queue_id, item_id, attempt + 1, title, send=result == "stuck")
                        continue
                    if data.get("event") != "queue_updated":
                        continue
                    queue = data.get("data") or {}
                    word = skipper.should_skip(queue)
                    if not word:
                        continue
                    item = queue["current_item"]
                    log.info("skipping on %s: %s (matched '%s')", queue.get("display_name"),
                             item.get("name"), word)
                    await skip(queue["queue_id"], item["queue_item_id"], 1, item.get("name"))
            finally:
                for task in tasks:
                    task.cancel()


async def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    settings = load_settings()
    skipper = Skipper(load_pattern(settings["words"], settings["remove"],
                                   chosen=settings["chosen"]))
    removed = [w.strip() for w in settings["remove"] if w.strip()]
    if removed:
        log.info("words turned off: %s", ", ".join(removed))
    waiting = False
    while True:
        # read again each time, so a token saved later is picked up
        settings = load_settings()
        if not settings["token"]:
            if not waiting:
                log.info("no Music Assistant token yet, see the README")
                waiting = True
            await asyncio.sleep(10)
            continue
        waiting = False
        try:
            await run(skipper, settings["url"], settings["token"])
            log.info("connection closed, retrying")
        except PermissionError as err:
            log.error("Music Assistant refused the token (%s): create one in Music Assistant, "
                      "not in your Home Assistant profile", err)
            await asyncio.sleep(300)
        except Exception as err:  # server restarting or unreachable
            log.warning("%s: %s; retrying", type(err).__name__, err)
        await asyncio.sleep(10)


if __name__ == "__main__":
    asyncio.run(main())
