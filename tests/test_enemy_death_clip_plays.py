"""BLOQUE 79: la nave destruida reproduce su clip `death` de 10 frames.

El arte ya esta: `Assets/sprites/enemies/<nave>/death/` declara 10 frames a
12.5 FPS. Lo que faltaba es que el runtime lo REPRODUJERA: `_on_enemy_killed`
liberaba la nave en el mismo frame del kill, asi que el clip nunca llegaba a
dibujarse.

BLOQUE 80.1: el clip ya NO se dibuja. Sus frames 1-9 son la SILUETA de la
nave rellena de fuego, y el usuario pidio una explosion normal: ahora la
explosion es una PARTICULA (`P_EXPLOSION`) y la nave muriendo no dibuja su
cuerpo. El clip sigue siendo el RELOJ de la muerte, que es lo que este
archivo fija.

Este archivo fija el contrato:

  * el reloj de la muerte es el PROPIO clip (no hay un segundo reloj): cuando
    `animation_state == "death"` llega al frame 10, la nave pasa a DEAD y el
    cull que ya existe en `_update_enemies` la libera;
  * una nave muriendo SOLO anima: no deriva, no dispara, no cuenta como
    escapada, no acepta golpes;
  * solo se difiere la liberacion de los kinds que TIENEN clip `death`
    (las 7 naves). CARRIER y SUB_BOSS siguen igual que antes.

La mina (BLOQUE 78) NO entra en este cambio: su clip `death` declara 10
frames pero son byte-identicos (1 sola imagen), asi que su explosion sigue
siendo una particula con su propio reloj de 0,3 s.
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
import pytest  # noqa: E402

pygame.init()
pygame.display.set_mode((320, 480))

from src.core.scene_manager import GameState  # noqa: E402
from src.core.settings import MINE_DEATH_DURATION_S  # noqa: E402
from src.anim.sets import ENEMY_SETS  # noqa: E402
from src.entities.enemies import EnemyKind, EnemyState  # noqa: E402

TICK = 1.0 / 120.0

# Los kinds que tienen clip `death`: la lista canonica de sets menos la
# mina (que tiene su propio reloj de 0,3 s). Se IMPORTA en vez de
# copiarse: una copia es una segunda verdad que se queda stale en silencio.
SHIP_KINDS = tuple(name for name in ENEMY_SETS if name != "mine_asteroid")


class _SpySurface(pygame.Surface):
    """Un target que registra cada blit que recibe."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.blits: list[object] = []

    def blit(self, source, dest, *args, **kwargs):
        self.blits.append(source)
        return super().blit(source, dest, *args, **kwargs)


def _noop_transition(state: GameState) -> None:
    pass


def _make_runtime():
    from src.ui.gameplay_runtime import GameplayRuntime

    rt = GameplayRuntime(transition_to=_noop_transition, is_boss=False, act=1)
    rt.on_enter()
    return rt


def _spawn_ship(rt, kind: EnemyKind = EnemyKind.SCOUT,
                x: float = 100.0, y: float = 200.0):
    """Una nave con 1 de HP, lista para morir de un golpe."""
    e = rt._enemies.spawn(kind, x, y)
    assert e is not None
    e.hp = 1
    return e


def _make_squadron_ship(rt, y_after_override: float):
    """Una nave de escuadron.

    El runtime le reposiciona la `y` DESPUES del `update()`, asi que este es
    el unico camino por el que una nave puede salir por abajo sin que el
    cull del propio `update()` la marque DEAD antes: es el camino real del
    contador de escapadas.
    """
    e = _spawn_ship(rt)
    e.squadron_id = 0
    e.squadron_origin_x = 100.0
    e.squadron_time_offset = 0.0
    e.squadron_age = (y_after_override - 16.0) / 50.0
    return e


# ---------------------------------------------------------------------------
# El arte: el clip de 10 frames existe y el reloj del entity es el del manifest
# ---------------------------------------------------------------------------
def test_every_ship_set_declares_a_ten_frame_death_clip():
    from src.anim.clip import load_player_for_kind

    for kind in SHIP_KINDS:
        player = load_player_for_kind(kind)
        assert player is not None, kind
        assert "death" in player.set.clips, kind
        clip = player.set.clips["death"]
        assert clip.frames == 10, kind
        for i in range(clip.frames):
            assert player.surface("death", i) is not None, (kind, i)


def test_the_entity_cadence_is_the_manifest_cadence():
    """El entity avanza un frame cada ANIMATION_FRAME_DURATION; el manifest
    declara 12.5 FPS. Si los dos numeros se separan, el clip se corta."""
    from src.anim.clip import load_player_for_kind
    from src.entities.enemies.enemy import Enemy

    clip = load_player_for_kind("scout").set.clips["death"]
    assert clip.fps == pytest.approx(1.0 / Enemy.ANIMATION_FRAME_DURATION)


# ---------------------------------------------------------------------------
# El entity: el clip es el reloj de la muerte
# ---------------------------------------------------------------------------
def test_a_killed_ship_starts_its_death_clip():
    rt = _make_runtime()
    e = _spawn_ship(rt)
    assert e.apply_damage(1) is True
    assert e.state == EnemyState.DYING
    assert e.animation_state == "death"
    assert e.animation_frame == 0


def test_the_death_clip_shows_all_ten_frames_and_never_idle():
    """Los 10 frames se dibujan, y la nave NUNCA vuelve a `idle` (la nave
    intacta) mientras esta muriendo."""
    rt = _make_runtime()
    e = _spawn_ship(rt)
    e.apply_damage(1)
    seen: list[tuple[str, int]] = []
    for _ in range(400):
        if e.state != EnemyState.DYING:
            break
        seen.append((e.animation_state, e.animation_frame))
        e.update(TICK, 0.0, 0.0)
    assert {state for state, _ in seen} == {"death"}
    assert sorted({frame for _, frame in seen}) == list(range(10))
    assert e.state == EnemyState.DEAD


def test_a_dying_ship_does_not_drift():
    rt = _make_runtime()
    e = _spawn_ship(rt)
    x0, y0 = e.x, e.y
    e.apply_damage(1)
    for _ in range(10):
        e.update(TICK, 0.0, 0.0)
    assert (e.x, e.y) == (x0, y0)


def test_a_dying_ship_does_not_fire():
    """Con el cooldown en 0 una nave VIVA dispara; una que esta muriendo no."""
    rt = _make_runtime()
    e = _spawn_ship(rt)
    e.apply_damage(1)
    e.on_fire = False
    e.fire_cd = 0.0
    for _ in range(10):
        e.update(TICK, 0.0, 0.0)
    assert e.on_fire is False


def test_a_live_ship_does_fire():
    """La contraposicion del test de arriba: si este falla, el de arriba no
    estaba mirando nada."""
    rt = _make_runtime()
    e = _spawn_ship(rt)
    e.on_fire = False
    e.fire_cd = 0.0
    e.update(TICK, 0.0, 0.0)
    assert e.on_fire is True


def test_a_dying_ship_cannot_be_hit_again():
    rt = _make_runtime()
    e = _spawn_ship(rt)
    e.apply_damage(1)
    assert e.apply_damage(1) is False


# ---------------------------------------------------------------------------
# El runtime: el release se difiere hasta que el clip termina
# ---------------------------------------------------------------------------
def test_a_dying_ship_draws_no_body():
    """La nave muriendo NO dibuja su cuerpo: lo que se ve es la explosion.

    BLOQUE 80.1: el clip `death` es la SILUETA de la nave rellena de fuego, y
    el usuario pidio una explosion normal. El clip sigue siendo el RELOJ de la
    muerte, pero ya no llega a pantalla: `_draw_enemy_scaled` corta antes de
    llamar al compositor, asi que la capa `enemies` no pone ni un pixel por
    una nave que esta muriendo.
    """
    rt = _make_runtime()
    e = _spawn_ship(rt)
    e.apply_damage(1)
    assert e.state.name == "DYING"
    target = _SpySurface((320, 480))
    rt._draw_enemy_scaled(target, e, 0, 0)
    assert target.blits == [], (
        "una nave muriendo dibujo cuerpo: el clip `death` volvio a pantalla"
    )


def test_the_killed_ship_is_not_released_in_the_kill_frame():
    rt = _make_runtime()
    e = _spawn_ship(rt)
    e.apply_damage(1)
    rt._on_enemy_killed(e)
    assert e.active is True


def test_the_ship_is_released_when_its_clip_ends():
    rt = _make_runtime()
    e = _spawn_ship(rt)
    e.apply_damage(1)
    rt._on_enemy_killed(e)
    ticks = 0
    while e.active and ticks < 400:
        rt._update_enemies(TICK)
        ticks += 1
    assert e.active is False
    # 10 frames x 0.08 s = 0.8 s = 96 ticks a 120 FPS. No puede ser el frame
    # del kill ni un clip recortado.
    assert ticks >= 90


def test_a_kind_without_a_death_clip_is_released_in_the_kill_frame():
    """CARRIER no tiene set de sprites: su liberacion NO cambia."""
    rt = _make_runtime()
    e = _spawn_ship(rt, EnemyKind.CARRIER)
    e.apply_damage(1)
    rt._on_enemy_killed(e)
    assert e.active is False


def test_a_dying_squadron_ship_is_not_moved_and_not_counted_as_escaped():
    """El escuadron reposiciona la nave DESPUES del `update()`. Sin el guard,
    la formacion se lleva la explosion por debajo del borde y el cull la
    cuenta como una nave ESCAPADA."""
    rt = _make_runtime()
    e = _make_squadron_ship(rt, 541.0)
    e.apply_damage(1)
    rt._on_enemy_killed(e)
    y0 = e.y
    before = rt._enemies_escaped
    rt._update_enemies(TICK)
    assert e.y == y0
    assert rt._enemies_escaped == before
    assert e.active is True


def test_a_live_squadron_ship_that_leaves_the_screen_is_counted_as_escaped():
    """La contraposicion del guard de arriba: si este falla, el de arriba no
    estaba mirando nada."""
    rt = _make_runtime()
    _make_squadron_ship(rt, 541.0)
    before = rt._enemies_escaped
    rt._update_enemies(TICK)
    assert rt._enemies_escaped == before + 1


def test_the_score_is_counted_once_while_the_clip_plays():
    """Con el release diferido, el flag `on_death` podria volver a disparar
    el kill en el tick siguiente: doble puntaje, doble drop, doble oleada."""
    rt = _make_runtime()
    e = _spawn_ship(rt)
    e.apply_damage(1)
    rt._on_enemy_killed(e)
    score = rt._scoring.score
    kills = rt._wave_mgr.current.kills
    assert e.on_death is False

    for _ in range(10):
        rt._update_enemies(TICK)
    assert rt._scoring.score == score
    assert rt._wave_mgr.current.kills == kills


# ---------------------------------------------------------------------------
# La mina NO entra en este cambio
# ---------------------------------------------------------------------------
def test_the_mine_keeps_its_own_death_clock():
    rt = _make_runtime()
    e = rt._enemies.spawn(EnemyKind.MINE_ASTEROID, 100.0, 200.0)
    assert e is not None
    e.mine_state = "open3"
    e.hp = 1
    e.apply_damage(1)
    assert e.death_timer == MINE_DEATH_DURATION_S
    assert e.state == EnemyState.DYING
