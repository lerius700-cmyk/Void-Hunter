"""BLOQUE 80.1: la explosion de una nave es una EXPLOSION, no su silueta.

El clip `death` de una nave es la nave RELLENA de fuego (naranja, amarillo):
se ve la silueta de la nave, no una explosion. El usuario lo rechazo.

Este archivo fija el contrato:

  * una nave que esta muriendo NO dibuja su cuerpo (igual que la mina): lo
    que se ve es la particula de explosion, no la silueta de la nave;
  * la explosion es la particula de explosion del juego (`P_EXPLOSION`, el
    arte que la mina ya usa), a escala de nave;
  * la explosion es MAS GRANDE que la nave que exploto;
  * una nave destruida tampoco conserva su anillo de lider;
  * la mina sigue con su propia explosion, sin cambios.
"""
from __future__ import annotations

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

pygame.init()
pygame.display.set_mode((320, 480))

from src.core.scene_manager import GameState  # noqa: E402
from src.core.settings import (  # noqa: E402
    MINE_EXPLOSION_RADIUS_PX,
    SHIP_EXPLOSION_RADIUS_PX,
)
from src.anim.sets import ENEMY_SETS  # noqa: E402
from src.entities.enemies import EnemyKind  # noqa: E402
from src.systems.particle_engine import P_EXPLOSION  # noqa: E402

TICK = 1.0 / 120.0
SHIP_X, SHIP_Y = 100.0, 200.0

# Los kinds con clip `death`: la lista canonica menos la mina. Se IMPORTA.
SHIP_KINDS = tuple(name for name in ENEMY_SETS if name != "mine_asteroid")


def _noop_transition(state: GameState) -> None:
    pass


def _make_runtime():
    """Un runtime con el pool de enemigos VACIO: lo que se dibuje es mio."""
    from src.ui.gameplay_runtime import GameplayRuntime

    rt = GameplayRuntime(transition_to=_noop_transition, is_boss=False, act=1)
    rt.on_enter()
    rt._enemies.release_all()
    return rt


def _spawn_ship(rt, kind: EnemyKind = EnemyKind.SCOUT):
    e = rt._enemies.spawn(kind, SHIP_X, SHIP_Y)
    assert e is not None
    e.hp = 1
    return e


def _kill(rt, e) -> None:
    e.apply_damage(1)
    rt._on_enemy_killed(e)


def _enemy_pass(rt) -> pygame.Surface:
    """La capa `enemies` (z=3) sola, sobre negro."""
    target = pygame.Surface((320, 480))
    target.fill((0, 0, 0))
    rt._draw_enemy_pass(target, 0, 0)
    return target


def _is_blank(surface: pygame.Surface) -> bool:
    return not any(pygame.image.tobytes(surface, "RGB"))


def _explosions(rt) -> list:
    return [p for p in rt._particles._pool if p.active and p.kind == P_EXPLOSION]


# ---------------------------------------------------------------------------
# El cuerpo: una nave muriendo no se dibuja
# ---------------------------------------------------------------------------
def test_a_live_ship_draws_its_body():
    """La contraposicion del test de abajo: si este falla, el de abajo no
    estaba mirando nada."""
    rt = _make_runtime()
    _spawn_ship(rt)
    assert not _is_blank(_enemy_pass(rt))


def test_a_dying_ship_draws_no_body():
    """La silueta de la nave no aparece en la explosion."""
    rt = _make_runtime()
    e = _spawn_ship(rt)
    _kill(rt, e)
    assert _is_blank(_enemy_pass(rt))


def test_every_ship_kind_dies_without_a_body():
    rt = _make_runtime()
    for kind in SHIP_KINDS:
        e = rt._enemies.spawn(EnemyKind(kind), SHIP_X, SHIP_Y)
        assert e is not None, kind
        e.hp = 1
        _kill(rt, e)
        assert _is_blank(_enemy_pass(rt)), kind


def test_a_kind_without_a_death_clip_still_draws():
    """CARRIER no tiene clip `death` ni pedazos: su muerte no cambia."""
    rt = _make_runtime()
    e = rt._enemies.spawn(EnemyKind.CARRIER, SHIP_X, SHIP_Y)
    assert e is not None
    e.hp = 1
    e.apply_damage(1)
    assert e.state.name == "DYING"
    # No se llama a `_on_enemy_killed`: el cuerpo sigue dibujandose.
    assert not _is_blank(_enemy_pass(rt))


# ---------------------------------------------------------------------------
# La explosion: la particula del juego, a escala de nave
# ---------------------------------------------------------------------------
def test_a_killed_ship_emits_the_explosion_particle():
    rt = _make_runtime()
    e = _spawn_ship(rt)
    _kill(rt, e)
    explosions = _explosions(rt)
    assert len(explosions) == 1
    assert (explosions[0].x, explosions[0].y) == (SHIP_X, SHIP_Y)
    assert explosions[0].radius == SHIP_EXPLOSION_RADIUS_PX


def test_the_explosion_carries_the_game_explosion_art():
    """La explosion es la del juego (el arte que la mina usa), no el clip
    `death` de la nave: ese es la silueta."""
    from src.systems.mine_explosion import explosion_surface

    rt = _make_runtime()
    e = _spawn_ship(rt)
    _kill(rt, e)
    art = explosion_surface()
    assert art is not None
    assert rt._particles._base_surfs[P_EXPLOSION] is art


def test_the_ship_explosion_is_bigger_than_the_ship():
    """Como la mina: una explosion tiene que ser mas grande que la cosa que
    exploto."""
    from src.anim.clip import load_player_for_kind

    rt = _make_runtime()
    e = _spawn_ship(rt)
    _kill(rt, e)
    drawn = _explosions(rt)[0].radius * 2.0
    for kind in SHIP_KINDS:
        body = load_player_for_kind(kind).surface("idle", 0)
        assert body is not None, kind
        width = body.get_bounding_rect().width
        assert drawn > width, (kind, drawn, width)


def test_the_mine_keeps_its_own_explosion_size():
    rt = _make_runtime()
    e = rt._enemies.spawn(EnemyKind.MINE_ASTEROID, SHIP_X, SHIP_Y)
    assert e is not None
    e.mine_state = "open3"
    e.hp = 1
    _kill(rt, e)
    explosions = _explosions(rt)
    assert len(explosions) == 1
    assert explosions[0].radius == MINE_EXPLOSION_RADIUS_PX
    assert MINE_EXPLOSION_RADIUS_PX != SHIP_EXPLOSION_RADIUS_PX


def test_the_pieces_still_fly_over_the_explosion():
    """BLOQUE 80 + 80.1: la nave se rompe Y hay explosion."""
    rt = _make_runtime()
    e = _spawn_ship(rt)
    _kill(rt, e)
    assert rt._ship_debris.active_count >= 4
    assert len(_explosions(rt)) == 1


def test_the_explosion_degrades_when_the_art_is_missing(monkeypatch):
    """Sin el arte de explosion la nave muere igual: los pedazos vuelan y
    NO queda una particula de explosion invisible en el pool."""
    import src.systems.mine_explosion as mine_explosion

    monkeypatch.setattr(mine_explosion, "explosion_surface", lambda: None)
    rt = _make_runtime()
    e = _spawn_ship(rt)
    _kill(rt, e)
    assert _explosions(rt) == []
    assert rt._ship_debris.active_count >= 4


# ---------------------------------------------------------------------------
# El anillo de lider: una nave destruida no lo conserva
# ---------------------------------------------------------------------------
def _leader_runtime(dying: bool):
    rt = _make_runtime()
    e = _spawn_ship(rt)
    rt._use_procedural_patterns = True
    rt._active_pattern_runtime = SimpleNamespace(leader_enemy_ids={id(e)})
    if dying:
        _kill(rt, e)
    target = pygame.Surface((320, 480))
    target.fill((0, 0, 0))
    rt._draw_leader_glows(target)
    return target


def test_a_live_leader_keeps_its_ring():
    assert not _is_blank(_leader_runtime(dying=False))


def test_a_destroyed_leader_keeps_no_ring():
    assert _is_blank(_leader_runtime(dying=True))
