"""Separación de entornos (desarrollo, pruebas, preview y producción) y conexión a PostgreSQL.

Regla principal: **un preview de Vercel nunca escribe en la base de producción.**

- ``USFQ_ENVIRONMENT`` fija el entorno; en Vercel se deduce de ``VERCEL_ENV``.
- En ``preview`` se usa ``USFQ_PREVIEW_DATABASE_URL`` (una base o rama de Supabase propia del preview).
  Si no está configurada, la API abre **todas** sus transacciones con ``SET TRANSACTION READ ONLY``:
  PostgreSQL rechaza cualquier escritura (usuarios, sesiones, progreso, horarios) aunque la URL
  apunte a producción. El catálogo publicado se puede leer; registro, inicio de sesión y guardado
  responden 503 ``PREVIEW_READ_ONLY``.
- En funciones serverless se usa ``NullPool`` (sin conexiones ociosas entre invocaciones) y
  ``prepare_threshold=None`` para ser compatible con el pooler en modo transacción de Supabase.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from urllib.parse import urlsplit

ENTORNOS = ("development", "test", "preview", "production")


class ConfiguracionInvalida(RuntimeError):
    pass


@dataclass(frozen=True)
class Entorno:
    nombre: str
    url_base: str
    solo_lectura: bool
    serverless: bool


def detectar(env: dict | None = None) -> Entorno:
    env = os.environ if env is None else env
    serverless = env.get("VERCEL") == "1"
    nombre = env.get("USFQ_ENVIRONMENT", "").strip()
    if serverless and env.get("VERCEL_ENV") == "preview":
        nombre = "preview"
    if not nombre:
        nombre = env.get("VERCEL_ENV", "development") if serverless else "development"
    if nombre not in ENTORNOS:
        raise ConfiguracionInvalida(f"USFQ_ENVIRONMENT debe ser uno de {ENTORNOS}")
    url = env.get("USFQ_DATABASE_URL", "")
    solo_lectura = False
    if nombre == "preview":
        propia = env.get("USFQ_PREVIEW_DATABASE_URL", "")
        if propia:
            base, candidata = urlsplit(url), urlsplit(propia)
            if (base.hostname, base.path) == (candidata.hostname, candidata.path):
                # Misma URL que producción: no es una base aislada.
                solo_lectura = True
            url = propia
        else:
            solo_lectura = True
    if not url.startswith("postgresql+psycopg://"):
        raise ConfiguracionInvalida("USFQ_DATABASE_URL must be an explicit PostgreSQL URL")
    return Entorno(nombre, url, solo_lectura, serverless)


def motor(entorno: Entorno):
    # Importación local: ``detectar`` se usa (y se prueba) sin las dependencias de la base de datos.
    from sqlalchemy import create_engine, event
    from sqlalchemy.pool import NullPool

    opciones: dict = {"hide_parameters": True}
    argumentos: dict = {"connect_timeout": 10}
    if entorno.serverless:
        opciones["poolclass"] = NullPool
        argumentos["prepare_threshold"] = None
    else:
        opciones["pool_pre_ping"] = True
    engine = create_engine(entorno.url_base, connect_args=argumentos, **opciones)
    if entorno.solo_lectura:
        @event.listens_for(engine, "begin")
        def _solo_lectura(conexion):  # noqa: ANN001 - firma de SQLAlchemy
            conexion.exec_driver_sql("SET TRANSACTION READ ONLY")
    return engine
