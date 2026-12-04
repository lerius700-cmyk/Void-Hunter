"""BLOQUE 78 Fase 2: la explosion de la mina es una PARTICULA con arte.

El arte es el clip `death` de la mina (32x32, con el fondo blanco pegado).
Aqui se prepara UNA vez, en memoria:

  * se recorta el fondo blanco (`src/anim/matte.py`);
  * se amplia x3 (nearest neighbour: los pixeles siguen cuadrados), para
    que la explosion (96x96) sea MAS GRANDE que el cuerpo de la mina
    (64x64).

El PNG en disco NO se toca: el gate del pipeline (P2-G5) promete que ni un
byte del arte cambia despues de BLOQUE 75.
"""
from __future__ import annotations

import pygame

from src.anim.matte import strip_white_matte
from src.core.settings import MINE_EXPLOSION_SCALE

# La superficie preparada. Se cachea a nivel de modulo: es la MISMA para
# todas las minas y para todos los runtimes (16 KB, uno solo).
_CACHE: dict[str, pygame.Surface | None] = {}


def explosion_surface() -> pygame.Surface | None:
    """La superficie de la explosion, o None si el arte no esta.

    None -- nunca una excepcion -- cuando el set de la mina no se puede
    cargar: la explosion se degrada a las brasas (el burst de fuego que
    el runtime emite siempre) y el juego sigue.
    """
    if "surface" in _CACHE:
        return _CACHE["surface"]
    surface = _build()
    _CACHE["surface"] = surface
    return surface


def _build() -> pygame.Surface | None:
    from src.anim.clip import load_player_for_kind

    player = load_player_for_kind("mine_asteroid")
    if player is None:
        return None
    raw = player.surface("death", 0)
    if raw is None:
        return None
    cut = strip_white_matte(raw)
    size = int(raw.get_width() * MINE_EXPLOSION_SCALE)
    # `transform.scale` de pygame es NEAREST al ampliar (medido: un patron
    # de 2x2 ampliado a 8x8 conserva los 4 colores, sin interpolar).
    return pygame.transform.scale(cut, (size, size))
