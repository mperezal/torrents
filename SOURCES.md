# Torrent sources — EDITABLE

This file is the source list for the search program. Edit it freely:
- Set `Enabled` to `yes` / `no` to turn a source on or off.
- Change `Endpoint` to switch mirrors (keep the `{q}` placeholder where present).
- To add a new source, add a row whose `Type` matches a plugin file in
  `torrents/adapters/<type>.py` (see `README.md` for how to write one).

The program reads this table on every run — no restart, no code changes.

| Enabled | Name      | Type   | Endpoint                                                   | Note                          |
|---------|-----------|--------|------------------------------------------------------------|-------------------------------|
| yes     | PirateBay | apibay | https://apibay.org/q.php?q={q}                             | General index (TPB mirror API)|
| yes     | Nyaa      | nyaa   | https://nyaa.si/?page=rss&q={q}&c=0_0&f=0                   | Anime / Asian media focused   |
| no      | YTS       | yts    | https://yts.lt/api/v2/list_movies.json                     | Movies only — sin mirror vivo (2026-11-22) |
| yes     | TorrentsCSV | csv  | https://torrents-csv.com/service/search                    | DHT aggregator, JSON API      |

## Manual sites (no scriptable API — use in the browser)

Taken from the [r/Piracy megathread](https://www.reddit.com/r/Piracy/s/cRHb94MsLt)
/ [FMHY torrenting guide](https://fmhy.net/torrenting). These need JavaScript,
logins, or block bots, so the program can't query them — kept here as a reference:

- [1337x](https://1337x.to/home/) (mirrors: x1337x.cc, 1337x.st) — Video / Audio
- [LimeTorrents](https://www.limetorrents.fun/) — Video / Audio / Books
- [RARBG Dump](https://rarbgdump.com/) — Video / Audio / Games / Books
- [RuTracker](https://rutracker.org/) — requires free sign-up, needs translator
- [rutor.info](https://rutor.info/) / [NNM-Club](https://nnmclub.to/) — Russian trackers
