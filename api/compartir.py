"""Enlaces de 256 bits. Una sola capacidad vigente por horario, independiente de la sesión."""

import hashlib
import secrets
import uuid

from fastapi import Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text

from api.client_ip import client_ip


class Enlace(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(pattern=r"^[A-Za-z0-9_-]{43}$")


def huella(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def instalar(router, engine, identity, rate_limit, service, fallo, source, vercel):
    def propio(c, sid, uid):
        # La API no puede actualizar saved_schedule. Serializar la rotación sin ampliar permisos.
        c.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:sid,3))"), {"sid": str(sid)})
        if not c.execute(
            text("SELECT 1 FROM saved_schedule WHERE id=:s AND user_id=:u"), {"s": sid, "u": uid}
        ).first():
            raise fallo("NOT_FOUND", 404)

    @router.post("/me/schedules/{sid}/share", status_code=201)
    def compartir(sid: uuid.UUID, request: Request):
        uid = identity(request, True)
        rate_limit("share:" + str(uid), 15)
        token = secrets.token_urlsafe(32)
        with engine.begin() as c:
            propio(c, sid, uid)
            if c.execute(text("SELECT 1 FROM schedule_simulation WHERE schedule_id=:s"), {"s": sid}).first():
                raise fallo("SIMULATION_ONLY", 409)
            expira = c.execute(
                text("""INSERT INTO schedule_share(schedule_id,token_hash,expires_at)
                    VALUES (:s,:t,now()+interval '7 days') ON CONFLICT (schedule_id)
                    DO UPDATE SET token_hash=excluded.token_hash,expires_at=excluded.expires_at
                    RETURNING expires_at"""),
                {"s": sid, "t": huella(token)},
            ).scalar_one()
        return {"token": token, "expira": expira.isoformat()}

    @router.delete("/me/schedules/{sid}/share")
    def revocar(sid: uuid.UUID, request: Request):
        uid = identity(request, True)
        with engine.begin() as c:
            propio(c, sid, uid)
            c.execute(text("DELETE FROM schedule_share WHERE schedule_id=:s"), {"s": sid})
        return Response(status_code=204)

    @router.post("/shared-schedules")
    def leer(body: Enlace, request: Request):
        rate_limit("shared:" + client_ip(request, vercel=vercel), 60)
        with engine.connect() as c:
            snap = (
                c.execute(
                    text("""SELECT s.id,s.digest,s.term_id,array_agg(o.nrc) nrcs
                FROM schedule_share l JOIN saved_schedule h ON h.id=l.schedule_id
                JOIN catalog_snapshot s ON s.id=h.snapshot_id
                JOIN saved_schedule_offering o ON o.schedule_id=h.id
                WHERE l.token_hash=:t AND l.expires_at>now() AND s.source=:src
                AND s.status IN ('published','retired') GROUP BY s.id"""),
                    {"t": huella(body.token), "src": source},
                )
                .mappings()
                .first()
            )
        if not snap:
            raise fallo("NOT_FOUND", 404)
        elegidas = set(snap["nrcs"])
        secciones = service(snap).oferta(snap["term_id"])["secciones"]
        return {
            "periodo": snap["term_id"],
            "secciones": [
                {
                    "codigo": s["codigo"],
                    "nrc": s["nrc"],
                    "componente": s["componente"],
                    "reuniones": [{k: r[k] for k in ("dia", "dia_letra", "inicio", "fin")} for r in s["reuniones"]],
                }
                for s in secciones
                if s["nrc"] in elegidas
            ],
        }
