"""Download .torrent files and send magnets to qBittorrent / Transmission (stdlib only)."""

from __future__ import annotations

import http.cookiejar
import json
import os
import re
import urllib.parse
import urllib.request

from .adapters.base import USER_AGENT, TorrentResult


def sanitize(name: str) -> str:
    name = re.sub(r"[^\w\-. ]+", "_", name).strip()
    return (name[:120] or "download").strip()


def download_torrent(result: TorrentResult, outdir: str = ".") -> str:
    if not result.torrent_url.startswith("http"):
        raise ValueError("this result has no direct .torrent file — use `magnet` instead")
    os.makedirs(outdir, exist_ok=True)
    req = urllib.request.Request(result.torrent_url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
        disp = resp.headers.get("Content-Disposition", "")
    m = re.search(r"filename\*?=(?:UTF-8''|\"?)([^\";]+)", disp)
    fname = urllib.parse.unquote(m.group(1).strip("\"")) if m else sanitize(result.title) + ".torrent"
    path = os.path.join(outdir, sanitize(fname))
    if not path.endswith(".torrent"):
        path += ".torrent"
    with open(path, "wb") as f:
        f.write(data)
    return path


# --- qBittorrent Web API ----------------------------------------------------

def _qb_opener(base: str, user: str, password: str):
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    login = urllib.parse.urlencode({"username": user or "", "password": password or ""}).encode()
    req = urllib.request.Request(base.rstrip("/") + "/api/v2/auth/login", data=login,
                                 headers={"User-Agent": USER_AGENT})
    with opener.open(req, timeout=15) as resp:
        if resp.read().strip() not in (b"Ok.", b""):
            raise RuntimeError("qBittorrent login failed — check user/password")
    return opener


def send_qb(magnets: list[str], url: str, user: str = "", password: str = "",
            savepath: str = "") -> None:
    opener = _qb_opener(url, user, password)
    boundary = "----torrentscli1234"
    fields = {"urls": "\n".join(magnets)}
    if savepath:
        fields["savepath"] = savepath
    body = b""
    for k, v in fields.items():
        body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n").encode()
    body += f"--{boundary}--\r\n".encode()
    req = urllib.request.Request(
        url.rstrip("/") + "/api/v2/torrents/add", data=body,
        headers={"User-Agent": USER_AGENT,
                 "Content-Type": f"multipart/form-data; boundary={boundary}"})
    with opener.open(req, timeout=20):
        pass


# --- Transmission RPC -------------------------------------------------------

def send_transmission(magnets: list[str], url: str, user: str = "",
                      password: str = "", download_dir: str = "") -> None:
    endpoint = url or "http://localhost:9091/transmission/rpc"

    def call(payload: dict, session: str = "") -> tuple[int, bytes, str]:
        data = json.dumps(payload).encode()
        headers = {"User-Agent": USER_AGENT, "Content-Type": "application/json"}
        if session:
            headers["X-Transmission-Session-Id"] = session
        req = urllib.request.Request(endpoint, data=data, headers=headers)
        if user:
            pm = urllib.request.HTTPPasswordMgrWithDefaultRealm()
            pm.add_password(None, endpoint, user, password or "")
            opener = urllib.request.build_opener(urllib.request.HTTPBasicAuthHandler(pm))
        else:
            opener = urllib.request.build_opener()
        try:
            with opener.open(req, timeout=20) as resp:
                return resp.status, resp.read(), ""
        except urllib.error.HTTPError as e:
            if e.code == 409:
                return 409, b"", e.headers.get("X-Transmission-Session-Id", "")
            raise

    session = ""
    for mag in magnets:
        args: dict = {"filename": mag}
        if download_dir:
            args["download-dir"] = download_dir
        status, body, new_session = call({"method": "torrent-add", "arguments": args}, session)
        if status == 409 and new_session:
            session = new_session
            status, body, _ = call({"method": "torrent-add", "arguments": args}, session)
        if status != 200:
            raise RuntimeError(f"Transmission RPC failed (HTTP {status})")
        res = json.loads(body.decode())
        if res.get("result") != "success":
            raise RuntimeError(f"Transmission refused the torrent: {res.get('result')}")
