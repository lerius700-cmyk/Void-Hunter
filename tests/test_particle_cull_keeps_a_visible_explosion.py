"""BLOQUE 82: el cull de particulas no puede descartar una explosion VISIBLE.

El cull de `ParticleEngine.update()` usaba un margen FIJO de 16 px en los
cuatro bordes, ignorando el radio de la particula. Los cuatro kinds que
escalan con el radio (shockwave, ring_fill, ring_thick y la explosion) se
dibujan a `int(radius * 2)`: la explosion de la mina es de 96x96 (radio 48)
y la de una nave de 60x60 (radio 30).

Con el margen fijo, una explosion centrada entre `y = 496` y `y = 510` se
LIBERABA en el mismo `update()` que la emitio, antes de que `draw()` la
viera. El enemigo sigue vivo hasta `y = 510` (`INTERNAL_H + 30`), asi que una
mina o una nave que moria en esa franja desaparecia SIN explosion. El mismo
defecto existe en los bordes izquierdo, derecho y superior.

Cada garantia lleva su contraposicion:

  * sin el margen por radio, la explosion del borde inferior no llega a
    pantalla (los tests rojos de este archivo);
  * sin el cull, una particula que ya no se ve queda viva para siempre
    (`test_a_fully_offscreen_explosion_is_still_culled`);
  * el margen de 16 px de las particulas chicas NO cambia
    (`test_a_small_particle_keeps_the_16_px_margin`).
"""
from __future__ import annotations

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import sys  # noqa: E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pygame  # noqa: E402

pygame.init()
pygame.display.set_mode((320, 480))

from src.core.scene_manager import GameState  # noqa: E402
from src.core.settings import (  # noqa: E402
    INTERNAL_H,
    INTERNAL_W,
    MINE_EXPLOSION_GROW_PX_PER_S,
    MINE_EXPLOSION_RADIUS_PX,
    SHIP_EXPLOSION_GROW_PX_PER_S,
    SHIP_EXPLOSION_RADIUS_PX,
)
from src.entities.enemies import EnemyKind  # noqa: E402
from src.systems.particle_engine import (  # noqa: E402
    P_EXPLOSION,
    P_SPARK,
    ParticleEngine,
)

TICK = 1.0 / 120.0

# La franja donde el enemigo sigue vivo (cull en INTERNAL_H + 30 = 510) pero
# el margen fijo de 16 px ya descartaba la particula (496).
EDGE_BAND_Y = 500.0


def _engine() -> ParticleEngine:
    return ParticleEngine(pool_size=1500, max_tint_cache=128)


def _opaque_art(size: int) -> pygame.Surface:
    """Un arte OPACO del tamano de la explosion: si se dibuja, se ve."""
    art = pygame.Surface((size, size), pygame.SRCALPHA)
    art.fill((255, 255, 255, 255))
    return art


# ---------------------------------------------------------------------------
# El motor: los cuatro bordes
# ---------------------------------------------------------------------------
def test_an_explosion_at_the_bottom_edge_survives_the_update() -> None:
    """La explosion de una mina que muere en la franja del borde sobrevive."""
    engine = _engine()
    p = engine.emit(
        P_EXPLOSION, 160.0, EDGE_BAND_Y,
        life=0.3, radius=MINE_EXPLOSION_RADIUS_PX,
    )
    assert p is not None
    engine.update(TICK)
    assert p.active, (
        f"la explosion en y={EDGE_BAND_Y} fue descartada por el cull: el "
        f"margen fijo de 16 px (y > {INTERNAL_H + 16}) ignora su radio de "
        f"{MINE_EXPLOSION_RADIUS_PX} px, y la mitad superior de la explosion "
        "todavia esta en pantalla"
    )


def test_the_explosion_actually_reaches_the_screen() -> None:
    """No basta con que sobreviva: tiene que llegar a pintar pixeles."""
    engine = _engine()
    engine.set_kind_surface(P_EXPLOSION, _opaque_art(96))
    p = engine.emit(
        P_EXPLOSION, 160.0, EDGE_BAND_Y,
        life=0.3, radius=MINE_EXPLOSION_RADIUS_PX,
    )
    assert p is not None
    engine.update(TICK)
    target = pygame.Surface((INTERNAL_W, INTERNAL_H), pygame.SRCALPHA)
    blits = engine.draw(target)
    assert blits == 1, f"la explosion no se dibujo (blits={blits})"
    # La explosion se centra en y=500 con 96 px de alto: su mitad superior
    # (452..480) tiene que estar en pantalla.
    lit = sum(
        1
        for yy in range(440, INTERNAL_H)
        for xx in range(100, 220)
        if target.get_at((xx, yy))[3] > 0
    )
    assert lit > 0, "la explosion sobrevivio pero no pinto ni un pixel"


def test_an_explosion_at_the_left_edge_survives_the_update() -> None:
    """El mismo defecto en el borde izquierdo: x=-20 con radio 48 se ve."""
    engine = _engine()
    p = engine.emit(
        P_EXPLOSION, -20.0, 240.0,
        life=0.3, radius=MINE_EXPLOSION_RADIUS_PX,
    )
    assert p is not None
    engine.update(TICK)
    assert p.active, (
        "la explosion en x=-20 fue descartada: su borde derecho llega a "
        f"x={-20 + MINE_EXPLOSION_RADIUS_PX}, o sea que se ve"
    )


def test_a_fully_offscreen_explosion_is_still_culled() -> None:
    """El cull sigue existiendo: lo que ya no se ve, se libera."""
    engine = _engine()
    y = INTERNAL_H + MINE_EXPLOSION_RADIUS_PX + 1
    p = engine.emit(
        P_EXPLOSION, 160.0, y,
        life=0.3, radius=MINE_EXPLOSION_RADIUS_PX,
    )
    assert p is not None
    engine.update(TICK)
    assert not p.active, (
        f"una explosion en y={y} ya no toca la pantalla y sigue viva: el "
        "cull desaparecio"
    )


def test_the_explosion_survives_until_its_last_visible_pixel() -> None:
    """El limite es el radio: en INTERNAL_H + radio - 1 todavia se ve."""
    engine = _engine()
    y = INTERNAL_H + MINE_EXPLOSION_RADIUS_PX - 1
    p = engine.emit(
        P_EXPLOSION, 160.0, y,
        life=0.3, radius=MINE_EXPLOSION_RADIUS_PX,
    )
    assert p is not None
    engine.update(TICK)
    assert p.active, f"en y={y} queda 1 px de explosion en pantalla"


def test_a_small_particle_keeps_the_16_px_margin() -> None:
    """Las particulas que NO escalan con el radio no cambian de margen."""
    engine = _engine()
    inside = engine.emit(P_SPARK, 160.0, INTERNAL_H + 15.0, life=1.0)
    outside = engine.emit(P_SPARK, 160.0, INTERNAL_H + 17.0, life=1.0)
    assert inside is not None and outside is not None
    engine.update(TICK)
    assert inside.active, "una chispa a 15 px del borde sigue dentro del margen"
    assert not outside.active, (
        "una chispa a 17 px del borde tiene que descartarse: el margen de "
        "las particulas chicas es de 16 px"
    )


# ---------------------------------------------------------------------------
# El camino real: un enemigo que muere en la franja
# ---------------------------------------------------------------------------
def _noop_transition(state: GameState) -> None:
    pass


def _make_runtime():
    from src.ui.gameplay_runtime import GameplayRuntime

    rt = GameplayRuntime(transition_to=_noop_transition, is_boss=False, act=1)
    rt.on_enter()
    rt._enemies.release_all()
    return rt


def _explosions_alive(rt) -> list:
    return [p for p in rt._particles._pool if p.active and p.kind == P_EXPLOSION]


def test_a_ship_that_dies_at_the_bottom_edge_still_explodes() -> None:
    """Una nave destruida en y=500 tiene que dejar su explosion."""
    rt = _make_runtime()
    e = rt._enemies.spawn(EnemyKind.SCOUT, 160.0, EDGE_BAND_Y)
    assert e is not None
    e.hp = 1
    e.apply_damage(1)
    rt._on_enemy_killed(e)
    rt._particles.update(TICK)
    alive = _explosions_alive(rt)
    assert alive, (
        "la nave murio en y=500 y no dejo explosion: el cull se la llevo "
        "antes de dibujarla"
    )
    # El radio emitido MAS un tick de crecimiento: el mismo `update()` que
    # la deja viva tambien la hace crecer.
    assert alive[0].radius == SHIP_EXPLOSION_RADIUS_PX + SHIP_EXPLOSION_GROW_PX_PER_S * TICK


def test_a_mine_that_dies_at_the_bottom_edge_still_explodes() -> None:
    """Una mina destruida en y=500 tiene que dejar su explosion."""
    rt = _make_runtime()
    e = rt._enemies.spawn(EnemyKind.MINE_ASTEROID, 160.0, EDGE_BAND_Y)
    assert e is not None
    e.mine_state = "open3"
    e.hp = 1
    e.apply_damage(1)
    rt._on_enemy_killed(e)
    rt._particles.update(TICK)
    alive = _explosions_alive(rt)
    assert alive, (
        "la mina murio en y=500 y no dejo explosion: el cull se la llevo "
        "antes de dibujarla"
    )
    assert alive[0].radius == MINE_EXPLOSION_RADIUS_PX + MINE_EXPLOSION_GROW_PX_PER_S * TICK
