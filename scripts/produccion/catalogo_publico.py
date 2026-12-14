"""Mide el catálogo publicado leyendo la API pública de la propia aplicación (solo GET, sin credenciales).

No vuelve a extraer nada de la universidad: lee ``/api/v1/offerings`` y ``/api/v1/careers`` del despliegue.
Nunca imprime ni guarda nombres de docentes: solo conteos y huellas.

    # Huella y conteos de la oferta publicada (comparar antes y después de republicar)
    python -m scripts.produccion.catalogo_publico huella --url https://usfq-schedule.vercel.app

    # Cobertura por carrera con la oferta de producción
    python -m scripts.produccion.catalogo_publico cobertura --url https://usfq-schedule.vercel.app \
        --salida docs/mallas_cobertura_produccion.md
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from collections import Counter
from pathlib import Path

from scripts.mallas.construir_catalogo import cobertura

AGENTE = "usfq-schedule-verificacion/1.0"


def leer_json(url: str) -> dict:
    peticion = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept": "application/json"})
    with urllib.request.urlopen(peticion, timeout=120) as r:  # noqa: S310 (URL indicada por quien lo ejecuta)
        return json.load(r)


def oferta_publicada(url: str | None, archivo: Path | None, periodo: str) -> dict:
    if archivo:
        return json.loads(archivo.read_text(encoding="utf-8"))
    return leer_json(url.rstrip("/") + f"/api/v1/offerings?term={periodo}")


def huella(oferta: dict) -> dict:
    """Conteos y SHA-256 canónico de las secciones (ordenadas por NRC). Sin nombres."""
    secciones = sorted(oferta["secciones"], key=lambda s: s["nrc"])
    canonico = json.dumps(secciones, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    reuniones = [r for s in secciones for r in s.get("reuniones", [])]
    return {
        "periodo": oferta.get("periodo"),
        "nrc": len(secciones),
        "nrc_distintos": len({s["nrc"] for s in secciones}),
        "materias": len({s["codigo"] for s in secciones}),
        "docentes": len({d for s in secciones for d in s.get("docentes", [])}),
        "bloques_publicados": sum(len(s.get("bloques_publicados") or []) for s in secciones),
        "nrc_con_horario_semanal": sum(1 for s in secciones if s.get("reuniones")),
        "reuniones_por_dia": len(reuniones),
        "campus": len({r.get("campus") for r in reuniones if r.get("campus")}),
        "edificios": len({r.get("edificio") for r in reuniones if r.get("edificio")}),
        "aulas": len({(r.get("edificio"), r.get("aula")) for r in reuniones if r.get("aula")}),
        "cupos_totales": sum(s.get("cupos") or 0 for s in secciones),
        "vinculos": sum(len(s.get("vinculos", [])) for s in secciones),
        "con_restricciones": sum(1 for s in secciones if s.get("restricciones")),
        "sha256_secciones": hashlib.sha256(canonico.encode("utf-8")).hexdigest(),
    }


def cobertura_md(mallas: dict, oferta: dict, origen: str) -> str:
    ofertados = Counter(s["codigo"] for s in oferta["secciones"])
    cob = cobertura(mallas, ofertados)
    total = len(oferta["secciones"])
    filas = []
    for codigo, c in cob.items():
        carrera = mallas["careers"][codigo]
        pendientes = sum(1 for x in carrera["courses"] if x.get("estado_requisito") == "no_interpretable")
        filas.append((codigo, carrera, c, pendientes))
    filas.sort(key=lambda f: (-f[2]["con_oferta"] / max(1, f[2]["materias"]), f[0]))
    con_alguna = sum(1 for f in filas if f[2]["con_oferta"])
    lineas = [
        "# Cobertura de la oferta de producción por carrera", "",
        f"Oferta: {origen}, período {oferta.get('periodo')}, **{total} NRC** (catálogo funcional autorizado). "
        f"Mallas: `public/data/mallas.json` ({len(cob)} carreras). Generado con "
        "`python -m scripts.produccion.catalogo_publico cobertura`; no se extrajo nada de la universidad.", "",
        "**Cómo leerlo.** «Sin NRC» significa que el catálogo **cargado** no tiene secciones de esa materia, no que "
        "la universidad no la ofrezca: los 1.181 NRC cubren 19 áreas. En la aplicación esas materias muestran "
        "«Esta materia no tiene secciones disponibles en el catálogo académico cargado». "
        "«NRC» cuenta las secciones cuyo código está en la malla (incluye componentes vinculados). "
        "«Requisitos por verificar» son entradas con requisito no interpretable: se tratan como desconocidos, "
        "nunca como «sin requisitos».", "",
        f"Carreras con al menos una materia con NRC: **{con_alguna} de {len(cob)}**.", "",
        "| Código | Carrera | Colegio | Verificación | Materias reales | Con NRC | Sin NRC | NRC | Cobertura "
        "| Requisitos por verificar |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for codigo, carrera, c, pendientes in filas:
        porcentaje = f"{100 * c['con_oferta'] / c['materias']:.0f} %" if c["materias"] else "—"
        verificacion = "a mano" if carrera.get("verificacion") == "verificada_manualmente" else "automática"
        lineas.append(
            f"| {codigo} | {carrera.get('title', '')} | {carrera.get('colegio') or '—'} | {verificacion} "
            f"| {c['materias']} | {c['con_oferta']} | {c['materias'] - c['con_oferta']} | {c['nrc']} "
            f"| {porcentaje} | {pendientes} |")
    return "\n".join(lineas) + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("accion", choices=("huella", "cobertura"))
    origen = p.add_mutually_exclusive_group(required=True)
    origen.add_argument("--url", help="raíz del despliegue, p. ej. https://usfq-schedule.vercel.app")
    origen.add_argument("--archivo", type=Path, help="respuesta guardada de /api/v1/offerings")
    p.add_argument("--periodo", default="202620")
    p.add_argument("--mallas", type=Path, default=Path("public/data/mallas.json"))
    p.add_argument("--salida", type=Path)
    a = p.parse_args(argv)
    oferta = oferta_publicada(a.url, a.archivo, a.periodo)
    if a.accion == "huella":
        print(json.dumps(huella(oferta), ensure_ascii=False, indent=2))
        return 0
    mallas = json.loads(a.mallas.read_text(encoding="utf-8"))
    texto = cobertura_md(mallas, oferta, f"`{a.url}/api/v1/offerings`" if a.url else f"`{a.archivo.name}`")
    if a.salida:
        a.salida.write_text(texto, encoding="utf-8")
    else:
        sys.stdout.write(texto)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
