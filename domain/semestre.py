"""Contrato del registro de semestre para el servidor y el adaptador sin dependencias."""
import re
from datetime import date
from uuid import UUID


def vacio():
    return {"revision": 0, "eventos": [], "asistencias": [], "metas": []}


def _exigir(condicion):
    if not condicion:
        raise ValueError("Registro de semestre inválido")


def _cadena(s, minimo=1, maximo=40):
    _exigir(isinstance(s, str) and minimo <= len(s) <= maximo and s == s.strip())
    # ZWJ y ZWNJ se usan en escritura y emojis compuestos. No aceptar controles ni saltos de línea.
    _exigir(all(c.isprintable() or c in "\u200c\u200d" for c in s))


def _centesimas(n):
    _exigir(type(n) in (int, float) and 0 <= n <= 100 and round(n, 2) == n)
    return round(n * 100)


def validar(documento):
    _exigir(isinstance(documento, dict) and documento.keys() == vacio().keys())
    _exigir(type(documento["revision"]) is int and 0 <= documento["revision"] < 2**53)
    ids, metas, pesos = set(), set(), {}
    for grupo, limite in (("eventos", 250), ("asistencias", 500), ("metas", 30)):
        lista = documento[grupo]
        _exigir(isinstance(lista, list) and len(lista) <= limite)
        for fila in lista:
            _exigir(isinstance(fila, dict))
            materia = fila.get("materia")
            _cadena(materia, 0 if grupo == "eventos" else 1)
            clave = materia.upper()
            if grupo == "metas":
                _exigir(fila.keys() == {"materia", "objetivo", "asistencia"} and clave not in metas)
                metas.add(clave)
                _centesimas(fila["objetivo"])
                _centesimas(fila["asistencia"])
                continue
            uid, fecha = fila.get("id"), fila.get("fecha")
            _cadena(uid, 36, 36)
            _exigir(str(UUID(uid)) == uid and uid not in ids)
            ids.add(uid)
            _cadena(fecha, 10, 10)
            dia = date.fromisoformat(fecha)
            _exigir(dia.isoformat() == fecha and 2000 <= dia.year <= 2100)
            if grupo == "asistencias":
                _exigir(fila.keys() == {"id", "materia", "fecha", "estado"})
                _exigir(fila["estado"] in ("presente", "falta", "justificada"))
                continue
            _exigir(fila.keys() == {"id", "materia", "fecha", "tipo", "titulo", "hora", "aviso", "hecho",
                                    "peso", "nota"})
            _exigir(fila["tipo"] in ("tarea", "examen", "entrega", "evento"))
            _cadena(fila["titulo"], 1, 100)
            _cadena(fila["hora"], 5, 5)
            _exigir(re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", fila["hora"]))
            _exigir(type(fila["aviso"]) is int and 0 <= fila["aviso"] <= 10080 and type(fila["hecho"]) is bool)
            pesos[clave] = pesos.get(clave, 0) + _centesimas(fila["peso"])
            _exigir(pesos[clave] <= 10000 and (clave or not pesos[clave]))
            if fila["nota"] is not None:
                _exigir(clave)
                _centesimas(fila["nota"])
