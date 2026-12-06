"""BLOQUE 78 Fase 2: la explosion de la mina es una PARTICULA.

La explosion de la mina (el clip `death`) salio con un CUADRADO BLANCO
opaco pegado: el arte venia recortado de una imagen con fondo. Y era
chica: 32x32 contra los 64x64 del cuerpo de la mina.

Este archivo fija las TRES cosas pedidas:

  1. BORDERLESS -- el sprite de la explosion no tiene fondo. El recorte
     es EN MEMORIA (`src/anim/matte.py`): el PNG del repo no se toca,
     porque el gate del pipeline (P2-G5) promete que ni un byte del arte
     cambia despues de BLOQUE 75.
  2. MAS GRANDE -- 96x96 (x3), mas grande que el cuerpo de la mina (64x64).
  3. COMO UNA PARTICULA -- vive en el pool de particulas, con vida, se
     desvanece y crece; la mina DYING no dibuja cuerpo.

Cada garantia lleva su contraposicion: sin el recorte volveria el
cuadrado, sin la particula no habria explosion, y una mina VIVA no
explota.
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
from src.core.settings import (  # noqa: E402
    MINE_DEATH_DURATION_S,
    MINE_EXPLOSION_RADIUS_PX,
    MINE_EXPLOSION_SCALE,
)
from src.entities.enemies import EnemyKind, EnemyState  # noqa: E402
from src.systems.particle_engine import (  # noqa: E402
    P_EXPLOSION,
    ParticleEngine,
)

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


def _explosions(rt) -> list:
    """Las particulas de explosion VIVAS del runtime."""
    return [
        p for p in rt._particles.pool
        if p.active and p.kind == P_EXPLOSION
    ]


def _non_black_pixels(surface: pygame.Surface) -> int:
    return sum(
        1
        for y in range(surface.get_height())
        for x in range(surface.get_width())
        if surface.get_at((x, y))[:3] != (0, 0, 0)
    )


# ---------------------------------------------------------------------------
# A. El sprite: sin cuadrado blanco, y del tamano de la mina
# ---------------------------------------------------------------------------
def test_the_explosion_sprite_has_no_white_square():
    """El fondo blanco se fue: el BORDE entero de la explosion es
    transparente.

    El recorte es un flood fill desde el borde, asi que el borde no
    puede quedar con el matte pegado.
    """
    from src.systems.mine_explosion import explosion_surface

    surf = explosion_surface()
    assert surf is not None
    width, height = surf.get_size()
    for x in range(width):
        assert surf.get_at((x, 0))[3] == 0, f"el borde superior tiene matte en x={x}"
        assert surf.get_at((x, height - 1))[3] == 0, f"el borde inferior tiene matte en x={x}"
    for y in range(height):
        assert surf.get_at((0, y))[3] == 0, f"el borde izquierdo tiene matte en y={y}"
        assert surf.get_at((width - 1, y))[3] == 0, f"el borde derecho tiene matte en y={y}"


def test_the_fire_core_survives_the_cut():
    """La contraposicion del recorte: el nucleo blanco de la explosion (el
    fuego a blanco vivo) NO se comio el flood fill.

    Es el interior de la explosion: esta ENCERRADO por las rocas y el
    humo, asi que el recorte -- que solo come lo que toca el borde --
    no lo alcanza.
    """
    from src.systems.mine_explosion import explosion_surface

    surf = explosion_surface()
    assert surf is not None
    width, height = surf.get_size()
    blancos = [
        (x, y)
        for y in range(height)
        for x in range(width)
        if surf.get_at((x, y))[3] > 0
        and min(surf.get_at((x, y))[:3]) >= 245
    ]
    assert blancos, "el recorte se comio el nucleo de la explosion"


def test_the_explosion_is_bigger_than_the_art():
    """Mas grande: el arte es 32x32 y la explosion se dibuja x3."""
    from src.anim.clip import load_player_for_kind
    from src.systems.mine_explosion import explosion_surface

    player = load_player_for_kind("mine_asteroid")
    assert player is not None
    raw = player.surface("death", 0)
    assert raw is not None
    surf = explosion_surface()
    assert surf is not None
    assert surf.get_width() == raw.get_width() * MINE_EXPLOSION_SCALE
    assert surf.get_height() == raw.get_height() * MINE_EXPLOSION_SCALE
    # Y MAS GRANDE que el cuerpo de la mina (64x64): una explosion
    # tiene que ser mas grande que lo que exploto.
    assert surf.get_width() > 64
    assert surf.get_height() > 64


def test_the_art_on_disk_is_untouched():
    """El PNG del repo conserva su fondo: el recorte es del runtime.

    El gate del pipeline (P2-G5) promete que ni un byte del arte cambia
    despues de BLOQUE 75, asi que el fondo se quita en memoria. Este
    test es el que lo deja escrito.
    """
    from src.anim.clip import load_player_for_kind

    player = load_player_for_kind("mine_asteroid")
    assert player is not None
    raw = player.surface("death", 0)
    assert raw is not None
    assert raw.get_at((0, 0))[3] == 255, "el PNG del repo deberia seguir con su matte"


# ---------------------------------------------------------------------------
# B. La mina que explota no dibuja cuerpo
# ---------------------------------------------------------------------------
def test_a_dying_mine_draws_no_body():
    """La explosion es una particula (capa `particles`, z=19): la mina no
    dibuja su arte underneath."""
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    e.apply_damage(1)
    target = pygame.Surface((320, 480))
    rt._draw_enemy_scaled(target, e, 0, 0)
    assert _non_black_pixels(target) == 0


def test_a_dying_mine_has_no_pipeline_clip():
    """No hay clip para el pipeline: la mina no tiene cuerpo."""
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    e.apply_damage(1)
    assert rt._enemy_pipeline_clip(e) is None


def test_a_live_mine_still_draws_its_body():
    """La contraposicion: una mina VIVA se dibuja como siempre."""
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    target = pygame.Surface((320, 480))
    rt._draw_enemy_scaled(target, e, 0, 0)
    assert _non_black_pixels(target) > 0


# ---------------------------------------------------------------------------
# C. La explosion es una particula
# ---------------------------------------------------------------------------
def test_the_mine_emits_one_explosion_particle():
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    e.apply_damage(1)
    rt._on_enemy_killed(e)
    parts = _explosions(rt)
    assert len(parts) == 1
    p = parts[0]
    assert (p.x, p.y) == (e.x, e.y)
    assert p.max_life == MINE_DEATH_DURATION_S
    assert p.radius == MINE_EXPLOSION_RADIUS_PX


def test_the_explosion_is_emitted_only_once():
    """La idempotencia del bookkeeping: el tick siguiente no vuelve a
    emitir la explosion."""
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    e.apply_damage(1)
    rt._on_enemy_killed(e)
    rt._update_enemies(TICK)
    assert len(_explosions(rt)) == 1


def test_the_explosion_fades():
    """Se desvanece como cualquier particula: el alpha baja con la vida."""
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    e.apply_damage(1)
    rt._on_enemy_killed(e)
    p = _explosions(rt)[0]
    assert p._alpha == 255
    rt._particles.update(MINE_DEATH_DURATION_S * 0.5)
    assert p._alpha < 255


def test_the_explosion_grows():
    """Y crece mientras se apaga: el radio sube."""
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    e.apply_damage(1)
    rt._on_enemy_killed(e)
    p = _explosions(rt)[0]
    radius0 = p.radius
    rt._particles.update(MINE_DEATH_DURATION_S * 0.5)
    assert p.radius > radius0


def test_the_explosion_ends_with_its_life():
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    e.apply_damage(1)
    rt._on_enemy_killed(e)
    rt._particles.update(MINE_DEATH_DURATION_S + 0.01)
    assert _explosions(rt) == []


def test_a_live_mine_does_not_explode():
    """La contraposicion: una mina VIVA no emite ninguna explosion."""
    rt = _make_runtime()
    _spawn_open_mine(rt)
    assert _explosions(rt) == []


def test_the_explosion_is_drawn_on_the_screen():
    """La explosion se VE: la capa de particulas pinta el arte en la
    posicion de la mina."""
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    e.apply_damage(1)
    rt._on_enemy_killed(e)
    target = pygame.Surface((320, 480))
    rt._particles.draw(target)
    assert target.get_at((int(e.x), int(e.y)))[3] > 0


def test_the_engine_does_not_tint_the_art_of_the_explosion():
    """El arte tiene sus propios colores: el motor no lo repinta.

    Una particula con color propio se TINTE (multiplica el color por el
    de la particula). La explosion lleva su arte: si el motor la
    tintara, el fuego dejaria de ser naranja.
    """
    from src.systems.mine_explosion import explosion_surface

    surf = explosion_surface()
    assert surf is not None
    engine = ParticleEngine(pool_size=10)
    engine.set_kind_surface(P_EXPLOSION, surf)
    # Un pixel del arte que NO sea el blanco del fondo: el fuego. Se
    # BUSCA en el arte (no en una posicion fija): la escala del arte
    # no es un detalle del test.
    esperado = None
    for y in range(surf.get_height()):
        for x in range(surf.get_width()):
            color = surf.get_at((x, y))
            if color[3] > 0 and color[0] > 200 and 60 < color[1] < 170 and color[2] < 90:
                esperado = (x, y, color[:3])
                break
        if esperado is not None:
            break
    assert esperado is not None, "el arte de la explosion no tiene fuego"
    # El radio es el del arte (48 = 16 * escala): el motor dibuja el arte
    # 1:1, sin reducirlo.
    engine.emit(
        P_EXPLOSION, 100.0, 100.0, color=(255, 0, 0),
        radius=MINE_EXPLOSION_RADIUS_PX,
    )
    target = pygame.Surface((320, 480))
    engine.draw(target)
    # La particula se dibuja CENTRADA en (100, 100): el pixel (x, y) del
    # arte cae en (100 - radio + x, 100 - radio + y).
    offset = 100 - int(MINE_EXPLOSION_RADIUS_PX)
    x, y, color = esperado
    assert target.get_at((offset + x, offset + y))[:3] == color
