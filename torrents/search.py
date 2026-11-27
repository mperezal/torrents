"""Parallel search across all enabled sources."""

from __future__ import annotations

import concurrent.futures
import importlib

from .adapters.base import TorrentResult
from .sources_md import Source


def _search_one(source: Source, query: str, timeout: int) -> tuple[str, list[TorrentResult] | str]:
    try:
        mod = importlib.import_module(f"torrents.adapters.{source.type}")
    except ImportError:
        return source.name, f"no adapter 'torrents/adapters/{source.type}.py'"
    try:
        results = mod.search(query, source.endpoint, timeout)
        for r in results:
            r.source = source.name
        return source.name, results
    except Exception as e:  # one dead source must not kill the search
        return source.name, f"{type(e).__name__}: {e}"


def run_search(sources: list[Source], query: str, timeout: int = 20,
               per_source_limit: int = 50,
               overall_timeout: float | None = None) -> tuple[list[TorrentResult], dict[str, str]]:
    """Returns (results, errors-by-source-name).

    `overall_timeout` caps the whole search (None = wait for every source).
    Sources still running when it expires are reported as errors and skipped,
    so one dead index cannot freeze a caller for minutes.
    """
    enabled = [s for s in sources if s.enabled]
    results: list[TorrentResult] = []
    errors: dict[str, str] = {}
    if not enabled:
        return results, errors
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=len(enabled))
    futures = {pool.submit(_search_one, s, query, timeout): s for s in enabled}
    try:
        done, pending = concurrent.futures.wait(futures, timeout=overall_timeout)
        for fut in done:
            name, outcome = fut.result()
            if isinstance(outcome, str):
                errors[name] = outcome
            else:
                results.extend(outcome[:per_source_limit])
        for fut in pending:
            errors[futures[fut].name] = "sin respuesta a tiempo"
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    return results, errors


def sort_results(results: list[TorrentResult], sort: str = "seeds") -> list[TorrentResult]:
    if sort == "size":
        return sorted(results, key=lambda r: r.size_bytes, reverse=True)
    if sort == "name":
        return sorted(results, key=lambda r: r.title.lower())
    return sorted(results, key=lambda r: (r.seeders, r.leechers), reverse=True)
