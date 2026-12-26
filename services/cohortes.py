"""Identidad curricular independiente de la fecha de descarga o la oferta."""
import hashlib
import json


def version_carrera(datos: dict) -> str:
    """La misma malla de una carrera conserva su versión si solo cambia otra carrera."""
    relevante = {k: v for k, v in datos.items() if k not in {"consultado", "avisos", "cohortes", "verificacion"}}
    raw = json.dumps(relevante, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def sin_correspondencia(carrera: str, ingreso: int) -> dict:
    return {"carrera": carrera, "ingreso": ingreso, "estado": "sin_confirmar", "malla": None}


def documentada(carrera: str, ingreso: int, enlace: dict, version: str, malla: dict) -> dict:
    return {"carrera": carrera, "ingreso": ingreso, "estado": "documentada", "version": version,
            "fuente": enlace["fuente"], "consultado": enlace["consultado"], "malla": malla}


def cobertura(catalogo, periodo: str) -> dict:
    """Cobertura histórica por carrera sin materializar los grafos curriculares."""
    from collections import Counter

    from services import ErrorServicio
    from services.catalogo import MallasPerezosas

    if periodo not in catalogo.periodos:
        raise ErrorServicio("UNKNOWN_TERM", "Período sin oferta cargada.", 404)
    oferta = Counter(s.codigo for s in catalogo.periodos[periodo].secciones)
    filas = []
    mallas = catalogo.mallas
    for codigo in sorted(mallas):
        if isinstance(mallas, MallasPerezosas):
            reales = mallas.codigos_reales(codigo)
            titulo = mallas.resumen(codigo)["titulo"]
        else:
            reales = {m.codigo for m in mallas[codigo].materias if not m.marcador}
            titulo = mallas[codigo].titulo
        con_oferta = reales.intersection(oferta)
        filas.append({"id": codigo, "titulo": titulo, "materias": len(reales), "con_oferta": len(con_oferta),
                      "nrc": sum(oferta[x] for x in con_oferta)})
    return {"periodo": periodo, "carreras": filas}
