"""Genera los fotogramas transparentes de Gastón a partir del GIF original (que se conserva intacto).

Procedimiento reproducible, sin redibujar al personaje:
1. Se extraen los 3 fotogramas de ``cerdito-original.gif`` (720², 180 ms).
2. El fondo es la región clara conectada con el borde de la imagen (relleno por inundación sobre
   píxeles con todos los canales ≥ ``CLARO``), más los huecos casi blancos rodeados de línea negra
   (el rizo de la cola). Los blancos interiores del dibujo (brillos, logotipo) no se tocan.
3. En esa región y en una franja de 2 px alrededor se aplica «color a alfa» respecto del blanco:
   el antialias del contorno queda suave y la sombra dibujada bajo las patas queda translúcida.
4. Se exportan WebP con alfa (y PNG de respaldo) a 240² para reposo, y un WebP animado para «hablar».

Uso: python scripts/recursos/recortar_mascota.py [--verificar]
Requiere Pillow, NumPy y SciPy (solo para regenerar los recursos; no son dependencias de la aplicación).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageSequence
from scipy import ndimage

RAIZ = Path(__file__).resolve().parents[2]
DIR = RAIZ / "public" / "assets" / "asistente"
ORIGEN = DIR / "cerdito-original.gif"
CLARO = 150      # un píxel es «claro» si sus tres canales superan este valor
UMBRAL_ALFA = 0.06
LADO = 240


def recortar(fotograma: Image.Image) -> Image.Image:
    rgb = np.asarray(fotograma.convert("RGB"), dtype=np.float32)
    claro = rgb.min(axis=2) >= CLARO
    etiquetas, _ = ndimage.label(claro)
    borde = np.unique(np.concatenate([etiquetas[0], etiquetas[-1], etiquetas[:, 0], etiquetas[:, -1]]))
    fondo = np.isin(etiquetas, borde[borde > 0])
    # Huecos encerrados por una línea oscura (el rizo de la cola): blancos casi puros rodeados de contorno.
    # No afecta al logotipo ni a los brillos, que están rodeados de color y no de línea negra.
    for i, sl in enumerate(ndimage.find_objects(etiquetas), start=1):
        if sl is None or i in borde:
            continue
        m = etiquetas == i
        anillo = ndimage.binary_dilation(m, iterations=3) & ~m
        if rgb[m].min(axis=1).mean() >= 240 and (rgb[anillo].mean(axis=1) < 90).mean() >= 0.8:
            fondo |= m
    franja = ndimage.binary_dilation(fondo, iterations=2)
    # color a alfa respecto del blanco: p = a·c + (1 − a)·255
    alfa = np.ones(rgb.shape[:2], dtype=np.float32)
    a = ((255.0 - rgb) / 255.0).max(axis=2)
    alfa[franja] = a[franja]
    alfa[alfa < UMBRAL_ALFA] = 0.0
    color = rgb.copy()
    seguro = np.maximum(alfa, 1e-6)[..., None]
    color[franja] = np.clip((rgb[franja] - (1 - alfa[franja, None]) * 255.0) / seguro[franja], 0, 255)
    rgba = np.dstack([color, alfa * 255.0]).round().astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


def fotogramas() -> list[Image.Image]:
    with Image.open(ORIGEN) as gif:
        return [recortar(f.copy()) for f in ImageSequence.Iterator(gif)]


def escalar(img: Image.Image, lado: int = LADO) -> Image.Image:
    # Lanczos sobre alfa premultiplicado para no generar halos claros
    pre = np.asarray(img, dtype=np.float32)
    pre[..., :3] *= pre[..., 3:4] / 255.0
    chico = Image.fromarray(pre.round().astype(np.uint8), "RGBA").resize((lado, lado), Image.LANCZOS)
    arr = np.asarray(chico, dtype=np.float32)
    a = np.maximum(arr[..., 3:4], 1e-6)
    arr[..., :3] = np.where(arr[..., 3:4] > 0, np.clip(arr[..., :3] * 255.0 / a, 0, 255), 0)
    return Image.fromarray(arr.round().astype(np.uint8), "RGBA")


def verificar(cuadros: list[Image.Image]) -> list[str]:
    """Comprobaciones objetivas: esquinas transparentes, sin halo blanco opaco en el borde, cuerpo opaco."""
    problemas = []
    for i, c in enumerate(cuadros):
        arr = np.asarray(c)
        alfa = arr[..., 3]
        for y, x in ((0, 0), (0, -1), (-1, 0), (-1, -1)):
            if alfa[y, x] != 0:
                problemas.append(f"fotograma {i}: esquina ({y},{x}) no es transparente")
        visible = alfa > 0
        contorno = visible & ~ndimage.binary_erosion(visible)
        rgb = arr[..., :3][contorno & (alfa > 200)]
        if rgb.size and (rgb.min(axis=1) > 235).mean() > 0.02:
            problemas.append(f"fotograma {i}: halo blanco opaco en {(rgb.min(axis=1) > 235).mean():.1%} del contorno")
        centro = alfa[alfa.shape[0] // 3: 2 * alfa.shape[0] // 3, alfa.shape[1] // 3: 2 * alfa.shape[1] // 3]
        if (centro == 255).mean() < 0.95:
            problemas.append(f"fotograma {i}: el cuerpo perdió opacidad ({(centro == 255).mean():.1%} opaco)")
    return problemas


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--verificar", action="store_true", help="solo comprueba los recortes, no escribe archivos")
    args = p.parse_args()
    cuadros = fotogramas()
    problemas = verificar(cuadros)
    for x in problemas:
        print("✗", x)
    if args.verificar or problemas:
        print("Recorte correcto" if not problemas else f"{len(problemas)} problema(s)")
        return 1 if problemas else 0
    chicos = [escalar(c) for c in cuadros]
    chicos[0].save(DIR / "gaston-reposo.webp", lossless=False, quality=90, method=6)
    chicos[0].save(DIR / "gaston-reposo.png", optimize=True)
    chicos[0].save(DIR / "gaston-habla.webp", save_all=True, append_images=chicos[1:], duration=180, loop=0,
                   lossless=False, quality=88, method=6)
    for nombre in ("gaston-reposo.webp", "gaston-reposo.png", "gaston-habla.webp"):
        print(f"{nombre}: {(DIR / nombre).stat().st_size} B")
    return 0


if __name__ == "__main__":
    sys.exit(main())
