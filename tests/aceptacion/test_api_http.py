"""Pruebas de aceptación HTTP del contrato PAA (docs/contratos_paa.md y docs/contratos_asistente.md).

Hablan HTTP de verdad (solo biblioteca estándar) con cuentas sintéticas.

- Sin variables de entorno: arrancan el adaptador en memoria (``scripts/dev/servidor_dev.py``).
  Sirve como regresión del entorno de desarrollo, **no** demuestra el backend real.
- Contra la API real de I2 (FastAPI + PostgreSQL)::

      USFQ_API_URL=https://host:puerto \\
      USFQ_API_ORIGIN=https://origen-permitido \\   # por defecto, el mismo USFQ_API_URL
      USFQ_API_INSECURE=1 \\                       # solo con certificados autofirmados de prueba
      python -m unittest tests/aceptacion/test_api_http.py -v

Necesita el catálogo 202620 sintético importado (public/data). Las pruebas usan un sufijo aleatorio para no chocar
con datos existentes. Hacen 6 llamadas de registro o login antes de la prueba de límite de intentos, para no
disparar el límite de 10 por minuto por IP antes de tiempo.
"""
from __future__ import annotations

import http.cookiejar
import json
import os
import secrets
import socket
import ssl
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PERIODO = "202620"
PRIMER_SEMESTRE = ["ESP 1001", "CMP 1001", "MAT 1201", "ECN 1001", "MAT 1401"]
INGLES = ["ESL 0001", "ESL 0002", "ESL 0003"]


def _puerto_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def arrancar_backend() -> tuple[str, str, subprocess.Popen | None]:
    """(url, origen, proceso). Con USFQ_API_URL usa ese backend; si no, el adaptador en memoria."""
    if os.environ.get("USFQ_API_URL"):
        url = os.environ["USFQ_API_URL"].rstrip("/")
        return url, os.environ.get("USFQ_API_ORIGIN", url).rstrip("/"), None
    puerto = _puerto_libre()
    proc = subprocess.Popen([sys.executable, str(RAIZ / "scripts/dev/servidor_dev.py"), "--puerto", str(puerto)],
                            env=dict(os.environ, USFQ_DEV="1"), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", puerto), timeout=0.2).close()
            url = f"http://127.0.0.1:{puerto}"
            return url, url, proc
        except OSError:
            time.sleep(0.1)
    proc.kill()
    raise RuntimeError("el adaptador en memoria no arrancó")


class Cliente:
    """Un navegador mínimo: cookies, cabecera Origin y X-CSRF-Token en las escrituras."""

    def __init__(self, base: str, origen: str):
        self.base, self.origen, self.csrf = base, origen, None
        self.cookies = http.cookiejar.CookieJar()
        manejadores = [urllib.request.HTTPCookieProcessor(self.cookies)]
        if os.environ.get("USFQ_API_INSECURE") == "1":
            contexto = ssl.create_default_context()
            contexto.check_hostname, contexto.verify_mode = False, ssl.CERT_NONE
            manejadores.append(urllib.request.HTTPSHandler(context=contexto))
        self.abrir = urllib.request.build_opener(*manejadores).open

    def __call__(self, metodo: str, ruta: str, cuerpo=None, *, csrf: bool = True):
        datos = None if cuerpo is None else json.dumps(cuerpo).encode()
        cab = {"Accept": "application/json", "Origin": self.origen}
        if datos is not None:
            cab["Content-Type"] = "application/json"
        if metodo != "GET" and csrf and self.csrf:
            cab["X-CSRF-Token"] = self.csrf
        pet = urllib.request.Request(self.base + ruta, data=datos, method=metodo, headers=cab)
        try:
            with self.abrir(pet, timeout=120) as r:
                estado, texto, cabeceras = r.status, r.read(), r.headers
        except urllib.error.HTTPError as e:
            estado, texto, cabeceras = e.code, e.read(), e.headers
        try:
            cuerpo_json = json.loads(texto) if texto else None
        except ValueError:
            cuerpo_json = {"_no_json": texto[:200].decode("utf-8", "replace")}
        return estado, cuerpo_json, cabeceras

    def refrescar_csrf(self):
        estado, datos, _ = self("GET", "/api/v1/auth/session")
        self.csrf = datos.get("csrf") if estado == 200 else None
        return estado


def error_del_contrato(prueba: unittest.TestCase, datos, codigo: str | None = None):
    """Formato del contrato: {"error": {"codigo": ..., "mensaje": ...}} con un mensaje legible."""
    prueba.assertIsInstance(datos, dict, datos)
    prueba.assertIn("error", datos, f"el error no sigue el formato del contrato: {datos}")
    err = datos["error"]
    prueba.assertTrue(err.get("codigo") and err.get("mensaje"), err)
    if codigo:
        prueba.assertEqual(err["codigo"], codigo)
    prueba.assertNotEqual(err["mensaje"], err["codigo"],
                          "la web muestra `mensaje` al usuario: debe ser un texto legible, no el código")


class AceptacionApi(unittest.TestCase):
    """Escenarios en orden (test_01 … test_13); comparten dos usuarios para no gastar intentos de login."""

    @classmethod
    def setUpClass(cls):
        cls.base, cls.origen, cls.proc = arrancar_backend()
        sufijo = secrets.token_hex(4)
        cls.clave = "clave-sintetica-" + sufijo
        cls.ana, cls.beto = Cliente(cls.base, cls.origen), Cliente(cls.base, cls.origen)
        cls.u_ana, cls.u_beto = f"acep.ana.{sufijo}", f"acep.beto.{sufijo}"
        cls.registro = cls.ana("POST", "/api/v1/auth/register",
                               {"usuario": cls.u_ana, "password": cls.clave, "nickname": "Ana"})
        cls.ana.refrescar_csrf()
        cls.beto("POST", "/api/v1/auth/register", {"usuario": cls.u_beto, "password": cls.clave, "nickname": "Beto"})
        cls.beto.refrescar_csrf()
        cls.compartido: dict = {}

    @classmethod
    def tearDownClass(cls):
        if cls.proc:
            cls.proc.terminate()
            cls.proc.wait(timeout=10)

    # --- Cuentas y sesión -------------------------------------------------------------------------------------
    def test_01_registro_emite_cookie_de_sesion_segura(self):
        estado, datos, cab = self.registro
        self.assertEqual(estado, 201, datos)
        self.assertEqual(datos, {"usuario": self.u_ana, "nickname": "Ana"})
        cookie = "; ".join(cab.get_all("Set-Cookie") or []).lower()
        self.assertIn("httponly", cookie)
        self.assertIn("samesite=lax", cookie)
        if self.base.startswith("https://"):
            self.assertIn("secure", cookie)
        estado, sesion, _ = self.ana("GET", "/api/v1/auth/session")
        self.assertEqual(estado, 200)
        self.assertEqual({sesion["usuario"], sesion["nickname"]}, {self.u_ana, "Ana"})
        self.assertTrue(sesion["csrf"])

    def test_02_errores_siguen_el_formato_del_contrato(self):
        anonimo = Cliente(self.base, self.origen)
        estado, datos, _ = anonimo("POST", "/api/v1/auth/login", {"usuario": self.u_ana, "password": "incorrecta-xx"})
        self.assertEqual(estado, 401)
        error_del_contrato(self, datos, "INVALID_CREDENTIALS")
        estado, datos, _ = anonimo("POST", "/api/v1/auth/register",
                                   {"usuario": self.u_ana, "password": "x" * 12, "nickname": "Otra"})
        self.assertEqual(estado, 409)
        error_del_contrato(self, datos, "USER_EXISTS")
        estado, datos, _ = anonimo("GET", "/api/v1/me/profile")
        self.assertEqual(estado, 401)
        error_del_contrato(self, datos, "NO_SESSION")
        estado, datos, _ = self.ana("GET", "/api/v1/me/no-existe")
        self.assertEqual(estado, 404, datos)
        error_del_contrato(self, datos)

    def test_03_escrituras_sin_csrf_se_rechazan(self):
        estado, datos, _ = self.ana("PATCH", "/api/v1/me/profile", {"nickname": "Intrusa"}, csrf=False)
        self.assertEqual(estado, 403, datos)
        error_del_contrato(self, datos, "CSRF")
        self.assertEqual(self.ana("GET", "/api/v1/me/profile")[1]["nickname"], "Ana")

    # --- Onboarding y progreso ----------------------------------------------------------------------------------
    def test_04_onboarding_y_recuperacion_del_progreso(self):
        estado, perfil, _ = self.ana("PATCH", "/api/v1/me/profile", {"carrera": "1CMP"})
        self.assertEqual((estado, perfil["carrera"]), (200, "1CMP"), perfil)
        self.assertTrue(perfil["version_malla"])
        progreso = {"aprobadas": INGLES, "equivalencias": {"CMP 5006": "Curso externo sintético homologado"}}
        estado, datos, _ = self.ana("PUT", "/api/v1/me/passed-courses", progreso)
        self.assertEqual(estado, 200, datos)
        estado, perfil, _ = self.ana("PATCH", "/api/v1/me/profile", {"onboarding_completo": True})
        self.assertEqual((estado, perfil["onboarding_completo"]), (200, True), perfil)
        self.assertEqual(set(perfil) - {"ignoradas"}, {"nickname", "carrera", "version_malla", "ingles_exonerado",
                                                       "exoneracion_posgrado", "nivel", "onboarding_completo"})
        # Cerrar sesión y volver a entrar: todo se recupera.
        self.assertEqual(self.ana("POST", "/api/v1/auth/logout")[0], 204)
        self.assertEqual(self.ana("GET", "/api/v1/auth/session")[0], 401)
        estado, datos, _ = self.ana("POST", "/api/v1/auth/login", {"usuario": self.u_ana, "password": self.clave})
        self.assertEqual(estado, 200, datos)
        self.ana.refrescar_csrf()
        estado, datos, _ = self.ana("GET", "/api/v1/me/passed-courses")
        self.assertEqual((estado, sorted(datos["aprobadas"])), (200, INGLES))
        self.assertEqual(datos["equivalencias"], progreso["equivalencias"])
        perfil = self.ana("GET", "/api/v1/me/profile")[1]
        self.assertEqual((perfil["carrera"], perfil["onboarding_completo"]), ("1CMP", True))

    def test_05_materias_habilitadas_y_secuencia_de_ingles(self):
        estado, eleg, _ = self.ana("GET", f"/api/v1/me/eligibility?term={PERIODO}")
        self.assertEqual(estado, 200, eleg)
        por_codigo = {m["codigo"]: m for m in eleg["materias"]}
        self.assertEqual(por_codigo["ESL 0003"]["estado"], "aprobada")
        self.assertEqual(por_codigo["ESL 0004"]["estado"], "habilitada")
        self.assertEqual(por_codigo["ESL 0005"]["estado"], "bloqueada")
        self.assertIn("ESL 0004", por_codigo["ESL 0005"]["motivo"])
        self.assertEqual(por_codigo["CMP 5006"]["estado"], "aprobada", "la equivalencia cuenta como aprobada")
        self.assertTrue({"ESP 1001", "MAT 1201"} <= {c for c, m in por_codigo.items() if m["estado"] == "habilitada"})

    def test_06_codigos_fuera_de_la_malla_se_rechazan(self):
        estado, datos, _ = self.ana("PUT", "/api/v1/me/passed-courses",
                                    {"aprobadas": INGLES + ["XYZ 9999"], "equivalencias": {}})
        self.assertEqual(estado, 400, datos)
        error_del_contrato(self, datos, "UNKNOWN_COURSE")
        self.assertEqual(sorted(self.ana("GET", "/api/v1/me/passed-courses")[1]["aprobadas"]), INGLES)

    # --- Oferta, componentes y generación -----------------------------------------------------------------------
    def test_07_teoria_y_ejercicios_ligados(self):
        estado, oferta, _ = self.ana("GET", f"/api/v1/offerings?term={PERIODO}&course_code=MAT%201201")
        self.assertEqual(estado, 200, oferta)
        teoria = next(s for s in oferta["secciones"] if s["componente"] == "Teoría")
        estado, comp, _ = self.ana("GET", f"/api/v1/offerings/{PERIODO}/{teoria['nrc']}/components")
        self.assertEqual(estado, 200, comp)
        self.assertEqual(comp["vinculacion"], "compatible")
        elegidas = comp["elegida"]["secciones"]
        self.assertEqual({s["componente"] for s in elegidas}, {"Teoría", "Ejercicios"})
        self.assertTrue(set(elegidas[0]["vinculos"]) & set(elegidas[1]["vinculos"]), "deben compartir un código")

    def test_08_generacion_automatica_con_restricciones(self):
        estado, r, _ = self.ana("POST", "/api/v1/schedules/generate",
                                {"periodo": PERIODO, "requeridas": PRIMER_SEMESTRE, "dias_bloqueados": [4], "k": 3})
        self.assertEqual(estado, 200, r)
        self.assertIn(r["estado"], ("optimo", "parcial"))
        self.assertTrue(r["horarios"], r.get("estado_descripcion"))
        h = r["horarios"][0]
        self.assertEqual({m["codigo"] for m in h["materias"]}, set(PRIMER_SEMESTRE))
        self.assertFalse([x for m in h["materias"] for s in m["secciones"] for x in s["reuniones"] if x["dia"] == 4])
        mat = next(m for m in h["materias"] if m["codigo"] == "MAT 1201")
        self.assertEqual({s["componente"] for s in mat["secciones"]}, {"Teoría", "Ejercicios"})
        self.assertTrue(12 <= h["creditos"] <= 16)
        type(self).compartido["nrcs"] = h["nrcs"]

    def test_09_guardar_horario_y_separacion_de_usuarios(self):
        nrcs = self.compartido.get("nrcs")
        self.assertTrue(nrcs, "requiere test_08")
        estado, h, _ = self.ana("POST", "/api/v1/me/schedules",
                                {"nombre": "Primer semestre", "periodo": PERIODO, "nrcs": nrcs, "origen": "generado"})
        self.assertEqual(estado, 201, h)
        estado, lista, _ = self.ana("GET", "/api/v1/me/schedules")
        self.assertEqual(estado, 200)
        self.assertIn(h["id"], [x["id"] for x in lista])
        estado, det, _ = self.ana("GET", f"/api/v1/me/schedules/{h['id']}")
        self.assertEqual((estado, det["detalle"]["valido"]), (200, True), det)
        # Otro usuario: 404 (no 403) y sin efecto.
        estado, datos, _ = self.beto("GET", f"/api/v1/me/schedules/{h['id']}")
        self.assertEqual(estado, 404, datos)
        self.assertEqual(self.beto("DELETE", f"/api/v1/me/schedules/{h['id']}")[0], 404)
        self.assertEqual(self.beto("GET", "/api/v1/me/passed-courses")[1]["aprobadas"], [])
        self.assertEqual(self.beto("GET", "/api/v1/me/schedules")[1], [])
        self.assertEqual(self.ana("GET", f"/api/v1/me/schedules/{h['id']}")[0], 200)
        # Un horario inválido no se guarda.
        estado, datos, _ = self.ana("POST", "/api/v1/me/schedules",
                                    {"nombre": "Malo", "periodo": PERIODO, "nrcs": nrcs + nrcs[:1], "origen": "manual"})
        self.assertEqual(estado, 422, datos)
        self.assertEqual(self.ana("DELETE", f"/api/v1/me/schedules/{h['id']}")[0], 204)

    def test_10_preferencias(self):
        pref = {"free_day": 4, "minimize_days": False, "minimize_gaps": True, "preferred_ranges": [],
                "avoided_ranges": [{"dia": 0, "inicio": "07:00", "fin": "08:30"}], "dias_bloqueados": [5],
                "profesores_preferidos": [], "profesores_evitar": [], "creditos_min": 12, "creditos_max": 15, "k": 4}
        estado, datos, _ = self.ana("PUT", "/api/v1/me/preferences", pref)
        self.assertEqual(estado, 200, datos)
        self.assertEqual(self.ana("GET", "/api/v1/me/preferences")[1], pref)
        estado, datos, _ = self.ana("PUT", "/api/v1/me/preferences", dict(pref, creditos_min=16, creditos_max=12))
        self.assertIn(estado, (400, 422), datos)
        error_del_contrato(self, datos)
        self.assertEqual(self.ana("GET", "/api/v1/me/preferences")[1], pref)

    # --- Asistente -------------------------------------------------------------------------------------------
    def test_11_asistente(self):
        estado, faq, _ = self.ana("GET", "/api/v1/assistant/faq")
        self.assertEqual(estado, 200, faq)
        self.assertGreaterEqual(len(faq["preguntas"]), 10)
        estado, datos, _ = self.ana("POST", "/api/v1/assistant/messages", {"mensaje": "hola"}, csrf=False)
        self.assertEqual(estado, 403, datos)
        estado, datos, _ = self.ana("POST", "/api/v1/assistant/messages",
                                    {"mensaje": "¿Por qué no puedo tomar inglés 5?"})
        self.assertEqual(estado, 200, datos)
        self.assertIn("ESL 0004", datos["respuesta"]["texto"])

    # --- Cambio de carrera --------------------------------------------------------------------------------------
    def test_12_cambio_de_carrera_limpia_codigos(self):
        self.ana("PUT", "/api/v1/me/passed-courses", {"aprobadas": INGLES + ["CMP 1001"], "equivalencias": {}})
        estado, perfil, _ = self.ana("PATCH", "/api/v1/me/profile", {"carrera": "1MAC"})
        self.assertEqual((estado, perfil["carrera"]), (200, "1MAC"), perfil)
        self.assertIn("CMP 1001", perfil["ignoradas"])
        aprobadas = self.ana("GET", "/api/v1/me/passed-courses")[1]["aprobadas"]
        self.assertNotIn("CMP 1001", aprobadas)
        self.assertTrue(set(INGLES) <= set(aprobadas))

    # --- Límite de intentos (al final: deja la IP bloqueada un minuto) -----------------------------------------
    def test_13_limite_de_intentos_de_login(self):
        anonimo = Cliente(self.base, self.origen)
        usuario = "acep.limite." + secrets.token_hex(3)
        estados = [anonimo("POST", "/api/v1/auth/login", {"usuario": usuario, "password": "incorrecta-xx"})[0]
                   for _ in range(11)]
        self.assertIn(429, estados, estados)


if __name__ == "__main__":
    unittest.main(verbosity=2)
