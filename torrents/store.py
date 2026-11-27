"""Remember the last search so magnet/get/send can use result numbers."""

from __future__ import annotations

import json
import os

from .adapters.base import TorrentResult


def cache_path() -> str:
    base = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.path.expanduser("~"), ".cache")
    d = os.path.join(base, "torrents")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "last.json")


def save(results: list[TorrentResult], query: str) -> str:
    path = cache_path()
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"query": query, "results": [r.to_dict() for r in results]}, f)
    return path


def load() -> tuple[str, list[TorrentResult]]:
    path = cache_path()
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return data.get("query", ""), [TorrentResult.from_dict(d) for d in data.get("results", [])]
