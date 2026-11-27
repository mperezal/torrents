"""CLI: search, magnet, get (.torrent), save (.magnet file), send (to a client)."""

from __future__ import annotations

import argparse
import os
import re
import sys

from . import store
from .adapters.base import TorrentResult
from .download import download_torrent, send_qb, send_transmission
from .search import run_search, sort_results
from .sources_md import parse_sources_md
from .web import serve

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES_DEFAULT = os.path.join(PROJECT_ROOT, "SOURCES.md")
MAGNET_DIR_DEFAULT = os.path.join(PROJECT_ROOT, "para-miguel")


def _print_table(results: list[TorrentResult]) -> None:
    print(f"{'#':>3}  {'SEED':>5}  {'SIZE':>10}  {'SRC':<9}  TITLE")
    print("-" * 100)
    for i, r in enumerate(results, 1):
        title = r.title if len(r.title) <= 72 else r.title[:69] + "..."
        print(f"{i:>3}  {r.seeders:>5}  {r.size_str:>10}  {r.source:<9}  {title}")


def _pick(idx: int) -> TorrentResult:
    query, results = store.load()
    if not results:
        sys.exit("No saved results — run `search` first.")
    if not 1 <= idx <= len(results):
        sys.exit(f"Number out of range (1–{len(results)}). Last query: {query!r}")
    return results[idx - 1]


def cmd_sources(args) -> None:
    sources = parse_sources_md(args.sources)
    print(f"{'ON?':<4} {'NAME':<12} {'TYPE':<8} ENDPOINT")
    for s in sources:
        print(f"{'yes' if s.enabled else 'no':<4} {s.name:<12} {s.type:<8} {s.endpoint}")


def cmd_search(args) -> None:
    sources = parse_sources_md(args.sources)
    if args.source:
        sources = [s for s in sources if s.name.lower() == args.source.lower()]
        if not sources:
            sys.exit(f"Unknown source {args.source!r}. See `sources` command.")
    results, errors = run_search(sources, args.query, timeout=args.timeout)
    if args.min_seeds:
        results = [r for r in results if r.seeders >= args.min_seeds]
    results = sort_results(results, args.sort)[:args.limit]
    if not results:
        print("No results.")
    else:
        store.save(results, args.query)
        _print_table(results)
    for name, err in errors.items():
        print(f"[warn] {name}: {err}", file=sys.stderr)


def cmd_magnet(args) -> None:
    r = _pick(args.n)
    print(r.magnet or "(no magnet for this result)")


def cmd_get(args) -> None:
    r = _pick(args.n)
    try:
        path = download_torrent(r, args.out)
        print(f"Saved: {path}")
        print(f"Info page: {r.info_url}" if r.info_url else "")
    except ValueError as e:
        print(f"{e}\nMagnet:\n{r.magnet}")


def magnet_filename(title: str) -> str:
    name = re.sub(r"\s+", ".", (title or "").strip())
    name = re.sub(r"[^\w.\-()\[\]]+", "", name)
    name = name.strip("._-")[:100] or "torrent"
    return name + ".magnet"


def cmd_save(args) -> None:
    query, results = store.load()
    if not results:
        sys.exit("No saved results — run `search` first.")
    outdir = args.out or MAGNET_DIR_DEFAULT
    os.makedirs(outdir, exist_ok=True)
    for n in args.ns:
        if not 1 <= n <= len(results):
            print(f"skip {n}: out of range (1–{len(results)})")
            continue
        r = results[n - 1]
        if not r.magnet:
            print(f"skip {n}: no magnet for this result")
            continue
        path = os.path.join(outdir, magnet_filename(r.title))
        k = 2
        base, ext = os.path.splitext(path)
        while os.path.exists(path):
            path = f"{base}-{k}{ext}"
            k += 1
        with open(path, "w", encoding="utf-8") as f:
            f.write(r.magnet + "\n")
        print(f"Saved: {path}")


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def cmd_send(args) -> None:
    r = _pick(args.n)
    if not r.magnet:
        sys.exit("This result has no magnet link.")
    if args.to == "qb":
        url = args.url or _env("QB_URL", "http://localhost:8080")
        send_qb([r.magnet], url,
                user=args.user or _env("QB_USER"), password=args.password or _env("QB_PASS"),
                savepath=args.dir or _env("QB_SAVEPATH"))
    else:
        url = args.url or _env("TR_URL", "http://localhost:9091/transmission/rpc")
        send_transmission([r.magnet], url,
                          user=args.user or _env("TR_USER"), password=args.password or _env("TR_PASS"),
                          download_dir=args.dir or _env("TR_DIR"))
    print(f"Sent to {args.to}: {r.title}")


def cmd_serve(args) -> None:
    serve(host=args.host, port=args.port, sources_path=args.sources,
          open_browser=args.open)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="torrents", description="Search torrents across sources from SOURCES.md")
    p.add_argument("--sources", default=SOURCES_DEFAULT, help="path to SOURCES.md")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("search", help="search all enabled sources")
    s.add_argument("query")
    s.add_argument("--limit", type=int, default=30)
    s.add_argument("--min-seeds", type=int, default=0)
    s.add_argument("--sort", choices=["seeds", "size", "name"], default="seeds")
    s.add_argument("--source", default="", help="search only this source name")
    s.add_argument("--timeout", type=int, default=20)
    s.set_defaults(func=cmd_search)

    s = sub.add_parser("sources", help="list sources parsed from SOURCES.md")
    s.set_defaults(func=cmd_sources)

    s = sub.add_parser("magnet", help="print magnet link of result N from last search")
    s.add_argument("n", type=int)
    s.set_defaults(func=cmd_magnet)

    s = sub.add_parser("get", help="download the .torrent file of result N")
    s.add_argument("n", type=int)
    s.add_argument("-o", "--out", default=".")
    s.set_defaults(func=cmd_get)

    s = sub.add_parser("save", help="save result magnets as one .magnet file each")
    s.add_argument("ns", nargs="+", type=int, help="result numbers from last search")
    s.add_argument("-o", "--out", default="", help="destination folder (default: para-miguel/)")
    s.set_defaults(func=cmd_save)

    s = sub.add_parser("serve", help="open the web UI (search + magnet/.torrent buttons)")
    s.add_argument("--host", default="127.0.0.1", help="bind address (use 0.0.0.0 for the LAN)")
    s.add_argument("--port", type=int, default=8765)
    s.add_argument("--open", action="store_true", help="open the browser on start")
    s.set_defaults(func=cmd_serve)

    s = sub.add_parser("send", help="send result N magnet to qBittorrent or Transmission")
    s.add_argument("n", type=int)
    s.add_argument("--to", choices=["qb", "tr"], required=True)
    s.add_argument("--url", default="")
    s.add_argument("--user", default="")
    s.add_argument("--password", default="")
    s.add_argument("--dir", default="", help="remote save path / download dir")
    s.set_defaults(func=cmd_send)

    return p


def main(argv=None) -> None:
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
