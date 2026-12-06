"""BLOQUE 81: the warning screens show the enemy the player is about to fight.

Before this BLOQUE the red alarm drew a red rectangle with a white eye and
the yellow alarm a hand-made polygon: neither was the thing coming. Both
now draw the real art:

  * red   -> one frame of GOLIATH's own `phase1_idle` clip, at 2x
  * yellow -> `Assets/sprites/sub_boss_down.png`, the sub-boss's own ship
             art (the Wolfen, nose down), at 5x

The guarantees here are pixel-exact on purpose. "The warning shows the
real enemy" is not something a smoke test can see, so every test compares
the screen against the art it claims to be showing, and the mutations in
`tools/playtest_out/b81_contraposiciones.py` turn each of them red.
"""
from __future__ import annotations

import hashlib
import math

import pygame

W, H = 320, 480
SETTLED = 3.0          # both scenes have finished their slide-in by now
BOSS_Y = 180           # where the red portrait settles
SHIP_Y = 200           # where the yellow preview settles


class _StubAudio:
    """The scenes only call `play_sfx` from `on_enter`, which is not used."""

    def play_sfx(self, *_args, **_kwargs) -> None:  # pragma: no cover
        pass


def _red(t: float, boss_name: str = "GOLIATH"):
    from src.ui.scenes import BossIntroScene

    scene = BossIntroScene(lambda _st: None, boss_name=boss_name,
                           audio=_StubAudio())
    scene._t = t
    return scene


def _yellow(t: float):
    from src.ui.scenes import SubBossIntroScene

    scene = SubBossIntroScene(lambda _st: None, audio=_StubAudio())
    scene._t = t
    return scene


def _draw(scene) -> pygame.Surface:
    surf = pygame.Surface((W, H))
    scene.draw(surf)
    return surf


def _weave(t: float) -> int:
    from src.ui import scenes

    return int(round(math.sin(t * scenes.SUB_BOSS_INTRO_WEAVE_HZ * 2.0 * math.pi)
                     * scenes.SUB_BOSS_INTRO_WEAVE_PX))


def _expected_ship(t: float) -> tuple[pygame.Surface, int, int]:
    """The sub-boss ship art as the scene must draw it: (surface, cx, cy).

    The file name is spelled out HERE on purpose: reading it from the
    scene's constant would make the test agree with any orientation the
    scene happens to load.
    """
    from src.ui import scenes

    raw = scenes._load_sprite("sub_boss_down.png")
    assert raw is not None, "sub_boss_down.png did not load"
    art = scenes._silhouette(
        pygame.transform.scale(
            raw,
            (raw.get_width() * scenes.SUB_BOSS_INTRO_SCALE,
             raw.get_height() * scenes.SUB_BOSS_INTRO_SCALE),
        ),
        scenes.SUB_BOSS_INTRO_SILHOUETTE,
    )
    cx = W // 2 + _weave(t)
    expected = pygame.Surface((W, H), pygame.SRCALPHA)
    expected.fill((0, 0, 0, 0))
    expected.blit(art, (cx - art.get_width() // 2,
                        SHIP_Y - art.get_height() // 2))
    return expected, cx, SHIP_Y


def _opaque_mismatches(expected: pygame.Surface, screen: pygame.Surface,
                       box: tuple[int, int, int, int]) -> tuple[int, int]:
    """(opaque pixels checked, mismatches) inside `box` (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = box
    checked = 0
    bad = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            r, g, b, a = expected.get_at((x, y))
            if a != 255:
                continue
            checked += 1
            if tuple(screen.get_at((x, y))[:3]) != (r, g, b):
                bad += 1
    return checked, bad


# --------------------------------------------------------------------- yellow


SHIP_BOX = (80, 130, 250, 280)


def test_the_yellow_warning_draws_the_sub_boss_ship():
    """The yellow screen shows the sub-boss's own art, pixel for pixel."""
    expected, _cx, _cy = _expected_ship(SETTLED)
    screen = _draw(_yellow(SETTLED))
    checked, bad = _opaque_mismatches(expected, screen, SHIP_BOX)
    assert checked > 800, f"only {checked} ship pixels were compared"
    assert bad == 0, f"{bad} of {checked} ship pixels are not the ship's art"


def test_the_yellow_warning_no_longer_draws_the_placeholder_dart():
    """The BLOQUE 50 polygon was opaque (255, 200, 80): it must be gone."""
    screen = _draw(_yellow(SETTLED))
    dart = (255, 200, 80)
    hits = sum(1 for y in range(SHIP_BOX[1], SHIP_BOX[3])
               for x in range(SHIP_BOX[0], SHIP_BOX[2])
               if tuple(screen.get_at((x, y))[:3]) == dart)
    assert hits == 0, f"{hits} pixels of the old dart are still on screen"


def test_the_yellow_warning_sways():
    """The small animation: the ship moves, and it moves as the scene says."""
    from src.ui import scenes

    assert scenes.SUB_BOSS_INTRO_WEAVE_PX > 0
    # A quarter of the sway's period apart: the two clocks must land on
    # different offsets (3.0 and 3.25 both sit on a zero crossing).
    times = (3.0, 3.125)
    assert _weave(times[0]) != _weave(times[1]), "the two clocks do not differ"
    for t in times:
        expected, _cx, _cy = _expected_ship(t)
        screen = _draw(_yellow(t))
        checked, bad = _opaque_mismatches(expected, screen, SHIP_BOX)
        assert checked > 800
        assert bad == 0, f"at t={t} the ship is not where the sway puts it"


def test_the_yellow_ship_is_enlarged_not_native():
    """At its native 27x23 the ship would be a speck; the warning enlarges it."""
    from src.ui import scenes

    assert scenes.SUB_BOSS_INTRO_SCALE >= 2
    raw = scenes._load_sprite("sub_boss_down.png")
    assert raw is not None
    expected, _cx, _cy = _expected_ship(SETTLED)
    screen = _draw(_yellow(SETTLED))
    xs = [x for y in range(SHIP_BOX[1], SHIP_BOX[3])
          for x in range(SHIP_BOX[0], SHIP_BOX[2])
          if expected.get_at((x, y))[3] == 255
          and tuple(screen.get_at((x, y))[:3]) == tuple(expected.get_at((x, y))[:3])]
    assert xs, "no ship pixels found"
    width = max(xs) - min(xs) + 1
    assert width > raw.get_width() * 2, (
        f"the ship is {width}px wide: it was not enlarged")


def test_the_yellow_warning_falls_back_to_the_drawn_ship(monkeypatch):
    """Without the PNG the warning shows the ship the game draws by code."""
    from src.entities.enemies.enemy import ENEMY_CONFIGS, EnemyKind
    from src.ui import scenes
    from src.ui.sub_boss_art import draw_sub_boss_sprite

    monkeypatch.setattr(scenes, "_load_sprite", lambda _name: None)
    cfg = ENEMY_CONFIGS[EnemyKind.SUB_BOSS]
    scratch = pygame.Surface(
        (scenes.SUB_BOSS_INTRO_SCRATCH, scenes.SUB_BOSS_INTRO_SCRATCH),
        pygame.SRCALPHA)
    scratch.fill((0, 0, 0, 0))
    half = scenes.SUB_BOSS_INTRO_SCRATCH // 2
    draw_sub_boss_sprite(
        scratch, half, half,
        cfg.width * scenes.SUB_BOSS_INTRO_SCALE,
        cfg.height * scenes.SUB_BOSS_INTRO_SCALE,
        SETTLED,
    )
    art = scenes._silhouette(scratch, scenes.SUB_BOSS_INTRO_SILHOUETTE)
    expected = pygame.Surface((W, H), pygame.SRCALPHA)
    expected.fill((0, 0, 0, 0))
    cx = W // 2 + _weave(SETTLED)
    expected.blit(art, (cx - art.get_width() // 2,
                        SHIP_Y - art.get_height() // 2))
    screen = _draw(_yellow(SETTLED))
    checked, bad = _opaque_mismatches(expected, screen, SHIP_BOX)
    assert checked > 500, f"only {checked} ship pixels were compared"
    assert bad == 0, "the fallback did not draw the ship the game draws"


def test_the_yellow_figure_is_one_flat_very_dark_yellow():
    """Only the shape: one colour on the whole figure, and a very dark one."""
    expected, _cx, _cy = _expected_ship(SETTLED)
    screen = _draw(_yellow(SETTLED))
    colors = set()
    for y in range(SHIP_BOX[1], SHIP_BOX[3]):
        for x in range(SHIP_BOX[0], SHIP_BOX[2]):
            if expected.get_at((x, y))[3] == 255:
                colors.add(tuple(screen.get_at((x, y))[:3]))
    assert colors, "there is no figure on screen"
    assert len(colors) == 1, f"the figure is not flat: {sorted(colors)[:6]}"
    r, g, b = colors.pop()
    assert r >= g > b, f"{(r, g, b)} is not a yellow"
    assert max(r, g, b) <= 60, f"{(r, g, b)} is not VERY dark"


# ------------------------------------------------------------------------ red


def _goliath_art(t: float):
    """(enlarged frame, top-left x, y) as the red scene must draw it."""
    from src.ui import scenes

    player = scenes.get_clip_player()
    assert player is not None, "GOLIATH's art did not load"
    frame = player.frame_at("phase1_idle", t)
    raw = player.surface("phase1_idle", frame)
    assert raw is not None
    art = scenes._silhouette(
        pygame.transform.scale(
            raw,
            (raw.get_width() * scenes.BOSS_INTRO_ART_SCALE,
             raw.get_height() * scenes.BOSS_INTRO_ART_SCALE),
        ),
        scenes.BOSS_INTRO_SILHOUETTE,
    )
    t_slide = min(1.0, (t - 0.8) / 0.8)
    eased = 1.0 - (1.0 - t_slide) ** 3
    boss_y = int(-36 + (BOSS_Y + 36) * eased)
    return art, W // 2 - art.get_width() // 2, boss_y - art.get_height() // 2


def _art_mismatches(art: pygame.Surface, ox: int, oy: int,
                    screen: pygame.Surface) -> tuple[int, int]:
    """(opaque art pixels checked, pixels that are not that art)."""
    checked = 0
    bad = 0
    for y in range(art.get_height()):
        for x in range(art.get_width()):
            r, g, b, a = art.get_at((x, y))
            if a != 255:
                continue
            checked += 1
            if tuple(screen.get_at((ox + x, oy + y))[:3]) != (r, g, b):
                bad += 1
    return checked, bad


def test_the_red_warning_draws_goliath():
    """The red screen shows GOLIATH's own art, pixel for pixel."""
    art, ox, oy = _goliath_art(SETTLED)
    checked, bad = _art_mismatches(art, ox, oy, _draw(_red(SETTLED)))
    assert checked > 2000, f"only {checked} art pixels were compared"
    assert bad == 0, f"{bad} of {checked} pixels are not GOLIATH's art"


def test_the_red_warning_plays_the_idle_clip():
    """The small animation: the portrait is the boss's own idle clip, running.

    Pixel-exact at BOTH clocks on purpose: a plain "the two frames differ"
    check is satisfied by the pulsing background alone, so it would stay
    green with the clip frozen on one frame.
    """
    from src.ui import scenes

    player = scenes.get_clip_player()
    assert player is not None
    assert player.frame_at("phase1_idle", 3.0) != player.frame_at("phase1_idle", 3.1)
    for t in (3.0, 3.1):
        art, ox, oy = _goliath_art(t)
        checked, bad = _art_mismatches(art, ox, oy, _draw(_red(t)))
        assert checked > 2000
        assert bad == 0, (
            f"at t={t} the portrait is not the clip's frame "
            f"{player.frame_at('phase1_idle', t)}")


def test_the_red_figure_is_one_flat_very_dark_red():
    """Only the shape: one colour on the whole figure, and a very dark one."""
    art, ox, oy = _goliath_art(SETTLED)
    screen = _draw(_red(SETTLED))
    colors = set()
    for y in range(art.get_height()):
        for x in range(art.get_width()):
            if art.get_at((x, y))[3] != 255:
                continue
            sx, sy = ox + x, oy + y
            if 0 <= sx < W and 0 <= sy < H:
                colors.add(tuple(screen.get_at((sx, sy))[:3]))
    assert colors, "there is no figure on screen"
    assert len(colors) == 1, f"the figure is not flat: {sorted(colors)[:6]}"
    r, g, b = colors.pop()
    assert g == 0 and b == 0, f"{(r, g, b)} is not a pure red"
    assert r <= 60, f"{(r, g, b)} is not VERY dark"


def test_the_title_stays_on_top_of_the_sliding_boss():
    """While the boss slides in, the WARNING text is drawn over it."""
    t = 1.0
    art, ox, oy = _goliath_art(t)
    screen = _draw(_red(t))
    text_colors = {(255, 60, 60), (200, 30, 30)}
    art_hits = 0
    on_top = 0
    for y in range(art.get_height()):
        for x in range(art.get_width()):
            if art.get_at((x, y))[3] != 255:
                continue
            sx, sy = ox + x, oy + y
            if not (0 <= sx < W and 0 <= sy < H):
                continue
            pixel = tuple(screen.get_at((sx, sy))[:3])
            if pixel in text_colors:
                art_hits += 1
                if art.get_at((x, y))[:3] != pixel:
                    on_top += 1
    assert art_hits > 0, "the boss does not reach the title band at t=1.0"
    assert on_top > 0, "the title is drawn UNDER the boss"


def test_a_boss_without_art_keeps_the_placeholder():
    """Only GOLIATH ships sprites: HYDRA must not be shown as GOLIATH."""
    screen = _draw(_red(SETTLED, boss_name="HYDRA"))
    assert tuple(screen.get_at((W // 2, BOSS_Y))[:3]) == (255, 255, 255), (
        "the placeholder's white eye is gone")


def test_the_red_warning_still_draws_when_the_art_cannot_load(monkeypatch):
    """A build without the assets must still show a warning, not a crash."""
    from src.ui import scenes

    monkeypatch.setattr(scenes, "get_clip_player", lambda: None)
    screen = _draw(_red(SETTLED))
    assert tuple(screen.get_at((W // 2, BOSS_Y))[:3]) == (255, 255, 255)


# ------------------------------------------------------- the shared Wolfen


def test_the_runtime_draws_the_shared_wolfen():
    """`GameplayRuntime` must keep drawing the module's Wolfen, unchanged.

    The warning screen shows the PNG now, so this no longer ties the two
    together; it still guards the in-game call site against drifting away
    from `src.ui.sub_boss_art`.
    """
    from src.ui.gameplay_runtime import GameplayRuntime
    from src.ui.sub_boss_art import draw_sub_boss_sprite

    class _Shim:
        _t = 1.25

    shim = _Shim()
    a = pygame.Surface((64, 64), pygame.SRCALPHA)
    a.fill((0, 0, 0, 0))
    b = pygame.Surface((64, 64), pygame.SRCALPHA)
    b.fill((0, 0, 0, 0))
    GameplayRuntime._draw_sub_boss_sprite(shim, a, 32, 32, 24, 14)
    draw_sub_boss_sprite(b, 32, 32, 24, 14, 1.25)
    assert pygame.image.tostring(a, "RGBA") == pygame.image.tostring(b, "RGBA")


# The in-game Wolfen, hashed from the render captured BEFORE the drawing
# moved out of `GameplayRuntime` (tools/playtest_out/b81_wolfen_ref.py). A
# hash instead of a PNG on purpose: a new PNG in the repo would trip the
# art gate, and this still fails if the ship the player fights changes by a
# single pixel.
_WOLFEN_24X14 = {
    0.0: '857694a76d3b3f9e739764e782a22cc94f0515030c50ed9ccfe78a02a05bbbd5',
    0.25: '07ec6ed664de714b8be82de823066bc0edbf74d9ae059669cd30d7f24ec511bb',
    0.5: '29ac0e8efd1a6b06daf3d73e3053870feeb654f0c41742b235458cd547f2291f',
    1.0: '34c248865f4de6664945132bd113bb4e245cd574b42df01a54fcc31d2290a1d0',
    2.0: '1540ca3135bacb30e21fa30360214d6435f373c2043b3d15d3f084aa36637224',
    3.0: 'aff37c9e9ef24e35424a1877b5c991f8383a6137d5b6d588cee76a191de28162',
    4.25: '1e9b5239d75f87a6d2fe247496b8e60e245ab486b1ae56f550f2f8108c1736e7',
}


def test_the_wolfen_the_player_fights_did_not_change():
    """BLOQUE 81 moved the drawing; the in-game ship must be the same one."""
    from src.ui.sub_boss_art import draw_sub_boss_sprite

    for t, digest in _WOLFEN_24X14.items():
        surf = pygame.Surface((32, 32), pygame.SRCALPHA)
        surf.fill((0, 0, 0, 0))
        draw_sub_boss_sprite(surf, 16, 16, 24, 14, t)
        got = hashlib.sha256(pygame.image.tostring(surf, "RGBA")).hexdigest()
        assert got == digest, f"the Wolfen changed at t={t}"
