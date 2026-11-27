"""Torrents-CSV DHT aggregator, public JSON API."""

from __future__ import annotations

import urllib.parse

from .base import TorrentResult, http_get_json, human_size, magnet_from_hash


def _i(v) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def search(query: str, endpoint: str, timeout: int = 20) -> list[TorrentResult]:
    base = (endpoint or "https://torrents-csv.com/service/search").strip()
    if "{q}" in base:
        url = base.replace("{q}", urllib.parse.quote_plus(query))
    else:
        qs = urllib.parse.urlencode({"q": query, "order_by": "seeders"})
        url = base + ("&" if "?" in base else "?") + qs
    data = http_get_json(url, timeout)
    items = data.get("torrents") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return []
    out: list[TorrentResult] = []
    for t in items:
        if not isinstance(t, dict):
            continue
        ih = (t.get("infohash") or "").strip()
        if not ih:
            continue
        name = t.get("name") or ""
        size = _i(t.get("size_bytes"))
        out.append(TorrentResult(
            title=name,
            size_bytes=size,
            size_str=human_size(size),
            seeders=_i(t.get("seeders")),
            leechers=_i(t.get("leechers")),
            magnet=magnet_from_hash(ih, name),
            torrent_url="",
            info_url="",
            category="aggregated",
        ))
    return out
