"""Optional Playwright-based inspection of public, dynamically loaded media.

Uses a fresh browser context for each inspection. It never reuses a personal browser
profile, extracts cookies, or attempts to bypass authentication/DRM.
"""
from __future__ import annotations

import asyncio
from urllib.parse import urljoin, urlsplit

from engine.capture.web_source import SourceInspectionError, _kind, _public_http_url

MAX_CANDIDATES = 30
NAVIGATION_TIMEOUT_MS = 15000
OBSERVE_MS = 4500


async def inspect_page_dynamic(raw_url: str) -> dict:
    page_url = _public_http_url(raw_url)
    if _kind(page_url):
        return {
            "page_url": page_url,
            "candidates": [{"url": page_url, "kind": _kind(page_url),
                            "label": "Fuente multimedia directa", "analyzable": True}],
            "iframes": [],
            "notes": ["La URL es una fuente multimedia directa; no se necesita navegador."],
        }

    try:
        from playwright.async_api import async_playwright
    except ImportError as exc:
        raise SourceInspectionError(
            "El inspector Chromium opcional no está instalado. Instala requirements-browser.txt "
            "y ejecuta 'playwright install chromium'."
        ) from exc

    candidates: dict[str, dict] = {}
    blocked: set[str] = set()
    frames: set[str] = set()

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        try:
            context = await browser.new_context(
                java_script_enabled=True,
                accept_downloads=False,
                service_workers="block",
                ignore_https_errors=False,
            )
            page = await context.new_page()
            page.set_default_timeout(5000)

            async def guard_route(route):
                request_url = route.request.url
                if request_url.startswith(("data:", "blob:", "about:")):
                    await route.continue_()
                    return
                try:
                    _public_http_url(request_url)
                except SourceInspectionError:
                    blocked.add(urlsplit(request_url).hostname or "destino no público")
                    await route.abort("blockedbyclient")
                    return
                await route.continue_()

            await page.route("**/*", guard_route)

            def on_response(response):
                if len(candidates) >= MAX_CANDIDATES:
                    return
                try:
                    safe_url = _public_http_url(response.url)
                except SourceInspectionError:
                    return
                content_type = (response.headers.get("content-type") or "").lower()
                kind = _kind(safe_url, content_type)
                if not kind:
                    return
                candidates.setdefault(safe_url, {
                    "url": safe_url,
                    "kind": kind,
                    "label": "HLS (.m3u8)" if kind == "hls" else "Vídeo HTML5",
                    "analyzable": True,
                })

            page.on("response", on_response)
            try:
                await page.goto(page_url, wait_until="domcontentloaded",
                                timeout=NAVIGATION_TIMEOUT_MS)
                await page.wait_for_timeout(OBSERVE_MS)
            except Exception as exc:
                if not candidates:
                    raise SourceInspectionError(
                        "Chromium no pudo cargar la página pública dentro del tiempo permitido. "
                        "Puede bloquear automatización, requerir permisos o no estar disponible."
                    ) from exc

            for frame in page.frames[1:11]:
                try:
                    frame_url = frame.url
                    if frame_url and not frame_url.startswith(("about:", "data:", "blob:")):
                        safe_frame = _public_http_url(frame_url)
                        frames.add(urlsplit(safe_frame).hostname or "reproductor externo")
                except SourceInspectionError:
                    continue

            await context.close()
        finally:
            await browser.close()

    notes = [
        "Chromium observó recursos multimedia públicos solicitados durante la carga normal de la página.",
        "No se recopilaron cookies ni cabeceras de autorización. No se intenta eludir DRM, CAPTCHA ni autenticación.",
        "La detección no garantiza que FFmpeg o el navegador puedan reproducir la fuente.",
    ]
    if blocked:
        notes.append("Se bloquearon solicitudes a destinos locales o no públicos.")
    if not candidates:
        notes.append("No se detectaron fuentes públicas HLS/MP4. Puede tratarse de un iframe protegido, DRM o un reproductor no compatible.")
    return {
        "page_url": page_url,
        "candidates": list(candidates.values()),
        "iframes": [{"host": host, "label": "Frame de reproductor externo; no se inspeccionan credenciales ni contenido protegido."}
                    for host in sorted(frames)],
        "notes": notes,
    }
