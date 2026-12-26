"""Expresiones de requisitos de la malla pública ('&' = Y, '|' = O, paréntesis).

La malla publica expresiones anidadas; las reglas de I1 (``CourseRule``) usan
una conjunción de grupos de alternativas (Y de O). ``a_grupos`` convierte una
expresión a esa forma por distribución, que es lógicamente equivalente; las
pruebas lo comparan contra ``evaluar`` sobre conjuntos aleatorios.

Las condiciones ``ESLEXO>=n`` (inglés exonerado hasta el nivel n) y
``GREXO>=1`` (exoneración de posgrado) se representan como códigos de condición
con el mismo texto; ``condiciones_cumplidas`` dice cuáles se cumplen.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import product

_TOKEN = re.compile(r"\s*(\(|\)|&|\||[A-Z]+>=\d+|[A-Z]{2,5} \d{4}[A-Z]?)")
_CONDICION = re.compile(r"^([A-Z]+)>=(\d+)$")


class RequisitoInvalido(ValueError):
    pass


@dataclass(frozen=True)
class Nodo:
    tipo: str  # "codigo", "y", "o"
    codigo: str = ""
    hijos: tuple[Nodo, ...] = ()


def _tokens(texto: str) -> list[str]:
    salida, i = [], 0
    while i < len(texto):
        if texto[i].isspace():
            i += 1
            continue
        m = _TOKEN.match(texto, i)
        if not m:
            raise RequisitoInvalido(f"símbolo no reconocido en {texto!r} (posición {i})")
        salida.append(m.group(1))
        i = m.end()
    return salida


def analizar(texto: str) -> Nodo | None:
    """Árbol de la expresión; ``None`` si no hay requisitos."""
    if not texto or not texto.strip():
        return None
    toks = _tokens(texto)
    pos = 0

    def ver():
        return toks[pos] if pos < len(toks) else None

    def tomar():
        nonlocal pos
        pos += 1
        return toks[pos - 1] if pos - 1 < len(toks) else None

    def atomo():
        t = tomar()
        if t == "(":
            nodo = o_expr()
            if tomar() != ")":
                raise RequisitoInvalido(f"falta ')' en {texto!r}")
            return nodo
        if t in (None, ")", "&", "|"):
            raise RequisitoInvalido(f"requisito mal formado: {texto!r}")
        return Nodo("codigo", t)

    def y_expr():
        items = [atomo()]
        while ver() == "&":
            tomar()
            items.append(atomo())
        return items[0] if len(items) == 1 else Nodo("y", hijos=tuple(items))

    def o_expr():
        items = [y_expr()]
        while ver() == "|":
            tomar()
            items.append(y_expr())
        return items[0] if len(items) == 1 else Nodo("o", hijos=tuple(items))

    arbol = o_expr()
    if pos != len(toks):
        raise RequisitoInvalido(f"texto sobrante en {texto!r}")
    return arbol


def evaluar(arbol: Nodo | None, cumplidos: set[str] | frozenset[str]) -> bool:
    if arbol is None:
        return True
    if arbol.tipo == "codigo":
        return arbol.codigo in cumplidos
    if arbol.tipo == "y":
        return all(evaluar(h, cumplidos) for h in arbol.hijos)
    return any(evaluar(h, cumplidos) for h in arbol.hijos)


def codigos(arbol: Nodo | None) -> tuple[str, ...]:
    if arbol is None:
        return ()
    if arbol.tipo == "codigo":
        return (arbol.codigo,)
    vistos: dict[str, None] = {}
    for h in arbol.hijos:
        for c in codigos(h):
            vistos.setdefault(c)
    return tuple(vistos)


def a_grupos(arbol: Nodo | None) -> tuple[tuple[str, ...], ...]:
    """Forma Y de grupos O, sin alternativas repetidas ni grupos redundantes."""
    if arbol is None:
        return ()

    def cnf(n: Nodo) -> list[frozenset[str]]:
        if n.tipo == "codigo":
            return [frozenset({n.codigo})]
        if n.tipo == "y":
            return [g for h in n.hijos for g in cnf(h)]
        # O de conjunciones: distribuye (A1&A2) | (B1&B2) = (A1|B1)&(A1|B2)&...
        partes = [cnf(h) for h in n.hijos]
        return [frozenset().union(*combo) for combo in product(*partes)]

    grupos = set(cnf(arbol))
    # Absorción: un grupo que contiene a otro es redundante.
    minimos = [g for g in grupos if not any(o < g for o in grupos)]
    orden = {c: i for i, c in enumerate(codigos(arbol))}
    return tuple(sorted((tuple(sorted(g, key=orden.__getitem__)) for g in minimos),
                        key=lambda g: [orden[c] for c in g]))


def es_condicion(codigo: str) -> bool:
    return bool(_CONDICION.match(codigo))


def condiciones_cumplidas(condiciones: set[str] | frozenset[str] | tuple[str, ...],
                          ingles_exonerado: int = 0, exoneracion_posgrado: bool = False) -> set[str]:
    """Qué códigos de condición se cumplen con los datos declarados por el estudiante."""
    valores = {"ESLEXO": ingles_exonerado, "GREXO": 1 if exoneracion_posgrado else 0}
    salida = set()
    for c in condiciones:
        m = _CONDICION.match(c)
        if m and valores.get(m.group(1), 0) >= int(m.group(2)):
            salida.add(c)
    return salida


def describir_faltantes(grupos: tuple[tuple[str, ...], ...], nombres: dict[str, str]) -> str:
    def etiqueta(c: str) -> str:
        m = _CONDICION.match(c)
        if m and m.group(1) == "ESLEXO":
            return f"inglés exonerado nivel ≥ {m.group(2)}"
        if m and m.group(1) == "GREXO":
            return "exoneración de prerrequisito por posgrado"
        return f"{c} ({nombres[c]})" if c in nombres else c

    partes = [" o ".join(etiqueta(c) for c in g) for g in grupos]
    return " y ".join(f"({p})" if " o " in p and len(partes) > 1 else p for p in partes)


def mezcla_sin_parentesis(partes: list[str]) -> bool:
    """True si en un mismo nivel de paréntesis aparecen '&' y '|'."""
    niveles: list[set[str]] = [set()]
    for parte in partes:
        if parte == "(":
            niveles.append(set())
        elif parte == ")":
            if len(niveles) > 1:
                niveles.pop()
        elif parte in ("&", "|"):
            niveles[-1].add(parte)
            if len(niveles[-1]) == 2:
                return True
    return False
