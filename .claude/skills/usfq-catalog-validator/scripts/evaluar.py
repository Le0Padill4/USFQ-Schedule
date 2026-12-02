#!/usr/bin/env python3
"""Compara hallazgos (del script o de un agente) con fixtures/esperado.json.

    python evaluar.py hallazgos.json        # lista JSON [{archivo, codigo|categoria, detalle}]
    python evaluar.py --script               # evalúa el propio validador sobre fixtures/

Un hallazgo cuenta como verdadero positivo si coincide en archivo, categoría y la «clave» del defecto
aparece en su detalle o ubicación. Hallazgos en archivos limpios o sin defecto que los explique son
falsos positivos (las advertencias no cuentan).
"""
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent.parent
ESPERADO = json.loads((AQUI / "fixtures" / "esperado.json").read_text(encoding="utf-8"))


def evaluar(hallazgos: list[dict]) -> dict:
    defectos = ESPERADO["defectos"]
    encontrados, fp = set(), []
    for x in hallazgos:
        if x.get("severidad", "error") != "error":
            continue
        archivo = Path(str(x.get("archivo", ""))).name
        cat = str(x.get("codigo") or x.get("categoria") or "").upper()
        texto = f"{x.get('detalle', '')} {x.get('donde', '')}"
        ok = [i for i, d in enumerate(defectos)
              if d["archivo"] == archivo and d["codigo"] == cat and d["clave"].lower() in texto.lower()]
        if ok:
            encontrados.update(ok)
        elif archivo != "esperado.json":
            fp.append(x)
    tp = len(encontrados)
    fn = [defectos[i] for i in range(len(defectos)) if i not in encontrados]
    return {"verdaderos_positivos": tp, "falsos_negativos": len(fn), "falsos_positivos": len(fp),
            "precision": round(tp / (tp + len(fp)), 3) if tp + len(fp) else 0.0,
            "exhaustividad": round(tp / len(defectos), 3), "no_detectados": fn, "sobrantes": fp}


if __name__ == "__main__":
    if sys.argv[1:] == ["--script"]:
        sys.path.insert(0, str(AQUI / "scripts"))
        from validar_catalogo import validar
        fx = AQUI / "fixtures"
        h = validar(sorted(p for p in fx.iterdir() if p.suffix in (".json", ".csv") and p.name != "esperado.json"))
        print(json.dumps(evaluar(h.items), ensure_ascii=False, indent=1))
    else:
        hallados = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
        print(json.dumps(evaluar(hallados), ensure_ascii=False, indent=1))
