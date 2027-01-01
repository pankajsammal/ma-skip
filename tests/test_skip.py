import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ma_skip"))
from skip import DEFAULT_URL, HERE, Skipper, load_pattern, load_settings, match

p = load_pattern()


def item(name, version="", album="", iid="1", kind="track"):
    return {"queue_item_id": iid, "name": name,
            "media_item": {"name": name, "version": version, "media_type": kind,
                           "album": {"name": album}}}


for name in ["Tum Hi Ho (Remix)", "Kesariya - LoFi Flip", "Lo-Fi Mix", "Arijit Mashup 2025",
             "Perfect (Slowed + Reverb)", "Song (Sped Up)", "Love Mash Up", "Hits 8D Audio"]:
    assert match(p, item(name)), name
for name in ["Mixed Emotions", "Teri Jhuki Nazar", "Shayad (From \"Love Aaj Kal\")", "Remixology101"]:
    assert not match(p, item(name)), name
assert match(p, item("Shayad", version="Remix"))
assert match(p, item("Shayad", album="Bollywood Lofi"))
assert not match(p, item("Remix FM", kind="radio"))

def at(name, iid, busy=False, state="playing"):
    return {"queue_id": "q", "state": state, "extra_attributes": {"play_action_in_progress": busy},
            "current_item": item(name, iid=iid)}


s = Skipper(p)
# the queue reaches a remix: skip it, once while it stays current, and again next time round
assert s.should_skip(at("A Remix", "a"), now=0)
assert not s.should_skip(at("A Remix", "a"), now=1)
assert not s.should_skip(at("Clean", "b"), now=2)
assert s.should_skip(at("A Remix", "a"), now=3)  # previous, next or autoplay
# you click it: Music Assistant is busy with your request while the song changes
assert not s.should_skip(at("Clean", "b"), now=4)
assert not s.should_skip(at("Clean", "b", busy=True), now=5)
assert not s.should_skip(at("A Remix", "a", state="idle"), now=6)  # still loading
assert not s.should_skip(at("A Remix", "a"), now=7)  # plays
assert not s.should_skip(at("A Remix", "a", busy=True), now=8)  # seek
assert not s.should_skip(at("A Remix", "a"), now=9)
# once it has moved on, coming back without a click skips it again
assert not s.should_skip(at("Clean", "b"), now=10)
assert s.should_skip(at("A Remix", "a"), now=11)
# a next/previous pressed while paused is skipped when playback starts
assert not s.should_skip(at("B Remix", "c", state="paused"), now=12)
assert s.should_skip(at("B Remix", "c"), now=13)
s = Skipper(p)
hits = [bool(s.should_skip(at("Z Remix", f"n{i}"), now=3)) for i in range(20)]
assert sum(hits) == 10  # at most 10 a minute

# personal words: plain text, any language, punctuation allowed
mine = load_pattern(["karaoke", "cover version", "(live)", "जुगलबंदी", r"re:part \d+", " 8-bit "])
for name in ["Song Karaoke", "Song Cover  Version", "Song (Live)", "राग जुगलबंदी", "Story Part 2",
             "Song 8-Bit", "Song Remix"]:
    assert match(mine, item(name)), name
for name in ["Alive", "Karaokes Night", "Cover Me"]:
    assert not match(mine, item(name)), name

# removing built-in words, in any spelling the built-in pattern accepts
less = load_pattern(["karaoke"], ["Reverb", "lofi", "sped  up", "KARAOKE", "remix", "not-a-word", ""])
for name in ["Song Reverb", "Lo-Fi Beats", "Song Sped Up", "Song Karaoke", "Song Remixed"]:
    assert not match(less, item(name)), name
assert match(less, item("Love Mashup")) and match(less, item("Song Slowed"))
nothing = load_pattern([], ["remix", "lofi", "mashup", "megamix", "dj mix", "slowed", "reverb",
                            "sped up", "nightcore", "8d"])
assert not match(nothing, item("Song Remix Lofi Mashup 8D"))

# the add-on's editable list starts with exactly the built-in words
config = (HERE.parent / "ma_skip" / "config.yaml").read_text(encoding="utf-8")
listed = [l.split('"')[1] for l in config.splitlines() if l.startswith('    - "')]
full = load_pattern(chosen=listed)
assert full.pattern.count("|") == p.pattern.count("|"), "config.yaml and words.txt disagree"
for name in ["Song Remixed", "Lofi Beats", "Love Mash Up", "Megamix", "A DJ-Mix", "Slowed", "Reverb",
             "Sped Up", "Nightcore", "8D Audio"]:
    assert match(full, item(name)), name
edited = load_pattern(chosen=[w for w in listed if w != "remix"] + ["karaoke"])
assert not match(edited, item("Song Remix")) and match(edited, item("Song Karaoke"))
assert match(edited, item("Lo Fi Song"))
assert not match(load_pattern(chosen=[]), item("Song Remix"))

# settings: config folder, environment, Home Assistant options
with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)
    env = {"CONFIG_DIR": tmp, "OPTIONS_FILE": str(folder / "options.json")}
    empty = load_settings(env)
    assert empty["token"] == "" and empty["url"] == DEFAULT_URL + "/ws"
    assert load_settings({**env, "MA_TOKEN": "from-env"})["token"] == "from-env"
    (folder / "token").write_text("from-file\n")
    assert load_settings({**env, "MA_TOKEN": ""})["token"] == "from-file"
    assert load_settings({**env, "MA_TOKEN": "from-env"})["token"] == "from-env"
    (folder / "my-words.txt").write_text("# mine\nkaraoke\n")
    got = load_settings({**env, "EXTRA_WORDS": "instrumental", "MA_URL": "http://ma:8095/"})
    assert got["token"] == "from-file" and got["url"] == "http://ma:8095/ws"
    assert {"karaoke", "instrumental"} <= set(got["words"])
    (folder / "remove-words.txt").write_text("reverb\n")
    got = load_settings({**env, "REMOVE_WORDS": "lofi"})
    assert {"reverb", "lofi"} <= set(got["remove"])
    (folder / "options.json").write_text(json.dumps(
        {"token": "from-addon", "url": "http://addon:8095", "words": ["unplugged"]}))
    got = load_settings(env)
    assert got["token"] == "from-addon" and got["url"] == "http://addon:8095/ws"
    assert got["chosen"] == ["unplugged"]
print("all tests passed")
