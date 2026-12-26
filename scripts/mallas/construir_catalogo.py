"""Construye el ``mallas.json`` multicarrera y su informe de importación.

Entradas:

* ``--base``: el ``mallas.json`` vigente. De él se toman **sin cambios** las
  materias de las carreras verificadas a mano en v1.0 (``1CMP`` y ``1MAC``).
* ``--extraidas``, ``--inventario``, ``--procedencia``: salida de
  ``extraer_mallas.py`` (mallas públicas de las demás carreras).
* ``--oferta`` (opcional, repetible): archivos de oferta con el formato del
  importador, solo para medir cobertura (qué materias tienen NRC cargados).

Salidas: el ``mallas.json`` combinado, ``conteos.json`` (carrera -> materias,
para ``--expected-courses @conteos.json``) y un informe Markdown con el
inventario, el estado de verificación, las diferencias de versión de las
carreras verificadas y la cobertura de oferta. Es determinista: con las mismas
entradas produce los mismos archivos.

Uso::

    python -m scripts.mallas.construir_catalogo --base public/data/mallas.json \\
        --extraidas data/mallas/mallas_extraidas.json --inventario data/mallas/inventario_carreras.json \\
        --procedencia data/mallas/procedencia.json --oferta public/data/oferta.json \\
        --salida public/data/mallas.json --conteos data/mallas/conteos.json --reporte docs/mallas_importacion.md
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from domain.carreras import VERIFICADAS_V1
from scripts.mallas.extraer_mallas import BASE, url_malla
from services.cohortes import version_carrera

INFO_COPIADA = ("colegio", "nombre_banner", "titulos_otorgados", "titulo_publicado", "creditos_totales_publicados",
                "guia_especializacion")
CAMPOS_COMPARADOS = ("name", "credits", "sem", "req", "placeholder")


def _leer(ruta: Path | str) -> dict:
    return json.loads(Path(ruta).read_text(encoding="utf-8"))


def diferencias_version(verificada: dict, extraida: dict) -> dict:
    """Compara la versión verificada (v1.0) de una carrera con la publicada hoy."""
    a = {c["code"]: c for c in verificada["courses"]}
    b = {c["code"]: c for c in extraida["courses"]}
    cambios = []
    for codigo in sorted(a.keys() & b.keys()):
        for campo in CAMPOS_COMPARADOS:
            va, vb = a[codigo].get(campo, False if campo == "placeholder" else ""), \
                b[codigo].get(campo, False if campo == "placeholder" else "")
            if campo == "name":
                va, vb = " ".join(str(va).split()), " ".join(str(vb).split())
                if va.replace(" ", "") == vb.replace(" ", ""):
                    continue  # solo espacios: no es un cambio de contenido
            if str(va) != str(vb):
                cambios.append({"codigo": codigo, "campo": campo, "verificada": va, "publicada": vb})
    return {"solo_verificada": sorted(a.keys() - b.keys()), "solo_publicada": sorted(b.keys() - a.keys()),
            "cambios": cambios}


SIN_NOMBRE = "(sin nombre publicado)"


def _con_nombres(datos: dict) -> dict:
    """La malla digital publica algunas casillas sin nombre; el importador exige uno.

    No se inventa: se rotula «(sin nombre publicado)» y se deja un aviso en la carrera.
    """
    vacias = [c["code"] for c in datos["courses"] if not str(c.get("name", "")).strip()]
    if not vacias:
        return datos
    datos = dict(datos, courses=[dict(c, name=SIN_NOMBRE) if c["code"] in vacias else c for c in datos["courses"]],
                 avisos=list(datos.get("avisos", ())) + [f"{c}: la malla no publica su nombre" for c in vacias])
    return datos


def combinar(base: dict, extraidas: dict, inventario: dict, procedencia: dict) -> tuple[dict, dict, dict]:
    careers, diferencias = {}, {}
    consultada_base = base.get("retrieved", "")
    for codigo, datos in extraidas["careers"].items():
        if codigo in VERIFICADAS_V1 and codigo in base["careers"]:
            verificada = dict(base["careers"][codigo])
            for clave in INFO_COPIADA:
                if clave in datos:
                    verificada[clave] = datos[clave]
            verificada.setdefault("fuente", url_malla(codigo))
            verificada.setdefault("consultado", consultada_base)
            verificada["verificacion"] = "verificada_manualmente"
            verificada["avisos"] = list(base["careers"][codigo].get("avisos", ()))
            careers[codigo] = verificada
            diferencias[codigo] = diferencias_version(base["careers"][codigo], datos)
        else:
            careers[codigo] = _con_nombres(datos)
    for codigo in VERIFICADAS_V1:  # nunca se pierde una carrera verificada
        if codigo not in careers and codigo in base["careers"]:
            careers[codigo] = base["careers"][codigo]
    ausentes = base["careers"].keys() - careers.keys()
    if ausentes:
        raise ValueError("EXTRACCION_INCOMPLETA " + ", ".join(sorted(ausentes)))
    for codigo, anterior in base["careers"].items():
        if anterior.get("cohortes"):
            if version_carrera(anterior) != version_carrera(careers[codigo]):
                raise ValueError(f"COHORTE_REQUIERE_REVISION {codigo}")
            careers[codigo] = dict(careers[codigo], cohortes=anterior["cohortes"])
    nombres = dict(base.get("names", {}))
    for codigo, nombre in extraidas.get("names", {}).items():
        nombres.setdefault(codigo, nombre)
    consultas = [c.get("consultado", "") for c in careers.values() if c.get("consultado")]
    mallas = {
        "source": f"{BASE}/DetalleMallaCurricular/DetalleMalla",
        "retrieved": max(consultas) if consultas else extraidas.get("retrieved", ""),
        "note": ("Mallas de grado de la USFQ leídas de la malla digital pública. 1CMP y 1MAC conservan la versión "
                 "verificada manualmente en v1.0; las demás se extrajeron automáticamente (ver 'verificacion' y "
                 "'consultado' por carrera). '&' = Y, '|' = O. 'ESLEXO>=n' = nivel de inglés exonerado >= n; "
                 "'GREXO>=1' = exoneración de prerrequisito por posgrado. Un 'estado_requisito' "
                 "'no_interpretable' o 'no_consultado' significa regla desconocida, no ausencia de requisitos. "
                 "La malla está sujeta a cambios; verificar con la universidad."),
        "careers": dict(sorted(careers.items())),
        "names": dict(sorted(nombres.items())),
    }
    conteos = {c: len(v["courses"]) for c, v in mallas["careers"].items()}
    estado_inventario = {c["codigo"]: c.get("estado_extraccion", "") for c in inventario["carreras"]}
    informe = {"inventario": inventario, "procedencia": procedencia, "diferencias": diferencias,
               "estado_inventario": estado_inventario}
    return mallas, conteos, informe


def codigos_ofertados(rutas: list[Path]) -> Counter:
    total: Counter = Counter()
    for ruta in rutas:
        for fila in _leer(ruta)["ofertas"]:
            total[fila["codigo"]] += 1
    return total


def cobertura(mallas: dict, ofertados: Counter) -> dict:
    """Por carrera: materias reales (no casillas) con y sin NRC en la oferta cargada."""
    salida = {}
    for codigo, datos in mallas["careers"].items():
        reales = [c["code"] for c in datos["courses"] if not c.get("placeholder")]
        con = [c for c in reales if ofertados.get(c)]
        salida[codigo] = {"materias": len(reales), "con_oferta": len(con), "nrc": sum(ofertados[c] for c in con)}
    return salida


def compartidas(mallas: dict) -> tuple[int, int]:
    """(materias reales en más de una carrera, materias reales exclusivas de una carrera)."""
    uso: Counter = Counter()
    for datos in mallas["careers"].values():
        for c in {x["code"] for x in datos["courses"] if not x.get("placeholder")}:
            uso[c] += 1
    return sum(1 for n in uso.values() if n > 1), sum(1 for n in uso.values() if n == 1)


def _sin_nombre(mallas: dict) -> set[str]:
    from services.requisitos import analizar, codigos, es_condicion
    conocidos = set(mallas["names"]) | {c["code"] for d in mallas["careers"].values() for c in d["courses"]}
    return {x for d in mallas["careers"].values() for c in d["courses"] for x in codigos(analizar(c["req"]))
            if not es_condicion(x) and x not in conocidos}


def informe_md(mallas: dict, informe: dict, cob: dict | None, fuentes_oferta: list[str]) -> str:
    inv = informe["inventario"]
    careers = mallas["careers"]
    estados = Counter(c.get("estado_requisito", "verificado") for d in careers.values() for c in d["courses"])
    total_materias = sum(len(d["courses"]) for d in careers.values())
    multi, exclusivas = compartidas(mallas)
    por_verificacion = Counter(d.get("verificacion") for d in careers.values())
    sin_malla = sum(1 for e in informe["estado_inventario"].values() if e != "extraida")
    lineas = [
        "# Importación de mallas multicarrera",
        "",
        "Informe generado por `scripts/mallas/construir_catalogo.py`; no editar a mano.",
        "",
        "## Resumen",
        "",
        "| Medida | Valor |",
        "|---|---|",
        f"| Filas publicadas en el inventario oficial de grado | {inv['filas_publicadas']} |",
        f"| Carreras distintas (código único) | {len(inv['carreras'])} |",
        f"| Carreras con malla importada | {len(careers)} |",
        f"| Verificadas manualmente (v1.0) | {por_verificacion['verificada_manualmente']} |",
        f"| Extraídas automáticamente | {por_verificacion['extraida_automaticamente']} |",
        f"| Carreras sin malla publicada (error de la fuente) | {sin_malla} |",
        f"| Entradas de malla (materias y casillas) | {total_materias} |",
        f"| Materias reales compartidas por 2 o más carreras | {multi} |",
        f"| Materias reales exclusivas de una carrera | {exclusivas} |",
        f"| Inventario consultado | {inv['consultado']} |",
        "",
        "Estados de requisito: " + ", ".join(f"`{k}` {v}" for k, v in sorted(estados.items())) + ".",
        "`verificado` = revisado a mano en v1.0; `publicado` = leído de la malla digital; `casilla` = espacio genérico "
        "(optativa, electiva, área) sin requisito propio.",
        "",
        "## Carreras por colegio",
        "",
        "| Colegio | Código | Carrera | Entradas | Créditos (suma) | Créditos publicados | Verificación | Consultado |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for codigo, d in sorted(careers.items(), key=lambda x: (x[1].get("colegio", ""), x[1]["title"], x[0])):
        suma = sum(c["credits"] for c in d["courses"])
        publicado = d.get("creditos_totales_publicados")
        marca = "" if publicado in (None, suma) else " ⚠"
        lineas.append(f"| {d.get('colegio', '')} | {codigo} | {d['title']} | {len(d['courses'])} | {suma}{marca} | "
                      f"{publicado if publicado is not None else '—'} | {d.get('verificacion', '')} | "
                      f"{str(d.get('consultado', ''))[:10]} |")
    sin = [c for c in inv["carreras"] if c.get("estado_extraccion") != "extraida"]
    lineas += ["", "## Carreras del inventario sin malla importada", ""]
    if sin:
        lineas += ["| Código | Nombre Banner | Título | Motivo |", "|---|---|---|---|"]
        for c in sin:
            lineas.append(f"| {c['codigo']} | {c['nombre_banner']} | {' / '.join(c['titulos_otorgados'])} | "
                          f"la página oficial de la malla respondió con error ({c.get('estado_extraccion')}) |")
        lineas += ["", "No se inventa su malla: quedan fuera del catálogo hasta que la fuente la publique."]
    else:
        lineas.append("Ninguna.")
    citados_sin_nombre = sorted(_sin_nombre(mallas))
    lineas += ["", "## Códigos citados sin nombre publicado", "",
               ("La fuente cita estos códigos en requisitos sin publicar su descripción; la interfaz muestra solo "
                "el código: " + ", ".join(f"`{c}`" for c in citados_sin_nombre) + ".") if citados_sin_nombre
               else "Ninguno."]
    avisos = [(c, a) for c, d in careers.items() for a in d.get("avisos", ())]
    lineas += ["", "## Avisos de la fuente", ""]
    lineas += [f"- **{c}**: {a}" for c, a in avisos] or ["Ninguno."]
    lineas += ["", "## Diferencias de versión de las carreras verificadas", "",
               "Se conserva la versión verificada en v1.0. Diferencias con la malla publicada hoy:", ""]
    for codigo, dif in sorted(informe["diferencias"].items()):
        lineas.append(f"### {codigo}")
        lineas.append("")
        if not (dif["solo_verificada"] or dif["solo_publicada"] or dif["cambios"]):
            lineas += ["Sin diferencias de contenido.", ""]
            continue
        if dif["solo_verificada"]:
            lineas.append("- Solo en la versión verificada: " + ", ".join(f"`{x}`" for x in dif["solo_verificada"]))
        if dif["solo_publicada"]:
            lineas.append("- Solo en la publicada hoy: " + ", ".join(f"`{x}`" for x in dif["solo_publicada"]))
        for cambio in dif["cambios"]:
            lineas.append(f"- `{cambio['codigo']}` {cambio['campo']}: "
                          f"`{cambio['verificada']}` → `{cambio['publicada']}`")
        lineas.append("")
    if cob is not None:
        lineas += ["## Cobertura de la oferta cargada", "",
                   "Fuente de oferta: " + ", ".join(fuentes_oferta) + ". "
                   "La oferta del repositorio es la proyección histórica de 1CMP/1MAC con docentes seudonimizados; "
                   "el catálogo funcional de 202620 tiene 1.181 NRC de 19 áreas (`docs/fuentes_academicas.md`). "
                   "Ninguna de las dos abarca toda la oferta de la universidad: \"sin NRC\" significa que la oferta "
                   "**cargada** no tiene secciones de esa materia, no que la universidad no la ofrezca. Por eso la "
                   "cobertura de las carreras fuera de 1CMP/1MAC es una cota inferior.", "",
                   "| Código | Materias reales | Con NRC | NRC | Cobertura |", "|---|---|---|---|---|"]
        for codigo, c in sorted(cob.items(), key=lambda x: (-x[1]["con_oferta"] / max(1, x[1]["materias"]), x[0])):
            porcentaje = f"{100 * c['con_oferta'] / c['materias']:.0f} %" if c["materias"] else "—"
            lineas.append(f"| {codigo} | {c['materias']} | {c['con_oferta']} | {c['nrc']} | {porcentaje} |")
    lineas += ["", "## Procedencia", "",
               f"- Inventario: {inv['fuente']}",
               f"- Malla por carrera: `{BASE}/DetalleMallaCurricular/DetalleMalla?codigoCarrera=<código>`",
               f"- Requisitos por materia: `{BASE}/DetalleMallaCurricular/PreRequisitos`",
               "- La huella SHA-256 de cada página está en `data/mallas/procedencia.json`.",
               "- No se extrajo oferta, NRC, docentes, aulas, horarios ni cupos.", ""]
    return "\n".join(lineas)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--base", type=Path, default=Path("public/data/mallas.json"))
    p.add_argument("--extraidas", type=Path, default=Path("data/mallas/mallas_extraidas.json"))
    p.add_argument("--inventario", type=Path, default=Path("data/mallas/inventario_carreras.json"))
    p.add_argument("--procedencia", type=Path, default=Path("data/mallas/procedencia.json"))
    p.add_argument("--oferta", type=Path, action="append", default=[])
    p.add_argument("--salida", type=Path, default=Path("public/data/mallas.json"))
    p.add_argument("--conteos", type=Path, default=Path("data/mallas/conteos.json"))
    p.add_argument("--reporte", type=Path, default=Path("docs/mallas_importacion.md"))
    a = p.parse_args(argv)
    mallas, conteos, informe = combinar(_leer(a.base), _leer(a.extraidas), _leer(a.inventario), _leer(a.procedencia))
    from persistence.catalog_import import validate_curriculum
    validate_curriculum(mallas)
    cob = cobertura(mallas, codigos_ofertados(a.oferta)) if a.oferta else None
    a.salida.write_text(json.dumps(mallas, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    a.conteos.parent.mkdir(parents=True, exist_ok=True)
    a.conteos.write_text(json.dumps(conteos, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    rutas_oferta = [f"`{str(x).replace(chr(92), '/')}` ({len(_leer(x)['ofertas'])} NRC)" for x in a.oferta]
    a.reporte.write_text(informe_md(mallas, informe, cob, rutas_oferta), encoding="utf-8")
    print(f"Carreras: {len(mallas['careers'])}; entradas: {sum(conteos.values())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
