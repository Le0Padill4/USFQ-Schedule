"""Estado personal por período. Cada escritura compara la revisión recibida en la misma sentencia."""
import json

from fastapi import Request
from sqlalchemy import text

from domain.semestre import vacio, validar


def instalar(router, engine, identity, rate_limit, snapshot, fallo):
    @router.get("/me/semesters/{periodo}")
    def leer_semestre(request: Request, periodo: str):
        uid = identity(request)
        snapshot(periodo)
        with engine.connect() as c:
            fila = c.execute(text("SELECT revision, data FROM semester_workspace "
                                  "WHERE user_id=:uid AND term_id=:t"), {"uid": uid, "t": periodo}).first()
        return dict(fila.data, revision=fila.revision) if fila else vacio()

    @router.put("/me/semesters/{periodo}")
    def guardar_semestre(request: Request, periodo: str, body: dict):
        uid = identity(request, write=True)
        rate_limit("semestre:" + str(uid), 60)
        snapshot(periodo)
        try:
            validar(body)
        except ValueError:
            raise fallo("INVALID_INPUT", 422) from None
        revision = body.pop("revision")
        if revision == 0:
            sql = """INSERT INTO semester_workspace(user_id, term_id, revision, data)
                     VALUES (:uid, :t, 1, CAST(:data AS jsonb))
                     ON CONFLICT (user_id,term_id) DO NOTHING RETURNING revision"""
        else:
            sql = """UPDATE semester_workspace SET revision=revision+1, data=CAST(:data AS jsonb)
                     WHERE user_id=:uid AND term_id=:t AND revision=:v RETURNING revision"""
        with engine.begin() as c:
            nueva = c.execute(text(sql), {"uid": uid, "t": periodo, "v": revision,
                                          "data": json.dumps(body, ensure_ascii=False)}).scalar_one_or_none()
            if nueva is None:
                raise fallo("SEMESTER_CHANGED", 409)
        return dict(body, revision=nueva)
