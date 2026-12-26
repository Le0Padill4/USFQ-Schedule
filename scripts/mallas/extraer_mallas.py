"""Extrae las mallas curriculares públicas de pregrado de la USFQ (solo mallas, nunca la oferta).

Fuente: la malla digital oficial (https://wsexternal.usfq.edu.ec/MallaCurricular-USFQ/), la misma
que ya usaba el proyecto para 1CMP y 1MAC. Se usan los tres servicios públicos que llama la propia
página, sin autenticación:

1. ``MallaCurricular/ObtenerCarreras?selectedValue=UG``: inventario de carreras de pregrado.
2. ``DetalleMallaCurricular/DetalleMalla?codigoCarrera=XXXX``: malla de cada carrera.
3. ``DetalleMallaCurricular/PreRequisitos?...``: requisitos de cada materia (una sola vez por código).

Cortesía con el servidor: solicitudes secuenciales, ``--espera`` segundos entre solicitudes de red,
reintentos acotados y caché local (``--cache``), de modo que repetir la extracción no vuelve a
consultar lo ya descargado. El sitio no publica robots.txt (404 el 2026-12-13); no se eluden
controles ni se usa sesión alguna.

Uso:
    python -m scripts.mallas.extraer_mallas --cache data/cache/mallas --salida data/mallas
    python -m scripts.mallas.extraer_mallas --sin-red ...   # reconstruye solo desde la caché
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from scripts.mallas.parsear import (
    CODIGO_MATERIA,
    creditos_enteros,
    huella,
    parsear_malla,
    parsear_prerrequisitos,
)

BASE = "https://wsexternal.usfq.edu.ec/MallaCurricular-USFQ"
AGENTE = "USFQ-Schedule/2.0 (planificador estudiantil; mallas publicas; +https://github.com/Le0Padill4/USFQ-Schedule)"
MINUSCULAS = {"de", "del", "la", "las", "los", "el", "en", "y", "e", "para", "con", "a", "por"}


class ErrorHTTP(RuntimeError):
    def __init__(self, datos):
        super().__init__(f"HTTP {datos['estado']}")
        self.datos = datos


class _SinRedireccion(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def _permitida(url: str) -> bool:
    if url == f"{BASE}/MallaCurricular/ObtenerCarreras?selectedValue=UG":
        return True
    if re.fullmatch(re.escape(BASE) + r"/DetalleMallaCurricular/DetalleMalla\?codigoCarrera=[0-9][A-Z]{3}", url):
        return True
    m = re.fullmatch(re.escape(BASE) + r"/DetalleMallaCurricular/PreRequisitos\?materia=([A-Z]{2,5})"
                     r"\+([0-9]{4}[A-Z]?)&area=\1&curso=\2&codigoMalla=\1\+\2", url)
    return bool(m)


class Cliente:
    def __init__(self, cache: Path, espera: float, sin_red: bool):
        if not math.isfinite(espera) or espera < 1:
            raise ValueError("espera mínima de 1 segundo")
        self.cache, self.espera, self.sin_red = cache, espera, sin_red
        self._abrir = urllib.request.build_opener(_SinRedireccion()).open
        self._detenido = False
        self.cache.mkdir(parents=True, exist_ok=True)
        self._ultima = 0.0
        self.solicitudes_red = 0

    def obtener(self, url: str) -> tuple[str, dict]:
        if not _permitida(url):
            raise ValueError("consulta fuera de las mallas públicas")
        clave = hashlib.sha256(url.encode()).hexdigest()[:32]
        fallo = self.cache / f"{clave}.error"
        cuerpo, meta = self.cache / f"{clave}.body", self.cache / f"{clave}.json"
        if cuerpo.exists() and meta.exists():
            datos = json.loads(meta.read_text(encoding="utf-8"))
            if datos["url"] != url or datos["estado"] != 200 or cuerpo.stat().st_size != datos["bytes"]:
                raise ValueError("caché inconsistente")
            return cuerpo.read_bytes().decode(datos["charset"], errors="replace"), datos
        if fallo.exists():
            datos = json.loads(fallo.read_text(encoding="utf-8"))
            if datos.get("url") != url or type(datos.get("estado")) is not int:
                raise ValueError("caché inconsistente")
            raise ErrorHTTP(datos)
        if self._detenido:
            raise RuntimeError("la fuente limitó las consultas")
        if self.sin_red:
            raise LookupError(f"sin caché para {url}")
        for intento in range(4):
            pausa = self.espera - (time.monotonic() - self._ultima)
            if pausa > 0:
                time.sleep(pausa)
            self._ultima = time.monotonic()
            try:
                pedido = urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept-Language": "es"})
                self.solicitudes_red += 1
                with self._abrir(pedido, timeout=60) as r:
                    datos_crudos = r.read(8 * 1024 * 1024 + 1)
                    if r.status != 200 or len(datos_crudos) > 8 * 1024 * 1024:
                        raise ValueError("respuesta incompleta o demasiado grande")
                    tipo = r.headers.get("Content-Type", "")
                    estado = r.status
                break
            except urllib.error.HTTPError as exc:
                # Los errores publicados se registran sin guardar el cuerpo ni repetir la petición.
                datos = {"url": url, "estado": exc.code, "consultado": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}
                exc.close()
                if exc.code in (401, 403, 429):
                    self._detenido = True
                fallo.write_text(json.dumps(datos), encoding="utf-8")
                raise ErrorHTTP(datos) from None
            except OSError as exc:  # fallo de transporte, reintento acotado con espera creciente
                if intento == 3:
                    raise RuntimeError(f"no se pudo consultar {url}: {type(exc).__name__}") from None
                time.sleep(self.espera * (2 ** (intento + 1)))
        charset = (re.search(r"charset=([\w-]+)", tipo) or [None, ""])[1] or "utf-8"
        try:
            datos_crudos.decode(charset)
        except (UnicodeDecodeError, LookupError):
            charset = "latin-1"
        meta_datos = {"url": url, "estado": estado, "tipo": tipo, "charset": charset,
                      "consultado": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                      "bytes": len(datos_crudos)}
        cuerpo.write_bytes(datos_crudos)
        meta.write_text(json.dumps(meta_datos, ensure_ascii=False), encoding="utf-8")
        return datos_crudos.decode(charset, errors="replace"), meta_datos


def titulo_legible(texto: str) -> str:
    """'INGENIERÍA EN CIENCIAS DE LA COMPUTACIÓN / COMPUTER SCIENCE' -> 'Ingeniería en Ciencias de la Computación'."""
    espanol = re.split(r"\s*/\s*", texto)[0].strip()
    palabras = espanol.lower().split()
    return " ".join(p if i and p in MINUSCULAS else p[:1].upper() + p[1:] for i, p in enumerate(palabras))


def inventario(cliente: Cliente) -> tuple[list[dict], dict]:
    texto, meta = cliente.obtener(f"{BASE}/MallaCurricular/ObtenerCarreras?selectedValue=UG")
    filas = json.loads(texto)
    carreras: dict[str, dict] = {}
    for fila in filas:
        codigo = str(fila.get("Codigo") or "").strip()
        if not re.fullmatch(r"\d[A-Z]{3}", codigo):
            continue
        nombre_banner = str(fila.get("Descripcion") or "").strip()
        item = carreras.setdefault(codigo, {"codigo": codigo, "nombre_banner": nombre_banner,
                                            "titulos_otorgados": []})
        titulo = str(fila.get("Titulo") or "").strip()
        if titulo and titulo not in item["titulos_otorgados"]:
            item["titulos_otorgados"].append(titulo)
    return sorted(carreras.values(), key=lambda c: c["codigo"]), dict(meta, filas=len(filas))


def url_malla(codigo: str) -> str:
    return f"{BASE}/DetalleMallaCurricular/DetalleMalla?codigoCarrera={urllib.parse.quote(codigo)}"


def url_prerrequisitos(area: str, curso: str, codigo: str) -> str:
    q = urllib.parse.urlencode({"materia": codigo, "area": area, "curso": curso, "codigoMalla": codigo})
    return f"{BASE}/DetalleMallaCurricular/PreRequisitos?{q}"


def extraer(cliente: Cliente, solo: set[str] | None = None, progreso=print) -> dict:
    carreras, meta_inv = inventario(cliente)
    if solo:
        carreras = [c for c in carreras if c["codigo"] in solo]
    paginas: dict[str, dict] = {}
    for i, c in enumerate(carreras, 1):
        url = url_malla(c["codigo"])
        try:
            documento, meta = cliente.obtener(url)
            malla = parsear_malla(documento)
            if malla.codigo != c["codigo"]:
                raise ValueError("carrera distinta de la solicitada")
            paginas[c["codigo"]] = {"malla": malla, "meta": meta, "sha256": huella(documento)}
            c["estado_extraccion"] = "extraida"
        except (ValueError, RuntimeError, LookupError) as exc:
            c["estado_extraccion"] = "sin_malla_publicada" if isinstance(exc, ValueError) else "error_consulta"
            c["detalle"] = str(exc)[:200]
        progreso(f"[{i}/{len(carreras)}] {c['codigo']}: {c['estado_extraccion']}")

    codigos: dict[str, tuple[str, str]] = {}
    for datos in paginas.values():
        for m in datos["malla"].materias:
            if not m.marcador and CODIGO_MATERIA.fullmatch(m.codigo):
                codigos.setdefault(m.codigo, (m.area, m.curso))
    requisitos: dict[str, dict] = {}
    for i, (codigo, (area, curso)) in enumerate(sorted(codigos.items()), 1):
        url = url_prerrequisitos(area, curso, codigo)
        try:
            documento, meta = cliente.obtener(url)
            r = parsear_prerrequisitos(documento)
            requisitos[codigo] = {"requisito": r, "meta": meta}
        except (RuntimeError, LookupError) as exc:
            requisitos[codigo] = {"requisito": None, "error": str(exc)[:200]}
        if i % 50 == 0 or i == len(codigos):
            progreso(f"prerrequisitos {i}/{len(codigos)} (solicitudes de red: {cliente.solicitudes_red})")
    return {"inventario": carreras, "meta_inventario": meta_inv, "paginas": paginas, "requisitos": requisitos}


def normalizar(datos: dict) -> dict:
    """Formato del importador (``mallas.json``) con metadatos de procedencia por carrera y materia."""
    from services.requisitos import RequisitoInvalido, a_grupos, analizar

    careers, names, procedencia = {}, {}, {}
    fechas = []
    for c in datos["inventario"]:
        pagina = datos["paginas"].get(c["codigo"])
        if not pagina:
            continue
        malla, meta = pagina["malla"], pagina["meta"]
        fechas.append(meta["consultado"])
        cursos, avisos = [], list(malla.avisos)
        # Casillas repetidas (p. ej. "Clases Privadas 1..7") son espacios distintos: se numeran.
        # Una materia real repetida es un error de publicación: se conserva la primera y se avisa.
        repeticiones = Counter(m.codigo for m in malla.materias)
        orden: Counter = Counter()
        vistos: dict[str, str] = {}
        for m in malla.materias:
            codigo = m.codigo
            if repeticiones[codigo] > 1:
                if m.marcador:
                    orden[codigo] += 1
                    codigo = f"{m.codigo} {orden[m.codigo]}"
                elif codigo in vistos:
                    avisos.append(f"la página publica {codigo} más de una vez (semestres {vistos[codigo]} y "
                                  f"{m.semestre}); se conserva la primera aparición")
                    continue
            vistos[codigo] = m.semestre
            creditos = creditos_enteros(m.creditos_texto)
            if creditos is None:
                raise ValueError(f"CREDITOS_NO_REPRESENTABLES {c['codigo']} {m.codigo}")
            curso = {"code": codigo, "name": m.nombre, "credits": creditos,
                     "sem": int(m.semestre) if m.semestre.isdigit() else m.semestre, "req": ""}
            if m.nombre_en:
                curso["name_en"] = m.nombre_en
            if m.anio:
                curso["anio"] = m.anio
            if m.marcador:
                curso["placeholder"] = True
                curso["estado_requisito"] = "casilla"
            else:
                info = datos["requisitos"].get(m.codigo) or {}
                r = info.get("requisito")
                if r is None:
                    curso["estado_requisito"] = "no_consultado"
                elif r.estado == "publicado":
                    try:
                        a_grupos(analizar(r.expresion))
                        curso["req"] = r.expresion
                        curso["estado_requisito"] = "publicado"
                    except RequisitoInvalido:
                        curso["estado_requisito"] = "no_interpretable"
                        curso["req_original"] = r.filas
                    if r.notas_minimas:
                        curso["notas_minimas"] = r.notas_minimas
                    for codigo, nombre in r.nombres.items():
                        if nombre:
                            names.setdefault(codigo, nombre)
                elif r.estado == "sin_requisitos":
                    curso["estado_requisito"] = "sin_requisitos"
                else:
                    curso["estado_requisito"] = "no_interpretable"
                    curso["req_original"] = r.filas
                    if r.notas_minimas:
                        curso["notas_minimas"] = r.notas_minimas
                    for codigo, nombre in r.nombres.items():
                        if nombre:
                            names.setdefault(codigo, nombre)
                    avisos.append(f"{m.codigo}: requisito no interpretable ({r.motivo})")
            cursos.append(curso)
        careers[c["codigo"]] = {
            "career": c["codigo"], "title": titulo_legible(malla.titulo) or c["nombre_banner"].title(),
            "modality": malla.modalidad.capitalize() if malla.modalidad else "",
            "courses": cursos,
            "colegio": malla.colegio, "nombre_banner": c["nombre_banner"],
            "titulos_otorgados": c["titulos_otorgados"], "titulo_publicado": malla.titulo,
            "creditos_totales_publicados": creditos_enteros(malla.total_publicado),
            "guia_especializacion": next((s["texto"] for s in malla.secciones
                                          if s["seccion"] == "guia_especializacion"), []),
            "fuente": url_malla(c["codigo"]), "consultado": meta["consultado"],
            "verificacion": "extraida_automaticamente",
            "avisos": avisos,
        }
        procedencia[c["codigo"]] = {"url": meta["url"], "consultado": meta["consultado"], "sha256": pagina["sha256"]}
    for datos_req in datos["requisitos"].values():
        r = datos_req.get("requisito")
        if r is not None:
            for codigo, nombre in r.nombres.items():
                if nombre:
                    names.setdefault(codigo, nombre)
    consultado = max(fechas) if fechas else datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "source": f"{BASE}/DetalleMallaCurricular/DetalleMalla",
        "retrieved": consultado,
        "note": ("Mallas y prerrequisitos leídos de la malla digital pública de la USFQ. '&' = Y, '|' = O. "
                 "'ESLEXO>=n' = nivel de inglés exonerado >= n. Una materia con estado_requisito distinto de "
                 "'publicado' o 'sin_requisitos' tiene reglas desconocidas, no ausentes. La malla está sujeta a "
                 "cambios; verificar con la universidad."),
        "careers": careers,
        "names": dict(sorted(names.items())),
    }, procedencia


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--cache", default="data/cache/mallas", help="directorio de caché (no se versiona)")
    p.add_argument("--salida", default="data/mallas", help="directorio de salida")
    p.add_argument("--espera", type=float, default=1.5, help="segundos entre solicitudes de red")
    p.add_argument("--solo", default="", help="códigos separados por coma (prueba)")
    p.add_argument("--sin-red", action="store_true", help="usar solo la caché")
    a = p.parse_args(argv)
    if not math.isfinite(a.espera) or a.espera < 1.0:
        p.error("--espera mínima: 1 segundo")
    cliente = Cliente(Path(a.cache), a.espera, a.sin_red)
    datos = extraer(cliente, {x.strip() for x in a.solo.split(",") if x.strip()} or None,
                    progreso=lambda s: print(s, flush=True))
    mallas, procedencia = normalizar(datos)
    salida = Path(a.salida)
    salida.mkdir(parents=True, exist_ok=True)
    inventario_json = {"fuente": datos["meta_inventario"]["url"], "consultado": datos["meta_inventario"]["consultado"],
                       "filas_publicadas": datos["meta_inventario"]["filas"], "carreras": datos["inventario"]}
    (salida / "inventario_carreras.json").write_text(json.dumps(inventario_json, ensure_ascii=False, indent=1) + "\n",
                                                     encoding="utf-8")
    (salida / "mallas_extraidas.json").write_text(json.dumps(mallas, ensure_ascii=False, indent=1) + "\n",
                                                  encoding="utf-8")
    texto = json.dumps(procedencia, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    (salida / "procedencia.json").write_text(texto,
                                             encoding="utf-8")
    print(f"Carreras extraídas: {len(mallas['careers'])} de {len(datos['inventario'])}; "
          f"solicitudes de red: {cliente.solicitudes_red}", flush=True)


if __name__ == "__main__":
    sys.exit(main())
