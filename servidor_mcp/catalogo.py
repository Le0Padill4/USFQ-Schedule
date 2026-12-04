"""Origen del catálogo para el MCP: PostgreSQL de solo lectura (producción) o archivos sintéticos (desarrollo).

No hay consultas nuevas: con PostgreSQL se usa ``CatalogRepository.service_catalog`` de I2 y, con archivos, el
mismo ``ServicioAcademico`` de la API. Variables de entorno:

- ``USFQ_MCP_DATABASE_URL``: ``postgresql+psycopg://…`` con un rol **propio** de solo lectura
  (``servidor_mcp/sql/rol_lectura.sql``). Todas las transacciones se abren con ``default_transaction_read_only``.
- ``USFQ_MCP_FUENTE=archivos``: usa ``public/data`` (solo para desarrollo y pruebas). Se debe pedir explícitamente.
- ``USFQ_MCP_PERIODO``: período publicado que se consulta (por defecto ``202620``).
"""
from __future__ import annotations

import os
import threading
import time
from dataclasses import dataclass

from persistence.repository import CATALOG_SOURCES, CatalogRepository
from services import ErrorServicio, ServicioAcademico

PERIODO_POR_DEFECTO = "202620"
VIGENCIA_SEGUNDOS = 120


class ConfiguracionInvalida(RuntimeError):
    """La configuración no permite arrancar de forma segura."""


@dataclass(frozen=True)
class Fuente:
    tipo: str  # "postgresql" | "archivos"
    periodo: str


def _motor_solo_lectura(url: str):
    from sqlalchemy import create_engine

    if not url.startswith("postgresql+psycopg://"):
        raise ConfiguracionInvalida("USFQ_MCP_DATABASE_URL debe usar postgresql+psycopg://")
    opciones = ("-c default_transaction_read_only=on -c statement_timeout=10000 "
                "-c idle_in_transaction_session_timeout=10000")
    return create_engine(url, pool_size=2, max_overflow=2, pool_pre_ping=True, hide_parameters=True,
                         connect_args={"options": opciones, "application_name": "usfq-mcp"})


class OrigenCatalogo:
    """Entrega un ``ServicioAcademico`` del período configurado, con una caché breve y segura entre hilos."""

    def __init__(self, entorno: dict | None = None):
        env = os.environ if entorno is None else entorno
        self.periodo = env.get("USFQ_MCP_PERIODO") or env.get("USFQ_ACADEMIC_TERM", PERIODO_POR_DEFECTO)
        self._source = env.get("USFQ_CATALOG_MODE", "authorized")
        if self._source not in CATALOG_SOURCES:
            raise ConfiguracionInvalida("USFQ_CATALOG_MODE debe ser authorized o synthetic")
        url = env.get("USFQ_MCP_DATABASE_URL", "")
        if url:
            self.fuente = Fuente("postgresql", self.periodo)
            self._motor = _motor_solo_lectura(url)
        elif env.get("USFQ_MCP_FUENTE") == "archivos":
            self.fuente = Fuente("archivos", self.periodo)
            self._motor = None
        else:
            raise ConfiguracionInvalida(
                "Define USFQ_MCP_DATABASE_URL (rol de solo lectura) o, solo en desarrollo, USFQ_MCP_FUENTE=archivos")
        self._lock = threading.Lock()
        self._servicio: ServicioAcademico | None = None
        self._cargado = 0.0
        self._snapshot_id: int | None = None

    def servicio(self) -> ServicioAcademico:
        with self._lock:
            if self._motor is None:
                if self._servicio is None or time.monotonic() - self._cargado > VIGENCIA_SEGUNDOS:
                    self._servicio = ServicioAcademico()
                    self._cargado = time.monotonic()
                return self._servicio

            repo = CatalogRepository(self._motor)
            snapshot = repo.published_snapshot(self.periodo, self._source)
            if snapshot is None:
                raise ErrorServicio("CATALOG_NOT_READY", "El catálogo académico no está disponible.", 503)
            if self._snapshot_id != snapshot["id"] or self._servicio is None:
                self._servicio = ServicioAcademico(repo.service_catalog_snapshot(snapshot["id"]))
                self._snapshot_id = snapshot["id"]
            return self._servicio

    def cerrar(self) -> None:
        if self._motor is not None:
            self._motor.dispose()
