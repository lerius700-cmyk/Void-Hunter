"""BLOQUE 78 Fase 2: el recorte del fondo blanco (matte) de un sprite.

El clip `death` de la mina (BLOQUE 75) se recorto de una imagen con
FONDO BLANCO: el arte de la explosion vino con el blanco de alrededor
pegado, y ese blanco es un CUADRADO opaco de 32x32. Dibujado en el
espacio, el cuadrado tapa la explosion entera.

Este modulo lo recorta EN MEMORIA, sin tocar ni un byte del PNG:

  * el MATTE es lo casi-blanco y NEUTRO: `min(r,g,b) >= 200` y
    `r - b <= 6`. La nube de humo de la explosion es CALIDA (su
    sombreado va de `r` a `b`), asi que el calor la salva del recorte;
  * el recorte es un FLOOD FILL desde el BORDE: solo se va el blanco
    que toca el borde. El nucleo blanco de la explosion (el fuego a
    blanco vivo) queda ENCERRADO por las rocas y el humo, y se
    conserva.

El PNG no se toca porque el gate del pipeline (P2-G5) promete que ni un
byte del arte cambia despues de BLOQUE 75. El recorte vive en el
runtime, donde el sprite se prepara.

Sin numpy: el runtime del juego solo usa la stdlib y pygame (R4).
"""
from __future__ import annotations

from collections import deque

import pygame

# El piso de "claro" para que un pixel entre en el matte.
MIN_LIGHT = 200
# Cuanto puede.calentar un pixel y seguir siendo matte: el humo de la
# explosion es calido (r - b >= 8), el fondo blanco es neutro.
MAX_WARMTH = 6


def is_matte_pixel(rgb: tuple[int, int, int]) -> bool:
    """True si el pixel es parte del fondo blanco.

    `rgb` son los tres canales (el alpha no cuenta: el matte del arte
    es opaco).
    """
    r, g, b = rgb[0], rgb[1], rgb[2]
    return min(r, g, b) >= MIN_LIGHT and (r - b) <= MAX_WARMTH


def strip_white_matte(surface: pygame.Surface) -> pygame.Surface:
    """Devuelve una copia de la superficie SIN el fondo blanco.

    La copia no tiene el alpha del original en el recorte: los pixeles
    del matte pasan a `(0, 0, 0, 0)`. El resto de la imagen queda
    intacto, byte a byte.

    La superficie de entrada NO se modifica.
    """
    width, height = surface.get_size()
    out = surface.copy()
    # El mapa de pixeles visitados del flood fill.
    visited = bytearray(width * height)

    def index(x: int, y: int) -> int:
        return y * width + x

    def is_matte_at(x: int, y: int) -> bool:
        if visited[index(x, y)]:
            return False
        color = surface.get_at((x, y))
        if not is_matte_pixel((color.r, color.g, color.b)):
            return False
        visited[index(x, y)] = 1
        return True

    queue: deque[tuple[int, int]] = deque()
    # La semilla: los pixeles del matte que TOCAN el borde.
    for x in range(width):
        for y in (0, height - 1):
            if is_matte_at(x, y):
                queue.append((x, y))
    for y in range(height):
        for x in (0, width - 1):
            if is_matte_at(x, y):
                queue.append((x, y))

    while queue:
        x, y = queue.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if 0 <= nx < width and 0 <= ny < height and is_matte_at(nx, ny):
                queue.append((nx, ny))

    # Los pixeles del matte pierden el alpha.
    for y in range(height):
        for x in range(width):
            if visited[index(x, y)]:
                out.set_at((x, y), (0, 0, 0, 0))
    return out
