"""Observabilidad mínima y segura para funciones serverless (Vercel) y contenedores.

Cada solicitud produce **una** línea JSON en stdout (Vercel la guarda en sus logs de funciones):
``evento``, ``id_solicitud``, método, **plantilla** de la ruta (nunca la URL con parámetros),
estado, duración y el código de error estable de la API. Los eventos de dominio (generación de
horarios, catálogo, base de datos) usan el mismo formato.

Qué **no** se registra nunca: cookies, encabezados, cuerpos, consultas, usuarios, IP, NRC elegidos,
materias aprobadas, mensajes a Gastón ni el texto de las excepciones (puede contener datos).
"""
from __future__ import annotations

import json
import logging
import re
import secrets
import sys
import time
from typing import Any

LOGGER = logging.getLogger("usfq")
_ID_VALIDO = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
# Campos permitidos en un evento: cualquier otro se descarta (lista blanca, no lista negra).
CAMPOS = {
    "evento", "id_solicitud", "metodo", "ruta", "estado", "duracion_ms", "codigo", "excepcion",
    "entorno", "snapshot", "periodo", "metodo_busqueda", "resultado", "horarios", "materias", "nodos",
    "cache", "construccion_ms", "carreras", "secciones", "categoria", "solo_lectura", "sesiones", "intentos",
    "sugerencias", "motivo_parcial",  # bloque 3: conteo y nodos/tiempo; sin datos del estudiante
}


def configurar(nivel: str = "INFO") -> None:
    if LOGGER.handlers:
        return
    manejador = logging.StreamHandler(sys.stdout)
    manejador.setFormatter(logging.Formatter("%(message)s"))
    LOGGER.addHandler(manejador)
    LOGGER.setLevel(nivel)
    LOGGER.propagate = False


def registrar(evento: str, nivel: int = logging.INFO, **campos: Any) -> None:
    datos = {"evento": evento, "ts": round(time.time(), 3)}
    for clave, valor in campos.items():
        if clave in CAMPOS and valor is not None:
            datos[clave] = valor if isinstance(valor, (int, float, bool)) else str(valor)[:120]
    LOGGER.log(nivel, json.dumps(datos, ensure_ascii=False, separators=(",", ":")))


def id_solicitud(entrante: str | None) -> str:
    """Respeta un ID de correlación bien formado (p. ej. de Vercel); si no, genera uno nuevo."""
    if entrante and _ID_VALIDO.fullmatch(entrante):
        return entrante
    return secrets.token_hex(8)


def plantilla_ruta(request) -> str:
    """'/api/v1/me/schedules/{schedule_id}' en lugar de la URL real (que puede llevar IDs)."""
    ruta = request.scope.get("route")
    plantilla = getattr(ruta, "path", None)
    if plantilla:
        return plantilla
    camino = request.url.path
    return camino if camino.startswith(("/api/", "/health", "/ready")) else "<estatico>"


class Cronometro:
    def __init__(self):
        self.inicio = time.perf_counter()

    @property
    def ms(self) -> float:
        return round((time.perf_counter() - self.inicio) * 1000, 1)
