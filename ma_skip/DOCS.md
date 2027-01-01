# MA Skip

**The token must come from Music Assistant, not from Home Assistant.** Both have a section called
"Long-lived access tokens", but only the Music Assistant one works here.

1. Open Music Assistant, then its **Settings** and your **Profile**, and create a long-lived access token.
2. On this add-on's **Configuration** tab, paste it into **token** and save.
3. Start the add-on. The **Log** tab should say `connected, watching all players`.

## Options

| Option | Meaning |
| --- | --- |
| `token` | Music Assistant long-lived access token (not a Home Assistant token) |
| `url` | Music Assistant address. Keep the default if Music Assistant is an add-on on this system |
| `words` | Every word that gets skipped. Delete any you want to hear, or add your own |

Restart the add-on after changing options.

A matching song is skipped every time the queue reaches it. Click it yourself and it plays.

Each built-in entry also covers its spelling variants: `lo-fi` covers `lofi`, and `remix` covers
`remixed`. To get a deleted word back, type it in again. After you have saved the list, words added
by later versions are not put into it for you; the changelog names them.
