"""Aceptación: los datos sobreviven al reinicio de la API y de PostgreSQL (HTTP, cuentas sintéticas).

Solo tiene sentido contra el backend real de I2: el adaptador en memoria pierde todo al reiniciar.

    # 1. Antes del reinicio: crea un usuario sintético con carrera, aprobadas, preferencias y un horario.
    USFQ_API_URL=https://host USFQ_API_INSECURE=1 python tests/aceptacion/reinicio.py preparar /tmp/reinicio.json
    # 2. Reinicia los contenedores de la API y de PostgreSQL conservando el volumen.
    # 3. Después del reinicio: inicia sesión y compara.
    USFQ_API_URL=https://host USFQ_API_INSECURE=1 python tests/aceptacion/reinicio.py verificar /tmp/reinicio.json

El archivo de estado guarda el usuario y la contraseña **sintéticos** de la prueba; bórralo al terminar.
Los pasos que dependen de rutas aún no implementadas se informan como PENDIENTE, no como éxito.
"""
from __future__ import annotations

import json
import secrets
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tests.aceptacion.test_api_http import INGLES, PERIODO, PRIMER_SEMESTRE, Cliente, arrancar_backend  # noqa: E402

PREF = {"free_day": 4, "minimize_days": False, "minimize_gaps": True, "preferred_ranges": [], "avoided_ranges": [],
        "dias_bloqueados": [], "profesores_preferidos": [], "profesores_evitar": [], "creditos_min": 12,
        "creditos_max": 16, "k": 3}


def preparar(ruta: Path) -> int:
    base, origen, proc = arrancar_backend()
    if proc:
        proc.terminate()
        print("Define USFQ_API_URL: el adaptador en memoria no persiste tras reiniciar.")
        return 2
    c = Cliente(base, origen)
    estado = {"usuario": "reinicio." + secrets.token_hex(4), "password": "clave-sintetica-" + secrets.token_hex(4)}
    r = c("POST", "/api/v1/auth/register", {**estado, "nickname": "Reinicio"})
    assert r[0] == 201, r[:2]
    c.refrescar_csrf()
    assert c("PATCH", "/api/v1/me/profile", {"carrera": "1CMP"})[0] == 200
    assert c("PUT", "/api/v1/me/passed-courses", {"aprobadas": INGLES, "equivalencias": {}})[0] == 200
    assert c("PATCH", "/api/v1/me/profile", {"onboarding_completo": True})[0] == 200
    assert c("PUT", "/api/v1/me/preferences", PREF)[0] == 200
    g = c("POST", "/api/v1/schedules/generate", {"periodo": PERIODO, "requeridas": PRIMER_SEMESTRE, "k": 1})
    if g[0] == 200 and g[1]["horarios"]:
        h = c("POST", "/api/v1/me/schedules", {"nombre": "Antes del reinicio", "periodo": PERIODO,
                                               "nrcs": g[1]["horarios"][0]["nrcs"], "origen": "generado"})
        estado["horario"] = h[1]["id"] if h[0] == 201 else None
        print("horario:", "guardado" if h[0] == 201 else f"PENDIENTE ({h[0]})")
    else:
        estado["horario"] = None
        print(f"horario: PENDIENTE (generación respondió {g[0]})")
    ruta.write_text(json.dumps(estado), encoding="utf-8")
    print("preparado:", estado["usuario"], "— ahora reinicia la API y PostgreSQL y ejecuta `verificar`.")
    return 0


def verificar(ruta: Path) -> int:
    estado = json.loads(ruta.read_text(encoding="utf-8"))
    base, origen, proc = arrancar_backend()
    if proc:
        proc.terminate()
        print("Define USFQ_API_URL.")
        return 2
    c = Cliente(base, origen)
    fallos = []
    r = c("POST", "/api/v1/auth/login", {"usuario": estado["usuario"], "password": estado["password"]})
    if r[0] != 200:
        print("FALLA login:", r[:2])
        return 1
    perfil = c("GET", "/api/v1/me/profile")[1]
    if (perfil.get("carrera"), perfil.get("onboarding_completo")) != ("1CMP", True):
        fallos.append(f"perfil {perfil}")
    aprobadas = c("GET", "/api/v1/me/passed-courses")[1].get("aprobadas")
    if sorted(aprobadas or []) != INGLES:
        fallos.append(f"aprobadas {aprobadas}")
    if c("GET", "/api/v1/me/preferences")[1] != PREF:
        fallos.append("preferencias distintas")
    if estado.get("horario"):
        h = c("GET", f"/api/v1/me/schedules/{estado['horario']}")
        if h[0] != 200:
            fallos.append(f"horario {h[0]}")
    else:
        print("horario: PENDIENTE (no se pudo guardar antes del reinicio)")
    print("FALLA:" if fallos else "OK: perfil, aprobadas y preferencias recuperados tras el reinicio", *fallos)
    return 1 if fallos else 0


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("preparar", "verificar"):
        print(__doc__)
        sys.exit(2)
    sys.exit({"preparar": preparar, "verificar": verificar}[sys.argv[1]](Path(sys.argv[2])))
