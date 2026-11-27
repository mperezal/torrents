"""Nyaa.si via its public RSS feed (anime / Asian media)."""

from __future__ import annotations

import re
import urllib.parse
import xml.etree.ElementTree as ET

from .base import TorrentResult, http_get, human_size, magnet_from_hash

NS = {"nyaa": "https://nyaa.si/xmlns/nyaa"}

_SIZE_RE = re.compile(r"([\d.]+)\s*([KMGT]?i?B)", re.IGNORECASE)
_MULT = {"B": 1, "KB": 1000, "MB": 1000**2, "GB": 1000**3, "TB": 1000**4,
         "KIB": 1024, "MIB": 1024**2, "GIB": 1024**3, "TIB": 1024**4}


def _parse_size(s: str) -> tuple[int, str]:
    m = _SIZE_RE.search(s or "")
    if not m:
        return 0, s or ""
    num = float(m.group(1))
    unit = m.group(2).upper()
    return int(num * _MULT.get(unit, 1)), s


def _text(el, path: str) -> str:
    child = el.find(path, NS)
    return (child.text or "").strip() if child is not None and child.text else ""


def _int(text: str) -> int:
    try:
        return int(text)
    except (TypeError, ValueError):
        return 0


def search(query: str, endpoint: str, timeout: int = 20) -> list[TorrentResult]:
    url = endpoint.replace("{q}", urllib.parse.quote_plus(query))
    xml_bytes = http_get(url, timeout)
    root = ET.fromstring(xml_bytes)
    out: list[TorrentResult] = []
    for item in root.iter("item"):
        title_el = item.find("title")
        link_el = item.find("link")
        guid_el = item.find("guid")
        title = (title_el.text or "").strip() if title_el is not None else ""
        if not title:
            continue
        ih = _text(item, "nyaa:infoHash")
        size_bytes, size_str = _parse_size(_text(item, "nyaa:size"))
        if not size_bytes:
            size_str = human_size(0)
        out.append(TorrentResult(
            title=title,
            size_bytes=size_bytes,
            size_str=size_str or human_size(size_bytes),
            seeders=_int(_text(item, "nyaa:seeders")),
            leechers=_int(_text(item, "nyaa:leechers")),
            magnet=magnet_from_hash(ih, title) if ih else "",
            torrent_url=(link_el.text or "").strip() if link_el is not None and link_el.text else "",
            info_url=(guid_el.text or "").strip() if guid_el is not None and guid_el.text else "",
            category=_text(item, "nyaa:category"),
        ))
    return out
