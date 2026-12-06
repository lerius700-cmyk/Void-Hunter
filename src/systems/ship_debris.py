"""BLOQUE 80: los pedazos de la nave destruida.

Cuando una nave es destruida no alcanza con el fuego: la nave se CORTA en
pedazos con SU PROPIO ARTE y cada pedazo sale disparado, girando, y se
desvanece.

* El corte se hace sobre la caja OPAQUE del sprite, en una grilla, y las
  celdas vacias se descartan: cada pedazo es un pedazo real de la nave, no
  un cuadradito generico.
* Cada pedazo arranca en SU celda (no en el centro de la nave) y sale
  hacia afuera, girando.
* Las rotaciones se hornean UNA vez por (kind, clip, frame) y se cachean
  con tope: en regimen no se aloja ninguna superficie por frame.
* El `set_alpha` del fade se aplica sobre una COPIA: los pasos horneados
  son compartidos y mutarlos los fundiria a todos a la vez.

Se dibuja en la capa `particles` (z=19), por encima de la particula de
explosion (BLOQUE 80.1: el clip `death` ya no se dibuja): los pedazos
vuelan sobre el fuego.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

import pygame

from src.core.settings import (
    SHIP_DEBRIS_ANGLE_STEPS,
    SHIP_DEBRIS_DAMPING,
    SHIP_DEBRIS_FADE_FROM,
    SHIP_DEBRIS_GRAVITY,
    SHIP_DEBRIS_GRID,
    SHIP_DEBRIS_JITTER_PX,
    SHIP_DEBRIS_LIFE_S,
    SHIP_DEBRIS_MAX_ALIVE,
    SHIP_DEBRIS_SEED,
    SHIP_DEBRIS_SPEED_MAX,
    SHIP_DEBRIS_SPEED_MIN,
    SHIP_DEBRIS_SPIN_MAX,
    SHIP_DEBRIS_SPIN_MIN,
)

# The angle between two baked rotation steps.
_STEP_DEG = 360.0 / SHIP_DEBRIS_ANGLE_STEPS

# The baked sets are keyed by (kind, clip, frame). The cache is capped so a
# long run cannot grow it without bound; the oldest key is evicted.
_CACHE_CAP = 24
_CACHE: dict[tuple[str, str, int], tuple["BakedFragment", ...]] = {}


@dataclass(frozen=True)
class BakedFragment:
    """One piece of the ship: its rotation steps and where it sat on it."""

    steps: tuple[pygame.Surface, ...]
    dx: float   # offset from the sprite centre, in sprite pixels
    dy: float


@dataclass
class DebrisPiece:
    """One piece in flight."""

    active: bool = False
    baked: BakedFragment | None = None
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    angle: float = 0.0
    angular_vel: float = 0.0
    life: float = 0.0
    max_life: float = 0.0


def _is_empty(surface: pygame.Surface) -> bool:
    rect = surface.get_bounding_rect()
    return rect.width <= 0 or rect.height <= 0


def cut_fragments(
    surface: pygame.Surface, cols: int, rows: int,
) -> list[tuple[pygame.Surface, float, float]]:
    """Cut the OPAQUE bounding box of `surface` into a `cols` x `rows` grid.

    Returns `(piece, dx, dy)` per non-empty cell, where `(dx, dy)` is the
    offset of the cell's centre from the centre of `surface`. A cell that
    holds no opaque pixel is dropped: an empty piece is not a piece of ship.
    """
    rect = surface.get_bounding_rect()
    if rect.width <= 0 or rect.height <= 0:
        return []
    cell_w = rect.width / cols
    cell_h = rect.height / rows
    cx = surface.get_width() / 2.0
    cy = surface.get_height() / 2.0
    pieces: list[tuple[pygame.Surface, float, float]] = []
    for row in range(rows):
        for col in range(cols):
            x0 = rect.x + int(round(col * cell_w))
            x1 = rect.x + int(round((col + 1) * cell_w))
            y0 = rect.y + int(round(row * cell_h))
            y1 = rect.y + int(round((row + 1) * cell_h))
            if x1 <= x0 or y1 <= y0:
                continue
            cell = surface.subsurface((x0, y0, x1 - x0, y1 - y0)).copy()
            if _is_empty(cell):
                continue
            pieces.append((cell, (x0 + x1) / 2.0 - cx, (y0 + y1) / 2.0 - cy))
    return pieces


def baked_fragments(kind: str, clip: str, frame: int) -> tuple[BakedFragment, ...]:
    """The cut pieces of one sprite, with their rotations baked. Cached."""
    key = (kind, clip, frame)
    hit = _CACHE.get(key)
    if hit is not None:
        return hit
    from src.anim.clip import load_player_for_kind

    player = load_player_for_kind(kind)
    if player is None:
        return ()
    raw = player.surface(clip, frame)
    if raw is None:
        return ()
    cols, rows = SHIP_DEBRIS_GRID
    baked = tuple(
        BakedFragment(
            steps=tuple(
                pygame.transform.rotate(cell, index * _STEP_DEG)
                for index in range(SHIP_DEBRIS_ANGLE_STEPS)
            ),
            dx=dx,
            dy=dy,
        )
        for cell, dx, dy in cut_fragments(raw, cols, rows)
    )
    _CACHE[key] = baked
    if len(_CACHE) > _CACHE_CAP:
        _CACHE.pop(next(iter(_CACHE)))
    return baked


def clear_baked_cache() -> None:
    """Drop the baked pieces (tests, and a scene that reloads its art)."""
    _CACHE.clear()


class ShipDebris:
    """The pieces of every ship destroyed in the scene.

    A fixed list of pieces: an explosion emits at most one piece per cell of
    the grid, and a piece that cannot be acquired is simply not emitted --
    the pool never grows at runtime.
    """

    def __init__(self, capacity: int = SHIP_DEBRIS_MAX_ALIVE,
                 seed: int = SHIP_DEBRIS_SEED) -> None:
        self._pieces: list[DebrisPiece] = [DebrisPiece() for _ in range(capacity)]
        # BLOQUE 80.2: the pieces draw from their OWN stream, so a death
        # cannot shift the global `random` for the rest of the frame.
        self._rng = random.Random(seed)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    @property
    def pieces(self) -> list[DebrisPiece]:
        return self._pieces

    @property
    def active_count(self) -> int:
        return sum(1 for piece in self._pieces if piece.active)

    def clear(self) -> None:
        for piece in self._pieces:
            piece.active = False
            piece.baked = None

    def emit(self, kind: str, clip: str, frame: int, x: float, y: float) -> int:
        """Cut the ship and fling its pieces. Returns how many flew out.

        The pieces start at their own cell on the ship and leave along the
        direction that cell lies from the centre, so the ship visibly
        breaks apart instead of a blob leaving from one point.
        """
        baked = baked_fragments(kind, clip, frame)
        if not baked:
            return 0
        emitted = 0
        for fragment in baked:
            piece = self._acquire()
            if piece is None:
                break
            distance = math.hypot(fragment.dx, fragment.dy)
            if distance > 0.0:
                dir_x = fragment.dx / distance
                dir_y = fragment.dy / distance
            else:
                # A cell that sits exactly on the centre: any direction.
                angle = self._rng.uniform(0.0, 2.0 * math.pi)
                dir_x = math.cos(angle)
                dir_y = math.sin(angle)
            speed = self._rng.uniform(SHIP_DEBRIS_SPEED_MIN, SHIP_DEBRIS_SPEED_MAX)
            piece.baked = fragment
            piece.x = x + fragment.dx
            piece.y = y + fragment.dy
            piece.vx = dir_x * speed + self._rng.uniform(
                -SHIP_DEBRIS_JITTER_PX, SHIP_DEBRIS_JITTER_PX)
            piece.vy = dir_y * speed + self._rng.uniform(
                -SHIP_DEBRIS_JITTER_PX, SHIP_DEBRIS_JITTER_PX)
            piece.angle = self._rng.uniform(0.0, 360.0)
            piece.angular_vel = self._rng.choice((-1.0, 1.0)) * self._rng.uniform(
                SHIP_DEBRIS_SPIN_MIN, SHIP_DEBRIS_SPIN_MAX)
            piece.max_life = SHIP_DEBRIS_LIFE_S * self._rng.uniform(0.85, 1.0)
            piece.life = piece.max_life
            piece.active = True
            emitted += 1
        return emitted

    def update(self, dt: float) -> None:
        """Advance the pieces. A piece dies when its life runs out."""
        if dt <= 0.0:
            return
        decay = SHIP_DEBRIS_DAMPING ** (dt * 60.0)
        for piece in self._pieces:
            if not piece.active:
                continue
            piece.life -= dt
            if piece.life <= 0.0:
                piece.active = False
                piece.baked = None
                continue
            piece.vx *= decay
            piece.vy *= decay
            piece.vy += SHIP_DEBRIS_GRAVITY * dt
            piece.x += piece.vx * dt
            piece.y += piece.vy * dt
            piece.angle = (piece.angle + piece.angular_vel * dt) % 360.0

    def draw(self, target: pygame.Surface, offset: tuple[int, int] = (0, 0)) -> int:
        """Blit every live piece. Returns the number of blits."""
        ox, oy = offset
        batch: list[tuple[pygame.Surface, tuple[int, int]]] = []
        for piece in self._pieces:
            if not piece.active or piece.baked is None:
                continue
            steps = piece.baked.steps
            surface = steps[int(piece.angle / _STEP_DEG) % len(steps)]
            alpha = _alpha_for(piece)
            if alpha < 255:
                # The baked step is SHARED: fading it in place would fade
                # every piece that uses the same step.
                surface = surface.copy()
                surface.set_alpha(alpha)
            batch.append((
                surface,
                (int(piece.x - surface.get_width() * 0.5) + ox,
                 int(piece.y - surface.get_height() * 0.5) + oy),
            ))
        if batch:
            target.blits(batch)
        return len(batch)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------
    def _acquire(self) -> DebrisPiece | None:
        for piece in self._pieces:
            if not piece.active:
                return piece
        return None


def _alpha_for(piece: DebrisPiece) -> int:
    """Opaque for most of the life, then a fade over its last stretch.

    The pieces have to be SEEN: a fade from the first frame would make the
    ship look like it dissolves instead of breaking apart.
    """
    if piece.max_life <= 0.0:
        return 255
    ratio = piece.life / piece.max_life
    if ratio >= SHIP_DEBRIS_FADE_FROM:
        return 255
    return max(0, min(255, int(255.0 * (ratio / SHIP_DEBRIS_FADE_FROM))))
