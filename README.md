# Torrents — multi-source search & download

Stdlib-only Python CLI + local web UI (no dependencies — runs on any Python 3.10+, including the NAS).
Sources are defined in **`SOURCES.md`** — edit that file to enable/disable indexes or switch mirrors.

## Quick start

```bash
cd proyectos-generales/torrents
python3 -m torrents search "ubuntu 24.04"
python3 -m torrents magnet 1        # print magnet of result #1
python3 -m torrents get 1 -o ~/dl  # download the .torrent file (if offered)
```

Send a magnet straight to your client:

```bash
python3 -m torrents send 1 --to qb --url http://NAS:8080 --user admin --password xxx
python3 -m torrents send 1 --to tr --url http://NAS:9091/transmission/rpc
```

Credentials/URLs can also come from env vars: `QB_URL QB_USER QB_PASS QB_SAVEPATH`,
`TR_URL TR_USER TR_PASS TR_DIR`.

## Flujo completo (buscar → guardar → añadir al NAS)

```bash
cd proyectos-generales/torrents
python3 -m torrents search "la vida es bella"   # 1. buscar
python3 -m torrents save 1                      # 2. guardar el nº 1
```

2. `save` crea **un archivo `.magnet` por resultado** en `para-miguel/`
   (nombre = título del torrent). Vale `save 1 2 3` para varios, y `-o DIR`
   para otra carpeta.
3. Esa carpeta está también en el NAS
   (`/volume1/docker/agentes-ia/proyectos/proyectos-generales/torrents/para-miguel/`):
   abre el `.magnet` y copia el enlace.
4. Añádelo al descargador con "añadir enlace magnet/torrent":
   - **Descargador de UGOS**: sin clave adicional (usa tu sesión de UGOS).
   - **qBittorrent Docker** (`http://192.168.1.41:8888`): pide usuario/clave
     del WebUI — estado y claves en `nas/docs/qbittorrent-docker.md`.
5. Lo descargado cae en `/volume1/Miguel`. Ojo: la ingesta automática a Plex
   (`nas/docs/plex-ingesta-automatica.md`) solo vigila el daemon **nativo**,
   no este contenedor.

## More search options

```bash
python3 -m torrents search "dune" --min-seeds 5 --sort size --limit 20
python3 -m torrents search "one piece" --source Nyaa
python3 -m torrents sources   # show what SOURCES.md currently defines
```

Results are remembered (`~/.cache/torrents/last.json`), so `magnet/get/send`
refer to numbers from your last `search`.

## Interfaz web (buscar en el navegador)

Misma búsqueda que la CLI, en una página: escribes, ves los resultados y te
llevas el **magnet** (botón + copiar + archivo `.magnet`) o el **`.torrent`**.

```bash
cd proyectos-generales/torrents
python3 -m torrents serve                 # http://127.0.0.1:8765/
python3 -m torrents serve --open          # abre el navegador solo
python3 -m torrents serve --host 0.0.0.0 --port 8765   # accesible desde la LAN
```

- Lee el mismo `SOURCES.md`, así que encender/apagar fuentes no requiere reiniciar.
- Ordenar por semillas / tamaño / nombre, filtrar por fuente y por semillas mínimas.
- El desplegable de fuentes y los errores por fuente salen de `SOURCES.md`.
- Cada búsqueda se guarda en la caché compartida: después del resultado `#4`
  de la web, `python3 -m torrents magnet 4` devuelve ese mismo magnet.
- Los botones `.torrent` pasan por `/api/torrent`, que descarga el archivo desde
  el índice y lo entrega como adjunto (solo `http/https` público, máx. 16 MiB).
- Por defecto escucha en `127.0.0.1` (solo tu equipo). Con `--host 0.0.0.0`
  queda abierta a la LAN **sin contraseña**: úsalo solo en tu red de confianza.
- La interfaz es `torrents/web_index.html`; el servidor, `torrents/web.py`
  (solo stdlib, nada que instalar).

## Sources (`SOURCES.md`)

One markdown table, read on every run. The current list follows the
[r/Piracy megathread](https://www.reddit.com/r/Piracy/s/cRHb94MsLt) /
[FMHY guide](https://fmhy.net/torrenting), restricted to what a script can
actually query (public API or RSS feed, no login, no bot-wall):

| Enabled | Name | Type | Endpoint | Note |
|---|---|---|---|---|
| yes | PirateBay | apibay | https://apibay.org/q.php?q={q} | … |

- `Enabled`: `yes`/`no`.
- `Type`: must match a plugin in `torrents/adapters/<type>.py`.
- `Endpoint`: `{q}` is replaced with the URL-encoded query. For `yts` the endpoint
  is the API base and parameters are appended automatically.

## Adding a source

1. Copy `torrents/adapters/nyaa.py` to `torrents/adapters/mysource.py`.
2. Implement `search(query, endpoint, timeout) -> list[TorrentResult]`
   (build magnets with `torrents.adapters.base.magnet_from_hash`).
3. Add a row to `SOURCES.md` with `Type = mysource`.

One failing source never breaks a search — its error is printed as `[warn]`.

## Notes

- Only download content you have the rights to (Linux ISOs, public-domain media, your own files).
- Public indexes change domains often; when one dies, just update its `Endpoint` row.
- qBittorrent needs Web UI enabled (Options → Web UI). Transmission needs RPC enabled.
