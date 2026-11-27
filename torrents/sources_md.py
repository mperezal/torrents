"""Parse the editable SOURCES.md table into Source entries."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Source:
    name: str
    type: str
    endpoint: str
    enabled: bool
    note: str = ""


TRUTHY = {"yes", "y", "true", "1", "on", "x", "enabled"}


def _split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _is_sep(line: str) -> bool:
    cells = _split_row(line)
    return bool(cells) and all(set(c) <= set("-: ") and "-" in c for c in cells)


def parse_sources_md(path: str) -> list[Source]:
    """Find the first markdown table whose header has Name + Type columns."""
    with open(path, encoding="utf-8") as f:
        lines = f.read().splitlines()

    # group consecutive pipe-lines into candidate tables
    tables: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        if line.strip().startswith("|"):
            current.append(line)
        else:
            if current:
                tables.append(current)
                current = []
    if current:
        tables.append(current)

    for table in tables:
        if len(table) < 2:
            continue
        header = [c.lower() for c in _split_row(table[0])]
        if "name" not in header or "type" not in header:
            continue
        rows = table[1:]
        if rows and _is_sep(rows[0]):
            rows = rows[1:]
        idx = {h: i for i, h in enumerate(header)}

        def col(row: list[str], *names: str) -> str:
            for n in names:
                if n in idx and idx[n] < len(row):
                    return row[idx[n]]
            return ""

        sources: list[Source] = []
        for line in rows:
            row = _split_row(line)
            name, stype = col(row, "name"), col(row, "type").lower()
            if not name or not stype:
                continue
            sources.append(Source(
                name=name,
                type=stype,
                endpoint=col(row, "endpoint", "url", "search"),
                enabled=col(row, "enabled", "on").lower() in TRUTHY,
                note=col(row, "note", "notes"),
            ))
        return sources
    raise ValueError(f"No source table (with Name/Type columns) found in {path}")
