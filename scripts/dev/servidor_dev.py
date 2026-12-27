"""ADAPTADOR DE PRUEBA — SOLO DESARROLLO. No es el backend del producto.

Sirve ``public/`` y una API en memoria que sigue ``docs/contratos_paa.md``, para
desarrollar y probar la web mientras I2 implementa la API real (FastAPI +
PostgreSQL). Las cuentas son sintéticas, viven en memoria y se pierden al
reiniciar. Solo escucha en 127.0.0.1 y exige ``USFQ_DEV=1``.

    USFQ_DEV=1 python scripts/dev/servidor_dev.py --puerto 8780
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import mimetypes
import os
import re
import secrets
import sys
import threading
import time
import uuid
from datetime import UTC, datetime
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from api import perfil_doble  # noqa: E402
from services import ErrorServicio, ServicioAcademico  # noqa: E402
from services.asistente.asistente import Asistente, contexto_desde_perfil, preguntas_frecuentes  # noqa: E402
from services.plan_carrera import planificar  # noqa: E402

PUBLICO = RAIZ / "public"
COOKIE = "usfq_dev_sesion"
USUARIO_RE = re.compile(r"^[a-z0-9._-]{3,40}$")
PREFERENCIAS_BASE = {"free_day": None, "minimize_days": False, "minimize_gaps": True, "preferred_ranges": [],
                     "avoided_ranges": [], "dias_bloqueados": [], "profesores_preferidos": [],
                     "profesores_evitar": [], "creditos_min": 12, "creditos_max": 16, "k": 5}


def _hora_valida(x) -> bool:
    return isinstance(x, str) and len(x) == 5 and x[2] == ":" and x[:2].isdigit() and x[3:].isdigit() \
        and int(x[:2]) < 24 and int(x[3:]) < 60


def validar_preferencias(p: dict) -> None:
    """Tipos y rangos de `Preferencias` (docs/contratos_paa.md); 422 INVALID_PREFERENCES si no cumplen."""
    def entero(v, a, b):
        return isinstance(v, int) and not isinstance(v, bool) and a <= v <= b

    def rangos(v):
        return isinstance(v, list) and len(v) <= 50 and all(
            isinstance(r, dict) and set(r) == {"dia", "inicio", "fin"} and entero(r["dia"], 0, 6)
            and _hora_valida(r["inicio"]) and _hora_valida(r["fin"]) and r["inicio"] < r["fin"] for r in v)

    def nombres(v):
        return isinstance(v, list) and len(v) <= 50 and all(isinstance(x, str) and 0 < len(x) <= 120 for x in v)

    ok = ((p["free_day"] is None or entero(p["free_day"], 0, 6))
          and all(isinstance(p[k], bool) for k in ("minimize_days", "minimize_gaps"))
          and rangos(p["preferred_ranges"]) and rangos(p["avoided_ranges"])
          and isinstance(p["dias_bloqueados"], list) and all(entero(d, 0, 6) for d in p["dias_bloqueados"])
          and nombres(p["profesores_preferidos"]) and nombres(p["profesores_evitar"])
          and entero(p["creditos_min"], 12, 16) and entero(p["creditos_max"], 12, 16)
          and p["creditos_min"] <= p["creditos_max"] and entero(p["k"], 1, 50))
    if not ok:
        raise ErrorApi(422, "INVALID_PREFERENCES", "preferencias fuera de los rangos del contrato")


class ErrorApi(Exception):
    def __init__(self, estado: int, codigo: str, mensaje: str, extra: dict | None = None):
        super().__init__(mensaje)
        self.estado, self.codigo, self.mensaje, self.extra = estado, codigo, mensaje, extra or {}


def _hash(password: str, sal: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=sal, n=2 ** 14, r=8, p=1)


class Almacen:
    """Estado en memoria: usuarios, perfiles, progreso, preferencias y horarios."""

    def __init__(self):
        self.bloqueo = threading.Lock()
        self.usuarios: dict[str, dict] = {}
        self.sesiones: dict[str, dict] = {}
        self.intentos: dict[str, list[float]] = {}
        self.reportes: list[dict] = []


def _doble(datos):
    segunda = datos.get("segunda_carrera")
    cursos = datos.get("aprobadas_segunda", [])
    if (not isinstance(cursos, list) or len(cursos) > 300
            or not all(isinstance(c, str) and 1 <= len(c) <= 40 for c in cursos)
            or (segunda is None and cursos)
            or (segunda is not None and (not isinstance(segunda, str)
                                         or not re.fullmatch(r"[0-9][A-Z0-9]{2,5}", segunda)))):
        raise ErrorApi(422, "INVALID_INPUT", "Revisa la segunda carrera y sus aprobadas.")
    if segunda is None:
        return {}
    return {"segunda_carrera": segunda, "aprobadas_segunda": sorted(set(cursos))}


class Api:
    def __init__(self, servicio: ServicioAcademico):
        self.s = servicio
        self.db = Almacen()
        self._clave_puntaje = secrets.token_bytes(32)
        self.periodo_actual = next(iter(servicio.catalogo.periodos))
        self.asistente = Asistente(servicio)

    # ---------------------------------------------------------------- sesión
    def _sesion(self, token: str | None) -> dict:
        ses = self.db.sesiones.get(token or "")
        if not ses:
            raise ErrorApi(401, "NO_SESSION", "inicia sesión")
        return ses

    def _usuario(self, token: str | None) -> dict:
        return self.db.usuarios[self._sesion(token)["usuario"]]

    def _limitar(self, clave: str, maximo: int = 10):
        ahora = time.time()
        lista = [t for t in self.db.intentos.get(clave, []) if ahora - t < 60]
        if len(lista) >= maximo:
            raise ErrorApi(429, "TOO_MANY_ATTEMPTS", "demasiados intentos; espera un minuto")
        lista.append(ahora)
        self.db.intentos[clave] = lista

    def registrar(self, cuerpo: dict) -> tuple[dict, str]:
        usuario = str(cuerpo.get("usuario", "")).strip().lower()
        password = str(cuerpo.get("password", ""))
        nickname = str(cuerpo.get("nickname", "")).strip()
        if not USUARIO_RE.match(usuario):
            raise ErrorApi(400, "INVALID_USER", "usuario: 3 a 40 caracteres a-z, 0-9, punto, guion o guion bajo")
        if len(password) < 10:
            raise ErrorApi(400, "WEAK_PASSWORD", "la contraseña debe tener al menos 10 caracteres")
        if not 3 <= len(nickname) <= 20:
            raise ErrorApi(400, "INVALID_NICKNAME", "el nickname debe tener entre 3 y 20 caracteres")
        with self.db.bloqueo:
            if usuario in self.db.usuarios:
                raise ErrorApi(409, "USER_EXISTS", "ese usuario ya existe")
            sal = secrets.token_bytes(16)
            self.db.usuarios[usuario] = {
                "usuario": usuario, "sal": sal, "hash": _hash(password, sal),
                "perfil": {"nickname": nickname, "carrera": None, "version_malla": None, "ingles_exonerado": 0,
                           "exoneracion_posgrado": False, "nivel": None, "onboarding_completo": False},
                "aprobadas": [], "equivalencias": {}, "preferencias": dict(PREFERENCIAS_BASE), "horarios": {}}
        return self._abrir(usuario)

    def entrar(self, cuerpo: dict, ip: str) -> tuple[dict, str]:
        usuario = str(cuerpo.get("usuario", "")).strip().lower()
        self._limitar("ip:" + ip)
        self._limitar("u:" + usuario)
        u = self.db.usuarios.get(usuario)
        if not u or not hmac.compare_digest(u["hash"], _hash(str(cuerpo.get("password", "")), u["sal"])):
            raise ErrorApi(401, "INVALID_CREDENTIALS", "usuario o contraseña incorrectos")
        return self._abrir(usuario)

    def _abrir(self, usuario: str) -> tuple[dict, str]:
        token = secrets.token_urlsafe(32)
        self.db.sesiones[token] = {"usuario": usuario, "csrf": secrets.token_urlsafe(16), "creada": time.time()}
        u = self.db.usuarios[usuario]
        return {"usuario": usuario, "nickname": u["perfil"]["nickname"]}, token

    # ---------------------------------------------------------------- rutas
    def manejar(self, metodo: str, ruta: str, query: dict, cuerpo: dict | None, token: str | None,
                csrf: str | None, ip: str):
        """Devuelve (estado, json, cookie_nueva | "" para borrar | None)."""
        q = {k: v[-1] for k, v in query.items()}
        if ruta == "/api/v1/auth/register" and metodo == "POST":
            datos, nuevo = self.registrar(cuerpo or {})
            return 201, datos, nuevo
        if ruta == "/api/v1/auth/login" and metodo == "POST":
            datos, nuevo = self.entrar(cuerpo or {}, ip)
            return 200, datos, nuevo
        if ruta == "/api/v1/auth/session" and metodo == "GET":
            ses = self._sesion(token)
            u = self.db.usuarios[ses["usuario"]]
            return 200, {"usuario": u["usuario"], "nickname": u["perfil"]["nickname"], "csrf": ses["csrf"]}, None
        if ruta == "/api/v1/auth/logout" and metodo == "POST":
            self.db.sesiones.pop(token or "", None)
            return 204, None, ""
        # Catálogo (sin sesión)
        if ruta == "/api/v1/careers" and metodo == "GET":
            return 200, self.s.carreras(), None
        if ruta == "/api/v1/careers/coverage" and metodo == "GET":
            from services.cohortes import cobertura
            return 200, cobertura(self.s.catalogo, q.get("term", self.periodo_actual)), None
        m = re.fullmatch(r"/api/v1/careers/([^/]+)/curriculum", ruta)
        if m and metodo == "GET":
            return 200, self.s.malla(m.group(1)), None
        m = re.fullmatch(r"/api/v1/careers/([^/]+)/curriculum/cohorts/([^/]+)", ruta)
        if m and metodo == "GET":
            from api.cohortes import consultar
            return 200, consultar(self.s, *m.groups()), None
        m = re.fullmatch(r"/api/v1/careers/([^/]+)/courses/([^/]+)/prerequisites", ruta)
        if m and metodo == "GET":
            return 200, self.s.prerrequisitos(m.group(1), m.group(2)), None
        if ruta == "/api/v1/offerings" and metodo == "GET":
            return 200, self.s.oferta(q.get("term", self.periodo_actual), q.get("course_code"), q.get("career"),
                                      q.get("instructor")), None
        if ruta == "/api/v1/instructors" and metodo == "GET":
            return 200, self.s.profesores(q.get("term", self.periodo_actual), q.get("q"), q.get("course_code")), None
        m = re.fullmatch(r"/api/v1/offerings/([^/]+)/([^/]+)/components", ruta)
        if m and metodo == "GET":
            sel = [x for x in q.get("selected", "").split(",") if x]
            u = self._usuario(token) if token in self.db.sesiones else None
            if u and u["perfil"]["carrera"]:
                p = u["perfil"]  # con sesión: carrera y progreso del perfil, nunca de la URL
                return 200, self.s.componentes(m.group(1), p["carrera"], m.group(2), sel, nivel=p["nivel"],
                                               aprobadas=u["aprobadas"], ingles_exonerado=p["ingles_exonerado"],
                                               exoneracion_posgrado=p["exoneracion_posgrado"],
                                               equivalencias=u["equivalencias"]), None
            if not q.get("career"):  # sin sesión la carrera es obligatoria (no se asume 1CMP)
                raise ErrorApi(422, "UNKNOWN_CAREER", "indica la carrera")
            return 200, self.s.componentes(m.group(1), q["career"], m.group(2), sel), None

        # Asistente: las preguntas frecuentes funcionan sin sesión; con sesión usa el perfil.
        if ruta == "/api/v1/assistant/faq" and metodo == "GET":
            return 200, {"preguntas": preguntas_frecuentes(self.asistente.base)}, None
        if ruta == "/api/v1/assistant/messages" and metodo == "POST":
            u = self.db.usuarios[self.db.sesiones[token]["usuario"]] if token in self.db.sesiones else None
            if u is not None and (not csrf or csrf != self.db.sesiones[token]["csrf"]):
                raise ErrorApi(403, "CSRF", "falta o no coincide el token CSRF")
            self._limitar("asistente:" + (u["usuario"] if u else ip), 30)
            ctx = None
            if u is not None and u["perfil"]["carrera"]:
                horarios = [h for h in u["horarios"].values() if "segunda_carrera" not in h]
                ctx = contexto_desde_perfil(u["perfil"], u["aprobadas"], u["equivalencias"], u["preferencias"],
                                            horarios, self.periodo_actual)
            cuerpo = cuerpo if isinstance(cuerpo, dict) else {}
            conversacion = cuerpo.get("conversacion")
            if conversacion is not None and (not isinstance(conversacion, dict)
                                             or len(json.dumps(conversacion)) > 4000):
                raise ErrorApi(400, "INVALID_INPUT", "conversación inválida")
            return 200, {"respuesta": self.asistente.responder(cuerpo.get("mensaje"), ctx, conversacion)}, None

        if ruta == "/api/v1/auth/recover" and metodo == "POST":
            return self._recuperar(cuerpo or {}, ip)

        if ruta.startswith("/api/v1/visitor/") and metodo == "POST":
            return self._visita(ruta.removeprefix("/api/v1/visitor/"), cuerpo, ip)

        # Rutas con sesión
        u = self._usuario(token)
        if metodo in {"POST", "PUT", "PATCH", "DELETE"}:
            if not csrf or csrf != self.db.sesiones[token]["csrf"]:
                raise ErrorApi(403, "CSRF", "falta o no coincide el token CSRF")
        perfil = u["perfil"]
        cuenta = self._cuenta(metodo, ruta, cuerpo or {}, token, u, ip)
        if cuenta is not None:
            return cuenta
        admin = self._admin(metodo, ruta, q, cuerpo if isinstance(cuerpo, dict) else {}, u)
        if admin is not None:
            return admin
        m = re.fullmatch(r"/api/v1/me/semesters/([^/]+)", ruta)
        if m and metodo in {"GET", "PUT"}:
            from domain.semestre import vacio, validar
            t = m.group(1)
            if t not in self.s.catalogo.periodos:
                raise ErrorApi(404, "UNKNOWN_TERM", "Período desconocido.")
            registros = u.setdefault("semestres", {})
            actual = registros.get(t, vacio())
            if metodo == "GET":
                return 200, actual, None
            try:
                validar(cuerpo)
            except ValueError:
                raise ErrorApi(422, "INVALID_INPUT", "Revisa el semestre.") from None
            if actual["revision"] != cuerpo["revision"]:
                raise ErrorApi(409, "SEMESTER_CHANGED", "El semestre cambió en otra pestaña.")
            registros[t] = dict(cuerpo, revision=actual["revision"] + 1)
            return 200, registros[t], None
        if ruta == "/api/v1/me/second-career" and metodo in {"GET", "PUT"}:
            if metodo == "PUT":
                self._limitar("perfil_doble:" + u["usuario"], 60)
            with self.db.bloqueo:
                actual = u.get("perfil_doble", perfil_doble.vacio())
                if metodo == "PUT":
                    try:
                        perfil_doble.validar(cuerpo)
                        actual = perfil_doble.actualizar(perfil["carrera"], actual, cuerpo, self.s)
                    except ErrorServicio as exc:
                        raise ErrorApi(exc.estado_http, exc.codigo, exc.mensaje) from None
                    u["perfil_doble"] = actual
                return 200, perfil_doble.consultar(perfil["carrera"], actual, self.s), None
        if ruta == "/api/v1/me/profile":
            if metodo == "GET":
                return 200, perfil, None
            if metodo == "PATCH":
                cambios = dict(cuerpo or {})
                ignoradas = []
                if "carrera" in cambios and cambios["carrera"] is None:
                    cambios["version_malla"] = None
                    ignoradas = sorted({*u["aprobadas"], *u["equivalencias"]})
                    u["aprobadas"], u["equivalencias"] = [], {}
                    cambios["onboarding_completo"] = False
                elif "carrera" in cambios:
                    carrera = cambios["carrera"]
                    malla = self.s.malla(carrera)  # valida la carrera
                    cambios["version_malla"] = malla["version"]
                    codigos = {x["codigo"] for x in malla["materias"]}
                    # Igual que la API real: lo que no aplica a la nueva malla se conserva como historial.
                    ignoradas = sorted({c for c in [*u["aprobadas"], *u["equivalencias"]] if c not in codigos})
                with self.db.bloqueo:
                    if cambios.get("carrera", perfil["carrera"]) != perfil["carrera"] and "perfil_doble" in u:
                        u["perfil_doble"]["segunda_carrera"] = None
                        u["perfil_doble"]["revision"] += 1
                    for k in ("nickname", "carrera", "version_malla", "ingles_exonerado", "exoneracion_posgrado",
                              "nivel", "onboarding_completo"):
                        if k in cambios:
                            perfil[k] = cambios[k]
                if not isinstance(perfil["ingles_exonerado"], int) or not 0 <= perfil["ingles_exonerado"] <= 7:
                    raise ErrorApi(400, "INVALID_PROFILE", "ingles_exonerado debe estar entre 0 y 7")
                return 200, dict(perfil, ignoradas=ignoradas), None
        if ruta == "/api/v1/me/passed-courses":
            codigos = ({x["codigo"] for x in self.s.malla(perfil["carrera"])["materias"]}
                       if perfil["carrera"] else None)
            if metodo == "GET":
                if codigos is None:
                    return 200, {"aprobadas": u["aprobadas"], "equivalencias": u["equivalencias"]}, None
                respuesta = {"aprobadas": [c for c in u["aprobadas"] if c in codigos],
                             "equivalencias": {k: v for k, v in u["equivalencias"].items() if k in codigos}}
                historial = {"aprobadas": [c for c in u["aprobadas"] if c not in codigos],
                             "equivalencias": {k: v for k, v in u["equivalencias"].items() if k not in codigos}}
                if historial["aprobadas"] or historial["equivalencias"]:
                    respuesta["historial"] = historial
                return 200, respuesta, None
            if metodo == "PATCH":
                datos = cuerpo or {}
                filas = datos.get("aprobadas") if isinstance(datos, dict) else None
                if (not isinstance(filas, list) or not 1 <= len(filas) <= 300 or set(datos) != {"carrera", "aprobadas"}
                        or any(not isinstance(c, str) or not 1 <= len(c) <= 64 or "\x00" in c for c in filas)):
                    raise ErrorApi(422, "INVALID_INPUT", "Revisa los códigos del archivo.")
                with self.db.bloqueo:
                    if not perfil["carrera"] or datos["carrera"] != perfil["carrera"]:
                        raise ErrorApi(409, "CURRICULUM_MISMATCH", "Recarga tu malla antes de importar.")
                    validas = {x["codigo"] for x in self.s.malla(perfil["carrera"])["materias"] if not x["marcador"]}
                    if not set(filas) <= validas:
                        raise ErrorApi(400, "UNKNOWN_COURSE", "La materia no pertenece a la malla.")
                    nuevas = set(filas).difference(u["aprobadas"], u["equivalencias"])
                    u["aprobadas"].extend(sorted(nuevas))
                    return 200, {"agregadas": len(nuevas)}, None
            if metodo == "PUT":
                if not perfil["carrera"]:
                    raise ErrorApi(409, "NO_CAREER", "elige tu carrera primero")
                aprobadas = list(dict.fromkeys((cuerpo or {}).get("aprobadas", [])))
                equivalencias = dict((cuerpo or {}).get("equivalencias", {}))
                malos = [c for c in aprobadas + list(equivalencias) if c not in codigos]
                if malos:
                    raise ErrorApi(400, "UNKNOWN_COURSE", f"no están en la malla: {', '.join(malos)}")
                # Solo se reemplaza lo de la malla actual; el historial de otra carrera se conserva.
                u["aprobadas"] = aprobadas + [c for c in u["aprobadas"] if c not in codigos]
                u["equivalencias"] = {**{k: v for k, v in u["equivalencias"].items() if k not in codigos},
                                      **equivalencias}
                return 200, {"aprobadas": aprobadas, "equivalencias": equivalencias}, None
        if ruta == "/api/v1/me/eligibility" and metodo == "GET":
            self._requiere_carrera(perfil)
            return 200, self.s.elegibilidad(perfil["carrera"], u["aprobadas"], perfil["ingles_exonerado"],
                                            perfil["exoneracion_posgrado"], u["equivalencias"],
                                            q.get("term", self.periodo_actual)), None
        if ruta == "/api/v1/schedules/eligibility" and metodo == "POST":
            self._requiere_carrera(perfil)
            if (not isinstance(cuerpo, dict) or set(cuerpo) - {"periodo", "segunda_carrera", "aprobadas_segunda"}
                    or not isinstance(cuerpo.get("periodo"), str) or not 1 <= len(cuerpo["periodo"]) <= 40):
                raise ErrorApi(422, "INVALID_INPUT", "Revisa el período y las carreras.")
            return 200, self.s.elegibilidad(perfil["carrera"], u["aprobadas"], perfil["ingles_exonerado"],
                                            perfil["exoneracion_posgrado"], u["equivalencias"],
                                            cuerpo["periodo"], **_doble(cuerpo)), None
        if ruta == "/api/v1/me/primary-schedule" and metodo in {"GET", "PUT"}:
            if metodo == "PUT":
                if not isinstance(cuerpo, dict) or set(cuerpo) != {"id"}:
                    raise ErrorApi(422, "INVALID_INPUT", "Revisa el horario seleccionado.")
                elegido = cuerpo["id"]
                if elegido is not None:
                    try:
                        elegido = str(uuid.UUID(str(elegido)))
                    except ValueError:
                        raise ErrorApi(422, "INVALID_INPUT", "Revisa el horario seleccionado.") from None
                    if elegido not in u["horarios"]:
                        raise ErrorApi(404, "NOT_FOUND", "No existe ese horario.")
                u["principal"] = elegido
            return 200, {"id": u.get("principal")}, None
        if ruta == "/api/v1/me/preferences":
            if metodo == "GET":
                return 200, u["preferencias"], None
            if metodo == "PUT":
                nuevas = dict(PREFERENCIAS_BASE)
                nuevas.update({k: v for k, v in (cuerpo or {}).items() if k in PREFERENCIAS_BASE})
                validar_preferencias(nuevas)
                u["preferencias"] = nuevas
                return 200, nuevas, None
        if ruta == "/api/v1/me/schedules":
            if metodo == "GET":
                horarios = sorted(u["horarios"].values(), key=lambda h: h["creado"], reverse=True)
                return 200, [self._resumen(h, perfil) for h in horarios], None
            if metodo == "POST":
                self._requiere_carrera(perfil)
                c = cuerpo or {}
                nombre = str(c.get("nombre", "")).strip()[:60] or "Mi horario"
                periodo = str(c.get("periodo", self.periodo_actual))
                nrcs = [str(n) for n in c.get("nrcs", [])]
                doble = _doble(c)
                v = self._validar(u, periodo, nrcs, **doble)
                simulado = c.get("simulacion") is True and bool(v["problemas"]) and all(
                    problema["tipo"] == "sin_cupo" for problema in v["problemas"])
                if not v["valido"] and not simulado:
                    raise ErrorApi(422, "INVALID_SCHEDULE", "el horario tiene problemas", {"problemas": v["problemas"]})
                prueba = c.get("comprobante_puntaje")
                if prueba is not None:
                    if (not doble or c.get("origen") != "generado" or c.get("puntaje") is None
                            or not isinstance(prueba, str) or not re.fullmatch(r"[0-9a-f]{64}", prueba)
                            or not hmac.compare_digest(
                                prueba, self._comprobante(u, periodo, nrcs, c["puntaje"], doble))):
                        raise ErrorApi(422, "INVALID_INPUT", "El comprobante no corresponde a este horario.")
                h = {"id": str(uuid.uuid4()), "nombre": nombre, "periodo": periodo, "nrcs": nrcs,
                     "origen": "generado" if c.get("origen") == "generado" else "manual",
                     "puntaje": c.get("puntaje"), "simulacion": simulado, "creado": datetime.now(UTC).isoformat()}
                if doble:
                    h.update(carrera=perfil["carrera"], **doble)
                    if prueba is None:
                        h["puntaje"] = None
                u["horarios"][h["id"]] = h
                return 201, self._resumen(h, perfil), None
        m = re.fullmatch(r"/api/v1/me/schedules/([0-9a-f-]+)", ruta)
        if m:
            h = u["horarios"].get(m.group(1))
            if not h:
                raise ErrorApi(404, "NOT_FOUND", "no existe ese horario")
            if metodo == "GET":
                resumen = self._resumen(h, perfil)
                detalle = None if resumen.get("historico") else self._validar(u, h["periodo"], h["nrcs"], **_doble(h))
                return 200, dict(resumen, detalle=detalle), None
            if metodo == "DELETE":
                del u["horarios"][h["id"]]
                if u.get("principal") == h["id"]:
                    u["principal"] = None
                return 204, None, None
        if ruta == "/api/v1/schedules/validate" and metodo == "POST":
            c = cuerpo or {}
            periodo = str(c.get("periodo", self.periodo_actual))
            return 200, self._validar(u, periodo, c.get("nrcs", []), **_doble(c)), None
        if ruta == "/api/v1/schedules/generate" and metodo == "POST":
            return self._generar(u, cuerpo)
        raise ErrorApi(404, "NOT_FOUND", f"ruta desconocida: {metodo} {ruta}")

    @staticmethod
    def _resumen(h, perfil):
        resumen = {k: v for k, v in h.items() if k != "detalle"}
        if "segunda_carrera" in h:
            resumen["historico"] = h["carrera"] != perfil["carrera"]
        return resumen

    def _comprobante(self, u, periodo, nrcs, puntaje, doble):
        datos = [u["usuario"], periodo, sorted(nrcs), puntaje, u["perfil"]["carrera"],
                 doble["segunda_carrera"], doble["aprobadas_segunda"]]
        return hmac.new(self._clave_puntaje, json.dumps(datos).encode(), hashlib.sha256).hexdigest()

    def _generar(self, u, cuerpo):
        perfil = u["perfil"]
        self._requiere_carrera(perfil)
        c = dict(u["preferencias"])
        c.update(cuerpo or {})
        pref = {k: c[k] for k in ("free_day", "minimize_days", "minimize_gaps", "preferred_ranges",
                                  "avoided_ranges") if c.get(k) is not None}
        doble = _doble(c)
        periodo = str(c.get("periodo", self.periodo_actual))
        resultado = self.s.generar_horarios(
            periodo, perfil["carrera"], u["aprobadas"], **doble,
            requeridas=c.get("requeridas", []), opcionales=[tuple(x) if isinstance(x, list) else x
                                                             for x in c.get("opcionales", [])],
            excluidos=c.get("excluidos", []), franjas_bloqueadas=c.get("franjas_bloqueadas", []),
            fijados=c.get("fijados", []), dias_bloqueados=c.get("dias_bloqueados", []),
            preferencias=pref, profesores_preferidos=c.get("profesores_preferidos"),
            profesores_evitar=c.get("profesores_evitar"), creditos_min=int(c.get("creditos_min", 12)),
            creditos_max=int(c.get("creditos_max", 16)), k=int(c.get("k", 5)),
            metodo=c.get("metodo", "branch_and_bound"), incluir_llenas=bool(c.get("incluir_llenas", False)),
            ingles_exonerado=perfil["ingles_exonerado"], exoneracion_posgrado=perfil["exoneracion_posgrado"],
            equivalencias=u["equivalencias"], nivel=perfil["nivel"],
            hora_entrada=c.get("hora_entrada"), hora_salida=c.get("hora_salida"),
            modo_horario=c.get("modo_horario", "obligatorio"), modo_profesores=c.get("modo_profesores"),
            diversidad=bool(c.get("diversidad", False)),
            tiempo_maximo_ms=min(max(int(c.get("tiempo_maximo_ms", 8000)), 500), 10000))
        if doble and "usuario" in u:
            for h in resultado["horarios"]:
                h["comprobante_puntaje"] = self._comprobante(u, periodo, h["nrcs"], h["puntaje"], doble)
        return 200, resultado, None

    def _visita(self, accion, cuerpo, ip):
        self._limitar("visitante:" + ip, 60)
        campos = {"eligibility": None, "validate": "seleccion", "generate": "solicitud", "projection": "parametros"}
        if accion not in campos:
            raise ErrorApi(404, "NOT_FOUND", "Operación de visita desconocida.")
        campo = campos[accion]
        invalido = ErrorApi(422, "INVALID_INPUT", "Revisa los datos de la visita.")
        permitidos = {"perfil", campo} if campo else {"perfil", "segunda_carrera", "aprobadas_segunda"}
        if not isinstance(cuerpo, dict) or set(cuerpo) - permitidos:
            raise invalido
        p = cuerpo.get("perfil")
        opciones = cuerpo.get(campo, {})
        if not isinstance(p, dict) or not isinstance(opciones, dict) or set(p) - {
            "carrera", "aprobadas", "ingles_exonerado", "exoneracion_posgrado", "nivel"
        }:
            raise invalido
        perfil = {"ingles_exonerado": 0, "exoneracion_posgrado": False, "nivel": None, **p}
        materias = perfil.pop("aprobadas", [])
        if (not isinstance(materias, list) or len(materias) > 300 or
                not all(isinstance(m, str) and 0 < len(m) <= 40 for m in materias) or
                not isinstance(p.get("carrera"), str) or p["carrera"] not in self.s.catalogo.mallas or
                not isinstance(perfil["ingles_exonerado"], int) or perfil["ingles_exonerado"] not in range(8) or
                not isinstance(perfil["exoneracion_posgrado"], bool)):
            raise invalido
        u = {"perfil": perfil, "aprobadas": materias, "equivalencias": {}, "preferencias": {}}
        if accion == "generate":
            self._limitar("generar-visita:" + ip, 5)
            return self._generar(u, opciones)
        if accion == "validate":
            periodo = str(opciones.get("periodo", self.periodo_actual))
            return 200, self._validar(u, periodo, opciones.get("nrcs", []), **_doble(opciones)), None
        if accion == "projection":
            return 200, self._proyectar(u, opciones), None
        return 200, self.s.elegibilidad(p["carrera"], materias, perfil["ingles_exonerado"],
                                        perfil["exoneracion_posgrado"], {}, self.periodo_actual, **_doble(cuerpo)), None

    # ---------------------------------------------------------------- cuentas (mismo contrato que api/cuentas.py)
    @staticmethod
    def _sid(token: str) -> str:
        return hashlib.sha256(("sesion-dev:" + token).encode()).hexdigest()[:20]

    def _clave_valida(self, u, password, ip):
        self._limitar("clave:" + u["usuario"])
        if not hmac.compare_digest(u["hash"], _hash(str(password or ""), u["sal"])):
            raise ErrorApi(401, "INVALID_CREDENTIALS", "Usuario o contraseña incorrectos.")

    def _recuperar(self, cuerpo, ip):
        usuario = str(cuerpo.get("usuario", "")).strip().lower()
        self._limitar("ip:" + ip)
        self._limitar("u:" + usuario)
        u = self.db.usuarios.get(usuario)
        rec = (u or {}).get("recuperacion") or {}
        codigo = re.sub(r"[\s-]", "", str(cuerpo.get("codigo", ""))).upper()
        nueva = str(cuerpo.get("nueva", ""))
        if len(nueva) < 10:
            raise ErrorApi(422, "INVALID_INPUT", "Revisa los datos ingresados.")
        if not u or not rec.get("verificada") or rec["codigos"].get(codigo) is not False:
            raise ErrorApi(401, "INVALID_RECOVERY", "Usuario o código de recuperación incorrectos.")
        rec["codigos"][codigo] = True
        u["sal"] = secrets.token_bytes(16)
        u["hash"] = _hash(nueva, u["sal"])
        for t in [t for t, ses in self.db.sesiones.items() if ses["usuario"] == usuario]:
            del self.db.sesiones[t]
        datos, token = self._abrir(usuario)
        datos["codigos_restantes"] = sum(not usado for usado in rec["codigos"].values())
        return 200, datos, token

    # ---------------------------------------------------------------- panel de administración y reportes
    def _es_admin(self, u) -> bool:
        return u["usuario"] in {x.strip().lower() for x in os.environ.get("USFQ_DEV_ADMINS", "").split(",") if x}

    @staticmethod
    def _reporte_publico(r, propio=False):
        d = {k: v for k, v in r.items() if k != "usuario"}
        if not propio and not d.get("nota"):
            d.pop("nota", None)
        return d

    def _admin(self, metodo, ruta, q, cuerpo, u):
        ahora = datetime.now(UTC).isoformat()
        if ruta == "/api/v1/me/reports" and metodo == "POST":
            if cuerpo.get("tipo") not in ("materia", "requisito", "horario", "experiencia", "otro") or \
                    not 5 <= len(str(cuerpo.get("mensaje", "")).strip()) <= 1000:
                raise ErrorApi(422, "INVALID_INPUT", "Revisa los datos ingresados.")
            self._limitar("reporte:" + u["usuario"], 3)
            r = {"id": len(self.db.reportes) + 1, "usuario": u["usuario"], "tipo": cuerpo["tipo"],
                 "carrera": cuerpo.get("carrera") or None, "materia": cuerpo.get("materia") or None,
                 "nrc": cuerpo.get("nrc") or None, "mensaje": str(cuerpo["mensaje"]).strip(), "estado": "abierto",
                 "nota": "", "creado": ahora, "actualizado": ahora}
            self.db.reportes.append(r)
            return 201, self._reporte_publico(r, True), None
        if ruta == "/api/v1/me/reports" and metodo == "GET":
            mios = [self._reporte_publico(r, True) for r in reversed(self.db.reportes) if r["usuario"] == u["usuario"]]
            return 200, {"disponible": True, "reportes": mios}, None
        if ruta == "/api/v1/admin/status" and metodo == "GET":
            return 200, {"admin": self._es_admin(u), "disponible": True}, None
        if not ruta.startswith("/api/v1/admin/"):
            return None
        if not self._es_admin(u):
            raise ErrorApi(403, "FORBIDDEN", "No tienes permiso para esta sección.")
        auditoria = self.db.__dict__.setdefault("auditoria", [])
        if ruta == "/api/v1/admin/overview" and metodo == "GET":
            secciones = self.s._periodo(self.periodo_actual).secciones
            por_carrera = {}
            for x in self.db.usuarios.values():
                if x["perfil"]["carrera"]:
                    por_carrera[x["perfil"]["carrera"]] = por_carrera.get(x["perfil"]["carrera"], 0) + 1
            visibles = [{"carrera": k, "estudiantes": n} for k, n in sorted(por_carrera.items()) if n >= 5]
            otras = sum(n for n in por_carrera.values() if n < 5)
            estados = ("abierto", "en_revision", "resuelto", "descartado")
            return 200, {
                "entorno": "desarrollo", "version": None, "periodo_configurado": self.periodo_actual,
                "fuente_catalogo": "synthetic",
                "configuracion": {"cron_secret": bool(os.environ.get("CRON_SECRET")), "plataforma": True},
                "snapshots": [{"id": 1, "periodo": self.periodo_actual, "fuente": "synthetic", "estado": "published",
                               "creado": ahora, "ofertas": len(secciones),
                               "carreras": len(self.s.carreras()["carreras"])}],
                "periodos": [{"id": self.periodo_actual, "snapshots": 1, "publicado": True}],
                "metricas": {"usuarios": len(self.db.usuarios),
                             "horarios_guardados": sum(len(x["horarios"]) for x in self.db.usuarios.values()),
                             "planes": sum(len(x.get("planes", {})) for x in self.db.usuarios.values()),
                             "k_anonimato": 5,
                             "por_carrera": visibles + ([{"carrera": "otras", "estudiantes": otras}] if otras else [])},
                "reportes": {e: sum(1 for r in self.db.reportes if r["estado"] == e) for e in estados},
                "fallos_importacion": [],
            }, None
        if ruta == "/api/v1/admin/reports" and metodo == "GET":
            lista = [self._reporte_publico(r) for r in reversed(self.db.reportes)
                     if not q.get("estado") or r["estado"] == q["estado"]]
            return 200, {"reportes": lista}, None
        m = re.fullmatch(r"/api/v1/admin/reports/(\d+)", ruta)
        if m and metodo == "PATCH":
            r = next((x for x in self.db.reportes if x["id"] == int(m.group(1))), None)
            if r is None:
                raise ErrorApi(404, "NOT_FOUND", "El recurso no existe.")
            if cuerpo.get("estado") not in ("abierto", "en_revision", "resuelto", "descartado"):
                raise ErrorApi(422, "INVALID_INPUT", "Revisa los datos ingresados.")
            auditoria.append({"id": len(auditoria) + 1, "actor": u["usuario"], "accion": "reporte_estado",
                              "objetivo": f"feedback_report:{r['id']}", "detalle": {"de": r["estado"],
                                                                                   "a": cuerpo["estado"]},
                              "fecha": ahora})
            r.update(estado=cuerpo["estado"], nota=str(cuerpo.get("nota", ""))[:1000], actualizado=ahora)
            return 200, self._reporte_publico(r), None
        if ruta == "/api/v1/admin/audit" and metodo == "GET":
            return 200, {"eventos": list(reversed(auditoria))[:100]}, None
        m = re.fullmatch(r"/api/v1/admin/snapshots/(\d+)/publish", ruta)
        if m and metodo == "POST":
            if m.group(1) != "1":
                raise ErrorApi(409, "SNAPSHOT_NO_PUBLICABLE", "Ese catálogo no se puede publicar.")
            return 200, {"publicado": 1, "anterior": 1}, None
        if ruta == "/api/v1/admin/imports/validate" and metodo == "POST":
            from persistence.catalog_import import InvalidCatalog, validate
            mallas, oferta = cuerpo.get("mallas"), cuerpo.get("oferta")
            if not isinstance(mallas, dict) or not isinstance(oferta, dict):
                raise ErrorApi(422, "INVALID_INPUT", "Revisa los datos ingresados.")
            try:
                validate(mallas, oferta)
            except InvalidCatalog as exc:
                return 200, {"valido": False, "codigo": str(exc)}, None
            lista = mallas.get("careers") or {}
            lista = list(lista.values()) if isinstance(lista, dict) else list(lista)
            carreras = {c["career"] for c in lista}
            antes = {c["id"] for c in self.s.carreras()["carreras"]}
            nrcs = {str(o["nrc"]) for o in oferta.get("ofertas", [])}
            antes_nrc = {x.nrc for x in self.s._periodo(self.periodo_actual).secciones}
            return 200, {"valido": True, "periodo": oferta.get("periodo"), "hay_publicado": True,
                         "resumen": {"carreras": len(carreras), "ofertas": len(nrcs),
                                     "materias": sum(len(c.get("courses", [])) for c in lista)},
                         "cambios": {"carreras_nuevas": sorted(carreras - antes),
                                     "carreras_quitadas": sorted(antes - carreras), "carreras_quitadas_en_uso": 0,
                                     "nrc_nuevos": len(nrcs - antes_nrc), "nrc_retirados": len(antes_nrc - nrcs)},
                         "aviso": "Validación en seco: no se importó ni publicó nada."}, None
        raise ErrorApi(404, "NOT_FOUND", "El recurso no existe.")

    def _proyectar(self, u, parametros):
        if not u["perfil"]["carrera"]:
            raise ErrorApi(409, "NO_CAREER", "Selecciona una carrera primero.")
        p = parametros if isinstance(parametros, dict) else {}
        extra = set(p) - {"creditos_max", "cargas", "fijadas", "en_curso"}
        if extra:
            raise ErrorApi(422, "INVALID_INPUT", "Revisa los datos ingresados.")
        return planificar(self.s, u["perfil"]["carrera"], u["aprobadas"], en_curso=p.get("en_curso") or [],
                          ingles_exonerado=u["perfil"]["ingles_exonerado"],
                          exoneracion_posgrado=u["perfil"]["exoneracion_posgrado"], equivalencias=u["equivalencias"],
                          creditos_max=p.get("creditos_max"), cargas=p.get("cargas") or {},
                          fijadas=p.get("fijadas") or {})

    def _guardar_plan(self, u, pid, cuerpo):
        cuerpo = cuerpo if isinstance(cuerpo, dict) else {}
        nombre = str(cuerpo.get("nombre", "")).strip()
        if not 1 <= len(nombre) <= 60:
            raise ErrorApi(422, "INVALID_INPUT", "Revisa los datos ingresados.")
        parametros = cuerpo.get("parametros") or {}
        self._proyectar(u, parametros)  # valida con la malla
        ahora = datetime.now(UTC).isoformat()
        previo = u.setdefault("planes", {}).get(pid, {})
        plan = {"id": pid, "nombre": nombre, "carrera": u["perfil"]["carrera"],
                "parametros": {"creditos_max": parametros.get("creditos_max"),
                               "cargas": parametros.get("cargas") or {}, "fijadas": parametros.get("fijadas") or {},
                               "en_curso": parametros.get("en_curso") or []},
                "notas": str(cuerpo.get("notas", ""))[:1000], "creado": previo.get("creado", ahora),
                "actualizado": ahora}
        u["planes"][pid] = plan
        return plan

    def _cuenta(self, metodo, ruta, cuerpo, token, u, ip):
        if ruta == "/api/v1/auth/change-password" and metodo == "POST":
            self._clave_valida(u, cuerpo.get("actual"), ip)
            if len(str(cuerpo.get("nueva", ""))) < 10:
                raise ErrorApi(422, "INVALID_INPUT", "Revisa los datos ingresados.")
            u["sal"] = secrets.token_bytes(16)
            u["hash"] = _hash(str(cuerpo["nueva"]), u["sal"])
            for t in [t for t, ses in self.db.sesiones.items() if ses["usuario"] == u["usuario"]]:
                del self.db.sesiones[t]
            return 204, None, ""
        if ruta == "/api/v1/me/plan/projection" and metodo == "POST":
            return 200, self._proyectar(u, cuerpo), None
        if ruta == "/api/v1/me/plans" and metodo == "GET":
            return 200, {"disponible": True, "planes": list(u.get("planes", {}).values())}, None
        if ruta == "/api/v1/me/plans" and metodo == "POST":
            planes = u.setdefault("planes", {})
            if len(planes) >= 10:
                raise ErrorApi(409, "PLAN_LIMIT", "Llegaste al máximo de planes guardados.")
            return 201, self._guardar_plan(u, str(uuid.uuid4()), cuerpo), None
        m = re.fullmatch(r"/api/v1/me/plans/([0-9a-f-]{36})", ruta)
        if m and metodo in ("PUT", "DELETE"):
            planes = u.setdefault("planes", {})
            if m.group(1) not in planes:
                raise ErrorApi(404, "NOT_FOUND", "El recurso no existe.")
            if metodo == "DELETE":
                del planes[m.group(1)]
                return 204, None, None
            return 200, self._guardar_plan(u, m.group(1), cuerpo), None
        if ruta == "/api/v1/me/sessions" and metodo == "GET":
            propias = [(t, ses) for t, ses in self.db.sesiones.items() if ses["usuario"] == u["usuario"]]
            return 200, {"sesiones": [{"id": self._sid(t), "creada": time.strftime(
                "%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(ses.get("creada", 0))), "expira": None, "actual": t == token}
                for t, ses in propias]}, None
        m = re.fullmatch(r"/api/v1/me/sessions/([0-9a-f]{20})", ruta)
        if m and metodo == "DELETE":
            for t, ses in list(self.db.sesiones.items()):
                if ses["usuario"] == u["usuario"] and self._sid(t) == m.group(1):
                    del self.db.sesiones[t]
                    return 204, None, ("" if t == token else None)
            raise ErrorApi(404, "NOT_FOUND", "El recurso no existe.")
        if ruta == "/api/v1/me/sessions/revoke-others" and metodo == "POST":
            otras = [t for t, ses in self.db.sesiones.items() if ses["usuario"] == u["usuario"] and t != token]
            for t in otras:
                del self.db.sesiones[t]
            return 200, {"cerradas": len(otras)}, None
        if ruta == "/api/v1/me/export" and metodo == "GET":
            self._limitar("export:" + u["usuario"], 5)
            rec = u.get("recuperacion") or {}
            return 200, {
                "formato": "usfq-schedule-exportacion@1", "cuenta": {"usuario": u["usuario"]},
                "perfil": u["perfil"], "progreso": {"aprobadas": u["aprobadas"], "equivalencias": u["equivalencias"]},
                "perfil_doble": perfil_doble.consultar(
                    u["perfil"]["carrera"], u.get("perfil_doble", perfil_doble.vacio()), exportar=True),
                "preferencias": {**u["preferencias"],
                                 **({"horario_principal": u["principal"]} if u.get("principal") else {})},
                "semestres": u.get("semestres", {}),
                "horarios": [{k: h[k] for k in ("nombre", "periodo", "nrcs", "origen", "puntaje",
                                                   "creado", "simulacion", "carrera", "segunda_carrera",
                                                   "aprobadas_segunda") if k in h}
                             for h in u["horarios"].values()],
                "planes": [{k: p[k] for k in ("nombre", "carrera", "datos")} for p in u.get("planes", {}).values()],
                "reportes": [dict(r) for r in self.db.reportes if r.get("usuario") == u["usuario"]],
                "recuperacion": {"activa": bool(rec), "verificada": bool(rec.get("verificada")),
                                 "codigos_restantes": sum(not x for x in rec.get("codigos", {}).values())},
            }, None
        if ruta == "/api/v1/me/account/delete" and metodo == "POST":
            if str(cuerpo.get("confirmacion", "")).strip().lower() != u["usuario"]:
                raise ErrorApi(422, "CONFIRMATION_MISMATCH", "Escribe tu usuario exactamente para confirmar.")
            self._clave_valida(u, cuerpo.get("password"), ip)
            for t in [t for t, ses in self.db.sesiones.items() if ses["usuario"] == u["usuario"]]:
                del self.db.sesiones[t]
            for r in self.db.reportes:
                if r.get("usuario") == u["usuario"]:
                    r["usuario"] = None
            del self.db.usuarios[u["usuario"]]
            return 204, None, ""
        if ruta == "/api/v1/me/recovery" and metodo == "GET":
            rec = u.get("recuperacion") or {}
            return 200, {"disponible": True, "activa": bool(rec), "verificada": bool(rec.get("verificada")),
                         "restantes": sum(not x for x in rec.get("codigos", {}).values())}, None
        if ruta == "/api/v1/me/recovery/codes" and metodo == "POST":
            self._clave_valida(u, cuerpo.get("password"), ip)
            alfabeto = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
            codigos = []
            for _ in range(10):
                c = "".join(secrets.choice(alfabeto) for _ in range(12))
                codigos.append(f"{c[:4]}-{c[4:8]}-{c[8:]}")
            u["recuperacion"] = {"verificada": False, "codigos": {c.replace("-", ""): False for c in codigos}}
            return 200, {"codigos": codigos, "verificada": False}, None
        if ruta == "/api/v1/me/recovery/confirm" and metodo == "POST":
            self._limitar("clave:" + u["usuario"])
            rec = u.get("recuperacion") or {}
            codigo = re.sub(r"[\s-]", "", str(cuerpo.get("codigo", ""))).upper()
            if rec.get("codigos", {}).get(codigo) is not False:
                raise ErrorApi(422, "INVALID_RECOVERY_CODE", "Ese código no coincide con ninguno de los que generaste.")
            rec["verificada"] = True
            return 200, {"verificada": True}, None
        return None

    def _requiere_carrera(self, perfil):
        if not perfil["carrera"]:
            raise ErrorApi(409, "NO_CAREER", "elige tu carrera primero")

    def _validar(self, u, periodo, nrcs, **doble):
        p = u["perfil"]
        return self.s.validar_horario(periodo, p["carrera"], nrcs, u["aprobadas"], p["ingles_exonerado"],
                                      p["exoneracion_posgrado"], u["equivalencias"], p["nivel"], **doble)


def crear_manejador(api: Api, publico: Path = PUBLICO, config_js: str | None = None):
    class Manejador(BaseHTTPRequestHandler):
        server_version = "USFQ-dev"

        def log_message(self, *a):  # silencioso
            pass

        def _responder(self, estado, datos=None, cookie=None, tipo="application/json; charset=utf-8", crudo=None):
            self.send_response(estado)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            if cookie is not None:
                if cookie == "":
                    self.send_header("Set-Cookie", f"{COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0")
                else:
                    self.send_header("Set-Cookie", f"{COOKIE}={cookie}; Path=/; HttpOnly; SameSite=Lax")
            if crudo is not None:
                self.send_header("Content-Type", tipo)
                self.send_header("Content-Length", str(len(crudo)))
                self.end_headers()
                self.wfile.write(crudo)
                return
            cuerpo = b"" if datos is None else json.dumps(datos, ensure_ascii=False).encode()
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            if cuerpo:
                self.wfile.write(cuerpo)

        def _api(self, metodo):
            url = urlparse(self.path)
            token = None
            if "Cookie" in self.headers:
                c = SimpleCookie(self.headers["Cookie"])
                token = c[COOKIE].value if COOKIE in c else None
            cuerpo = None
            if metodo in {"POST", "PUT", "PATCH"}:
                n = int(self.headers.get("Content-Length") or 0)
                # La validación en seco recibe mallas + oferta: mismo tope que Vercel (4,5 MB); el resto, 200 KB.
                if n > (4_500_000 if url.path == "/api/v1/admin/imports/validate" else 200_000):
                    return self._responder(413, {"error": {"codigo": "TOO_LARGE", "mensaje": "cuerpo muy grande"}})
                try:
                    cuerpo = json.loads(self.rfile.read(n) or b"{}")
                except json.JSONDecodeError:
                    return self._responder(400, {"error": {"codigo": "INVALID_JSON", "mensaje": "JSON inválido"}})
            try:
                estado, datos, cookie = api.manejar(metodo, unquote(url.path), parse_qs(url.query), cuerpo, token,
                                                    self.headers.get("X-CSRF-Token"), self.client_address[0])
                self._responder(estado, datos, cookie)
            except ErrorApi as e:
                self._responder(e.estado, {"error": dict({"codigo": e.codigo, "mensaje": e.mensaje}, **e.extra)})
            except ErrorServicio as e:
                self._responder(e.estado_http, {"error": e.como_dict()})

        def _estatico(self):
            ruta = urlparse(self.path).path
            if ruta == "/config.js" and config_js is not None:
                return self._responder(200, tipo="application/javascript", crudo=config_js.encode())
            if ruta in ("", "/"):
                ruta = "/index.html"
            archivo = (publico / ruta.lstrip("/")).resolve()
            if publico.resolve() not in archivo.parents or not archivo.is_file():
                return self._responder(404, {"error": {"codigo": "NOT_FOUND", "mensaje": "no existe"}})
            tipo = mimetypes.guess_type(archivo.name)[0] or "application/octet-stream"
            if tipo.startswith("text/") or tipo in ("application/javascript", "application/json"):
                tipo += "; charset=utf-8"
            self._responder(200, tipo=tipo, crudo=archivo.read_bytes())

        def do_GET(self):
            (self._api if self.path.startswith("/api/") else lambda m: self._estatico())("GET")

        def do_POST(self):
            self._api("POST")

        def do_PUT(self):
            self._api("PUT")

        def do_PATCH(self):
            self._api("PATCH")

        def do_DELETE(self):
            self._api("DELETE")

    return Manejador


def main(argv=None):
    p = argparse.ArgumentParser(description="Adaptador de prueba (solo desarrollo)")
    p.add_argument("--puerto", type=int, default=8780)
    a = p.parse_args(argv)
    if os.environ.get("USFQ_DEV") != "1":
        print("Adaptador de prueba: define USFQ_DEV=1 para arrancarlo (solo desarrollo).", file=sys.stderr)
        return 2
    api = Api(ServicioAcademico())
    # La web usa la API del mismo origen en desarrollo.
    config = "window.USFQ_CONFIG = { apiBase: '', modo: 'desarrollo' };\n"
    servidor = ThreadingHTTPServer(("127.0.0.1", a.puerto), crear_manejador(api, config_js=config))
    print(f"Adaptador de prueba en http://127.0.0.1:{a.puerto} (datos en memoria)", file=sys.stderr)
    servidor.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
