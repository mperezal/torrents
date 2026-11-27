"""YTS movie API (yts.* mirrors, JSON). Movies only."""

from __future__ import annotations

import urllib.parse

from .base import TorrentResult, http_get_json, human_size, magnet_from_hash


def search(query: str, endpoint: str, timeout: int = 20) -> list[TorrentResult]:
    base = endpoint.strip()
    if "{q}" in base:
        url = base.replace("{q}", urllib.parse.quote_plus(query))
    else:
        qs = urllib.parse.urlencode({
            "query_term": query, "limit": 50,
            "sort_by": "seeds", "order_by": "desc",
        })
        url = base + ("&" if "?" in base else "?") + qs
    data = http_get_json(url, timeout)
    movies = (data.get("data") or {}).get("movies") or []
    out: list[TorrentResult] = []
    for m in movies:
        if not isinstance(m, dict):
            continue
        name = f"{m.get('title_english') or m.get('title')} ({m.get('year')})"
        for t in m.get("torrents") or []:
            q = t.get("quality", "")
            title = f"{name} [{q}]"
            size = t.get("size_bytes") or 0
            try:
                size = int(size)
            except (TypeError, ValueError):
                size = 0
            ih = (t.get("hash") or "").strip()
            out.append(TorrentResult(
                title=title,
                size_bytes=size,
                size_str=t.get("size") or human_size(size),
                seeders=_i(t.get("seeds")),
                leechers=_i(t.get("peers")),
                magnet=magnet_from_hash(ih, title) if ih else "",
                torrent_url=t.get("url") or "",
                info_url=m.get("url") or "",
                category="movies",
            ))
    return out


def _i(v) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0
