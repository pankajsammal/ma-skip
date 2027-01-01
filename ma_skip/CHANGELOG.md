## 1.3.1

- Docker Compose: the token can be given as `MA_TOKEN`, for Portainer and `.env` files.

## 1.3.0

- Matching songs are skipped every time the queue reaches them, not only once.
- A song you click yourself plays.

## 1.2.3

- A player that is still loading no longer counts as skipped. The log shows the song it moved to.

## 1.2.2

- Keeps trying for about a minute and a half, for a song played on its own with nothing queued after it yet.

## 1.2.1

- Checks that a skip happened and tries again if the player ignored it.

## 1.2.0

- The add-on shows every word in one editable list: delete or add entries. It replaces
  `extra_words` and `remove_words`.

## 1.1.1

- Clearer settings labels: the token is a Music Assistant token, not a Home Assistant one.

## 1.1.0

- Turn off built-in words with `remove_words`, `REMOVE_WORDS` or `config/remove-words.txt`.

## 1.0.0

- First release: Home Assistant add-on, Docker Compose and plain Python.
