"""Shared model, HTTP helpers and magnet builder (stdlib only)."""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass

USER_AGENT = "torrents-cli/1.0 (+https://github.com/local/torrents)"

PUBLIC_TRACKERS = [
    "udp://tracker.opentrackr.org:1337/announce",
    "udp://open.tracker.cl:1337/announce",
    "udp://exodus.desync.com:6969/announce",
    "udp://tracker.torrent.eu.org:451/announce",
    "udp://open.demonii.com:1337/announce",
]


@dataclass
class TorrentResult:
    source: str = ""
    title: str = ""
    size_bytes: int = 0
    size_str: str = ""
    seeders: int = 0
    leechers: int = 0
    magnet: str = ""
    torrent_url: str = ""   # direct .torrent download, "" if not offered
    info_url: str = ""      # details page
    category: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "TorrentResult":
        return cls(**{f: d.get(f, "") if not isinstance(getattr(cls, f, 0), int) else _to_int(d.get(f)) for f in
                      ("source", "title", "size_bytes", "size_str", "seeders", "leechers",
                       "magnet", "torrent_url", "info_url", "category")})


def _to_int(v) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def magnet_from_hash(info_hash: str, name: str = "") -> str:
    """Build a magnet link from a 40-char hex info hash."""
    h = (info_hash or "").strip().lower()
    parts = [f"magnet:?xt=urn:btih:{h}"]
    if name:
        parts.append("dn=" + urllib.parse.quote(name))
    for t in PUBLIC_TRACKERS:
        parts.append("tr=" + urllib.parse.quote(t, safe=""))
    return "&".join(parts)


def http_get(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def http_get_json(url: str, timeout: int = 20):
    return json.loads(http_get(url, timeout).decode("utf-8", "replace"))


def human_size(n: int) -> str:
    f = float(n or 0)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if f < 1024 or unit == "TiB":
            return f"{f:.1f} {unit}" if unit != "B" else f"{int(f)} B"
        f /= 1024
    return f"{f:.1f} TiB"
