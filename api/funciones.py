"""Funciones que dependen de una migración opcional (0007).

El código se despliega antes de que se aplique la migración: mientras falte, `/ready` sigue en 200 y
solo las funciones nuevas responden `503 FEATURE_NOT_READY`. Así un despliegue nunca vuelve a dejar la
aplicación caída por una migración pendiente (incidente de la 0006, diciembre de 2026).
"""
import threading
import time

_REINTENTO_S = 30


class Funciones:
    def __init__(self, engine):
        self.engine = engine
        self._lock = threading.Lock()
        self._plataforma = False
        self._revisado = float("-inf")  # Sin consulta previa, incluso en un arranque en frío.

    def plataforma(self) -> bool:
        """True cuando la 0007 está aplicada. Un resultado positivo no se vuelve a consultar."""
        if self._plataforma:
            return True
        with self._lock:
            if self._plataforma or time.monotonic() - self._revisado < _REINTENTO_S:
                return self._plataforma
            self._revisado = time.monotonic()
            try:
                from sqlalchemy import text  # perezoso: el job mínimo de CI no instala SQLAlchemy
                with self.engine.connect() as c:
                    self._plataforma = bool(c.execute(text(
                        "SELECT to_regclass('career_plan') IS NOT NULL AND to_regclass('admin_audit') IS NOT NULL"
                    )).scalar_one())
            except Exception:
                self._plataforma = False
            return self._plataforma
