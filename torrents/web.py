"""Local web UI: search in the browser and grab magnet links or .torrent files.

It is a thin HTTP layer over the same pieces the CLI uses (SOURCES.md,
`search.run_search`, `store`), so the UI and `torrents search` always agree.
Standard library only — no Flask, no build step.
"""

from __future__ import annotations

import ipaddress
import json
import os
import re
import time
import urllib.parse
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import store
from .adapters.base import USER_AGENT
from .search import run_search, sort_results
from .sources_md import parse_sources_md

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(HERE)
INDEX_PATH = os.path.join(HERE, "web_index.html")
SOURCES_DEFAULT = os.path.join(PROJECT_ROOT, "SOURCES.md")

MAX_TORRENT_BYTES = 16 * 1024 * 1024
SORTS = {"seeds", "size", "name"}
SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


# --- helpers ----------------------------------------------------------------

Outcome = tuple[int, bytes, str, dict]


def _json(status: int, payload: dict) -> Outcome:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return status, body, "application/json; charset=utf-8", {"Cache-Control": "no-store"}


def _error(status: int, message: str) -> Outcome:
    return _json(status, {"error": message})


def public_url(url: str) -> bool:
    """Only http(s) to a public host — the proxy must not become an SSRF door."""
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return False
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return False
    host = parts.hostname.lower()
    if host in ("localhost", "localhost.localdomain") or host.endswith(".local"):
        return False
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return True  # a name: let it resolve at fetch time
    return not (ip.is_private or ip.is_loopback or ip.is_link_local
                or ip.is_reserved or ip.is_multicast or ip.is_unspecified)


def safe_filename(name: str, fallback: str = "torrent") -> str:
    name = SAFE_NAME.sub("_", (name or "").strip()).strip("._-")
    return (name[:120] or fallback)


# --- routes -----------------------------------------------------------------

def api_sources(sources_path: str, query: dict) -> Outcome:
    sources = parse_sources_md(sources_path)
    return _json(200, {"sources": [
        {"name": s.name, "type": s.type, "endpoint": s.endpoint,
         "enabled": s.enabled, "note": s.note}
        for s in sources
    ]})


def api_search(sources_path: str, query: dict) -> Outcome:
    text = (query.get("q") or "").strip()
    if not text:
        return _error(400, "falta el parámetro q")

    only = (query.get("source") or "").strip().lower()
    sort = (query.get("sort") or "seeds").lower()
    if sort not in SORTS:
        sort = "seeds"
    try:
        min_seeds = max(0, int(query.get("min_seeds") or 0))
    except ValueError:
        min_seeds = 0
    try:
        limit = min(500, max(1, int(query.get("limit") or 100)))
    except ValueError:
        limit = 100
    try:
        timeout = min(120, max(3, int(query.get("timeout") or 20)))
    except ValueError:
        timeout = 20

    sources = parse_sources_md(sources_path)
    if only:
        sources = [s for s in sources if s.name.lower() == only]
        if not sources:
            return _error(404, f"fuente desconocida: {only}")
    if not any(s.enabled for s in sources):
        return _json(200, {"query": text, "results": [], "errors": {},
                           "elapsed": 0.0,
                           "notice": "no hay fuentes activas en SOURCES.md"})

    started = time.monotonic()
    results, errors = run_search(sources, text, timeout=timeout,
                                 overall_timeout=timeout + 5)
    if min_seeds:
        results = [r for r in results if r.seeders >= min_seeds]
    results = sort_results(results, sort)[:limit]
    elapsed = round(time.monotonic() - started, 2)

    if results:
        try:
            store.save(results, text)  # so `torrents magnet N` keeps working
        except OSError:
            pass

    return _json(200, {
        "query": text,
        "elapsed": elapsed,
        "results": [r.to_dict() for r in results],
        "errors": errors,
    })


def api_torrent(sources_path: str, query: dict) -> Outcome:
    url = (query.get("url") or "").strip()
    if not url:
        return _error(400, "falta el parámetro url")
    if not public_url(url):
        return _error(400, "url no permitida (solo http/https público)")

    name = safe_filename(query.get("name") or "")
    if not name.lower().endswith(".torrent"):
        name += ".torrent"

    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=40) as resp:
            data = resp.read(MAX_TORRENT_BYTES + 1)
    except Exception as e:  # network, 404, TLS…
        return _error(502, f"no se pudo descargar el .torrent: {e}")
    if len(data) > MAX_TORRENT_BYTES:
        return _error(502, "el .torrent es demasiado grande")
    if not data:
        return _error(502, "el servidor devolvió un archivo vacío")

    ctype = "application/x-bittorrent"
    headers = {"Content-Disposition": f'attachment; filename="{name}"',
               "Cache-Control": "no-store"}
    return 200, data, ctype, headers


def api_health(sources_path: str, query: dict) -> Outcome:
    return _json(200, {"ok": True})


ROUTES = {
    "/api/search": api_search,
    "/api/sources": api_sources,
    "/api/torrent": api_torrent,
    "/api/health": api_health,
}


# --- HTTP plumbing ----------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    server_version = "torrents-web/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args) -> None:  # noqa: A003 - stdlib hook
        print(f"[web] {self.address_string()} {fmt % args}", flush=True)

    def _send(self, status: int, body: bytes, ctype: str, headers: dict | None = None) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command == "HEAD":
            return
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass  # the browser cancelled the search: nothing to report

    def _call(self, fn, query: dict) -> None:
        try:
            status, body, ctype, headers = fn(self.server.sources_path, query)  # type: ignore[attr-defined]
        except Exception as e:  # never drop the connection without an answer
            status, body, ctype, headers = _error(500, f"{type(e).__name__}: {e}")
        self._send(status, body, ctype, headers)

    def do_GET(self) -> None:  # noqa: N802 - stdlib hook
        parts = urllib.parse.urlsplit(self.path)
        path = parts.path.rstrip("/") or "/"
        query = {k: v[-1] for k, v in urllib.parse.parse_qs(parts.query).items()}
        route = ROUTES.get(path)
        if route:
            self._call(route, query)
            return
        if path in ("/", "/index.html"):
            self._send_index()
            return
        if path == "/favicon.ico":
            self._send(204, b"", "image/x-icon")
            return
        self._send(404, b"no encontrado", "text/plain; charset=utf-8")

    do_HEAD = do_GET

    def _send_index(self) -> None:
        try:
            with open(INDEX_PATH, "rb") as f:
                body = f.read()
        except OSError as e:
            self._send(500, f"No se pudo leer la interfaz: {e}".encode(), "text/plain; charset=utf-8")
            return
        self._send(200, body, "text/html; charset=utf-8",
                   {"Cache-Control": "no-store",
                    "Content-Security-Policy":
                        "default-src 'self'; img-src 'self' data:; "
                        "style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; "
                        "connect-src 'self'"})

    def do_POST(self) -> None:  # noqa: N802 - stdlib hook
        self._send(405, b"solo GET", "text/plain; charset=utf-8")


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, sources_path: str):
        self.sources_path = sources_path
        super().__init__(address, Handler)


def serve(host: str = "127.0.0.1", port: int = 8765, sources_path: str = SOURCES_DEFAULT,
          open_browser: bool = False) -> None:
    if not os.path.isfile(INDEX_PATH):
        raise SystemExit(f"Falta la interfaz: {INDEX_PATH}")
    if not os.path.isfile(sources_path):
        raise SystemExit(f"No existe SOURCES.md: {sources_path}")

    try:
        httpd = Server((host, port), sources_path)
    except OSError as e:
        raise SystemExit(f"No se pudo abrir {host}:{port} — {e}\n"
                         f"Prueba con otro puerto: --port {port + 1}")
    url = f"http://{host}:{port}/"
    print(f"Interfaz lista en {url}  (Ctrl+C para parar)", flush=True)
    print(f"Fuentes: {sources_path}", flush=True)
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nCerrando…", flush=True)
    finally:
        httpd.server_close()
