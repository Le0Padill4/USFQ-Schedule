#!/usr/bin/env python3
"""Validador de catálogos académicos de USFQ Schedule (oferta y mallas, en JSON o CSV).

Solo usa la biblioteca estándar. Detecta:
  FORMATO        archivo ilegible, JSON/CSV inválido o campos obligatorios ausentes
  NRC_DUPLICADO  el mismo (período, NRC) más de una vez
  PERIODO        período con formato inválido o mezcla de períodos en un archivo
  HORARIO        día desconocido, hora inválida, inicio ≥ fin o reuniones que se cruzan en la misma sección
  VINCULO        materia con varios componentes y alguna sección sin códigos «Agrupado con»,
                 códigos con formato raro o compartidos entre materias distintas
  COMPONENTE     sección sin ninguna sección compatible de otro componente de su materia
  PRERREQUISITO  expresión mal formada, materia que se requiere a sí misma, ciclo o código desconocido
  CARRERA        código de carrera inválido, carrera extraída sin procedencia o metadatos inconsistentes
  ESTADO_REQUISITO  estado de requisito desconocido o contradictorio con la expresión
  SEMESTRE       semestre que no es un entero >= 1 ni "V" (verano)
  CREDITOS       (advertencia) la suma de créditos no coincide con el total publicado de la carrera
  ORDEN          (advertencia) un prerrequisito dentro de la malla está en un semestre posterior
  NOMBRE         (advertencia) código citado sin nombre publicado en una carrera extraída
  VERSION        (advertencia, con --comparar) diferencias entre dos versiones de las mallas
  DATO_PERSONAL  correos, cédulas, teléfonos, IDs Banner, campos personales o nombres de docentes
                 que no son seudónimos en archivos destinados al repositorio

Mallas multicarrera: un código citado que no está en la carrera es válido si está en `names` o en
la malla de otra carrera del mismo archivo. En carreras extraídas automáticamente
(`verificacion: extraida_automaticamente`) un ciclo entre alternativas es advertencia, porque el
servicio omite la alternativa que lo cierra (regla más estricta) e informa el ajuste.

    python validar_catalogo.py ARCHIVO [ARCHIVO ...] [--malla mallas.json] [--comparar otra.json] [--json] [--privado]

Código de salida: 0 sin errores, 1 si hay errores (las advertencias no fallan).
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from itertools import combinations
from pathlib import Path

DIAS = set("LMXJVSD")
HORA = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
PERIODO = re.compile(r"^\d{4}(10|20|30)$")
CODIGO_VINC = re.compile(r"^[A-Z0-9]{2}$")
SEUDONIMO = re.compile(r"^Docente Sintético \d{3}$")
CORREO = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
CEDULA = re.compile(r"(?<!\d)\d{10}(?!\d)")
BANNER = re.compile(r"(?<!\d)00\d{6}(?!\d)")
TELEFONO = re.compile(r"(?<!\d)(?:\+?593[\s-]?)?0?9\d{8}(?!\d)")
CAMPOS_PERSONALES = {"correo", "email", "mail", "mail_usfq", "banner_id", "cedula", "cédula", "telefono",
                     "teléfono", "celular", "direccion", "dirección", "foto", "fecha_nacimiento"}
TOKEN_REQ = re.compile(r"\s*(\(|\)|&|\||[A-Z]+>=\d+|[A-Z]{2,5} \d{4}[A-Z]?)")
CODIGO_CARRERA = re.compile(r"^[0-9][A-Z0-9]{2,5}$")
CODIGO_MATERIA = re.compile(r"^[A-Z]{2,5} \d{4}[A-Z]?$")
ESTADOS_REQUISITO = {"verificado", "publicado", "sin_requisitos", "casilla", "no_interpretable", "no_consultado"}


class Hallazgos:
    def __init__(self):
        self.items: list[dict] = []

    def agregar(self, archivo, codigo, severidad, detalle, donde=""):
        self.items.append({"archivo": str(archivo), "codigo": codigo, "severidad": severidad,
                           "detalle": detalle, "donde": donde})

    @property
    def errores(self):
        return [h for h in self.items if h["severidad"] == "error"]


def _minutos(h: str) -> int:
    return int(h[:2]) * 60 + int(h[3:])


def leer(ruta: Path, h: Hallazgos):
    try:
        texto = ruta.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as e:
        h.agregar(ruta, "FORMATO", "error", f"no se pudo leer: {e}")
        return None
    if ruta.suffix.lower() == ".csv":
        try:
            separador = ";" if texto.count(";") > texto.count(",") else ","
            filas = list(csv.DictReader(io.StringIO(texto), delimiter=separador))
        except csv.Error as e:
            h.agregar(ruta, "FORMATO", "error", f"CSV inválido: {e}")
            return None
        ofertas = {}
        for i, f in enumerate(filas, start=2):
            f = {k.strip().lower(): (v or "").strip() for k, v in f.items() if k}
            if not f.get("nrc") or not f.get("codigo"):
                h.agregar(ruta, "FORMATO", "error", "fila sin nrc o codigo", f"línea {i}")
                continue
            clave = (f.get("periodo", ""), f["nrc"])
            if clave in ofertas and ofertas[clave]["codigo"] != f["codigo"]:
                # Varias filas del mismo NRC son bloques de horario; con otra materia, es un duplicado.
                h.agregar(ruta, "NRC_DUPLICADO", "error", f"NRC {f['nrc']} repetido con otra materia ({f['codigo']})",
                          f"línea {i}")
                continue
            o = ofertas.setdefault(clave, {"nrc": f["nrc"], "codigo": f["codigo"], "periodo": f.get("periodo", ""),
                                           "tipo": f.get("tipo", ""), "docente": f.get("docente", ""),
                                           "vinculos": [v for v in re.split(r"[|;\s]+", f.get("vinculos", "")) if v],
                                           "horarios": [], "_linea": i, "_extra": f})
            if f.get("dias"):
                o["horarios"].append({"dias": f["dias"], "inicio": f.get("inicio", ""), "fin": f.get("fin", "")})
        return {"tipo": "oferta", "periodo": None, "ofertas": list(ofertas.values()), "texto": texto}
    try:
        datos = json.loads(texto)
    except json.JSONDecodeError as e:
        h.agregar(ruta, "FORMATO", "error", f"JSON inválido: {e.msg} (línea {e.lineno})")
        return None
    if isinstance(datos, dict) and "careers" in datos:
        return {"tipo": "malla", "datos": datos, "texto": texto}
    if isinstance(datos, dict) and isinstance(datos.get("ofertas"), list):
        return {"tipo": "oferta", "periodo": datos.get("periodo"), "ofertas": datos["ofertas"], "texto": texto,
                "meta": datos}
    if isinstance(datos, list):
        return {"tipo": "oferta", "periodo": None, "ofertas": datos, "texto": texto}
    h.agregar(ruta, "FORMATO", "error", "no es una oferta (clave 'ofertas') ni una malla (clave 'careers')")
    return None


def validar_oferta(ruta, doc, h: Hallazgos, codigos_malla: set[str] | None, privado: bool):
    ofertas = doc["ofertas"]
    periodo_archivo = doc.get("periodo")
    if periodo_archivo is not None and not PERIODO.match(str(periodo_archivo)):
        h.agregar(ruta, "PERIODO", "error", f"período inválido: {periodo_archivo!r}")
    vistos, periodos = {}, set()
    for i, o in enumerate(ofertas):
        donde = f"NRC {o.get('nrc', '?')}"
        if not isinstance(o, dict) or not o.get("nrc") or not o.get("codigo"):
            h.agregar(ruta, "FORMATO", "error", "sección sin nrc o codigo", f"posición {i}")
            continue
        per = str(o.get("periodo") or periodo_archivo or "")
        if per:
            periodos.add(per)
            if not PERIODO.match(per):
                h.agregar(ruta, "PERIODO", "error", f"período inválido: {per!r}", donde)
        clave = (per, str(o["nrc"]))
        if clave in vistos:
            h.agregar(ruta, "NRC_DUPLICADO", "error", f"NRC {o['nrc']} repetido en {per or 'sin período'}", donde)
        vistos[clave] = o
        if codigos_malla is not None and o["codigo"] not in codigos_malla:
            h.agregar(ruta, "FORMATO", "advertencia", f"{o['codigo']} no está en la malla indicada", donde)
        bloques = []
        for b in o.get("horarios") or []:
            dias, ini, fin = str(b.get("dias", "")), str(b.get("inicio", "")), str(b.get("fin", ""))
            if not dias or set(dias) - DIAS:
                h.agregar(ruta, "HORARIO", "error", f"días inválidos {dias!r}", donde)
                continue
            if not HORA.match(ini) or not HORA.match(fin):
                h.agregar(ruta, "HORARIO", "error", f"hora inválida {ini!r}–{fin!r}", donde)
                continue
            if _minutos(ini) >= _minutos(fin):
                h.agregar(ruta, "HORARIO", "error", f"inicio {ini} no es anterior al fin {fin}", donde)
                continue
            bloques += [(d, _minutos(ini), _minutos(fin)) for d in dias]
        for a, b in combinations(bloques, 2):
            if a[0] == b[0] and a[1] < b[2] and b[1] < a[2]:
                h.agregar(ruta, "HORARIO", "error", "dos reuniones de la misma sección se cruzan", donde)
                break
        for v in o.get("vinculos") or []:
            if not CODIGO_VINC.match(str(v)):
                h.agregar(ruta, "VINCULO", "advertencia", f"código de vinculación con formato inesperado {v!r}", donde)
        validar_personales(ruta, o, h, donde, privado)
    if len(periodos) > 1:
        h.agregar(ruta, "PERIODO", "error", f"el archivo mezcla períodos: {sorted(periodos)}")
    # Vinculaciones por materia.
    por_materia: dict[str, list[dict]] = {}
    for o in vistos.values():
        por_materia.setdefault(o["codigo"], []).append(o)
    duenos: dict[str, set[str]] = {}
    for codigo, secs in por_materia.items():
        for s in secs:
            for v in s.get("vinculos") or []:
                duenos.setdefault(v, set()).add(codigo)
        tipos = {s.get("tipo") or "Teoría" for s in secs}
        if len(tipos) < 2:
            continue
        sin = [s for s in secs if not s.get("vinculos")]
        if sin:
            h.agregar(ruta, "VINCULO", "error", f"{codigo} tiene {len(tipos)} componentes y {len(sin)} secciones sin "
                      "códigos «Agrupado con»: vinculación desconocida", f"NRC {', '.join(str(s['nrc']) for s in sin)}")
            continue
        for s in secs:
            for t in tipos - {s.get("tipo") or "Teoría"}:
                if not any(set(s["vinculos"]) & set(x["vinculos"]) for x in secs if (x.get("tipo") or "Teoría") == t):
                    h.agregar(ruta, "COMPONENTE", "error", f"{codigo}: {s.get('tipo')} {s['nrc']} no tiene ningún "
                              f"{t} compatible", f"NRC {s['nrc']}")
    for v, materias in duenos.items():
        if len(materias) > 1:
            h.agregar(ruta, "VINCULO", "advertencia",
                      f"el código {v} aparece en materias distintas: {sorted(materias)}")


def validar_personales(ruta, o: dict, h: Hallazgos, donde: str, privado: bool):
    extra = o.get("_extra", o)
    for k in extra:
        if str(k).lower() in CAMPOS_PERSONALES:
            h.agregar(ruta, "DATO_PERSONAL", "error", f"campo personal {k!r}", donde)
    docentes = o.get("docentes")
    if docentes is None:
        docentes = [d.strip() for d in str(o.get("docente") or "").split(" / ") if d.strip()]
    if not privado:
        for d in docentes:
            if not SEUDONIMO.match(str(d)):
                h.agregar(ruta, "DATO_PERSONAL", "error", "docente que no es seudónimo «Docente Sintético NNN» en un "
                          "archivo destinado al repositorio (el valor no se reproduce)", donde)
                break
    texto = json.dumps({k: v for k, v in extra.items() if not str(k).startswith("_")}, ensure_ascii=False)
    for nombre, patron in (("correo", CORREO), ("ID Banner", BANNER), ("cédula", CEDULA), ("teléfono", TELEFONO)):
        if patron.search(texto):
            h.agregar(ruta, "DATO_PERSONAL", "error", f"posible {nombre} (el valor no se reproduce)", donde)


def _tokens(expr: str):
    i, salida = 0, []
    while i < len(expr):
        if expr[i].isspace():
            i += 1
            continue
        m = TOKEN_REQ.match(expr, i)
        if not m:
            return None
        salida.append(m.group(1))
        i = m.end()
    return salida


def _bien_formada(toks: list[str]) -> bool:
    prof, esperando_operando = 0, True
    for t in toks:
        if t == "(":
            if not esperando_operando:
                return False
            prof += 1
        elif t == ")":
            if esperando_operando:
                return False
            prof -= 1
            if prof < 0:
                return False
        elif t in "&|":
            if esperando_operando:
                return False
            esperando_operando = True
        else:
            if not esperando_operando:
                return False
            esperando_operando = False
    return prof == 0 and not esperando_operando


def _orden_semestre(valor) -> int:
    texto = str(valor)
    return int(texto) if texto.isdigit() else 99


def validar_carrera_info(ruta, car: str, d: dict, h: Hallazgos):
    if not CODIGO_CARRERA.match(str(car)) or d.get("career", car) != car:
        h.agregar(ruta, "CARRERA", "error", f"código de carrera inválido o inconsistente: {car}")
    extraida = d.get("verificacion") == "extraida_automaticamente"
    if extraida and not (d.get("fuente") and d.get("consultado")):
        h.agregar(ruta, "CARRERA", "error", f"{car}: carrera extraída sin fuente o fecha de consulta")
    if "verificacion" in d and d["verificacion"] not in ("verificada_manualmente", "extraida_automaticamente"):
        h.agregar(ruta, "CARRERA", "error", f"{car}: verificación desconocida")
    publicado = d.get("creditos_totales_publicados")
    suma = sum(c.get("credits", 0) for c in d.get("courses") or [] if isinstance(c.get("credits"), int))
    if isinstance(publicado, int) and publicado != suma:
        h.agregar(ruta, "CREDITOS", "advertencia",
                  f"{car}: suma de créditos {suma} ≠ total publicado {publicado} (revisar avisos de la carrera)")


def validar_malla(ruta, doc, h: Hallazgos):
    careers = doc["datos"]["careers"]
    en_alguna = {c.get("code") for d in careers.values() for c in d.get("courses") or []}
    nombres = set((doc["datos"].get("names") or {}).keys())
    for car, d in careers.items():
        validar_carrera_info(ruta, car, d, h)
        extraida = d.get("verificacion") == "extraida_automaticamente"
        cursos = d.get("courses") or []
        codigos = [c.get("code") for c in cursos]
        for c in {x for x in codigos if codigos.count(x) > 1}:
            h.agregar(ruta, "FORMATO", "error", f"{car}: materia repetida {c}")
        propios = set(codigos)
        semestre = {c.get("code"): c.get("sem") for c in cursos}
        grafo: dict[str, set[str]] = {}
        for c in cursos:
            codigo, req = c.get("code"), str(c.get("req") or "")
            if not codigo:
                h.agregar(ruta, "FORMATO", "error", f"{car}: materia sin código")
                continue
            if not isinstance(c.get("credits"), int) or c["credits"] < 0:
                h.agregar(ruta, "FORMATO", "error", f"{car}: créditos inválidos en {codigo}")
            sem = c.get("sem")
            if not (sem == "V" or (isinstance(sem, int) and not isinstance(sem, bool) and sem >= 1)
                    or (isinstance(sem, str) and sem.isdigit() and int(sem) >= 1)):
                h.agregar(ruta, "SEMESTRE", "error", f"{car}: semestre inválido en {codigo}")
            estado = c.get("estado_requisito")
            if estado is not None:
                if estado not in ESTADOS_REQUISITO:
                    h.agregar(ruta, "ESTADO_REQUISITO", "error", f"{car}: estado desconocido en {codigo}")
                elif (estado in ("no_interpretable", "no_consultado", "sin_requisitos", "casilla") and req.strip()) \
                        or (estado == "publicado" and not req.strip()):
                    h.agregar(ruta, "ESTADO_REQUISITO", "error",
                              f"{car}: {codigo} tiene estado {estado} contradictorio con su requisito")
            if not c.get("placeholder") and not CODIGO_MATERIA.match(str(codigo)):
                h.agregar(ruta, "FORMATO", "advertencia", f"{car}: código de materia inusual {codigo}")
            if not req.strip():
                continue
            toks = _tokens(req)
            if toks is None or not _bien_formada(toks):
                h.agregar(ruta, "PRERREQUISITO", "error", f"{car}: requisito mal formado en {codigo}: {req!r}")
                continue
            refs = {t for t in toks if t not in "()&|" and not re.match(r"^[A-Z]+>=\d+$", t)}
            if codigo in refs:
                h.agregar(ruta, "PRERREQUISITO", "error", f"{car}: {codigo} se requiere a sí misma")
            for r in sorted(refs - propios - nombres):
                if r in en_alguna:
                    continue  # materia de otra carrera del mismo archivo
                if extraida:
                    h.agregar(ruta, "NOMBRE", "advertencia", f"{car}: {codigo} cita {r}, sin nombre publicado")
                else:
                    h.agregar(ruta, "PRERREQUISITO", "error", f"{car}: {codigo} requiere {r}, que no está en la "
                              "malla ni en 'names' (requisito externo sin nombre)")
            for r in sorted(refs & propios):
                if _orden_semestre(c.get("sem")) < _orden_semestre(semestre[r]) != 99:
                    h.agregar(ruta, "ORDEN", "advertencia",
                              f"{car}: {codigo} (semestre {c.get('sem')}) cita {r} (semestre {semestre[r]})")
            grafo[codigo] = refs & propios
        for ciclo in _ciclos(grafo):
            if extraida:
                h.agregar(ruta, "PRERREQUISITO", "advertencia",
                          f"{car}: ciclo entre alternativas {' → '.join(ciclo)} (el servicio omite la alternativa "
                          "que lo cierra e informa el ajuste)")
            else:
                h.agregar(ruta, "PRERREQUISITO", "error", f"{car}: ciclo de prerrequisitos {' → '.join(ciclo)}")
    validar_texto_personal(ruta, doc["texto"], h)


def comparar_versiones(ruta, anterior: dict, nueva: dict, h: Hallazgos):
    """Diferencias de versión carrera por carrera (advertencias informativas)."""
    a, b = anterior.get("careers", {}), nueva.get("careers", {})
    for car in sorted(a.keys() - b.keys()):
        h.agregar(ruta, "VERSION", "advertencia", f"{car}: carrera presente solo en la versión anterior")
    for car in sorted(b.keys() - a.keys()):
        h.agregar(ruta, "VERSION", "advertencia", f"{car}: carrera nueva")
    for car in sorted(a.keys() & b.keys()):
        ca = {c["code"]: c for c in a[car].get("courses", [])}
        cb = {c["code"]: c for c in b[car].get("courses", [])}
        for codigo in sorted(ca.keys() - cb.keys()):
            h.agregar(ruta, "VERSION", "advertencia", f"{car}: {codigo} ya no está en la malla")
        for codigo in sorted(cb.keys() - ca.keys()):
            h.agregar(ruta, "VERSION", "advertencia", f"{car}: {codigo} es nueva en la malla")
        for codigo in sorted(ca.keys() & cb.keys()):
            for campo in ("name", "credits", "sem", "req", "estado_requisito", "placeholder", "notas_minimas"):
                if str(ca[codigo].get(campo, "")) != str(cb[codigo].get(campo, "")):
                    h.agregar(ruta, "VERSION", "advertencia", f"{car}: {codigo} cambió {campo}")


def _ciclos(grafo: dict[str, set[str]]) -> list[list[str]]:
    """Ciclos encontrados por DFS (uno por arista de retorno)."""
    estado: dict[str, int] = {}
    ciclos: list[list[str]] = []

    def dfs(n, pila):
        estado[n] = 1
        for m in sorted(grafo.get(n, ())):
            if estado.get(m) == 1:
                ciclos.append(pila[pila.index(m):] + [m] if m in pila else [n, m])
            elif not estado.get(m):
                dfs(m, pila + [m])
        estado[n] = 2

    for n in grafo:
        if not estado.get(n):
            dfs(n, [n])
    return ciclos


def validar_texto_personal(ruta, texto: str, h: Hallazgos):
    for nombre, patron in (("correo", CORREO), ("ID Banner", BANNER), ("cédula", CEDULA)):
        if patron.search(texto):
            h.agregar(ruta, "DATO_PERSONAL", "error", f"posible {nombre} en el archivo (el valor no se reproduce)")


def validar(rutas: list[Path], malla: Path | None = None, privado: bool = False,
            comparar: Path | None = None) -> Hallazgos:
    h = Hallazgos()
    codigos_malla = None
    if malla:
        doc = leer(malla, h)
        if doc and doc["tipo"] == "malla":
            codigos_malla = {c["code"] for d in doc["datos"]["careers"].values() for c in d.get("courses", [])}
            codigos_malla |= set((doc["datos"].get("names") or {}).keys())
    for ruta in rutas:
        doc = leer(ruta, h)
        if not doc:
            continue
        if doc["tipo"] == "malla":
            validar_malla(ruta, doc, h)
            if comparar:
                anterior = leer(comparar, h)
                if anterior and anterior["tipo"] == "malla":
                    comparar_versiones(ruta, anterior["datos"], doc["datos"], h)
        else:
            validar_oferta(ruta, doc, h, codigos_malla, privado)
    return h


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Valida ofertas y mallas de USFQ Schedule.")
    p.add_argument("archivos", nargs="+", type=Path)
    p.add_argument("--malla", type=Path, help="malla para comprobar que los códigos de la oferta existen")
    p.add_argument("--comparar", type=Path, help="versión anterior de las mallas para informar diferencias")
    p.add_argument("--json", action="store_true", help="salida JSON")
    p.add_argument("--privado", "--catalogo-autorizado", dest="privado", action="store_true",
                   help="catálogo funcional autorizado o importación privada: acepta nombres reales de docentes "
                        "(sigue rechazando correos, cédulas, IDs Banner y teléfonos)")
    a = p.parse_args(argv)
    h = validar(a.archivos, a.malla, a.privado, a.comparar)
    if a.json:
        print(json.dumps({"errores": len(h.errores), "hallazgos": h.items}, ensure_ascii=False, indent=1))
    else:
        for x in h.items:
            print(f"[{x['severidad'].upper():11}] {x['codigo']:14} {x['archivo']}: {x['detalle']}"
                  + (f" ({x['donde']})" if x["donde"] else ""))
        print(f"{len(h.errores)} errores, {len(h.items) - len(h.errores)} advertencias")
    return 1 if h.errores else 0


if __name__ == "__main__":
    sys.exit(main())
