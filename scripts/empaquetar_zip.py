"""Arma el ZIP de entrega del Proyecto (CMP3002) desde la raiz del repositorio.

Uso (desde la raiz):

    python scripts/empaquetar_zip.py proyecto-apellido1-apellido2-apellido3 --manifest archivos-entrega.txt

El nombre lleva el primer apellido de cada integrante en orden alfabetico. Genera
``<nombre>.zip`` en la carpeta padre de la raiz (o en ``--salida``), con todo dentro de una
carpeta ``<nombre>/``. Excluye el historial de Git, caches, entornos virtuales, ejecutables y
archivos de secretos o datos personales tipicos. Se requiere un manifiesto explícito
de rutas relativas; revisar manualmente el contenido antes de entregar.
No reemplaza un ZIP existente; elegir otro nombre o destino para una nueva corrida.
"""

from __future__ import annotations

import argparse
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


def collect_files(root: Path, files: list[str]) -> list[Path]:
    """Valida una lista explícita; nunca descubre archivos automáticamente."""
    if not files:
        raise ValueError("El manifiesto debe contener al menos un archivo.")
    found = []
    for raw in files:
        if (not isinstance(raw, str) or not raw or raw.startswith("/")
                or "\\" in raw or ":" in raw):
            raise ValueError("Ruta inválida en manifiesto.")
        rel = Path(raw)
        if rel.is_absolute() or any(part in (".", "..") for part in raw.split("/")):
            raise ValueError("La ruta debe ser relativa y no contener . ni ...")
        if any(part.lower() in {name.lower() for name in EXCLUDED_DIRS} | {"paa"}
               for part in rel.parts[:-1]):
            raise ValueError("Directorio excluido.")
        name = rel.name.lower()
        if (name in {item.lower() for item in EXCLUDED_NAMES}
                or name.startswith((".env.", "credentials", "credential", "secret"))
                or rel.suffix.lower() in EXCLUDED_SUFFIXES):
            raise ValueError("Archivo excluido.")
        path = root / rel
        if any((root.joinpath(*rel.parts[:i])).is_symlink()
               for i in range(1, len(rel.parts) + 1)) or not path.is_file():
            raise ValueError("La ruta debe ser un archivo existente sin enlaces.")
        with path.open("rb") as source:
            magic = source.read(4)
        if magic.startswith((b"\x7fELF", b"MZ")) or magic in (
                b"\xfe\xed\xfa\xce", b"\xce\xfa\xed\xfe",
                b"\xfe\xed\xfa\xcf", b"\xcf\xfa\xed\xfe",
                b"\xca\xfe\xba\xbe", b"\xbe\xba\xfe\xca"):
            raise ValueError("Ejecutable binario excluido.")
        if rel in found:
            raise ValueError("Ruta repetida en manifiesto.")
        found.append(rel)
    return sorted(found)


def build_zip(root: Path, dest_dir: Path, name: str, *, files: list[str]) -> tuple[Path, int]:
    if not name or name in {".", ".."} or "/" in name or "\\" in name or name.endswith(".zip"):
        raise ValueError("el nombre debe ser sin extension ni rutas, p. ej. proyecto-mora-vega")
    root, dest_dir = root.resolve(), dest_dir.resolve()
    if dest_dir == root or root in dest_dir.parents:
        raise ValueError("La carpeta de salida no debe estar dentro del repositorio.")
    selected = collect_files(root, files)
    target = dest_dir / f"{name}.zip"
    with zipfile.ZipFile(target, "x", zipfile.ZIP_DEFLATED) as zf:
        for rel in selected:
            zf.write(root / rel, f"{name}/{rel.as_posix()}")
    return target, len(selected)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("nombre", help="p. ej. proyecto-apellido1-apellido2-apellido3")
    parser.add_argument("--salida", type=Path, default=None, help="carpeta de destino")
    parser.add_argument("--manifest", type=Path, required=True,
                        help="archivo UTF-8 con una ruta relativa por línea")
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parent.parent
    dest = (args.salida or root.parent).resolve()
    if root in (dest, *dest.parents) and dest != root.parent:
        print("La carpeta de salida no debe estar dentro del repositorio.", file=sys.stderr)
        return 2
    dest.mkdir(parents=True, exist_ok=True)
    try:
        lines = args.manifest.read_text(encoding="utf-8").splitlines()
        files = [line for line in lines if line and not line.startswith("#")]
        target, count = build_zip(root, dest, args.nombre, files=files)
    except (FileExistsError, ValueError, OSError, UnicodeError) as error:
        print(f"No se creo el ZIP: {error}", file=sys.stderr)
        return 2
    print(f"{target} ({count} archivos, {target.stat().st_size / 1024:.0f} KiB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
