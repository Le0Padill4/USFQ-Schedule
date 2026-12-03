"""Normaliza una exportación del catálogo de cursos USFQ a ``public/data/oferta.json``.

La exportación se obtiene en el navegador con la sesión del propio estudiante
(procedimiento en ``docs/importacion_oferta.md``). Cada registro conserva solo
campos académicos y el **nombre** visible de los docentes; el procedimiento
descarta correo e ID Banner antes de guardar nada.

Uso (repositorio y demo de PAA: docentes sintéticos, por defecto):
    python scripts/oferta/normalizar_oferta.py exportacion.json \
        --mallas public/data/mallas.json --salida public/data/oferta.json

Importación privada con nombres reales (fuera de git, p. ej. data/privado/):
    python scripts/oferta/normalizar_oferta.py exportacion.json --docentes reales \
        --salida data/privado/oferta_202620.json
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path

DIAS = (("lunes", "L"), ("martes", "M"), ("miercoles", "X"), ("jueves", "J"),
        ("viernes", "V"), ("sabado", "S"), ("domingo", "D"))
# Optativas de gestión de proyectos de 1CMP que no aparecen como código en la malla.
EXTRAS = ("ADM 4006", "DIT 4001", "ICV 4080", "IIN 4011", "REL 4005")
_CODIGO_LIGA = re.compile(r"\|\s*([A-Z0-9]+)\s*\|")


def codigos_liga(liga: str | None) -> list[str]:
    """Códigos de «Agrupado con» en el orden publicado: '| VJ | | VK | ' -> ['VJ', 'VK']."""
    return _CODIGO_LIGA.findall(liga or "")


_BLOQUE_RESTRICCION = re.compile(r"([A-ZÁÉÍÓÚÑ ]+?)\s+(INCLUIDOS|EXCLUIDOS|INCLUIDAS|EXCLUIDAS)\s*:")


def restricciones(texto: str | None) -> dict:
    """'CAMPUS INCLUIDOS: ; Cumbayá; CLASES EXCLUIDOS: ; Primer Año, Semestre 1;' ->
    {'campus_incluidos': ['Cumbayá'], 'clases_excluidos': ['Primer Año, Semestre 1']}.

    Acepta el HTML original (<strong>, <br>) o el texto ya limpio. Conserva los valores tal cual.
    """
    limpio = re.sub(r"<br\s*/?>", "; ", str(texto or ""), flags=re.I)
    limpio = re.sub(r"<[^>]*>", "", limpio)
    limpio = re.sub(r"\s+", " ", limpio).strip()
    salida: dict[str, list[str]] = {}
    marcas = list(_BLOQUE_RESTRICCION.finditer(limpio))
    for i, m in enumerate(marcas):
        fin = marcas[i + 1].start() if i + 1 < len(marcas) else len(limpio)
        clave = (m.group(1).strip() + "_" + m.group(2)).lower().replace(" ", "_")
        clave = clave.replace("incluidas", "incluidos").replace("excluidas", "excluidos")
        valores = [v.strip() for v in limpio[m.end():fin].split(";") if v.strip()]
        salida.setdefault(clave, []).extend(valores)
    return salida


def _hora(hhmm: str) -> str:
    hhmm = str(hhmm or "").strip()
    if not re.fullmatch(r"\d{3,4}", hhmm):
        raise ValueError(f"hora inválida: {hhmm!r}")
    hhmm = hhmm.zfill(4)
    return f"{hhmm[:2]}:{hhmm[2:]}"


def bloques_publicados(reuniones: list[dict], campus: str) -> list[dict]:
    from datetime import datetime

    bloques = []
    for r in reuniones:
        dias = "".join(letra for campo, letra in DIAS if str(r.get(campo) or "").strip())
        bloque = {"dias": dias}
        for origen, destino in (("hora_inicio", "inicio"), ("hora_fin", "fin")):
            if r.get(origen):
                bloque[destino] = _hora(r[origen])
        for campo in ("fecha_inicio", "fecha_fin"):
            if r.get(campo):
                bloque[campo] = datetime.strptime(r[campo], "%d/%m/%Y").date().isoformat()
        if r.get("campus") or campus:
            bloque["campus"] = str(r.get("campus") or campus).strip()
        for campo in ("edificio", "aula"):
            if r.get(campo):
                bloque[campo] = str(r[campo]).strip()
        bloques.append(bloque)
    return bloques


def horarios(reuniones: list[dict]) -> list[dict]:
    salida = []
    for r in reuniones or []:
        dias = "".join(letra for campo, letra in DIAS if str(r.get(campo) or "").strip())
        if not dias:
            continue  # reunión sin días (p. ej. en línea 0000-0001): no hay bloque que ubicar
        lugar = " ".join(p for p in (str(r.get("edificio") or "").strip(), str(r.get("aula") or "").strip()) if p)
        salida.append({"dias": dias, "inicio": _hora(r.get("hora_inicio")), "fin": _hora(r.get("hora_fin")),
                       "lugar": lugar})
    return salida


def codigo_malla(codigo_catalogo: str, malla: set[str]) -> str:
    """Las versiones en inglés (sufijo E) cuentan como la materia de la malla si solo esa existe."""
    if codigo_catalogo in malla or not codigo_catalogo.endswith("E"):
        return codigo_catalogo
    base = codigo_catalogo[:-1]
    return base if base in malla else codigo_catalogo


def seudonimizar(ofertas: list[dict], semilla: int | None = None) -> None:
    """Reemplaza cada docente real por «Docente Sintético NNN» (en el lugar).

    Conserva la estructura: el mismo docente en varios NRC recibe el mismo seudónimo, los NRC con
    varios docentes siguen teniendo varios y los NRC sin docente siguen vacíos. El orden de
    asignación es aleatorio y la semilla no se guarda, así que el seudónimo no revela el nombre
    ni su orden alfabético.
    """
    reales = sorted({d for o in ofertas for d in o["docentes"]})
    random.Random(semilla).shuffle(reales)
    mapa = {nombre: f"Docente Sintético {i:03d}" for i, nombre in enumerate(reales, start=1)}
    for o in ofertas:
        o["docentes"] = [mapa[d] for d in o["docentes"]]
        o["docente"] = " / ".join(o["docentes"])


def _valor_publicado(value):
    return int(value) if value is not None and str(value).strip() else None


def normalizar(exportacion: dict, mallas: dict, modo_docentes: str = "sinteticos", semilla: int | None = None,
               alcance: str = "mallas") -> dict:
    if alcance not in ("mallas", "areas"):
        raise ValueError("alcance debe ser mallas o areas")
    malla = {c["code"] for d in mallas["careers"].values() for c in d["courses"]}
    permitidos = malla | set(EXTRAS)
    periodo = str(exportacion["periodo"])
    ofertas = []
    def clave(r):
        return (r["code_numb"], int(r["seq_num"] or 0), r["nrc"])

    for rec in sorted(exportacion["registros"].values(), key=clave):
        if str(rec.get("periodo")) != periodo:
            continue
        catalogo = str(rec["code_numb"]).replace("-", " ").strip()
        codigo = codigo_malla(catalogo, malla)
        if alcance == "mallas" and codigo not in permitidos:
            continue
        docentes = [str(p).strip() for p in rec.get("profesores") or [] if str(p).strip()]
        if any("@" in p for p in docentes):
            raise ValueError(f"NRC {rec['nrc']}: la exportación trae correos; solo se aceptan nombres")
        reuniones = rec.get("reuniones") or []
        bloques = horarios(reuniones)
        bloques_fuente = bloques_publicados(reuniones, rec.get("campus") or "")
        intervalos = {}
        for horario, fuente in zip(bloques, (b for b in bloques_fuente if b["dias"]), strict=True):
            clave_horario = (horario["dias"], horario["inicio"], horario["fin"])
            intervalos.setdefault(clave_horario, {k: fuente[k] for k in ("campus", "edificio", "aula") if k in fuente})
        ubicaciones = list(intervalos.values())
        item = {
            "nrc": str(rec["nrc"]), "codigo": codigo, "nombre": str(rec.get("nombre_curso") or "").strip(),
            "tipo": rec.get("tipo", ""), "paralelo": str(rec.get("seq_num", "")),
            "creditos": int(rec.get("creditos") or 0),
            "cupos": _valor_publicado(rec.get("maximo_registrados")),
            "inscritos": _valor_publicado(rec.get("numero_registrados")),
            "lugar": bloques[0]["lugar"] if bloques else "",
            "horarios": [{"dias": dias, "inicio": inicio, "fin": fin} for dias, inicio, fin in intervalos],
            "docentes": docentes, "docente": " / ".join(docentes),
            "liga": rec.get("liga") or "", "vinculos": codigos_liga(rec.get("liga")),
            "restricciones": restricciones(rec.get("restricciones")),
        }
        if any(ubicaciones):
            item["ubicaciones"] = ubicaciones
        if bloques_fuente:
            item["bloques_publicados"] = bloques_fuente
        if _valor_publicado(rec.get("cupos_reservados")):
            item["cupos_desglose"] = {
                "abiertos": _valor_publicado(rec.get("cupos_abiertos")),
                "abiertos_usados": _valor_publicado(rec.get("cupos_abiertos_usados")),
                "reservados": _valor_publicado(rec.get("cupos_reservados")),
                "reservados_usados": _valor_publicado(rec.get("cupos_reservados_usados")),
            }
        for campo in ("campus", "modalidad", "sesion"):
            if rec.get(campo):
                item[campo] = str(rec[campo]).strip()
        if catalogo != codigo:
            item["codigo_catalogo"] = catalogo
        ofertas.append(item)
    if modo_docentes == "sinteticos":
        seudonimizar(ofertas, semilla)
    elif modo_docentes != "reales":
        raise ValueError("docentes debe ser 'sinteticos' o 'reales'")
    return {
        "periodo": periodo,
        "periodo_nombre": exportacion.get("periodo_nombre", periodo),
        "docentes": ("sinteticos: seudónimos «Docente Sintético NNN» que conservan la estructura (varios por NRC, "
                     "sin asignar); los nombres reales solo existen en importaciones privadas fuera del repositorio"
                     if modo_docentes == "sinteticos" else
                     "REALES: importación privada; no subir al repositorio (ver docs/privacidad_docentes.md)"),
        "fuente": "https://catalogodecursos.usfq.edu.ec (Oferta de cursos), consultado con sesión de estudiante",
        "consultado": exportacion.get("fin") or exportacion.get("inicio", ""),
        "metodo": (f"{len(exportacion.get('areas', []))} consultas por área; "
                   + ("materias de 1CMP y 1MAC y optativas de gestión de proyectos de 1CMP."
                      if alcance == "mallas" else "todos los NRC del período en las áreas exportadas.")),
        "campos": ("cupos = capacidad máxima de registro; inscritos = estudiantes registrados al momento de la "
                   "consulta; docentes = nombres que muestra el catálogo (lista vacía si no hay docente asignado); "
                   "liga = texto original de «Agrupado con»; vinculos = sus códigos; restricciones = bloques "
                   "«X INCLUIDOS/EXCLUIDOS» del catálogo con sus valores originales. No se guardan correos ni "
                   "identificadores de docentes."),
        "ofertas": ofertas,
    }


def escribir(datos: dict, ruta: Path) -> None:
    """Una sección por línea para que los diffs de git sean legibles."""
    ofertas = datos["ofertas"]
    cabecera = {k: v for k, v in datos.items() if k != "ofertas"}
    texto = json.dumps(cabecera, ensure_ascii=False, separators=(",", ":"))[:-1]
    lineas = [json.dumps(o, ensure_ascii=False, separators=(",", ":")) for o in ofertas]
    ruta.write_text(texto + ',"ofertas":[' + ",\n".join(lineas) + "]}\n", encoding="utf-8")


RAIZ = Path(__file__).resolve().parents[2]


def _dentro_del_repo(ruta: Path) -> bool:
    ruta = ruta.resolve()
    privado = RAIZ / "data" / "privado"
    return (RAIZ in ruta.parents or ruta == RAIZ) and privado not in ruta.parents


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("exportacion", type=Path)
    p.add_argument("--mallas", type=Path, default=Path("public/data/mallas.json"))
    p.add_argument("--salida", type=Path, default=Path("public/data/oferta.json"))
    p.add_argument("--periodo-nombre", default=None)
    p.add_argument("--docentes", choices=("sinteticos", "reales"), default="sinteticos",
                   help="sinteticos (por defecto, para el repositorio) o reales (solo importación privada)")
    p.add_argument("--alcance", choices=("mallas", "areas"), default="mallas",
                   help="areas conserva todo el período de la exportación, sin filtrar por las mallas")
    a = p.parse_args(argv)
    if a.docentes == "reales" and _dentro_del_repo(a.salida):
        p.error("los nombres reales solo se escriben fuera del repositorio o en data/privado/ (ignorado por git)")
    exportacion = json.loads(a.exportacion.read_text(encoding="utf-8"))
    if a.periodo_nombre:
        exportacion["periodo_nombre"] = a.periodo_nombre
    datos = normalizar(exportacion, json.loads(a.mallas.read_text(encoding="utf-8")), a.docentes, alcance=a.alcance)
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    escribir(datos, a.salida)
    print(f"{len(datos['ofertas'])} secciones -> {a.salida}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
