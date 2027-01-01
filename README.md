# MA Skip

Skips remixes, lo-fi edits, mashups, "slowed + reverb" and other unofficial versions of songs in
[Music Assistant](https://www.music-assistant.io/), plus any words you choose.

## Why I built this

I hate it when these things start playing. I put on music to hear the song the way the artist made
it, and then the queue drifts into a remix, a lo-fi flip or some mashup I never asked for. It
happens most with YouTube Music and with "Don't stop the music", and I did not want to keep
reaching for the next button. So this presses it for me.

## What it does

- Watches every player and presses "next" when the track title, version tag or album matches.
- Skips a match every time the queue reaches it, including with next and previous.
- **Plays it if you click it yourself.** That includes a single song you start, and the first song
  when you press play on a list.
- Works with the dashboard closed, however you started the music, because it talks to the server.
- Never skips radio stations.
- Does not modify Music Assistant.

## Which setup do you have?

| Your setup | Follow |
| --- | --- |
| Home Assistant OS or Supervised, with Music Assistant as an add-on (app) | [A. Home Assistant add-on](#a-home-assistant-add-on) |
| Music Assistant in Docker (Linux, Raspberry Pi, NAS), or Home Assistant Container | [B. Docker Compose](#b-docker-compose) |
| You manage Docker with Portainer | [B. With Portainer](#with-portainer) |
| No Docker, or you want to run it from another computer | [C. Plain Python](#c-plain-python) |

Run one MA Skip per Music Assistant server. If you have two servers, set it up on each.

## First: create a Music Assistant token

Open **Music Assistant**, then **Settings** and your **Profile**, and create a **long-lived access
token**. Copy it right away.

> Home Assistant has its own "Long-lived access tokens" page. A token from there **will not work**.

## A. Home Assistant add-on

1. Go to **Settings → Apps** (or **Add-ons**) and open the store.
2. Open the three-dot menu, then **Repositories**, and add `https://github.com/pankajsammal/ma-skip`.
3. Install **MA Skip**. It is built on your machine, so the first install takes a few minutes.
4. On the **Configuration** tab, paste the token and save.
5. Start it. The **Log** tab should end with `connected, watching all players`.

Options are described in [ma_skip/DOCS.md](ma_skip/DOCS.md).

## B. Docker Compose

You need Docker with the Compose plugin, and `git`.

```sh
git clone https://github.com/pankajsammal/ma-skip.git
cd ma-skip
sh add-token.sh
```

`add-token.sh` asks for the token (the input stays hidden), saves it to `config/token` and starts
the container. Check it with:

```sh
docker compose logs -f
```

If Music Assistant runs on **another machine**, or you use Docker Desktop on Windows or macOS,
create a `.env` file next to `docker-compose.yml` before the step above:

```
MA_URL=http://192.168.x.x:8095
```

You can also put the token in that `.env` file instead of running `add-token.sh`, then start with
`docker compose up -d --build`:

```
MA_TOKEN=your-music-assistant-token
```

### With Portainer

1. **Stacks → Add stack**, name it `ma-skip`, and choose **Repository**.
2. **Repository URL:** `https://github.com/pankajsammal/ma-skip`. **Reference:** `refs/heads/main`.
   **Compose path:** `docker-compose.yml`.
3. Under **Environment variables**, add:

   | Name | Value |
   | --- | --- |
   | `MA_TOKEN` | your Music Assistant token |
   | `MA_URL` | only if Music Assistant is on another machine |
   | `EXTRA_WORDS` | optional, for example `mix,karaoke` |
   | `REMOVE_WORDS` | optional, for example `reverb` |

4. **Deploy the stack**, then check the container log for `connected, watching all players`.

To change a word or the token, edit the variables and update the stack. Anyone who can manage your
Docker or Portainer can read these variables. If that matters, use the `config/token` file instead.

If you already run MA Skip another way on that machine, stop it first: two copies would press
"next" twice.

## C. Plain Python

Needs Python 3.10 or newer. Download this repository, then in its folder create `config/token`
containing only your token.

Linux or macOS:

```sh
pip install -r requirements.txt
MA_URL=http://<music-assistant-address>:8095 python3 ma_skip/skip.py
```

Windows PowerShell:

```powershell
pip install -r requirements.txt
$env:MA_URL = "http://<music-assistant-address>:8095"
python ma_skip/skip.py
```

It skips only while it is running.

## Choose your words

The built-in list is in [ma_skip/words.txt](ma_skip/words.txt): remix, lo-fi, mashup, megamix,
DJ mix, slowed, reverb, sped up, nightcore and 8D.

| How you run it | Add your own | Turn a built-in word off |
| --- | --- | --- |
| Add-on | Add it to **Words to skip** | Delete it from **Words to skip** |
| Docker or Python | `config/my-words.txt`, or `EXTRA_WORDS=a,b` | `config/remove-words.txt`, or `REMOVE_WORDS=a,b` |

The two `*.example.txt` files in `config/` show the format. Restart MA Skip after a change.

- Words match whole words, in any language, ignoring case.
- Spelling variants count: `lofi` also covers `lo-fi`, and `remix` also covers `remixed`.
- A line starting with `re:` is a regular expression.
- Plain `mix` is **not** built in, because official releases use it ("Original Mix", "Radio Mix").
  Add it if you want "Dance Mix" and "Chill Mix" skipped too.

## Update

| How you run it | Do this |
| --- | --- |
| Add-on | Press **Update** when Home Assistant offers it |
| Docker Compose | `git pull`, then `docker compose up -d --build` |
| Python | `git pull`, then start it again |

## Troubleshooting

| You see | What to do |
| --- | --- |
| `no Music Assistant token yet` | Add the token, see your setup above |
| `Music Assistant refused the token` | Create a new one **inside Music Assistant** |
| `...; retrying` | Check `url` / `MA_URL`, and that Music Assistant is running |
| A match played anyway | Did you click it yourself? Is the word in the list? Check the log |

## Limits

- It judges by the text only. An unofficial upload with a clean title gets through.
- You may hear a few seconds before the skip, or around 10 seconds if the song is the only one in
  the queue and Music Assistant has not added the next ones yet.
- If nothing is ever queued after a match, it plays to the end.
- At most 10 skips a minute per queue, so a playlist full of matches cannot loop endlessly.
- YouTube Music or Spotify apps playing or casting directly are not covered, only Music Assistant.

## What has been tried

Running as a Home Assistant add-on (Home Assistant OS, amd64, Music Assistant 2.11.3) and with
Docker Compose (Raspberry Pi 4, arm64, Music Assistant 2.11.1), with browser and Squeezelite-style
players. Other combinations should work but have not been tried. Reports are welcome.

## Development

```sh
python tests/test_skip.py
pip install -r requirements.txt
python tests/test_retry.py
```

## License

[MIT](LICENSE)
