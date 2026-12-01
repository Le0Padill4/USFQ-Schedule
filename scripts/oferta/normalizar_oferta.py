"""Normaliza una exportación del catálogo de cursos USFQ a ``public/data/oferta.json``.

La exportación se obtiene en el navegador con la sesión del propio estudiante
(procedimiento en ``docs/importacion_oferta.md``). Cada registro conserva solo
campos académicos y el **nombre** visible de los docentes; el procedimiento
descarta correo e ID Banner antes de guardar nada.

Uso:
    python scripts/oferta/normalizar_oferta.py exportacion.json \
        --mallas public/data/mallas.json --salida public/data/oferta.json
"""
from __future__ import annotations

import argparse
import json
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


def normalizar(exportacion: dict, mallas: dict) -> dict:
    malla = {c["code"] for d in mallas["careers"].values() for c in d["courses"]}
    permitidos = malla | set(EXTRAS)
    periodo = str(exportacion["periodo"])
    ofertas = []
    for rec in sorted(exportacion["registros"].values(), key=lambda r: (r["code_numb"], int(r["seq_num"] or 0), r["nrc"])):
        if str(rec.get("periodo")) != periodo:
            continue
        catalogo = str(rec["code_numb"]).replace("-", " ").strip()
        codigo = codigo_malla(catalogo, malla)
        if codigo not in permitidos:
            continue
        docentes = [str(p).strip() for p in rec.get("profesores") or [] if str(p).strip()]
        if any("@" in p for p in docentes):
            raise ValueError(f"NRC {rec['nrc']}: la exportación trae correos; solo se aceptan nombres")
        bloques = horarios(rec.get("reuniones"))
        item = {
            "nrc": str(rec["nrc"]), "codigo": codigo, "nombre": rec.get("nombre_curso", ""),
            "tipo": rec.get("tipo", ""), "paralelo": str(rec.get("seq_num", "")), "creditos": int(rec.get("creditos") or 0),
            "cupos": int(rec.get("maximo_registrados") or 0), "inscritos": int(rec.get("numero_registrados") or 0),
            "lugar": bloques[0]["lugar"] if bloques else "",
            "horarios": [{k: b[k] for k in ("dias", "inicio", "fin")} for b in bloques],
            "docentes": docentes, "docente": " / ".join(docentes),
            "liga": rec.get("liga") or "", "vinculos": codigos_liga(rec.get("liga")),
            "restricciones": restricciones(rec.get("restricciones")),
        }
        if catalogo != codigo:
            item["codigo_catalogo"] = catalogo
        ofertas.append(item)
    return {
        "periodo": periodo,
        "periodo_nombre": exportacion.get("periodo_nombre", periodo),
        "fuente": "https://catalogodecursos.usfq.edu.ec (Oferta de cursos), consultado con sesión de estudiante",
        "consultado": exportacion.get("fin") or exportacion.get("inicio", ""),
        "metodo": (f"{len(exportacion.get('areas', []))} consultas por área con 2 s de espera entre consultas; "
                   "se conservan solo las materias de las mallas 1CMP y 1MAC y las optativas de gestión de "
                   "proyectos de 1CMP."),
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


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("exportacion", type=Path)
    p.add_argument("--mallas", type=Path, default=Path("public/data/mallas.json"))
    p.add_argument("--salida", type=Path, default=Path("public/data/oferta.json"))
    p.add_argument("--periodo-nombre", default=None)
    a = p.parse_args(argv)
    exportacion = json.loads(a.exportacion.read_text(encoding="utf-8"))
    if a.periodo_nombre:
        exportacion["periodo_nombre"] = a.periodo_nombre
    datos = normalizar(exportacion, json.loads(a.mallas.read_text(encoding="utf-8")))
    escribir(datos, a.salida)
    print(f"{len(datos['ofertas'])} secciones -> {a.salida}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
