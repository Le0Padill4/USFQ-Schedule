"""Encabezados de seguridad compartidos por la API, nginx (Compose) y Vercel (``vercel.json``).

La web no usa scripts en línea ni recursos de terceros, así que la CSP permite solo el mismo
origen. ``style-src-attr 'unsafe-inline'`` existe porque el calendario posiciona bloques con
atributos ``style`` calculados; no habilita scripts. ``tests/test_seguridad_http.py`` comprueba
que ``vercel.json`` y ``deploy/nginx.conf`` declaren exactamente estos valores.
"""
from __future__ import annotations

CSP = "; ".join((
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self'",
    "style-src-attr 'unsafe-inline'",
    "img-src 'self' data:",
    "font-src 'self'",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
    "upgrade-insecure-requests",
))

ENCABEZADOS = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=(), interest-cohort=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Strict-Transport-Security": "max-age=63072000; includeSubDomains",
}


def aplicar(headers) -> None:
    for clave, valor in ENCABEZADOS.items():
        headers.setdefault(clave, valor)
