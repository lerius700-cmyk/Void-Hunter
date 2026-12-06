"""BLOQUE 80: los pedazos de la nave destruida salen disparados.

La explosion de una nave no es solo fuego: la nave se CORTA con su propio
arte y cada pedazo sale disparado, girando, y se desvanece.

Este archivo fija el contrato:

  * el corte se hace sobre la caja OPAQUE del sprite y las celdas vacias se
    descartan (un pedazo vacio no es un pedazo de nave);
  * cada pedazo arranca en SU celda, no en el centro de la nave;
  * los pedazos salen hacia afuera, giran, y se mantienen opacos durante la
    mayor parte de su vida (un fade desde el primer frame haria ver que la
    nave se disuelve en vez de romperse);
  * el fade se aplica sobre una COPIA: los pasos de rotacion horneados son
    compartidos y mutarlos los fundiria a todos a la vez;
  * la mina y los kinds sin set de sprites no emiten pedazos.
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
    SHIP_DEBRIS_ANGLE_STEPS,
    SHIP_DEBRIS_FADE_FROM,
    SHIP_DEBRIS_LIFE_S,
)
from src.anim.sets import ENEMY_SETS  # noqa: E402
from src.entities.enemies import EnemyKind  # noqa: E402
from src.systems.ship_debris import (  # noqa: E402
    ShipDebris,
    _alpha_for,
    baked_fragments,
    clear_baked_cache,
    cut_fragments,
)
from src.systems import ship_debris  # noqa: E402

TICK = 1.0 / 120.0
# Los kinds con clip `death`: la lista canonica menos la mina. Se IMPORTA.
SHIP_KINDS = tuple(name for name in ENEMY_SETS if name != "mine_asteroid")


def _noop_transition(state: GameState) -> None:
    pass


def _make_runtime():
    from src.ui.gameplay_runtime import GameplayRuntime

    rt = GameplayRuntime(transition_to=_noop_transition, is_boss=False, act=1)
    rt.on_enter()
    return rt


def _spawn(rt, kind: EnemyKind = EnemyKind.SCOUT,
           x: float = 100.0, y: float = 200.0):
    e = rt._enemies.spawn(kind, x, y)
    assert e is not None
    e.hp = 1
    return e


def _count_opaque(surface: pygame.Surface) -> int:
    """How many pixels of `surface` are not fully transparent."""
    width, height = surface.get_size()
    raw = pygame.image.tobytes(surface, "RGBA")
    return sum(1 for i in range(3, len(raw), 4) if raw[i] != 0)


# ---------------------------------------------------------------------------
# El corte
# ---------------------------------------------------------------------------
def test_the_cut_drops_the_empty_cells():
    """Una L: la celda de abajo a la derecha no tiene ni un pixel opaco."""
    surface = pygame.Surface((8, 8), pygame.SRCALPHA)
    for i in range(8):
        surface.set_at((i, 0), (255, 255, 255, 255))   # fila de arriba
        surface.set_at((0, i), (255, 255, 255, 255))   # columna de la izquierda
    pieces = cut_fragments(surface, 2, 2)
    assert len(pieces) == 3
    offsets = sorted((round(dx, 3), round(dy, 3)) for _, dx, dy in pieces)
    # La celda de abajo a la derecha (dx>0, dy>0) NO esta.
    assert (2.0, 2.0) not in offsets


def test_the_cut_keeps_every_opaque_pixel_of_the_ship():
    """Ningun pixel de la nave se pierde al cortar."""
    from src.anim.clip import load_player_for_kind

    raw = load_player_for_kind("scout").surface("death", 0)
    assert raw is not None
    cols, rows = (3, 2)
    pieces = cut_fragments(raw, cols, rows)
    assert pieces
    assert sum(_count_opaque(piece) for piece, _, _ in pieces) == _count_opaque(raw)


def test_every_ship_set_yields_at_least_four_pieces():
    clear_baked_cache()
    for kind in SHIP_KINDS:
        baked = baked_fragments(kind, "death", 0)
        assert len(baked) >= 4, (kind, len(baked))


def test_the_pieces_carry_their_rotation_steps():
    baked = baked_fragments("scout", "death", 0)
    assert baked
    for fragment in baked:
        assert len(fragment.steps) == SHIP_DEBRIS_ANGLE_STEPS


def test_the_baked_pieces_are_cached():
    clear_baked_cache()
    first = baked_fragments("scout", "death", 0)
    second = baked_fragments("scout", "death", 0)
    assert first is second


def test_the_baked_cache_is_capped():
    """El cache de pasos horneados tiene TOPE: una sesion larga no puede
    alojar superficies sin limite. Sin el tope, cada (kind, clip, frame)
    distinto dejaria sus 16 pasos vivos para siempre."""
    clear_baked_cache()
    keys = [(kind, "death", frame) for kind in SHIP_KINDS for frame in range(10)]
    assert len(keys) > ship_debris._CACHE_CAP
    for kind, clip, frame in keys:
        baked_fragments(kind, clip, frame)
    assert len(ship_debris._CACHE) <= ship_debris._CACHE_CAP


def test_a_kind_without_a_set_has_no_pieces():
    assert baked_fragments("carrier", "death", 0) == ()


# ---------------------------------------------------------------------------
# El vuelo
# ---------------------------------------------------------------------------
def test_the_pieces_start_at_their_own_cells():
    debris = ShipDebris()
    emitted = debris.emit("scout", "death", 0, 100.0, 200.0)
    assert emitted >= 4
    live = [p for p in debris.pieces if p.active]
    assert len(live) == emitted
    for piece in live:
        assert piece.baked is not None
        assert piece.x == 100.0 + piece.baked.dx
        assert piece.y == 200.0 + piece.baked.dy
    starts = {(round(p.x, 3), round(p.y, 3)) for p in live}
    assert len(starts) >= 3, "todos los pedazos salieron del mismo punto"


def test_the_pieces_fly_outward():
    debris = ShipDebris()
    debris.emit("scout", "death", 0, 100.0, 200.0)
    live = [p for p in debris.pieces if p.active]
    before = [((p.x - 100.0) ** 2 + (p.y - 200.0) ** 2) ** 0.5 for p in live]
    for _ in range(20):
        debris.update(TICK)
    after = [((p.x - 100.0) ** 2 + (p.y - 200.0) ** 2) ** 0.5 for p in live]
    assert all(a > b for a, b in zip(after, before))


def test_the_pieces_spin():
    debris = ShipDebris()
    debris.emit("scout", "death", 0, 100.0, 200.0)
    live = [p for p in debris.pieces if p.active]
    before = [p.angle for p in live]
    for _ in range(10):
        debris.update(TICK)
    after = [p.angle for p in live]
    assert any(a != b for a, b in zip(after, before))


def test_the_pieces_die_when_their_life_runs_out():
    debris = ShipDebris()
    debris.emit("scout", "death", 0, 100.0, 200.0)
    assert debris.active_count > 0
    for _ in range(int((SHIP_DEBRIS_LIFE_S + 0.2) / TICK)):
        debris.update(TICK)
    assert debris.active_count == 0


def test_the_pool_is_capped():
    debris = ShipDebris(capacity=2)
    emitted = debris.emit("scout", "death", 0, 100.0, 200.0)
    assert emitted == 2
    assert debris.active_count == 2


def test_a_piece_is_opaque_for_most_of_its_life():
    """El fade arranca en el ultimo tramo: si empezara en el frame 0, la nave
    pareceria disolverse en vez de romperse."""
    debris = ShipDebris()
    debris.emit("scout", "death", 0, 100.0, 200.0)
    piece = next(p for p in debris.pieces if p.active)
    assert _alpha_for(piece) == 255
    # A mitad de vida TODAVIA no se fundo. Aca es donde un fade desde el
    # primer frame se pone rojo: 255 * 0.7 = 178 != 255.
    piece.life = piece.max_life * ((SHIP_DEBRIS_FADE_FROM + 1.0) / 2.0)
    assert _alpha_for(piece) == 255
    piece.life = piece.max_life * SHIP_DEBRIS_FADE_FROM * 0.5
    assert 0 < _alpha_for(piece) < 255
    piece.life = 0.0
    assert _alpha_for(piece) == 0


def test_the_fade_does_not_touch_the_shared_baked_step():
    """Los pasos horneados son compartidos: `set_alpha` muta la superficie,
    asi que el fade va sobre una COPIA. Si el draw mutara el paso, todos los
    pedazos que usan ese paso se fundirian a la vez."""
    debris = ShipDebris()
    debris.emit("scout", "death", 0, 100.0, 200.0)
    live = [p for p in debris.pieces if p.active]
    shared = live[0].baked
    assert shared is not None
    # Dos pedazos con el MISMO paso de rotacion y alphas distintas.
    step_index = int(live[0].angle / (360.0 / SHIP_DEBRIS_ANGLE_STEPS))
    step_index %= len(shared.steps)
    for piece in live:
        piece.baked = shared
        piece.angle = step_index * (360.0 / SHIP_DEBRIS_ANGLE_STEPS)
    live[0].life = live[0].max_life * 0.1     # casi fundido
    live[1].life = live[1].max_life           # opaco
    alphas_before = [step.get_alpha() for step in shared.steps]
    target = pygame.Surface((320, 480), pygame.SRCALPHA)
    debris.draw(target, (0, 0))
    alphas_after = [step.get_alpha() for step in shared.steps]
    assert alphas_after == alphas_before


def test_a_faded_piece_and_an_opaque_one_draw_differently():
    """La contraposicion del fade: un pedazo fundido se dibuja distinto de uno
    opaco. Los dos van en pixeles distintos, o el opaco taparia al otro."""
    debris = ShipDebris()
    debris.emit("scout", "death", 0, 100.0, 200.0)
    live = [p for p in debris.pieces if p.active]
    shared = live[0].baked
    for piece in live:
        piece.baked = shared
        piece.angle = 0.0
    for piece in live[2:]:
        piece.active = False
    live[0].x, live[0].y = 100.0, 240.0
    live[1].x, live[1].y = 200.0, 240.0
    live[0].life = live[0].max_life * 0.1
    live[1].life = live[1].max_life

    first = pygame.Surface((320, 480), pygame.SRCALPHA)
    debris.draw(first, (0, 0))
    live[0].life = live[0].max_life
    second = pygame.Surface((320, 480), pygame.SRCALPHA)
    debris.draw(second, (0, 0))
    assert pygame.image.tobytes(first, "RGBA") != pygame.image.tobytes(second, "RGBA")


# ---------------------------------------------------------------------------
# El runtime
# ---------------------------------------------------------------------------
def test_a_destroyed_ship_emits_its_pieces():
    rt = _make_runtime()
    e = _spawn(rt)
    e.apply_damage(1)
    rt._on_enemy_killed(e)
    assert rt._ship_debris.active_count >= 4


def test_the_mine_emits_no_pieces():
    """La mina conserva su explosion aprobada (BLOQUE 78)."""
    rt = _make_runtime()
    e = rt._enemies.spawn(EnemyKind.MINE_ASTEROID, 100.0, 200.0)
    assert e is not None
    e.mine_state = "open3"
    e.hp = 1
    e.apply_damage(1)
    rt._on_enemy_killed(e)
    assert rt._ship_debris.active_count == 0


def test_a_kind_without_a_set_emits_no_pieces():
    rt = _make_runtime()
    e = _spawn(rt, EnemyKind.CARRIER)
    e.apply_damage(1)
    rt._on_enemy_killed(e)
    assert rt._ship_debris.active_count == 0


def test_the_pieces_are_drawn_in_the_particles_layer():
    """Los pedazos se dibujan en la capa `particles` (z=19).

    La comparacion es CON pedazos y SIN pedazos. Contra una pantalla en
    blanco el test pasaba igual, porque la rafaga de particulas del kill
    tambien dibuja en esta capa: asi el test no probaba nada.
    """
    rt = _make_runtime()
    e = _spawn(rt)
    e.apply_damage(1)
    rt._on_enemy_killed(e)
    assert rt._ship_debris.active_count >= 4

    with_pieces = pygame.Surface((320, 480))
    with_pieces.fill((0, 0, 0))
    rt._draw_particles(with_pieces, 0, 0)

    rt._ship_debris.clear()
    without_pieces = pygame.Surface((320, 480))
    without_pieces.fill((0, 0, 0))
    rt._draw_particles(without_pieces, 0, 0)

    assert pygame.image.tobytes(with_pieces, "RGB") != pygame.image.tobytes(
        without_pieces, "RGB")


def test_the_pieces_are_drawn_above_the_fireball():
    """La bola de fuego del clip `death` se dibuja en la capa `enemies`
    (z=3) y los pedazos en `particles` (z=19). Si el z de `particles` bajara
    por debajo de `enemies`, los pedazos quedarian TAPADOS por el fuego y la
    nave no se veria romperse."""
    from src.ui.gameplay_layers import _LAYERS

    z = {layer_id: layer_z for layer_id, _, layer_z, _ in _LAYERS}
    assert z["particles"] > z["enemies"]


def test_leaving_the_scene_clears_the_pieces():
    """`on_exit` limpia los pedazos: si no, los pedazos de la escena que se
    deja seguirian volando sobre la que entra."""
    rt = _make_runtime()
    e = _spawn(rt)
    e.apply_damage(1)
    rt._on_enemy_killed(e)
    assert rt._ship_debris.active_count > 0
    rt.on_exit()
    assert rt._ship_debris.active_count == 0


def test_entering_the_scene_clears_the_pieces():
    """`on_enter` tambien: el reset de la escena no puede dejar pedazos
    vivos de la anterior."""
    rt = _make_runtime()
    e = _spawn(rt)
    e.apply_damage(1)
    rt._on_enemy_killed(e)
    assert rt._ship_debris.active_count > 0
    rt.on_enter()
    assert rt._ship_debris.active_count == 0
