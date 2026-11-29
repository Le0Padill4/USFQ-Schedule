"""Arma el ZIP de entrega del Proyecto (CMP3002) desde la raiz del repositorio.

Uso (desde la raiz):

    python scripts/empaquetar_zip.py proyecto-apellido1-apellido2-apellido3

El nombre lleva el primer apellido de cada integrante en orden alfabetico. Genera
``<nombre>.zip`` en la carpeta padre de la raiz (o en ``--salida``), con todo dentro de una
carpeta ``<nombre>/``. Excluye el historial de Git, caches, entornos virtuales, ejecutables y
archivos de secretos o datos personales tipicos; los resultados ``benchmarks/results`` SI se
incluyen. Solo usa la biblioteca estandar.
No reemplaza un ZIP existente; elegir otro nombre o destino para una nueva corrida.
"""

from __future__ import annotations

import argparse
import os
import sys
import zipfile
from pathlib import Path

EXCLUDED_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "env", "node_modules", ".ruff_cache",
    ".mypy_cache", ".pytest_cache", ".idea", ".vscode", "dist", "build", ".android",
    ".next", "coverage", ".test-build", "test-results", "playwright-report",
}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".exe", ".dll", ".so", ".dylib", ".zip", ".db", ".sqlite",
                     ".sqlite3", ".pem", ".key"}
EXCLUDED_NAMES = {".git", ".env", ".DS_Store", "Thumbs.db"}


def collect_files(root: Path) -> list[Path]:
    """Archivos a incluir, ordenados, relativos a ``root``."""
    found = []
    for current, directories, filenames in os.walk(root, topdown=True, followlinks=False):
        # Prune before descending: ignored caches can contain thousands of files.
        directories[:] = sorted(name for name in directories if name not in EXCLUDED_DIRS
                                 and not (Path(current) / name).is_symlink())
        for name in filenames:
            path = Path(current) / name
            if not path.is_file() or path.is_symlink():
                continue
            if (name in EXCLUDED_NAMES or path.suffix.lower() in EXCLUDED_SUFFIXES
                    or name.startswith(".env.")):
                continue
            found.append(path.relative_to(root))
    return sorted(found)


def build_zip(root: Path, dest_dir: Path, name: str) -> tuple[Path, int]:
    if not name or name in {".", ".."} or "/" in name or "\\" in name or name.endswith(".zip"):
        raise ValueError("el nombre debe ser sin extension ni rutas, p. ej. proyecto-mora-vega")
    root, dest_dir = root.resolve(), dest_dir.resolve()
    if dest_dir == root or root in dest_dir.parents:
        raise ValueError("La carpeta de salida no debe estar dentro del repositorio.")
    files = collect_files(root)
    target = dest_dir / f"{name}.zip"
    with zipfile.ZipFile(target, "x", zipfile.ZIP_DEFLATED) as zf:
        for rel in files:
            zf.write(root / rel, f"{name}/{rel.as_posix()}")
    return target, len(files)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("nombre", help="p. ej. proyecto-apellido1-apellido2-apellido3")
    parser.add_argument("--salida", type=Path, default=None, help="carpeta de destino")
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parent.parent
    dest = (args.salida or root.parent).resolve()
    if root in (dest, *dest.parents) and dest != root.parent:
        print("La carpeta de salida no debe estar dentro del repositorio.", file=sys.stderr)
        return 2
    dest.mkdir(parents=True, exist_ok=True)
    try:
        target, count = build_zip(root, dest, args.nombre)
    except (FileExistsError, ValueError) as error:
        print(f"No se creo el ZIP: {error}", file=sys.stderr)
        return 2
    print(f"{target} ({count} archivos, {target.stat().st_size / 1024:.0f} KiB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
