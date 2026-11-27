"""The Pirate Bay index via the apibay.org JSON API."""

from __future__ import annotations

import html
import urllib.parse

from .base import TorrentResult, http_get_json, human_size


def search(query: str, endpoint: str, timeout: int = 20) -> list[TorrentResult]:
    url = endpoint.replace("{q}", urllib.parse.quote_plus(query))
    data = http_get_json(url, timeout)
    if not isinstance(data, list):
        return []
    out: list[TorrentResult] = []
    for e in data:
        if not isinstance(e, dict):
            continue
        ih = (e.get("info_hash") or "").strip()
        if not ih or set(ih) == {"0"}:
            continue
        title = html.unescape(str(e.get("name", "")))
        try:
            size = int(e.get("size", 0) or 0)
        except (TypeError, ValueError):
            size = 0
        from .base import magnet_from_hash
        out.append(TorrentResult(
            title=title,
            size_bytes=size,
            size_str=human_size(size),
            seeders=_i(e.get("seeders")),
            leechers=_i(e.get("leechers")),
            magnet=magnet_from_hash(ih, title),
            torrent_url="",
            info_url=f"https://thepiratebay.org/description.php?id={e.get('id', '')}",
        ))
    return out


def _i(v) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0
