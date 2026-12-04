"""BLOQUE 78: la columna izquierda tiene UN solo `y`.

La aritmetica de las tres filas estaba metida en `HUD.draw()`, asi que una
capa por elemento no tendria de donde sacar su `y`. Este test fija el helper
puro: una sola definicion, usada por `draw()` y por las tres capas.

Ademas fija que los cuatro elementos tengan su propio metodo publico: las
capas los llaman a ellos, no a `draw()` (D2).
"""
from __future__ import annotations

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.core.settings import INTERNAL_H  # noqa: E402
from src.ui.hud import HUD, HUD_MARGIN, ROW_H, left_column_y  # noqa: E402


def test_the_helper_is_the_only_definition_of_the_column_arithmetic():
    """La columna arranca ABAJO: la fila 0 es la de HP."""
    assert left_column_y(0) == INTERNAL_H - (3 * ROW_H + HUD_MARGIN)
    assert left_column_y(0) == 444
    assert left_column_y(1) == 455
    assert left_column_y(2) == 466


def test_each_row_is_exactly_one_row_below_the_previous():
    assert left_column_y(1) == left_column_y(0) + ROW_H
    assert left_column_y(2) == left_column_y(1) + ROW_H


def test_every_hud_element_has_its_own_public_method():
    """D2: `HUD.draw()` no se borra, pero las capas llaman a los metodos."""
    for name in ("draw", "draw_hp", "draw_overheat", "draw_missiles", "draw_score"):
        assert hasattr(HUD, name), name
