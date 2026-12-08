"""Regresión determinista: los cupos del MCP no se liberan al vencer el timeout (defecto informado por I2 en #54).

Antes, ``anyio.to_thread.run_sync(..., abandon_on_cancel=True)`` liberaba los ``CapacityLimiter`` al vencer el
plazo, aunque el hilo siguiera trabajando: con ``max_generaciones=2`` se observaron 8 generaciones a la vez.
Estas pruebas bloquean el trabajo con un ``threading.Event`` (sin depender de tiempos del motor) y llaman al
manejador del servidor. El protocolo completo se prueba en ``test_protocolo_mcp.py``.
"""
from __future__ import annotations

import sys
import threading
import time
import unittest
from pathlib import Path

import anyio
from mcp.types import CallToolRequestParams

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from servidor_mcp.servidor import Cupos, ServidorUsfq, _Trabajo  # noqa: E402

PERFIL = {"sintetico": True, "carrera": "1CMP"}
GENERAR = CallToolRequestParams(name="generate_schedules", arguments={"perfil": PERFIL, "k": 1})
BUSCAR = CallToolRequestParams(name="search_courses", arguments={"texto": "calculo"})


class _Origen:
    periodo = "202620"

    class fuente:
        tipo = "archivos"

    def servicio(self):  # pragma: no cover - el trabajo se reemplaza
        raise AssertionError("no debe usarse")

    def cerrar(self):
        pass


class _Trabajo_Bloqueante:
    """Sustituye ejecutar_sincrono: las generaciones esperan un evento; cuenta cuántas corren a la vez."""

    def __init__(self, fallar: bool = False):
        self.evento = threading.Event()
        self.lock = threading.Lock()
        self.activas = self.maximo = self.ejecutadas = 0
        self.fallar = fallar

    def __call__(self, nombre, argumentos):
        if nombre != "generate_schedules":
            return {"resultados": [], "total": 0}
        with self.lock:
            self.activas += 1
            self.maximo = max(self.maximo, self.activas)
        try:
            self.evento.wait(30)
            if self.fallar:
                raise RuntimeError("fallo sintético después del timeout")
            return {"estado": "optimo", "horarios": []}
        finally:
            with self.lock:
                self.activas -= 1
                self.ejecutadas += 1


def servidor(trabajo, **kw):
    estado = ServidorUsfq(_Origen(), max_concurrentes=4, max_generaciones=2,
                          **{"tiempo_maximo": 0.1, "espera_maxima": 0.3, **kw})
    estado.ejecutar_sincrono = trabajo
    return estado


def codigo(r) -> str:
    return r.content[0].text.split(":")[0] if r.is_error else "OK"


async def tanda(estado, params, n):
    codigos = []

    async def una():
        codigos.append(codigo(await estado.llamar(None, params)))
    async with anyio.create_task_group() as tg:
        for _ in range(n):
            tg.start_soon(una)
    return codigos


def esperar_cupos_libres(estado, limite=5.0):
    fin = time.monotonic() + limite
    while estado.cupos.activos and time.monotonic() < fin:
        time.sleep(0.01)
    return estado.cupos.activos


class ConcurrenciaTrasTimeout(unittest.TestCase):
    def test_timeouts_repetidos_no_superan_el_limite(self):
        t = _Trabajo_Bloqueante()
        estado = servidor(t)

        async def principal():
            return [c for _ in range(4) for c in await tanda(estado, GENERAR, 4)]
        codigos = anyio.run(principal)
        self.assertLessEqual(t.maximo, 2, "nunca más de 2 generaciones en ejecución real")
        self.assertLessEqual(estado.cupos.max_generaciones_observado, 2)
        self.assertEqual(codigos.count("TIMEOUT"), 2, "solo las 2 que obtuvieron cupo llegan a ejecutarse")
        self.assertEqual(codigos.count("SERVER_BUSY"), 14)
        self.assertEqual(estado.cupos.generaciones, 2, "los hilos abandonados siguen contados")
        t.evento.set()
        self.assertEqual(esperar_cupos_libres(estado), 0, "al terminar los hilos se liberan los cupos")
        t.evento.clear()
        t.evento.set()
        self.assertEqual(anyio.run(lambda: tanda(estado, GENERAR, 1)), ["OK"])

    def test_espera_acotada_sin_acumulacion(self):
        t = _Trabajo_Bloqueante()
        estado = servidor(t, max_en_espera=2, espera_maxima=1.0)

        async def principal():
            await tanda(estado, GENERAR, 2)            # ocupan los 2 cupos de generación (TIMEOUT)
            inicio = time.monotonic()
            codigos = await tanda(estado, GENERAR, 12)  # 2 esperan; 10 se rechazan al instante
            return codigos, time.monotonic() - inicio
        codigos, duracion = anyio.run(principal)
        self.assertEqual(codigos.count("SERVER_BUSY"), 12)
        self.assertLess(duracion, 2.0, "las rechazadas no esperan; las 2 en espera solo hasta espera_maxima")
        self.assertEqual(estado.en_espera, 0)
        self.assertLessEqual(t.maximo, 2)
        t.evento.set()
        self.assertEqual(esperar_cupos_libres(estado), 0)

    def test_consultas_ligeras_siguen_con_generaciones_bloqueadas(self):
        t = _Trabajo_Bloqueante()
        estado = servidor(t)

        async def principal():
            await tanda(estado, GENERAR, 2)
            return await tanda(estado, BUSCAR, 2)
        self.assertEqual(anyio.run(principal), ["OK", "OK"], "quedan 2 cupos generales para otras herramientas")
        t.evento.set()
        self.assertEqual(esperar_cupos_libres(estado), 0)

    def test_error_despues_del_timeout_libera_el_cupo(self):
        t = _Trabajo_Bloqueante(fallar=True)
        estado = servidor(t)
        self.assertEqual(anyio.run(lambda: tanda(estado, GENERAR, 2)), ["TIMEOUT", "TIMEOUT"])
        t.evento.set()
        self.assertEqual(esperar_cupos_libres(estado), 0, "un fallo en el hilo también suelta el cupo")
        self.assertEqual(t.ejecutadas, 2)

    def test_trabajo_cancelado_antes_de_iniciar_no_corre_ni_duplica_la_liberacion(self):
        cupos = Cupos(4, 2)
        self.assertTrue(cupos.tomar(True))
        trabajo = _Trabajo(cupos, True)
        trabajo.descartar_si_no_inicio()
        self.assertEqual((cupos.activos, cupos.generaciones), (0, 0))
        llamado = []
        self.assertIsNone(trabajo.correr(lambda: llamado.append(1)))
        self.assertEqual(llamado, [], "si se descartó, el hilo no ejecuta nada")
        self.assertEqual((cupos.activos, cupos.generaciones), (0, 0), "no se libera dos veces")
        trabajo.descartar_si_no_inicio()
        self.assertEqual(cupos.activos, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
