"""Operaciones de lectura. Un resultado de planificación no certifica una graduación."""
from __future__ import annotations

from services.academico import AVISO_OFERTA
from services.plan_carrera import planificar


def progreso(ctx):
    return dict(aprobadas=ctx.aprobadas, ingles_exonerado=ctx.ingles_exonerado,
                exoneracion_posgrado=ctx.exoneracion_posgrado, equivalencias=ctx.equivalencias)


def plan(servicio, ctx, creditos_max=None):
    return planificar(servicio, ctx.carrera, **progreso(ctx), creditos_max=creditos_max)


def diagnostico(servicio, ctx, *, auditar=False):
    """Devuelve solo agregados salvo que se solicite el desglose de la auditoría."""
    p = plan(servicio, ctx)
    salida = {k: p[k] for k in ("carrera", "version", "verificacion", "creditos", "materias", "aviso")}
    if not auditar:
        return salida
    malla = servicio.malla(ctx.carrera)
    elegibilidad = servicio.elegibilidad(ctx.carrera, **progreso(ctx))
    pendientes = [m for m in elegibilidad["materias"] if m["estado"] not in ("aprobada", "exonerada")]
    return dict(salida, certifica_graduacion=False, fuente=malla["fuente"], consultado=malla["consultado"],
                graduacion=p["graduacion"], sin_ubicar=p["sin_ubicar"],
                semestres_simulados=p["semestres_restantes"],
                por_verificar=[m["codigo"] for m in pendientes if m["estado"] == "desconocida"
                               or m.get("notas_minimas") or m.get("ajuste_regla")],
                pendientes=[{k: m[k] for k in ("codigo", "nombre", "creditos", "estado", "marcador")}
                            for m in pendientes])


def comparar(servicio, ctx, a, b):
    """Nunca recomienda una opción inválida, aunque tenga menos días o huecos."""
    resultado = {"periodo": ctx.periodo, "aviso_oferta": AVISO_OFERTA}
    validos = []
    for clave, nrcs in (("a", a), ("b", b)):
        validacion = servicio.validar_horario(ctx.periodo, ctx.carrera, nrcs, nivel=ctx.nivel, **progreso(ctx))
        resumen = validacion["resumen"]
        resultado[clave] = {"valido": validacion["valido"], "creditos": validacion["creditos"], "resumen": resumen,
                            "problemas": [p["tipo"] for p in validacion["problemas"]],
                            "restricciones_sin_verificar": validacion["restricciones_sin_verificar"]}
        if validacion["valido"]:
            validos.append((len(resumen["dias"]), resumen["huecos_minutos"], clave))
    resultado["mas_compacto"] = (None if not validos or len(validos) == 2 and validos[0][:2] == validos[1][:2]
                                 else min(validos)[-1])
    resultado["criterio"] = "Solo horarios válidos. Menos días, luego menos minutos de huecos."
    return resultado
