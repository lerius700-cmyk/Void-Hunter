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


# ---------------------------------------------------------------------------
# B2: la explosion es una PARTICULA y la mina no dibuja cuerpo
# ---------------------------------------------------------------------------
def test_a_dying_mine_has_no_pipeline_clip():
    """D12: la mina que explota no tiene cuerpo.

    BLOQUE 78 Fase 2: su explosion es una PARTICULA (la capa
    `particles`, z=19), asi que el pipeline no tiene ningun clip
    que dibujar para ella. Ver `test_mine_explosion_is_a_particle`.
    """
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    e.apply_damage(1)
    assert rt._enemy_pipeline_clip(e) is None


def test_the_death_clip_exists_in_the_mine_set():
    from src.anim.clip import load_player_for_kind

    player = load_player_for_kind("mine_asteroid")
    assert player is not None
    assert "death" in player.set.clips
    assert player.surface("death", 0) is not None


def test_the_legacy_path_agrees_with_the_pipeline():
    """D13: el camino legacy dice lo mismo."""
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    e.apply_damage(1)
    assert e.animation_path == "enemies/mine_asteroid/death/frame_00.png"


def test_a_dying_mine_draws_nothing_at_all():
    """D11: la explosion la dibuja la capa de particulas.

    La mina que explota no dibuja cuerpo NI overlay: su
    explosion es UNA particula (la capa `particles`, z=19), y el
    flash del golpe mortal no puede lavarla en blanco porque
    no hay mina debajo.
    """
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    e.apply_damage(1)
    e.hit_timer = 0.15
    rt._enemy_flash[id(e)] = 0.15
    target = pygame.Surface((320, 480))
    rt._draw_enemy_scaled(target, e, 0, 0)
    assert (
        pygame.image.tostring(target, "RGB")
        == pygame.image.tostring(pygame.Surface((320, 480)), "RGB")
    )


# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# B3: el bookkeeping una vez, el release diferido, los dos guards
# ---------------------------------------------------------------------------
def test_the_score_is_counted_once():
    """D9: la idempotencia.

    El camino de la bala llama a `_on_enemy_killed` y NO limpia el flag
    `on_death`. Con el release diferido, el flag queda vivo y el tick
    siguiente de `_update_enemies` vuelve a llamar: doble puntaje, doble
    drop, doble conteo de oleada.
    """
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    e.apply_damage(1)          # hp <= 0: state=DYING, on_death=True
    rt._on_enemy_killed(e)      # el camino de la bala
    score = rt._scoring.score
    kills = rt._wave_mgr.current.kills
    assert e.on_death is False  # el flag quedo limpio al entrar

    rt._update_enemies(TICK)    # el tick siguiente
    assert rt._scoring.score == score
    assert rt._wave_mgr.current.kills == kills


def test_the_mine_is_released_only_when_it_is_dead():
    """D8: el release se difiere; el cull que ya existe la saca del pool."""
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    e.apply_damage(1)
    rt._on_enemy_killed(e)
    assert e.active is True            # todavia esta en el pool
    assert rt._enemy_pipeline_clip(e) is None   # y explotando (su explosion es una particula)

    e.death_timer = 0.0                # el reloj vence
    rt._update_enemies(TICK)
    assert e.active is False           # el cull la libero


def test_a_dying_mine_does_not_damage_the_player():
    """D10: el guard va en los DOS loops de `_handle_collisions`."""
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    e.x = rt._player.x
    e.y = rt._player.y
    hp_before = rt._player.hp
    e.apply_damage(1)                  # la mina esta DYING
    rt._handle_collisions()
    assert rt._player.hp == hp_before


def test_a_live_mine_overlapping_the_player_does_damage_it():
    """La contraposicion del guard de arriba.

    Si este test falla, el de arriba no estaba mirando nada: el jugador
    tiene que perder vida con una mina VIVA encima.
    """
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    e.x = rt._player.x
    e.y = rt._player.y
    hp_before = rt._player.hp
    rt._handle_collisions()
    assert rt._player.hp < hp_before
