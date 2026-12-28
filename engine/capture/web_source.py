"""Safe, best-effort discovery of public HTML5/HLS/MP4 sources.

This module does not authenticate, execute page scripts, inspect third-party iframe
contents, or bypass DRM. Network access is restricted to public HTTP(S) endpoints.
"""
from __future__ import annotations

import ipaddress
import re
import socket
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


MAX_HTML_BYTES = 1_000_000
TIMEOUT_SECONDS = 8
MAX_REDIRECTS = 3


class SourceInspectionError(ValueError):
    pass


def _public_http_url(value: str) -> str:
    value = (value or "").strip()
    if not value or len(value) > 4096:
        raise SourceInspectionError("Introduce una URL válida (máximo 4096 caracteres).")
    parts = urlsplit(value)
    if parts.scheme.lower() not in {"http", "https"}:
        raise SourceInspectionError("Solo se permiten direcciones HTTP o HTTPS.")
    if not parts.hostname or parts.username or parts.password:
        raise SourceInspectionError("La URL debe tener un host público y no incluir credenciales.")
    try:
        port = parts.port
    except ValueError as exc:
        raise SourceInspectionError("La URL contiene un puerto no válido.") from exc
    if port not in (None, 80, 443):
        raise SourceInspectionError("Por seguridad solo se permiten los puertos HTTP/HTTPS estándar.")
    host = parts.hostname.rstrip(".").lower()
    if host in {"localhost", "localhost.localdomain"} or host.endswith(".localhost"):
        raise SourceInspectionError("No se permiten destinos locales.")
    try:
        addresses = {ipaddress.ip_address(host)}
    except ValueError:
        try:
            addresses = {ipaddress.ip_address(item[4][0]) for item in socket.getaddrinfo(host, port or (443 if parts.scheme == "https" else 80), type=socket.SOCK_STREAM)}
        except OSError as exc:
            raise SourceInspectionError("No se pudo resolver el dominio.") from exc
    if not addresses or any(not address.is_global for address in addresses):
        raise SourceInspectionError("El destino resuelve a una dirección privada o no pública; se bloqueó por seguridad.")
    return urlunsplit((parts.scheme.lower(), parts.netloc, parts.path or "/", parts.query, ""))


def _safe_open(url: str):
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            raise SourceInspectionError("La página solicita una redirección. Vuelve a introducir la URL final pública.")
    safe_url = _public_http_url(url)
    request = Request(safe_url, headers={"User-Agent": "FootballBroadcastRadar/0.3", "Accept": "text/html,application/vnd.apple.mpegurl,application/x-mpegURL,video/mp4,*/*;q=0.5"})
    opener = build_opener(NoRedirect())
    try:
        response = opener.open(request, timeout=TIMEOUT_SECONDS)
    except SourceInspectionError:
        raise
    except (HTTPError, URLError, TimeoutError, OSError) as exc:
        raise SourceInspectionError("No se pudo acceder a la URL pública. Puede requerir permisos, cookies o una URL directa.") from exc
    return response


class _MediaParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.candidates = []
        self.iframes = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "video":
            for key in ("src", "data-src"):
                if attrs.get(key):
                    self.candidates.append(("video", attrs[key]))
        elif tag == "source" and attrs.get("src"):
            self.candidates.append(("source", attrs["src"]))
        elif tag == "iframe" and attrs.get("src"):
            self.iframes.append(attrs["src"])


def _kind(url: str, tag: str = "") -> str | None:
    path = urlsplit(url).path.lower()
    if path.endswith(".m3u8") or "mpegurl" in tag.lower():
        return "hls"
    if path.endswith((".mp4", ".m4v", ".webm", ".mov")):
        return "video"
    return None


def inspect_page(raw_url: str) -> dict:
    page_url = _public_http_url(raw_url)
    direct_kind = _kind(page_url)
    if direct_kind:
        return {
            "page_url": page_url,
            "candidates": [{"url": page_url, "kind": direct_kind, "label": "Fuente multimedia directa", "analyzable": True}],
            "iframes": [],
            "notes": ["La URL parece ser una fuente multimedia directa."],
        }

    response = _safe_open(page_url)
    try:
        content_type = response.headers.get("Content-Type", "").lower()
        final_url = response.geturl()
        _public_http_url(final_url)
        if not ("text/html" in content_type or content_type.startswith("application/xhtml")):
            kind = _kind(final_url, content_type)
            if kind:
                return {"page_url": page_url, "candidates": [{"url": final_url, "kind": kind, "label": "Fuente multimedia directa", "analyzable": True}], "iframes": [], "notes": []}
            raise SourceInspectionError("La URL no devolvió una página HTML ni una fuente HLS/MP4 reconocible.")
        raw = response.read(MAX_HTML_BYTES + 1)
    finally:
        response.close()
    if len(raw) > MAX_HTML_BYTES:
        raise SourceInspectionError("La página supera el límite de inspección de 1 MB.")
    html = raw.decode("utf-8", errors="replace")
    parser = _MediaParser()
    parser.feed(html)

    # Best-effort scan of literal public URLs in HTML/script text; scripts are not executed.
    for match in re.findall(r"""(?:https?:)?//[^\s"'<>\\]+?\.(?:m3u8|mp4)(?:\?[^\s"'<>\\]*)?""", html, flags=re.I):
        parser.candidates.append(("markup", match))

    candidates, seen = [], set()
    for tag, candidate in parser.candidates:
        candidate = candidate.strip()
        if candidate.startswith("//"):
            candidate = urlsplit(page_url).scheme + ":" + candidate
        absolute = urljoin(final_url, candidate)
        try:
            safe = _public_http_url(absolute)
        except SourceInspectionError:
            continue
        kind = _kind(safe, tag)
        if not kind or safe in seen:
            continue
        seen.add(safe)
        candidates.append({"url": safe, "kind": kind, "label": "HLS (.m3u8)" if kind == "hls" else "Vídeo HTML5", "analyzable": True})

    iframe_hosts = []
    for iframe in parser.iframes[:10]:
        absolute = urljoin(final_url, iframe)
        try:
            safe = _public_http_url(absolute)
        except SourceInspectionError:
            continue
        host = urlsplit(safe).hostname or "reproductor externo"
        iframe_hosts.append({"host": host, "label": "Reproductor incrustado (no extraíble automáticamente)"})

    notes = []
    if not candidates:
        notes.append("No se encontró una fuente HLS/MP4 pública en el HTML. Los reproductores cargados por JavaScript pueden no ser detectables.")
    if iframe_hosts:
        notes.append("Se detectaron reproductores iframe; se muestran como referencia, pero no se inspecciona su contenido ni se extrae su señal.")
    notes.append("La reproducción en el navegador puede fallar por CORS, restricciones del proveedor, autenticación o DRM.")
    return {"page_url": page_url, "candidates": candidates, "iframes": iframe_hosts, "notes": notes}
