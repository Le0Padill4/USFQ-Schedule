"""Contrasta el catálogo local con las mallas públicas oficiales. Nunca publica.

Usar una caché nueva por revisión y conservarla para reproducir con --sin-red.
El modo --local no requiere acceso a red, PostgreSQL ni archivos de oferta.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from persistence.catalog_import import validate_curriculum
from scripts.mallas.construir_catalogo import _con_nombres, diferencias_version
from scripts.mallas.extraer_mallas import (
    Cliente,
    ErrorHTTP,
    inventario,
    normalizar,
    url_malla,
    url_prerrequisitos,
)
from scripts.mallas.parsear import huella, parsear_malla, parsear_prerrequisitos
from services.catalogo import ESTADOS_DESCONOCIDOS, construir_malla
from services.cohortes import version_carrera

RAIZ = Path(__file__).resolve().parents[2]
DATA = RAIZ / "data/mallas"
CATALOGO = RAIZ / "public/data/mallas.json"


def _leer(ruta: Path) -> dict:
    return json.loads(ruta.read_text(encoding="utf-8"))


def validar_catalogo(ruta: Path, conteos: Path) -> dict:
    """La misma validación de la importación, más conteos, grafo real y revisión por carrera."""
    mallas = _leer(ruta)
    validate_curriculum(mallas)
    if {k: len(v["courses"]) for k, v in mallas["careers"].items()} != _leer(conteos):
        raise ValueError("CONTEO_MALLAS")
    resultado = {}
    for carrera, datos in sorted(mallas["careers"].items()):
        if datos.get("fuente") != url_malla(carrera):
            raise ValueError(f"{carrera}: fuente distinta de la malla solicitada")
        version = version_carrera(datos)
        malla = construir_malla(carrera, datos, version)
        materias = malla.materias
        resultado[carrera] = {
            "version": version,
            "entradas": len(materias),
            "casillas": sum(m.marcador for m in materias),
            "creditos": sum(m.creditos for m in materias),
            "publicados": datos.get("creditos_totales_publicados"),
            "avisos": datos.get("avisos", []),
            "desconocidas": sorted(m.codigo for m in materias if not m.requisito_conocido),
            "ajustes": malla.info.get("ajustes_reglas", {}),
            "cohortes": sorted(datos.get("cohortes", {})),
        }
    return resultado


def comparar(anterior: dict | None, pagina: dict, referencia: str | None) -> dict:
    """Separa contenido académico y cambios en HTML. Las reglas se consultan aparte."""
    malla = pagina["malla"]
    if anterior and malla.codigo != anterior["career"]:
        raise ValueError("el código de la fuente no coincide")
    datos = {"inventario": [{"codigo": malla.codigo, "nombre_banner": "", "titulos_otorgados": []}],
             "paginas": {malla.codigo: pagina}, "requisitos": {}}
    actual = _con_nombres(normalizar(datos)[0]["careers"][malla.codigo])
    dif = diferencias_version(anterior or {"courses": []}, actual)
    cambios = [r for r in dif["cambios"] if r["campo"] != "req"]
    campos = ("creditos_totales_publicados", "colegio", "titulo_publicado", "guia_especializacion")
    metadatos = [k for k in campos if anterior and k in anterior and actual[k] != anterior[k]]
    distinto = bool(dif["solo_verificada"] or dif["solo_publicada"] or cambios or metadatos)
    estado = ("nueva" if not anterior else "diferencias" if distinto else
              "pagina_modificada" if pagina["sha256"] != referencia else "coincide")
    # La salida identifica los campos para revisión. Nunca replica texto libre de la fuente.
    return {"estado": estado, "http": pagina["meta"].get("estado", 200),
            "consultado": pagina["meta"]["consultado"], "sha256": pagina["sha256"],
            "altas": dif["solo_publicada"], "bajas": dif["solo_verificada"], "metadatos": metadatos,
            "cambios": [{"codigo": r["codigo"], "campo": r["campo"]} for r in cambios]}


def _requisitos(cliente: Cliente, paginas: dict, extraidas: dict, alcance: str) -> dict:
    """Una petición por código único. La malla por sí sola no incluye las reglas dinámicas."""
    anteriores = {m["code"]: m for c in extraidas.values() for m in c["courses"] if not m.get("placeholder")}
    reales = {m.codigo: m for p in paginas.values() for m in p["malla"].materias if not m.marcador}
    if alcance == "pendientes":
        reales = {c: m for c, m in reales.items() if c not in anteriores or
                  anteriores[c].get("estado_requisito") in ESTADOS_DESCONOCIDOS}
    cambios, fallos, pendientes, fechas = {}, {}, [], []
    for codigo, materia in sorted(reales.items()):
        url = url_prerrequisitos(materia.area, materia.curso, codigo)
        try:
            documento, meta = cliente.obtener(url)
            r = parsear_prerrequisitos(documento)
            fechas.append(meta["consultado"])
        except (LookupError, RuntimeError, ValueError) as exc:
            fallos[codigo] = exc.datos["estado"] if isinstance(exc, ErrorHTTP) else "sin_verificar"
            continue
        previo = anteriores.get(codigo, {})
        if r.estado in ESTADOS_DESCONOCIDOS:
            pendientes.append(codigo)
        nuevo = {"estado_requisito": r.estado, "req": r.expresion, "notas_minimas": r.notas_minimas,
                 "req_original": r.filas if r.estado in ESTADOS_DESCONOCIDOS else []}
        distintos = [k for k, v in nuevo.items() if (previo.get(k) or None) != (v or None)]
        if distintos:
            cambios[codigo] = distintos
    return {"alcance": alcance, "consultados": len(fechas), "desde": min(fechas, default=None),
            "hasta": max(fechas, default=None), "cambios": cambios, "fallos": fallos, "pendientes": pendientes}


def verificar(cliente: Cliente, catalogo: Path = CATALOGO, datos: Path = DATA,
              requisitos: str = "pendientes") -> dict:
    anterior = _leer(catalogo)["careers"]
    referencias = _leer(datos / "procedencia.json")
    conocidas = {c["codigo"]: c for c in _leer(datos / "inventario_carreras.json")["carreras"]}
    inventariadas, meta = inventario(cliente)
    carreras = {c["codigo"]: c for c in inventariadas}
    bajas = sorted((conocidas.keys() | anterior.keys()) - carreras.keys())
    altas = sorted(carreras.keys() - conocidas.keys())
    cambios = sorted(c for c in carreras.keys() & conocidas.keys() if any(
        conocidas[c][k] != carreras[c][k] for k in ("nombre_banner", "titulos_otorgados")))
    informe = {"inventario": {"consultado": meta["consultado"], "filas": meta["filas"],
                              "codigos": len(carreras), "altas": altas, "bajas": bajas, "cambios": cambios},
               "carreras": {}}
    paginas = {}
    for codigo in sorted(carreras):
        try:
            html, detalle = cliente.obtener(url_malla(codigo))
            malla = parsear_malla(html)
            if malla.codigo != codigo:
                raise ValueError("se recibió otra malla")
            pagina = {"malla": malla, "meta": detalle, "sha256": huella(html)}
            estado = comparar(anterior.get(codigo), pagina, referencias.get(codigo, {}).get("sha256"))
            paginas[codigo] = pagina
        except ErrorHTTP as exc:
            previo = conocidas.get(codigo, {}).get("estado_extraccion")
            pendiente = codigo not in anterior and previo == "error_consulta" and exc.datos["estado"] == 500
            estado = {"estado": "sigue_pendiente" if pendiente else "error_http",
                      "http": exc.datos["estado"], "consultado": exc.datos["consultado"]}
        except (LookupError, RuntimeError, ValueError):
            estado = {"estado": "sin_verificar"}
        informe["carreras"][codigo] = estado
    req = _requisitos(cliente, paginas, _leer(datos / "mallas_extraidas.json")["careers"], requisitos)
    informe["requisitos"] = req
    conteos = Counter(c["estado"] for c in informe["carreras"].values())
    informe["resumen"] = dict(conteos)
    informe["requiere_revision"] = bool(altas or bajas or cambios or not carreras or req["cambios"] or
                                        req["fallos"] or conteos.keys() - {"coincide", "sigue_pendiente"})
    return informe


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modos = parser.add_mutually_exclusive_group()
    modos.add_argument("--local", action="store_true", help="solo validación, sin conexiones")
    modos.add_argument("--sin-red", action="store_true", help="cotejo exclusivamente desde caché")
    parser.add_argument("--cache", type=Path, help="directorio único por revisión, obligatorio para cotejar")
    parser.add_argument("--salida", type=Path)
    parser.add_argument("--catalogo", type=Path, default=CATALOGO)
    parser.add_argument("--datos", type=Path, default=DATA)
    parser.add_argument("--requisitos", choices=("todos", "pendientes"), default="pendientes")
    parser.add_argument("--espera", type=float, default=1.5)
    args = parser.parse_args(argv)
    if not args.local and not args.cache:
        parser.error("indica --cache o usa --local")
    informe = {"local": validar_catalogo(args.catalogo, args.datos / "conteos.json")}
    if not args.local:
        cliente = Cliente(args.cache, args.espera, args.sin_red)
        informe.update(verificar(cliente, args.catalogo, args.datos, args.requisitos))
    print(f"{len(informe['local'])} carreras válidas. Cotejo oficial: {informe.get('resumen', 'no solicitado')}")
    if args.salida:
        args.salida.parent.mkdir(parents=True, exist_ok=True)
        args.salida.write_text(json.dumps(informe, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
                               encoding="utf-8")
    return 1 if informe.get("requiere_revision") else 0


if __name__ == "__main__":
    sys.exit(main())
