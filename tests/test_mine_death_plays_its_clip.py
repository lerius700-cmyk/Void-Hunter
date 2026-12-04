"""BLOQUE 78: la mina muere MOSTRANDO su explosion.

Hoy la mina muere sin explosion: `_enemy_pipeline_clip` ramifica por
`mine_state` y nunca consulta `animation_state`, y `_on_enemy_killed` libera
al enemigo en la misma llamada (:2902). Todo enemigo muestra 1 frame de su
clip `death` y desaparece; la mina muestra 1 frame de `open3`.

Este archivo fija el reloj de la muerte: 0,3 s, sin deriva, sin disparo, sin
golpe y con un solo conteo de puntaje. Las partes B2 y B3 agregan sus tests
a este mismo archivo.
"""
from __future__ import annotations

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

pygame.init()
pygame.display.set_mode((320, 480))

from src.core.scene_manager import GameState  # noqa: E402
from src.core.settings import MINE_DEATH_DURATION_S  # noqa: E402
from src.entities.enemies import EnemyKind, EnemyState  # noqa: E402

TICK = 1.0 / 120.0


def _noop_transition(state: GameState) -> None:
    pass


def _make_runtime():
    from src.ui.gameplay_runtime import GameplayRuntime

    rt = GameplayRuntime(transition_to=_noop_transition, is_boss=False, act=1)
    rt.on_enter()
    return rt


def _spawn_open_mine(rt):
    """Una mina VULNERABLE (`open3`) con 1 de HP, lista para morir."""
    e = rt._enemies.spawn(EnemyKind.MINE_ASTEROID, 100.0, 200.0)
    assert e is not None
    e.mine_state = "open3"
    e.hp = 1
    return e


# ---------------------------------------------------------------------------
# B1: el reloj
# ---------------------------------------------------------------------------
def test_a_killed_mine_starts_its_death_clock():
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    assert e.apply_damage(1) is True
    assert e.state == EnemyState.DYING
    assert e.death_timer == MINE_DEATH_DURATION_S


def test_the_clock_marks_the_mine_dead_when_it_expires():
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    e.apply_damage(1)
    e.update(MINE_DEATH_DURATION_S + 0.01, 0.0, 0.0)
    assert e.state == EnemyState.DEAD


def test_a_dying_mine_does_not_drift():
    """D6: mientras explota, la mina no se mueve."""
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    x0, y0 = e.x, e.y
    e.apply_damage(1)
    for _ in range(10):
        e.update(TICK, 0.0, 0.0)
    assert (e.x, e.y) == (x0, y0)


def test_a_dying_mine_does_not_fire():
    """D6: mientras explota, la mina no dispara."""
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    e.apply_damage(1)
    e.on_fire = False
    for _ in range(10):
        e.update(TICK, 0.0, 0.0)
    assert e.on_fire is False


def test_a_dying_mine_cannot_be_hit_again():
    """D10: ni `hit()` ni `apply_damage()` aceptan una mina DYING.

    Y `hit()` NO toca `hit_timer`: el flash del golpe mortal no puede
    lavar la explosion en blanco.
    """
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    e.apply_damage(1)
    assert e.hit(1) is False
    assert e.hit_timer == 0.0
    assert e.apply_damage(1) is False
