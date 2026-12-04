"""BLOQUE 78: el HUD son 4 capas, no una.

El HUD dibujaba cuatro elementos desde UNA capa. Este test fija que sean
cuatro capas con su `z` contiguo, y que el metodo viejo haya muerto: un
metodo sin llamadores es codigo muerto, y este BLOQUE no crea codigo muerto.
"""
from __future__ import annotations

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402


@pytest.fixture(scope="module")
def display():
    import pygame

    pygame.init()
    pygame.display.set_mode((320, 480))
    yield


def _stack():
    from src.ui.gameplay_layers import build_layers
    from src.ui.gameplay_runtime import GameplayRuntime

    runtime = GameplayRuntime(lambda *a, **k: None, is_boss=False, act=1, audio=None)
    return build_layers(runtime)


def test_the_frame_has_thirty_three_layers(display):
    stack = _stack()
    assert len(stack.layers) == 33


def test_the_hud_is_four_layers_in_order(display):
    stack = _stack()
    ids = [layer.id for layer in stack.layers]
    assert ids[23:27] == ["hud_hp", "hud_overheat", "hud_missiles", "hud_score"]
    assert [layer.z for layer in stack.layers][23:27] == [23, 24, 25, 26]


def test_the_z_of_every_layer_is_contiguous(display):
    stack = _stack()
    assert tuple(layer.z for layer in stack.layers) == tuple(range(33))


def test_the_old_single_hud_layer_is_gone(display):
    stack = _stack()
    assert "hud" not in [layer.id for layer in stack.layers]


def test_the_old_draw_hud_method_is_gone(display):
    from src.ui.gameplay_runtime import GameplayRuntime

    assert not hasattr(GameplayRuntime, "_draw_hud")


def test_hud_draw_still_exists_for_its_public_callers(display):
    """D2: `HUD.draw()` no se borra: 3 archivos de test y sprite_forge lo usan."""
    from src.ui.hud import HUD

    assert hasattr(HUD, "draw")
