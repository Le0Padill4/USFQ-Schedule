"""Compare a reviewed private catalog with its published PostgreSQL and FastAPI records."""
import argparse
import json
import os
from pathlib import Path

import httpx
from sqlalchemy import create_engine, text

from persistence.catalog_import import DAYS, minute
from persistence.repository import CatalogRepository


def require(condition, check):
    if not condition:
        raise SystemExit(f"Verificación fallida: {check}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalogo", type=Path)
    parser.add_argument("api")
    parser.add_argument("--ca", type=Path, help="CA local para HTTPS, cuando corresponda")
    args = parser.parse_args()
    mallas = json.loads((args.catalogo / "mallas.json").read_text(encoding="utf-8"))
    oferta = json.loads((args.catalogo / "oferta.json").read_text(encoding="utf-8"))
    periodo = oferta["periodo"]
    engine = create_engine(os.environ["USFQ_DATABASE_URL"], hide_parameters=True)
    repo = CatalogRepository(engine)
    snapshot = repo.published_snapshot(periodo, "authorized")
    require(snapshot is not None, "snapshot autorizado")
    require(repo.documents(periodo) == (mallas, oferta), "documentos de fuente")
    identificadores = {"id": snapshot["id"], "malla": snapshot["curriculum_id"]}
    raw = {row["nrc"]: row for row in oferta["ofertas"]}
    with engine.connect() as conn:
        def rows(sql):
            return set(conn.execute(text(sql), identificadores).tuples())

        require(rows("SELECT nrc,course_code,credits,capacity,enrolled,component,link_raw "
                     "FROM offering WHERE snapshot_id=:id") ==
                {(o["nrc"], o["codigo"], o["creditos"], o["cupos"], o["inscritos"], o["tipo"], o["liga"])
                 for o in raw.values()}, "NRC y datos de sección")
        require(rows("SELECT nrc,position,label FROM offering_instructor WHERE snapshot_id=:id") ==
                {(o["nrc"], index, name) for o in raw.values() for index, name in enumerate(o["docentes"], 1)},
                "docentes")
        require(rows("SELECT nrc,day,start_minute,end_minute FROM meeting WHERE snapshot_id=:id") ==
                {(o["nrc"], DAYS.index(day), minute(h["inicio"]), minute(h["fin"]))
                 for o in raw.values() for h in o["horarios"] for day in h["dias"]}, "reuniones")
        require(rows("SELECT nrc,position,code FROM offering_link WHERE snapshot_id=:id") ==
                {(o["nrc"], index, code) for o in raw.values() for index, code in enumerate(o["vinculos"], 1)},
                "vinculaciones")
        require(rows("SELECT nrc,kind,position,value FROM offering_restriction WHERE snapshot_id=:id") ==
                {(o["nrc"], kind, index, value) for o in raw.values()
                 for kind, values in o["restricciones"].items() for index, value in enumerate(values, 1)},
                "restricciones")
        require(rows("SELECT career_code,code,name,credits,semester,requirement,placeholder "
                     "FROM curriculum_course WHERE snapshot_id=:malla") ==
                {(career, c["code"], c["name"], c["credits"], str(c["sem"]), c["req"], c.get("placeholder", False))
                 for career, m in mallas["careers"].items() for c in m["courses"]}, "mallas")

    with httpx.Client(base_url=args.api, verify=str(args.ca) if args.ca else True, timeout=30) as client:
        response = client.get("/api/v1/offerings", params={"term": periodo})
        require(response.is_success, f"FastAPI oferta HTTP {response.status_code}")
        payload = response.json()
        require(payload["fuente"] == oferta["fuente"] and payload["consultado"] == oferta["consultado"],
                "procedencia FastAPI")
        returned = {section["nrc"]: section for section in payload["secciones"]}
        require(set(returned) == set(raw), "NRC de FastAPI")
        for nrc, source in raw.items():
            actual = returned[nrc]
            shared = ("codigo", "nombre", "tipo", "paralelo", "creditos", "cupos", "inscritos",
                      "docentes", "vinculos", "liga", "restricciones")
            require(all(actual[k] == source[k] for k in shared), "campos de oferta FastAPI")
            require(actual["lugar"] == source.get("lugar", ""), "lugar FastAPI")
            detail = ("codigo_catalogo", "campus", "modalidad", "sesion", "bloques_publicados", "cupos_desglose")
            require(all(actual.get(k) == source.get(k) for k in detail), "detalle de la fuente en FastAPI")
            if seats := source.get("cupos_desglose"):
                expected_seats = max(0, seats["abiertos"] - seats["abiertos_usados"])
            elif source["cupos"] is None or source["inscritos"] is None:
                expected_seats = None
            else:
                expected_seats = max(0, source["cupos"] - source["inscritos"])
            require(actual["disponibles"] == expected_seats, "cupos abiertos FastAPI")
            expected = sorted((day, minute(h["inicio"]), minute(h["fin"]))
                              for h in source["horarios"] for day in h["dias"])
            observed = sorted((h["dia_letra"], minute(h["inicio"]), minute(h["fin"])) for h in actual["reuniones"])
            require(expected == observed, "reuniones FastAPI")
        for career, curriculum in mallas["careers"].items():
            response = client.get(f"/api/v1/careers/{career}/curriculum")
            require(response.is_success, f"FastAPI malla HTTP {response.status_code}")
            observed = {(c["codigo"], c["nombre"], c["creditos"], c["semestre"], c["requisito"], c["marcador"])
                        for c in response.json()["materias"]}
            expected = {(c["code"], c["name"], c["credits"], str(c["sem"]), c["req"], c.get("placeholder", False))
                        for c in curriculum["courses"]}
            require(observed == expected, f"malla FastAPI {career}")

    print(f"Verificado: período {periodo}, {len(raw)} NRC, "
          f"{len({name for row in raw.values() for name in row['docentes']})} docentes y "
          f"{sum(len(m['courses']) for m in mallas['careers'].values())} entradas de malla.")


if __name__ == "__main__":
    main()
