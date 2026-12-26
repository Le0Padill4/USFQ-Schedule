"""Contadores diarios de operaciones, sin identificadores, textos, rutas libres ni eventos individuales."""

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from api import observabilidad

CLASES = {
    "/api/v1/schedules/generate": "generar",
    "/api/v1/visitor/generate": "generar",
    "/api/v1/assistant/messages": "gaston",
    "/api/v1/me/plan/projection": "plan",
    "/api/v1/visitor/projection": "plan",
}


def contar(engine, ruta, estado, duracion):
    if not (ruta in CLASES or estado >= 500):
        return
    try:
        with engine.begin() as c:
            c.execute(text("SET LOCAL lock_timeout='200ms'"))
            c.execute(
                text("""
                INSERT INTO daily_activity(kind,requests,elapsed_ms,failures) VALUES (:tipo,1,:ms,:fallo)
                ON CONFLICT (day,kind) DO UPDATE SET requests=daily_activity.requests+1,
                elapsed_ms=daily_activity.elapsed_ms+excluded.elapsed_ms,
                failures=daily_activity.failures+excluded.failures"""),
                {"tipo": CLASES.get(ruta, "error"), "ms": round(duracion), "fallo": int(estado >= 500)},
            )
    except SQLAlchemyError as error:
        observabilidad.registrar("metrica_no_disponible", excepcion=type(error).__name__)


def resumen(c):
    cuentas = (
        c.execute(
            text("""SELECT
        (SELECT count(DISTINCT user_id) FROM user_session WHERE expires_at>now()) AS sesiones_activas,
        (SELECT count(*) FROM user_profile p JOIN app_user u ON u.id=p.user_id
         WHERE NOT p.onboarding_completed AND u.created_at<now()-interval '24 hours') AS sin_terminar""")
        )
        .mappings()
        .one()
    )
    resultado = dict(cuentas)
    if c.execute(text("SELECT to_regclass('daily_activity') IS NULL")).scalar_one():
        return resultado
    actividad = (
        c.execute(
            text("""SELECT
        coalesce(sum(requests) FILTER (WHERE kind='generar'),0)::bigint AS generaciones,
        coalesce(sum(requests) FILTER (WHERE kind='gaston'),0)::bigint AS gaston,
        coalesce(sum(requests) FILTER (WHERE kind='plan'),0)::bigint AS proyecciones,
        coalesce(sum(failures),0)::bigint AS errores,
        round(sum(elapsed_ms) FILTER (WHERE kind<>'error') /
              nullif(sum(requests) FILTER (WHERE kind<>'error'),0))::bigint AS media_ms
        FROM daily_activity WHERE day >= (now() AT TIME ZONE 'UTC')::date-6""")
        )
        .mappings()
        .one()
    )
    return {**resultado, **actividad}
