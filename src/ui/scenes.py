"""Concrete scenes for the 9 game states (BLOQUE 14).

All fonts are sized for the 240x360 internal surface (the screen is
scaled 4x to 960x1440 by Game._present). 240px width is the hard cap.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Callable, Optional
import math
import random
import sys
from pathlib import Path, PurePath

import pygame

from src.anim.anchors import AnchorSet, FrameAnchor, load_anchors
from src.anim.clip import ClipPlayer
from src.anim.manifest import AnimSet, clear_loaded_cache, load_set
from src.anim.parts import canonical_shield_ellipse
from src.core.scene_manager import GameState, Scene
from src.core.settings import INTERNAL_H, INTERNAL_W
from src.utils.palette import PALETTE


# BLOQUE 58.59: VideoPlayer drives the title screen video (V1-G) and the
# cinematic ship zoom (V2-G). Imported here to avoid a hard dependency on
# the parallax/VideoPlayer modules at module import time.
try:
    from src.ui.video_player import VideoPlayer
except ImportError:
    VideoPlayer = None  # type: ignore


# Type alias for scene constructor
TransitionFn = Callable[[GameState], None]

if TYPE_CHECKING:
    from src.audio.synth import AudioEngine
    from src.entities.enemies.boss import BossId
    from src.systems.parallax import ParallaxBackground


# BLOQUE 58.45: title-screen enemy sprite dispatcher.
# Maps each EnemyKind value to the title scene's procedural ship
# drawing function. Used by TitleScene._draw_demo_ships when atlas
# sprites aren't bundled (i.e. when running from the .exe).
_ENEMY_DRAWERS: dict[str, Any] = {}  # populated below once the
# TitleScene class is defined; the values are bound methods.

# BLOQUE 58.47: path resolver for the pre-rendered ship sprite PNGs.
# Same logic as src.audio.music._find_assets_dir — probes
# <_MEIPASS>/Assets/sprites/, <exe_dir>/Assets/sprites/, etc.
_sprite_cache: dict[str, pygame.Surface] = {}


def _find_sprites_dir() -> Optional[Path]:
    """Locate the Assets/sprites/ directory containing ship PNGs."""
    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        meipass_p = Path(meipass)
        candidates.append(meipass_p / "Assets" / "sprites")
        candidates.append(meipass_p / "_internal" / "Assets" / "sprites")
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).parent
    else:
        exe_dir = Path(__file__).resolve().parent.parent.parent
    candidates.append(exe_dir / "Assets" / "sprites")
    candidates.append(exe_dir / "_internal" / "Assets" / "sprites")
    candidates.append(exe_dir.parent / "Assets" / "sprites")
    for c in candidates:
        if c.is_dir():
            return c
    return None


# BLOQUE 58.59: same pattern as _find_sprites_dir but for Assets/video/.
def _find_video_assets_dir() -> Optional[Path]:
    """Locate the Assets/video/ directory containing the cinematic PNG sequences."""
    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        meipass_p = Path(meipass)
        candidates.append(meipass_p / "Assets" / "video")
        candidates.append(meipass_p / "_internal" / "Assets" / "video")
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).parent
    else:
        exe_dir = Path(__file__).resolve().parent.parent.parent
    candidates.append(exe_dir / "Assets" / "video")
    candidates.append(exe_dir / "_internal" / "Assets" / "video")
    candidates.append(exe_dir.parent / "Assets" / "video")
    for c in candidates:
        if c.is_dir():
            return c
    return None


def _build_video_player(subdir: str, loop: bool) -> Optional["VideoPlayer"]:
    """Build a VideoPlayer for a subdirectory of Assets/video/. Returns None if assets missing."""
    if VideoPlayer is None:
        return None
    base = _find_video_assets_dir()
    if base is None:
        return None
    frames_dir = base / subdir / "frames"
    manifest_path = base / subdir / "manifest.json"
    if not frames_dir.is_dir() or not manifest_path.is_file():
        return None
    return VideoPlayer(
        frames_dir=frames_dir,
        manifest_path=manifest_path,
        loop=loop,
        autoplay=True,
        scale_to_fit=True,
    )


def _load_sprite(name: str) -> Optional[pygame.Surface]:
    """Load a pre-rendered ship sprite from Assets/sprites/.

    Returns the Surface (with alpha preserved) or None if not found.
    Results are cached in `_sprite_cache` so we only load each file once.
    """
    if name in _sprite_cache:
        return _sprite_cache[name]
    sprites_dir = _find_sprites_dir()
    if sprites_dir is None:
        return None
    path = sprites_dir / name
    if not path.is_file():
        return None
    try:
        surf = pygame.image.load(str(path)).convert_alpha()
    except pygame.error:
        return None
    _sprite_cache[name] = surf
    return surf


# ---------------------------------------------------------------------------
# BLOQUE 74: GOLIATH anchors, read from the baked table
# ---------------------------------------------------------------------------
# The measurement of every frame is baked at BUILD time by
# tools/sprite_pipeline/audit.py into
# Assets/sprites/bosses/goliath/anchors.toml. The runtime used to scan the
# sprite's pixels the first time it saw a frame (3.9 ms per frame, 60
# frames): now every anchor is a dict lookup.
#
# The clip DIRECTORY and the clip ID are not necessarily the same string
# (the manifest maps one to the other), and the sprite path the runtime
# holds is relative to Assets/sprites/ ("bosses/goliath/<dir>/frame_NN.png"),
# so the lookup takes the LAST directory of the path as the clip's name.
#
# BLOQUE 66.3 canvas anchor: all GOLIATH frames are 96x80 and the design
# intent is for the body silhouette to be centred around (col 48, row 40).
# Frames whose body leans (javelin/frame_03 is dx=-19 since BLOQUE 74
# mirrored it) are re-aligned so the visible body, not the canvas, lands
# on the world anchor.

_anchor_set_cache: AnchorSet | None = None
_manifest_cache: AnimSet | None = None
_manifest_failed = False
_clip_player_cache: ClipPlayer | None = None
_clip_dir_cache: dict[str, str] | None = None

# The canvas the GOLIATH frames are authored on. It is DECLARED by the
# manifest (meta.canvas) -- see get_canvas_size(). This fallback is only
# used when the manifest cannot be read at all.
CANVAS_FALLBACK = (96, 80)


def _load_manifest() -> AnimSet | None:
    """The GOLIATH manifest, loaded once."""
    global _manifest_cache, _manifest_failed
    if _manifest_cache is None and not _manifest_failed:
        try:
            _manifest_cache = load_set("goliath")
        except (OSError, ValueError):
            _manifest_failed = True
    return _manifest_cache


def _load_anchor_set() -> AnchorSet:
    """The baked anchor table. One read, then a dict lookup."""
    global _anchor_set_cache
    if _anchor_set_cache is None:
        anim_set = _load_manifest()
        if anim_set is None:
            return AnchorSet(entries={})
        try:
            _anchor_set_cache = load_anchors(anim_set.path / "anchors.toml")
        except (OSError, ValueError):
            _anchor_set_cache = AnchorSet(entries={})
    return _anchor_set_cache


def get_clip_player() -> ClipPlayer | None:
    """The GOLIATH compositor: manifest + baked anchors + the frame cache.

    The compositor owns the 60 PNGs. The UI's own sprite cache must NOT
    keep a second copy of them: two caches of the same 1.76 MB is RAM the
    game does not need.

    None when the manifest or the anchor table cannot be read -- the
    runtime then falls back to the plain sprite blit.
    """
    global _clip_player_cache
    if _clip_player_cache is None:
        anim_set = _load_manifest()
        if anim_set is None:
            return None
        anchors = _load_anchor_set()
        if not anchors.entries:
            return None
        _clip_player_cache = ClipPlayer(anim_set, anchors)
    return _clip_player_cache


def clear_anchor_cache() -> None:
    """Drop the loaded table, the manifest and the compositor.

    The tests that swap the art at runtime call this, so the next read
    picks up the new files. The manifest cache of `src.anim.manifest` is
    dropped too: it holds the SAME file, and a stale `AnimSet` would
    serve the old clips after the swap.
    """
    global _anchor_set_cache, _manifest_cache, _manifest_failed
    global _clip_player_cache, _clip_dir_cache

    _anchor_set_cache = None
    _manifest_cache = None
    _manifest_failed = False
    _clip_player_cache = None
    _clip_dir_cache = None
    clear_loaded_cache()


def _clip_id_for_dir(clip_dir: str) -> str | None:
    """Map a clip's directory name to its clip id.

    MEMOIZED: the anchor lookup runs once per sprite per frame (67 times
    a frame in the worst case) and the clip set does not change at
    runtime, so the scan is done ONCE and then it is a dict lookup.
    """
    global _clip_dir_cache
    if _clip_dir_cache is None:
        anim_set = _load_manifest()
        if anim_set is None:
            return None
        _clip_dir_cache = {clip.dir: clip.id for clip in anim_set.clips.values()}
    return _clip_dir_cache.get(clip_dir)


def get_canvas_size() -> tuple[int, int]:
    """The animated set's declared canvas size.

    The canvas is the size the set's frames are authored on, and the
    manifest DECLARES it (`meta.canvas`): it is a property of the set, not
    a constant of the game. A set with a different canvas does not need
    the runtime to change.

    The fallback is used only when the manifest cannot be read at all
    (a build without the assets bundled).
    """
    anim_set = _load_manifest()
    if anim_set is None:
        return CANVAS_FALLBACK
    width, height = anim_set.canvas
    if width <= 0 or height <= 0:
        return CANVAS_FALLBACK
    return (width, height)


def _anchor_for(name: str) -> FrameAnchor | None:
    """The baked anchor of a sprite, by its path-relative name.

    `name` is "<clip dir>/frame_NN.png" or the longer
    "bosses/goliath/<clip dir>/frame_NN.png" the runtime holds: only the
    LAST directory names the clip. The anchor table is keyed by (clip id,
    frame index), and the clip directory and the clip id are not
    necessarily the same string -- the manifest maps one to the other.
    """
    anchors = _load_anchor_set()
    if not anchors.entries or "/" not in name:
        return None
    filename = name.rpartition("/")[2]
    if not filename.startswith("frame_") or not filename.endswith(".png"):
        return None
    try:
        index = int(filename[len("frame_"):-len(".png")])
    except ValueError:
        return None
    clip_id = _clip_id_for_dir(PurePath(name).parent.name)
    if clip_id is None:
        return None
    return anchors.get(clip_id, index)


def _canonical_shield_ellipse() -> tuple[float, float, float, float]:
    """The canonical ellipse: the manifest's radii at the canonical centre.

    BLOQUE 74: this is what a frame WITHOUT a measurement gets. The
    alternative -- no ellipse at all -- would delete the shield's hitbox
    and leave the laser with nowhere to come from.
    """
    anim_set = _load_manifest()
    part = None
    if anim_set is not None:
        try:
            part = anim_set.part("shield_plate")
        except ValueError:
            part = None
    return canonical_shield_ellipse(part)


def get_sprite_centroid_offset(name: str) -> tuple[int, int]:
    """(dx, dy) that puts the sprite's centroid on the world anchor.

    BLOQUE 74: this used to scan the sprite's pixels the first time a
    frame was seen (3.9 ms). The measurement is now baked into
    anchors.toml at build time; this is a dict lookup.
    """
    anchor = _anchor_for(name)
    if anchor is None:
        return (0, 0)
    return (anchor.body_dx, anchor.body_dy)


def get_sprite_eye_anchor(name: str) -> tuple[int, int]:
    """Sprite-local (col, row) of the eye.

    BLOQUE 74: baked. The eye moves between frames (rows 13 to 28 across
    the set), so a fixed offset could never work -- the laser used to
    start 2 to 6 px below the eye and read as if it came from the chest.

    The eye anchor is NOT centroid-corrected: it is a sprite-local pixel
    position, so the caller adds the same centroid shift the sprite blit
    uses. See `_draw_eye_laser`.
    """
    anchor = _anchor_for(name)
    if anchor is None or anchor.eye is None:
        return (48, 20)
    return anchor.eye


# ---------------------------------------------------------------------------
# BLOQUE 74: la elipse del escudo sale de la tabla horneada
# ---------------------------------------------------------------------------
# GOLIATH lleva el escudo en el brazo derecho, y la elipse tiene que caer
# SOBRE la placa: por eso se midio por FORMA (la ultima placa de pixeles
# solidos de cada fila en la banda media), no por color -- la placa usa la
# MISMA paleta que el cuerpo (160,110,50).
#
# Esa medicion ya no se hace en runtime: la hace el auditor (build time) y
# queda escrita en anchors.toml. El runtime solo la lee.


def get_sprite_shield_ellipse(name: str) -> tuple[float, float, float, float]:
    """Sprite-local (cx, cy, rx, ry) de la elipse del escudo.

    BLOQUE 74: la elipse sale de la tabla horneada. Los frames donde el
    arte NO tiene placa (el haz del ojo horneado o el proyectil la tapan)
    traen la elipse INTERPOLADA de sus vecinos, asi que el ovalo sigue la
    placa en vez de clavarse en una constante.

    Un frame sin medicion alguna (no esta en la tabla, o su placa quedo sin
    resolver) recibe la elipse CANONICA: los radios canonicos del manifest
    en el centro canonico. La alternativa -- no devolver nada -- le
    borraria el hitbox al escudo y le dejaria al laser sin origen.
    """
    anchor = _anchor_for(name)
    if anchor is None or anchor.shield is None:
        return _canonical_shield_ellipse()
    return anchor.shield


# Map enemy kind value → sprite PNG filename (BLOQUE 58.47)
_ENEMY_SPRITE_FILES: dict[str, str] = {
    "scout":    "enemy_scout.png",
    "cruiser":  "enemy_cruiser.png",
    "heavy":    "enemy_heavy.png",
    "kamikaze": "enemy_kamikaze.png",
    "drone":    "enemy_drone.png",
    "sniper":   "enemy_sniper.png",
    "turret":   "enemy_turret.png",
}


def _center_blit(
    target: pygame.Surface,
    text_surface: pygame.Surface,
    y: int,
) -> None:
    """Blit a surface centered horizontally at the given y on target."""
    x = target.get_width() // 2 - text_surface.get_width() // 2
    target.blit(text_surface, (x, y))


def _wrap_text(text: str, font: pygame.font.Font, max_width: int) -> list[str]:
    """Wrap text to fit max_width, breaking on spaces or at hard char limits."""
    if font.size(text)[0] <= max_width:
        return [text]
    words = text.split(" ")
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = (current + " " + word).strip()
        if font.size(candidate)[0] <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            # Hard-break words longer than max_width
            while font.size(word)[0] > max_width and len(word) > 1:
                # Binary search largest prefix that fits
                lo, hi = 1, len(word)
                while lo < hi:
                    mid = (lo + hi + 1) // 2
                    if font.size(word[:mid])[0] <= max_width:
                        lo = mid
                    else:
                        hi = mid - 1
                lines.append(word[:lo])
                word = word[lo:]
            current = word
    if current:
        lines.append(current)
    return lines


class TitleScene(Scene):
    """BLOQUE 58.41: TITLE — animated background with ships fighting,
    just the logo + 'PRESS ANY KEY' overlay. Controls are gone (moved
    to the Pause scene for an interactive reference).

    Background runs a small demo loop:
      - ParallaxBackground starfield
      - 2 enemy ships + 1 player ship flying across the screen
      - Projectiles between them
      - Occasional explosions (death)
    """

    def __init__(self, transition_to: TransitionFn) -> None:
        self._transition_to = transition_to
        self._t: float = 0.0
        # BLOQUE 58.59: title screen now plays a pre-rendered video (V1-G)
        # as its background. The procedural demo (ships/bullets/explosions)
        # has been retired; the video provides the ambient + demo loop.
        self._video = _build_video_player("title", loop=True)
        # Fallback flag: if the video assets are missing, fall back to a
        # black canvas (so the title still works in dev environments
        # without the generated assets).
        self._video_available = self._video is not None
        # Keep _bg for the rare case the video is unavailable (older dev
        # machines without the new assets) — draws a minimal starfield.
        self._bg: Optional[ParallaxBackground] = None
        # The "demo_ships/bullets/explosions" lists are now unused but kept
        # as None to avoid touching the rest of the class. The draw() / update()
        # methods are simplified to use the video.

    def on_enter(self) -> None:
        self._t = 0.0
        # BLOQUE 58.59: start the title video.
        if self._video is not None:
            self._video.play()
        # Legacy parallax fallback (only used if video unavailable)
        if not self._video_available:
            from src.systems.parallax import ParallaxBackground
            self._bg = ParallaxBackground(rng_seed=0xCAFE2026)
        # BLOQUE 58.45: play the title-screen track on loop.
        from src.audio import music
        # BLOQUE 58.57: diagnostic to confirm on_enter is reached
        try:
            with open("logs/_audio_status.log", "a", encoding="utf-8") as _f:
                _f.write("TitleScene.on_enter() reached\n")
                _f.write(f"  calling music.play_title_music()\n")
        except Exception:
            pass
        ok = music.play_title_music()
        try:
            with open("logs/_audio_status.log", "a", encoding="utf-8") as _f:
                _f.write(f"  play_title_music() returned: {ok}\n")
        except Exception:
            pass
        # BLOQUE 58.58: title-screen voice clip removed per user request
        # (was: "Pantalla principal" SAPI announcement). The other voice
        # clips (gameplay / jefe / act_cleared) stay — they fire mid-game
        # and help the player know which phase is starting. Title screen
        # already has its own BGM; the redundant announcement was noise.

    def _spawn_demo_ship(self) -> None:
        """Spawn an enemy or player demo ship on the left or right side."""
        from src.entities.enemies.enemy import EnemyKind
        # Player ship (small) flying up-right or down-left
        is_player = (len(self._demo_ships) % 3 == 0)
        if is_player:
            from_left = self._demo_rng.random() < 0.5
            x = -16.0 if from_left else INTERNAL_W + 16.0
            y = self._demo_rng.uniform(40, INTERNAL_H - 40)
            vx = 60.0 if from_left else -60.0
            vy = (self._demo_rng.random() - 0.5) * 30.0
            self._demo_ships.append(_TitleDemoShip(
                x=x, y=y, vx=vx, vy=vy,
                kind="player", angle_deg=0.0,
                health=1, fire_cd=self._demo_rng.uniform(0.5, 2.0),
            ))
        else:
            enemy_kinds = [
                (EnemyKind.SCOUT, (12, 8)),
                (EnemyKind.CRUISER, (14, 10)),
                (EnemyKind.DRONE, (8, 8)),
                (EnemyKind.KAMIKAZE, (10, 10)),
            ]
            kind, size = self._demo_rng.choice(enemy_kinds)
            x = self._demo_rng.uniform(20, INTERNAL_W - 20)
            y = -16.0
            vx = (self._demo_rng.random() - 0.5) * 20.0
            vy = self._demo_rng.uniform(40, 70)
            self._demo_ships.append(_TitleDemoShip(
                x=x, y=y, vx=vx, vy=vy,
                kind="enemy", enemy_kind=kind, size=size,
                health=1, fire_cd=self._demo_rng.uniform(1.0, 3.0),
            ))

    def _spawn_demo_bullet(self, x: float, y: float, vx: float, vy: float,
                            color: tuple[int, int, int]) -> None:
        self._demo_bullets.append(_TitleDemoBullet(
            x=x, y=y, vx=vx, vy=vy, color=color, life=2.0,
        ))

    def _spawn_demo_explosion(self, x: float, y: float) -> None:
        # 8-12 particles
        for _ in range(self._demo_rng.randint(8, 12)):
            a = self._demo_rng.uniform(0, 6.28)
            speed = self._demo_rng.uniform(40, 100)
            self._demo_explosions.append(_TitleDemoExplosion(
                x=x, y=y,
                vx=math.cos(a) * speed,
                vy=math.sin(a) * speed,
                life=self._demo_rng.uniform(0.4, 0.8),
                color=(255, 200, 100) if self._demo_rng.random() < 0.5 else (255, 100, 80),
            ))

    def update(self, dt: float) -> None:
        self._t += dt
        # BLOQUE 73.6: decay the "BG: <theme>" label timer here, where dt
        # is available. draw() has no dt (Scene contract is draw(target)).
        if getattr(self, "_bg_variant_label_t", 0.0) > 0.0:
            self._bg_variant_label_t = max(0.0, self._bg_variant_label_t - dt)
        # BLOQUE 58.59: advance the title video.
        if self._video is not None:
            self._video.update(dt)
        # Legacy parallax fallback (only when video is unavailable)
        elif self._bg is not None:
            self._bg.update(dt)
        # "PRESS ANY KEY" or mouse click → start (BLOQUE 58.59: goes to CINEMATIC)
        # BLOQUE 58.60: S = sprite sheet gallery, V = video gallery.
        # BLOQUE 73.6: 1-4 / arrows cycle the background variant (the
        # choice is stored on the Game and applied by Cinematic / ActIntro
        # / Gameplay when those scenes enter).
        for event in pygame.event.get(pygame.KEYDOWN):
            if event.key in (
                pygame.K_LSHIFT, pygame.K_RSHIFT,
                pygame.K_LCTRL, pygame.K_RCTRL,
                pygame.K_LALT, pygame.K_RALT,
            ):
                continue
            if event.key == pygame.K_s:
                self._transition_to(GameState.GALLERY_SPRITE)
                return
            if event.key == pygame.K_v:
                self._transition_to(GameState.GALLERY_VIDEO)
                return
            from src.systems.parallax import _STRIP_VARIANT_THEMES
            variants = len(_STRIP_VARIANT_THEMES)
            # BLOQUE 76: the back-reference is optional, the way every
            # OTHER scene treats it. A TitleScene built without a Game
            # (the tests build one) has nowhere to store the choice, so
            # the keys that change the background do nothing -- instead of
            # raising AttributeError in the middle of the event loop.
            #
            # The block is SKIPPED, not returned from: the key still has
            # to reach the "any key starts the game" line below.
            game = getattr(self, "_game", None)
            if game is not None:
                delta = 0
                if event.key in (pygame.K_1,):
                    delta = 0 - game.bg_variant_idx
                elif event.key in (pygame.K_2,):
                    delta = 1 - game.bg_variant_idx
                elif event.key in (pygame.K_3,):
                    delta = 2 - game.bg_variant_idx
                elif event.key in (pygame.K_4,):
                    delta = 3 - game.bg_variant_idx
                elif event.key in (pygame.K_LEFT, pygame.K_a):
                    delta = -1
                elif event.key in (pygame.K_RIGHT, pygame.K_d):
                    delta = 1
                if delta:
                    game.bg_variant_idx = (game.bg_variant_idx + delta) % variants
                    self._bg_variant_label_t = 1.2  # seconds the label stays on screen
                    # Apply the change to the legacy parallax fallback if
                    # the video is missing. Gameplay reads the choice from
                    # the Game object when its scene enters.
                    if self._bg is not None:
                        self._bg.set_theme(_STRIP_VARIANT_THEMES[game.bg_variant_idx])
                    return
            self._transition_to(GameState.CINEMATIC)
            return
        for event in pygame.event.get(pygame.MOUSEBUTTONDOWN):
            self._transition_to(GameState.CINEMATIC)
            return

    def draw(self, target: pygame.Surface) -> None:
        # BLOQUE 58.59: video background (V1-G). Falls back to legacy parallax
        # starfield if the video assets are missing.
        if self._video is not None:
            self._video.draw(target)
        elif self._bg is not None:
            self._bg.draw(target)
        else:
            target.fill((0, 0, 0))
        # Text overlay (BLOQUE 58.59: VOID HUNTER title is now baked into
        # the video for the reveal phase, so we don't render it here).
        # Keep "PRESS ANY KEY TO START" and "C: CREDITS" as overlays.
        font2 = pygame.font.Font(None, 14)
        sub = font2.render("PRESS ANY KEY TO START", True, (255, 240, 140))
        if int(self._t * 2) % 2 == 0:
            _center_blit(target, sub, 200)
        # Tiny credits hint (corner, not center)
        credits = font2.render("C: CREDITS", True, (80, 80, 100))
        target.blit(credits, (INTERNAL_W - credits.get_width() - 4,
                              INTERNAL_H - credits.get_height() - 2))
        # BLOQUE 58.60: gallery hotkey hints in the bottom-left
        gallery = font2.render("S: SHIPS  V: VIDEOS", True, (110, 130, 160))
        target.blit(gallery, (4, INTERNAL_H - gallery.get_height() - 2))
        # BLOQUE 73.6: bg variant selector. The 4 themes are blue_void,
        # teal, gold_amber, purple_dusk. Show the current name above the
        # gallery hint, briefly, after the user changes it. The legacy
        # parallax fallback also picks up the choice immediately so the
        # preview is visible even when the video is showing.
        from src.systems.parallax import _STRIP_VARIANT_THEMES
        game = getattr(self, "_game", None)
        idx = game.bg_variant_idx if game is not None else 3
        # Render a permanent small line so the user can see the keys.
        keys_hint = font2.render("1-4 / LEFT-RIGHT: BG THEME", True, (110, 130, 160))
        target.blit(keys_hint, (4, INTERNAL_H - keys_hint.get_height() * 2 - 4))
        # Render the current selection, optionally with a fade after a change.
        # NOTE: the fade timer is decayed in update(), NOT here. The Scene
        # contract is draw(target) — there is no `dt` in draw(). Upstream
        # (master, v1.6.3) referenced `dt` right here, which raised
        # NameError on the frame after the user pressed 1-4 on the title
        # screen and crashed the game. Fixed in the port.
        if not hasattr(self, "_bg_variant_label_t"):
            self._bg_variant_label_t = 0.0
        label_alpha = 255 if self._bg_variant_label_t > 0 else 180
        label_color = (255, 240, 140) if self._bg_variant_label_t > 0 else (180, 180, 200)
        theme_name = _STRIP_VARIANT_THEMES[idx].replace("_", " ").upper()
        label = font2.render(f"BG: {theme_name}  (1-4)", True, label_color)
        # Fade the label when not actively changing.
        if label_alpha < 255:
            label.set_alpha(label_alpha)
        # Apply the live variant to the legacy parallax fallback so the
        # preview reflects the choice even with the video up.
        if self._bg is not None:
            self._bg.set_theme(_STRIP_VARIANT_THEMES[idx])
        _center_blit(target, label, 175)

    def _draw_demo_ships(self, target: pygame.Surface) -> None:
        """BLOQUE 58.47: draw demo ships using the REAL ship sprites
        from `Assets/sprites/` (the same PNGs that the gameplay forge
        generates for the player + enemy ships).

        Previously this drew simplified procedural versions (~14x8 px)
        and scaled them 2.5x, which still looked like little colored
        dots. Now we load the pre-rendered PNGs (28x26 player, 13-24
        for enemies) and scale them by TITLE_SHIP_SCALE so the title
        screen shows the same recognizable Arwing-style spaceships the
        player sees in gameplay.

        BLOQUE 58.52: rotate each ship to match its velocity direction
        so the nose/tip points WHERE the ship is moving. Previously the
        player ship moved horizontally (vx=±60) but its sprite pointed
        UP, making it look like it was flying sideways. Now we compute
        the angle from the velocity vector and apply pygame.transform.
        rotate to align the nose with motion.

        Falls back to the procedural drawers if the sprite PNGs are
        missing (e.g. running from source without the bundle).
        """
        # BLOQUE 58.47: scale factor for title screen ships. The base
        # sprites are 13-28 px; SCALE=3.0 makes them ~40-85 px, big
        # enough to be clearly recognizable spaceships.
        scale = getattr(self, "_title_ship_scale", 3.0)
        for ship in self._demo_ships:
            cx, cy = int(ship.x), int(ship.y)
            # Pick the right sprite PNG
            if ship.kind == "player":
                # Alternate between IDLE and PROPULSION based on velocity
                # for visual variety (fast ship = propulsion sprite).
                if abs(ship.vx) + abs(ship.vy) > 60.0:
                    sprite_name = "player_propulsion.png"
                else:
                    sprite_name = "player_idle.png"
            else:
                kind = ship.enemy_kind
                key = kind.value if hasattr(kind, "value") else str(kind)
                sprite_name = _ENEMY_SPRITE_FILES.get(key, "")
            sprite = _load_sprite(sprite_name) if sprite_name else None
            # BLOQUE 58.52: compute rotation from velocity so the ship's
            # TIP/NOSE points in the direction it's moving. Convention
            # (matches gameplay): 0°=up, 90°=right, 180°=down, 270°=left.
            # pygame.transform.rotate is CCW, so we negate the angle.
            import math
            nose_angle_deg = math.degrees(math.atan2(ship.vx, -ship.vy)) % 360.0
            rot_deg = -nose_angle_deg
            if sprite is not None:
                # Rotate first, then scale (so the resulting image is
                # cleaner than scaling-then-rotating).
                if abs(rot_deg) > 0.5:
                    sprite = pygame.transform.rotate(sprite, rot_deg)
                w, h = sprite.get_size()
                scaled = pygame.transform.scale(
                    sprite, (int(w * scale), int(h * scale)),
                )
                blit_x = int(cx - scaled.get_width() / 2)
                blit_y = int(cy - scaled.get_height() / 2)
                target.blit(scaled, (blit_x, blit_y))
            else:
                # Fallback: scratch + procedural (in case PNGs missing)
                scratch_size = 64
                scratch = pygame.Surface((scratch_size, scratch_size), pygame.SRCALPHA)
                mid = scratch_size // 2
                if ship.kind == "player":
                    self._draw_player_ship(scratch, mid, mid, ship)
                else:
                    kind = ship.enemy_kind
                    key = kind.value if hasattr(kind, "value") else str(kind)
                    drawer = _ENEMY_DRAWERS.get(key)
                    if drawer is not None:
                        drawer(self, scratch, mid, mid, ship)
                    else:
                        self._draw_enemy_fallback(scratch, mid, mid, ship)
                if abs(rot_deg) > 0.5:
                    scratch = pygame.transform.rotate(scratch, rot_deg)
                scaled = pygame.transform.scale(
                    scratch, (int(scratch_size * scale), int(scratch_size * scale)),
                )
                blit_x = int(cx - (scratch_size * scale) / 2)
                blit_y = int(cy - (scratch_size * scale) / 2)
                target.blit(scaled, (blit_x, blit_y))

    # ----- BLOQUE 58.45: procedural ship sprites for the title demo -----
    def _draw_player_ship(self, target: pygame.Surface,
                           cx: int, cy: int, ship: "_TitleDemoShip") -> None:
        """Player Arwing sprite: cyan/white delta wing with 2 engines.
        Oriented by the ship's horizontal velocity direction (left/right).
        """
        facing_right = ship.vx >= 0
        # Body color
        body_main = (210, 230, 250)
        body_dark = (60, 80, 110)
        canopy = (140, 200, 255)
        engine = (255, 220, 140)
        # Body
        pygame.draw.polygon(target, body_dark, [
            (cx, cy - 4),                       # nose
            (cx + (5 if facing_right else -5), cy - 1),  # shoulder
            (cx + (5 if facing_right else -5), cy + 1),
            (cx, cy + 4),                       # tail
            (cx + (-5 if facing_right else 5), cy + 1),
            (cx + (-5 if facing_right else 5), cy - 1),
        ])
        # Wings (delta silhouette)
        wing_y_top = cy - 2
        wing_y_bot = cy + 2
        wing_x_out = 7 if facing_right else -7
        pygame.draw.polygon(target, body_main, [
            (cx, wing_y_top),
            (cx + wing_x_out, wing_y_top + 1),
            (cx + wing_x_out, wing_y_bot - 1),
            (cx, wing_y_bot),
        ])
        # Canopy
        pygame.draw.circle(target, canopy, (cx, cy - 1), 1)
        # Engines
        eng_x_back = -3 if facing_right else 3
        pygame.draw.circle(target, engine, (cx + eng_x_back, cy + 3), 1)
        pygame.draw.circle(target, (255, 100, 50), (cx + eng_x_back, cy + 3), 0)

    def _draw_enemy_fallback(self, target: pygame.Surface,
                              cx: int, cy: int, ship: "_TitleDemoShip") -> None:
        """Used when an enemy kind has no specific drawer."""
        pygame.draw.polygon(target, (200, 100, 100), [
            (cx, cy - 3), (cx + 3, cy), (cx, cy + 3), (cx - 3, cy),
        ])

    def _draw_enemy_scout(self, target: pygame.Surface, cx: int, cy: int,
                          ship: "_TitleDemoShip") -> None:
        """SCOUT: small cyan dart, pointed nose."""
        facing_right = ship.vx >= 0
        col = (80, 220, 240)
        dark = (30, 90, 110)
        # Dart body
        pygame.draw.polygon(target, dark, [
            (cx, cy - 4),
            (cx + (4 if facing_right else -4), cy),
            (cx, cy + 4),
            (cx + (-2 if facing_right else 2), cy),
        ])
        pygame.draw.polygon(target, col, [
            (cx, cy - 3),
            (cx + (3 if facing_right else -3), cy),
            (cx, cy + 3),
            (cx + (-1 if facing_right else 1), cy),
        ])
        # Eye
        pygame.draw.circle(target, (255, 255, 200), (cx, cy), 0)

    def _draw_enemy_cruiser(self, target: pygame.Surface, cx: int, cy: int,
                            ship: "_TitleDemoShip") -> None:
        """CRUISER: green delta wing with side guns."""
        facing_right = ship.vx >= 0
        col = (100, 220, 100)
        dark = (40, 90, 40)
        # Body
        pygame.draw.polygon(target, dark, [
            (cx, cy - 5),
            (cx + (5 if facing_right else -5), cy - 2),
            (cx + (5 if facing_right else -5), cy + 2),
            (cx, cy + 5),
            (cx + (-5 if facing_right else 5), cy + 2),
            (cx + (-5 if facing_right else 5), cy - 2),
        ])
        # Wings
        pygame.draw.polygon(target, col, [
            (cx, cy - 3),
            (cx + (6 if facing_right else -6), cy - 1),
            (cx + (6 if facing_right else -6), cy + 1),
            (cx, cy + 3),
        ])
        # Side guns
        for side in (-1, 1):
            gx = cx + (6 if facing_right else -6)
            pygame.draw.rect(target, (60, 60, 70),
                              (gx, cy - 2, 3 if facing_right else -3, 4))
        # Eye
        pygame.draw.circle(target, (255, 240, 100), (cx, cy), 1)

    def _draw_enemy_heavy(self, target: pygame.Surface, cx: int, cy: int,
                          ship: "_TitleDemoShip") -> None:
        """HEAVY: red armored delta wing."""
        facing_right = ship.vx >= 0
        col = (220, 60, 70)
        dark = (120, 20, 30)
        # Body
        pygame.draw.polygon(target, dark, [
            (cx, cy - 5),
            (cx + (4 if facing_right else -4), cy - 3),
            (cx + (4 if facing_right else -4), cy + 3),
            (cx, cy + 5),
            (cx + (-4 if facing_right else 4), cy + 3),
            (cx + (-4 if facing_right else 4), cy - 3),
        ])
        # Wings (wider, armored)
        pygame.draw.polygon(target, col, [
            (cx, cy - 4),
            (cx + (7 if facing_right else -7), cy - 2),
            (cx + (7 if facing_right else -7), cy + 2),
            (cx, cy + 4),
        ])
        # Heavy outline
        pygame.draw.rect(target, (80, 10, 10), (cx - 1, cy - 1, 2, 2))
        # Eye
        pygame.draw.circle(target, (255, 200, 80), (cx, cy), 1)

    def _draw_enemy_kamikaze(self, target: pygame.Surface, cx: int, cy: int,
                             ship: "_TitleDemoShip") -> None:
        """KAMIKAZE: orange delta with bright flame trail."""
        facing_right = ship.vx >= 0
        col = (255, 140, 50)
        dark = (160, 70, 20)
        # Body
        pygame.draw.polygon(target, dark, [
            (cx, cy - 4),
            (cx + (5 if facing_right else -5), cy - 2),
            (cx + (5 if facing_right else -5), cy + 2),
            (cx, cy + 4),
        ])
        # Bright orange
        pygame.draw.polygon(target, col, [
            (cx, cy - 3),
            (cx + (4 if facing_right else -4), cy - 1),
            (cx + (4 if facing_right else -4), cy + 1),
            (cx, cy + 3),
        ])
        # Flame trail behind
        flame_x = -4 if facing_right else 4
        for i in range(3):
            pygame.draw.circle(target, (255, 200, 50),
                              (cx + flame_x - (flame_x // 2) * i, cy), 2 - i)

    def _draw_enemy_drone(self, target: pygame.Surface, cx: int, cy: int,
                          ship: "_TitleDemoShip") -> None:
        """DRONE: small cyan round."""
        # Body
        pygame.draw.circle(target, (30, 60, 90), (cx, cy), 4)
        pygame.draw.circle(target, (80, 200, 255), (cx, cy), 3)
        # Eye
        pygame.draw.circle(target, (255, 255, 200), (cx, cy), 1)
        # Ring outline
        pygame.draw.circle(target, (140, 230, 255), (cx, cy), 4, 1)

    def _draw_enemy_sniper(self, target: pygame.Surface, cx: int, cy: int,
                           ship: "_TitleDemoShip") -> None:
        """SNIPER: blue elongated with long cannon."""
        facing_right = ship.vx >= 0
        col = (100, 160, 255)
        dark = (30, 60, 130)
        # Elongated body
        pygame.draw.polygon(target, dark, [
            (cx, cy - 2),
            (cx + (6 if facing_right else -6), cy - 1),
            (cx + (6 if facing_right else -6), cy + 1),
            (cx, cy + 2),
            (cx + (-4 if facing_right else 4), cy + 1),
            (cx + (-4 if facing_right else 4), cy - 1),
        ])
        # Body
        pygame.draw.polygon(target, col, [
            (cx, cy - 1),
            (cx + (5 if facing_right else -5), cy),
            (cx + (-3 if facing_right else 3), cy),
        ])
        # Long cannon (extends from nose)
        cnx = cx + (7 if facing_right else -7)
        pygame.draw.line(target, (60, 60, 80),
                          (cnx, cy), (cx + (12 if facing_right else -12), cy), 1)
        # Eye
        pygame.draw.circle(target, (255, 100, 100), (cx, cy), 1)

    def _draw_enemy_turret(self, target: pygame.Surface, cx: int, cy: int,
                           ship: "_TitleDemoShip") -> None:
        """TURRET: pink round with rotating guns."""
        # Round body
        pygame.draw.circle(target, (80, 30, 70), (cx, cy), 4)
        pygame.draw.circle(target, (255, 100, 180), (cx, cy), 3)
        # Eye
        pygame.draw.circle(target, (255, 255, 200), (cx, cy), 1)
        # 4 small gun barrels around
        import math
        for i in range(4):
            ang = i * (math.pi / 2) + (ship.x * 0.1)  # slow rotation
            gx = cx + int(math.cos(ang) * 5)
            gy = cy + int(math.sin(ang) * 5)
            pygame.draw.circle(target, (40, 40, 50), (gx, gy), 1)

    def _draw_demo_bullets(self, target: pygame.Surface) -> None:
        for b in self._demo_bullets:
            alpha = int(255 * min(1.0, b.life))
            # Simple glow + core
            halo = pygame.Surface((8, 8), pygame.SRCALPHA)
            pygame.draw.circle(halo, (*b.color, alpha // 2), (4, 4), 3)
            target.blit(halo, (int(b.x) - 4, int(b.y) - 4))
            pygame.draw.circle(target, b.color, (int(b.x), int(b.y)), 1)
            # Bright center
            pygame.draw.circle(target, (255, 255, 255), (int(b.x), int(b.y)), 0)

    def _draw_demo_explosions(self, target: pygame.Surface) -> None:
        for e in self._demo_explosions:
            t = max(0.0, e.life / 0.8)
            r = max(1, int(3 * (1.0 - t) + 1))
            alpha = int(220 * t)
            halo = pygame.Surface((r * 4 + 4, r * 4 + 4), pygame.SRCALPHA)
            pygame.draw.circle(halo, (*e.color, alpha), (r * 2 + 2, r * 2 + 2), r * 2)
            target.blit(halo, (int(e.x) - r * 2 - 2, int(e.y) - r * 2 - 2))
            # Bright core
            pygame.draw.circle(target, (255, 240, 200),
                              (int(e.x), int(e.y)), max(0, r - 1))


@dataclass
class _TitleDemoShip:
    """A demo ship flying across the title screen."""
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    kind: str = "enemy"  # "player" or "enemy"
    enemy_kind: Any = None
    size: tuple[int, int] = (12, 8)
    health: int = 1
    fire_cd: float = 1.0
    angle_deg: float = 0.0


@dataclass
class _TitleDemoBullet:
    """A demo bullet flying across the title screen."""
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    color: tuple[int, int, int] = (255, 255, 255)
    life: float = 2.0


@dataclass
class _TitleDemoExplosion:
    """A demo explosion particle."""
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    life: float = 0.8
    color: tuple[int, int, int] = (255, 200, 100)


# BLOQUE 58.45: bind the procedural enemy drawers after the class is
# defined. The map is used by TitleScene._draw_demo_ships to dispatch
# to the right per-enemy-kind drawing function.
_ENEMY_DRAWERS.update({
    "scout":    TitleScene._draw_enemy_scout,
    "cruiser":  TitleScene._draw_enemy_cruiser,
    "heavy":    TitleScene._draw_enemy_heavy,
    "kamikaze": TitleScene._draw_enemy_kamikaze,
    "drone":    TitleScene._draw_enemy_drone,
    "sniper":   TitleScene._draw_enemy_sniper,
    "turret":   TitleScene._draw_enemy_turret,
})


# BLOQUE 73.7: MainMenuScene — appears AFTER the cinematica, before any
# wave fires. Three options:
#   NEW GAME     -> ACT_INTRO  (the regular flow)
#   BOSS TIME    -> BOSS_INTRO  (skip directly to the GOLIATH arena)
#   BACKGROUND   -> submenu with two background modes
#     SPACE VOID       (0): sparse starfield, no procedural strip
#     ASTEROID NEBULA  (1): the rich purple procedural strip (default)
# Up/Down navigates; Enter activates; Esc returns to TITLE.
class MainMenuScene(Scene):
    """BLOQUE 73.7: post-cinematic main menu (NEW GAME / BOSS TIME / BACKGROUND)."""

    # Top-level menu items.
    _ITEMS_TOP = ("NEW GAME", "BOSS TIME", "BACKGROUND")
    # Background submenu items. The order matches the image the user
    # provided: space void first, asteroid nebula second.
    _ITEMS_BG = ("SPACE VOID", "ASTEROID NEBULA")

    def __init__(self, transition_to: "TransitionFn") -> None:
        self._transition_to = transition_to
        self._t: float = 0.0
        # 0 = NEW GAME, 1 = BOSS TIME, 2 = BACKGROUND
        self._cursor: int = 0
        # "top" (root menu) or "bg" (background submenu)
        self._layer: str = "top"
        # 0 = SPACE VOID, 1 = ASTEROID NEBULA — when the submenu is open
        self._bg_cursor: int = 1
        self._last_action: Optional[str] = None  # for the bottom hint

    def on_enter(self) -> None:
        self._t = 0.0
        self._cursor = 0
        self._layer = "top"
        # When re-entering (e.g. after the background submenu), make sure
        # the cursor lands on the user's previous choice so the menu feels
        # consistent.
        game = getattr(self, "_game", None)
        if game is not None and hasattr(game, "bg_mode"):
            self._bg_cursor = int(game.bg_mode) if game.bg_mode in (0, 1) else 1

    def _items(self) -> tuple[str, ...]:
        return self._ITEMS_BG if self._layer == "bg" else self._ITEMS_TOP

    def _selected_label(self) -> str:
        return self._items()[self._cursor if self._layer == "top" else self._bg_cursor]

    def on_exit(self) -> None:
        pass

    def update(self, dt: float) -> None:
        self._t += dt
        for event in pygame.event.get(pygame.KEYDOWN):
            if event.key in (
                pygame.K_LSHIFT, pygame.K_RSHIFT,
                pygame.K_LCTRL, pygame.K_RCTRL,
                pygame.K_LALT, pygame.K_RALT,
            ):
                continue
            # Submenu keys must be intercepted BEFORE the top-level 1-2-3
            # keys, otherwise K_1/K_2 here would jump to NEW GAME / BOSS TIME
            # instead of toggling the background mode.
            if self._layer == "bg":
                if event.key == pygame.K_1:
                    self._bg_cursor = 0; self._apply_bg(); return
                if event.key == pygame.K_2:
                    self._bg_cursor = 1; self._apply_bg(); return
                if event.key in (pygame.K_DOWN, pygame.K_s):
                    self._cursor_down(); return
                if event.key in (pygame.K_UP, pygame.K_w):
                    self._cursor_up(); return
                if event.key == pygame.K_RETURN:
                    self._apply_bg(); return
                if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                    self._cancel(); return
            else:
                if event.key in (pygame.K_DOWN, pygame.K_s):
                    self._cursor_down(); return
                if event.key in (pygame.K_UP, pygame.K_w):
                    self._cursor_up(); return
                if event.key == pygame.K_RETURN:
                    self._activate(); return
                if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                    self._cancel(); return
                if event.key == pygame.K_1:
                    self._cursor = 0; self._activate(); return
                if event.key == pygame.K_2:
                    self._cursor = 1; self._activate(); return
                if event.key == pygame.K_3:
                    self._cursor = 2; self._activate(); return
        for event in pygame.event.get(pygame.MOUSEBUTTONDOWN):
            self._activate()

    # -- menu navigation helpers --------------------------------------
    def _cursor_down(self) -> None:
        items = self._items()
        idx = (self._bg_cursor if self._layer == "bg" else self._cursor) + 1
        self._cursor, self._bg_cursor = self._advance(idx, items)

    def _cursor_up(self) -> None:
        items = self._items()
        idx = (self._bg_cursor if self._layer == "bg" else self._cursor) - 1
        self._cursor, self._bg_cursor = self._advance(idx, items)

    def _advance(self, raw: int, items: tuple[str, ...]) -> tuple[int, int]:
        n = len(items)
        if self._layer == "bg":
            return self._cursor, raw % n
        return raw % n, self._bg_cursor

    def _activate(self) -> None:
        if self._layer == "bg":
            self._apply_bg()
            return
        choice = self._ITEMS_TOP[self._cursor]
        if choice == "NEW GAME":
            self._transition_to(GameState.ACT_INTRO)
        elif choice == "BOSS TIME":
            self._transition_to(GameState.BOSS_INTRO)
        elif choice == "BACKGROUND":
            self._layer = "bg"

    def _apply_bg(self) -> None:
        game = getattr(self, "_game", None)
        if game is not None and hasattr(game, "bg_mode"):
            game.bg_mode = self._bg_cursor
        self._layer = "top"

    def _cancel(self) -> None:
        if self._layer == "bg":
            self._layer = "top"
        else:
            self._transition_to(GameState.TITLE)

    def draw(self, target: pygame.Surface) -> None:
        # Subtle dim background so the menu reads as a separate screen.
        veil = pygame.Surface((INTERNAL_W, INTERNAL_H), pygame.SRCALPHA)
        veil.fill((0, 0, 0, 160))
        target.blit(veil, (0, 0))
        items = self._items()
        active_idx = self._bg_cursor if self._layer == "bg" else self._cursor
        title = "BACKGROUND" if self._layer == "bg" else "VOID HUNTER"
        title_font = pygame.font.Font(None, 40)
        item_font = pygame.font.Font(None, 28)
        hint_font = pygame.font.Font(None, 18)
        title_surf = title_font.render(title, True, (255, 240, 140))
        _center_blit(target, title_surf, 120)
        base_y = 200
        for i, label in enumerate(items):
            color = (255, 240, 140) if i == active_idx else (200, 200, 220)
            prefix = ">" if i == active_idx else " "
            text = f"{prefix} {label}"
            surf = item_font.render(text, True, color)
            _center_blit(target, surf, base_y + i * 36)
        hint_text = "ARROWS: NAVIGATE   ENTER: SELECT   ESC: BACK"
        if self._layer == "bg":
            hint_text = "ARROWS: NAVIGATE   1-2: PICK   ESC: BACK"
        hint = hint_font.render(hint_text, True, (160, 160, 180))
        _center_blit(target, hint, 430)


# BLOQUE 58.59: CinematicScene plays the ship zoom video (V2-G) between
# TITLE and ACT_INTRO. Plays once (10s). ESC skips to ACT_INTRO. When the
# video finishes naturally, also transitions to ACT_INTRO.
class CinematicScene(Scene):
    """CINEMATIC — pre-gameplay cinematic. Plays V2-G once, then ACT_INTRO."""

    def __init__(self, transition_to: TransitionFn) -> None:
        self._transition_to = transition_to
        self._t: float = 0.0
        self._video = _build_video_player("zoom", loop=False)
        self._video_available = self._video is not None
        self._finished: bool = False

    def on_enter(self) -> None:
        self._t = 0.0
        self._finished = False
        if self._video is not None:
            self._video.play()
        # BLOQUE 58.59: trigger the procedural sting (1.5s impact + 8.5s swell).
        try:
            from src.audio import music
            music.play_cinematic_sting()
        except (ImportError, AttributeError):
            pass

    def update(self, dt: float) -> None:
        self._t += dt
        if self._video is not None:
            self._video.update(dt)
            if self._video.is_finished():
                self._finished = True
        # ESC = skip the cinematic and go straight to ACT_INTRO
        for event in pygame.event.get(pygame.KEYDOWN):
            if event.key == pygame.K_ESCAPE:
                self._finished = True
        # Safety net: if the video takes longer than 15s, force-finish
        if self._t > 15.0:
            self._finished = True
        if self._finished:
            # BLOQUE 73.7: chain into the main menu (NEW GAME / BOSS TIME
            # / BACKGROUND) rather than straight to ACT_INTRO. The menu
            # handles the NEW GAME → ACT_INTRO edge itself.
            self._transition_to(GameState.MENU)

    def draw(self, target: pygame.Surface) -> None:
        if self._video is not None:
            self._video.draw(target)
        else:
            # Fallback: black with a small ship drawn procedurally
            target.fill((0, 0, 0))


class ActIntroScene(Scene):
    """ACT_INTRO — 'ACT N' title + boss portrait placeholder."""

    def __init__(self, transition_to: TransitionFn, act: int = 1) -> None:
        self._transition_to = transition_to
        self._act = act
        self._t: float = 0.0
        self._duration: float = 4.0

    def on_enter(self) -> None:
        self._t = 0.0

    def update(self, dt: float) -> None:
        self._t += dt
        for event in pygame.event.get(pygame.KEYDOWN):
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self._transition_to(GameState.GAMEPLAY)
        if self._t >= self._duration:
            self._transition_to(GameState.GAMEPLAY)

    def draw(self, target: pygame.Surface) -> None:
        target.fill((0, 0, 0))
        font = pygame.font.Font(None, 40)
        text = font.render(f"ACT {self._act}", True, (255, 220, 100))
        _center_blit(target, text, 120)
        # Boss name — 18px fits "GOLIATH AWAITS" comfortably
        font2 = pygame.font.Font(None, 18)
        boss_names = {1: "GOLIATH AWAITS", 2: "HYDRA EMERGES", 3: "PHANTOM & NEMESIS"}
        sub = font2.render(boss_names.get(self._act, ""), True, (220, 80, 80))
        _center_blit(target, sub, 200)


class GameplayScene(Scene):
    """GAMEPLAY — main action scene. Delegates to GameplayRuntime.

    Runtime handles: bullets, enemies, waves, score, particles, HUD,
    boss transitions, collisions, hitstop, shake, slowmo.
    """

    def __init__(self, transition_to: "TransitionFn", act: int = 1,
                 audio: Optional["AudioEngine"] = None,
                 set_session_score: "Optional[Callable[[int], None]]" = None) -> None:
        self._transition_to = transition_to
        self._act = act
        self._set_session_score = set_session_score  # BLOQUE 58.46: score carry-over
        from src.ui.gameplay_runtime import GameplayRuntime
        self._rt = GameplayRuntime(transition_to, is_boss=False, act=act, audio=audio)

    def on_enter(self) -> None:
        # BLOQUE 73.7 fix: GameplayRuntime is NOT a Scene, so it never got
        # the `_game` back-reference that _register_with_back_ref() injects
        # into scenes. The runtime reads Game.bg_mode to choose its
        # background draw path, so without this line `bg_mode` was always
        # the default 1 and the BACKGROUND menu option had NO effect on
        # gameplay. Inject it before on_enter() so the very first frame
        # already draws the right background.
        self._rt._game = getattr(self, "_game", None)
        self._rt.on_enter()
        # BLOQUE 73.6: apply the user-chosen background variant (set on
        # the title screen via 1-4 / arrows). on_enter fires every time
        # the scene becomes active, so the latest choice always wins,
        # even when the user backed out of the pause menu or just changed
        # the variant in the title and stepped straight into gameplay.
        # The default is 3 = purple_dusk, matching the procedural
        # backdrop the user approved.
        game = getattr(self, "_game", None)
        if game is not None:
            from src.systems.parallax import _STRIP_VARIANT_THEMES
            idx = max(0, min(len(_STRIP_VARIANT_THEMES) - 1, game.bg_variant_idx))
            if self._rt._parallax_bg is not None:
                self._rt._parallax_bg.set_theme(_STRIP_VARIANT_THEMES[idx])
        # BLOQUE 58.45: switch to the gameplay soundtrack (loop).
        # BLOQUE 58.6x: don't restart if already playing. on_enter fires
        # every time we return to gameplay (after sub-boss kill, after
        # boss death before act_cleared, etc.). Restarting the BGM every
        # time was audible to the user. With force=False the music
        # continues seamlessly through transitions.
        from src.audio import music
        if music.get_current_track() != "gameplay":
            music.play_gameplay_music(force=True)
        # BLOQUE 58.59: voice clip removed per user request (was "Gameplay")

    def on_exit(self) -> None:
        # BLOQUE 58.46: push the player's accumulated score to the game
        # session so the boss / act_cleared scene can keep it.
        if self._set_session_score is not None:
            self._set_session_score(self._rt._scoring.score)
        self._rt.on_exit()

    def update(self, dt: float) -> None:
        # BLOQUE 76: the filtered copy joins the BGM as soon as the
        # background generation finishes, so the pause swap is instant.
        # One flag check per frame.
        from src.audio import music
        music.update()
        self._rt.update(dt)

    def draw(self, target: pygame.Surface) -> None:
        self._rt.draw(target)

    def get_pause_stats(self) -> dict:
        """BLOQUE 58.14: forward to the runtime so PauseScene can read live stats."""
        return self._rt.get_pause_stats()

    def enable_procedural_patterns(
        self, seed: int = 42, floor: int = 1, spawn_interval: float = 4.0,
    ) -> None:
        """BLOQUE 58.8: forward to the runtime to enable procedural patterns."""
        self._rt.enable_procedural_patterns(
            seed=seed, floor=floor, spawn_interval=spawn_interval,
        )


# ---------------------------------------------------------------------------
# BLOQUE 81: the warning screens show the REAL enemy
# ---------------------------------------------------------------------------
# The red alarm used to draw a red rectangle with a white eye, and the yellow
# alarm a hand-made polygon: neither was the thing the player was about to
# fight. Both now draw the real art, enlarged with an INTEGER scale
# (nearest-neighbour) so the pixels stay square and the 8-bit look survives.
#
# And only as a SILHOUETTE: one flat colour per screen, very dark, so the
# figure reads as a shape coming out of the alarm instead of a picture.
BOSS_INTRO_ART_SCALE = 2        # GOLIATH's 96x80 canvas -> 192x160
SUB_BOSS_INTRO_SPRITE = "sub_boss_down.png"   # the Wolfen's own art, nose down
SUB_BOSS_INTRO_SCALE = 5        # 27x23 -> 135x115
SUB_BOSS_INTRO_SCRATCH = 256    # the fallback's scratch, at the enlarged size
SUB_BOSS_INTRO_WEAVE_PX = 6     # the "frenetic" sway of the preview
SUB_BOSS_INTRO_WEAVE_HZ = 2.0
SUB_BOSS_INTRO_HALO_W = 160     # the yellow ring around the enlarged ship
SUB_BOSS_INTRO_HALO_H = 136
# Very dark on purpose: darker than the darkest phase of each background, so
# the shape never dissolves into it.
BOSS_INTRO_SILHOUETTE = (32, 0, 0)        # very dark red
SUB_BOSS_INTRO_SILHOUETTE = (45, 34, 0)   # very dark yellow


def _silhouette(surface: pygame.Surface,
                color: tuple[int, int, int]) -> pygame.Surface:
    """The SHAPE of `surface`, flat in `color`.

    Every pixel that is more than half opaque becomes `color`; the rest
    becomes transparent. That is the whole figure: no shading, no palette,
    no inner detail -- which is what a warning screen shows.
    """
    mask = pygame.mask.from_surface(surface, 127)
    return mask.to_surface(setcolor=(*color, 255), unsetcolor=(0, 0, 0, 0))


class BossIntroScene(Scene):
    """BOSS_INTRO — RED ALARM warning, 4-6s animated intro (BLOQUE 50).

    The whole scene pulses bright red like a fire alarm. The "WARNING"
    text is rendered in big red letters, flashes at alarm frequency, and
    a scanline / diagonal-stripe pattern overlays the screen to make it
    feel like an emergency klaxon.

    Phases (4.5s total):
      0.0 - 0.3s : White flash burst, then red flash
      0.3 - 1.5s : "!! WARNING !!" text grows + flashes red
      1.5 - 3.5s : Boss portrait slides down from top with red glow
      3.5 - 4.5s : Pulsing red, boss locked in
    """

    def __init__(self, transition_to: TransitionFn, boss_name: str = "BOSS",
                 audio: Optional["AudioEngine"] = None) -> None:
        self._transition_to = transition_to
        self._boss_name = boss_name
        self._audio = audio
        self._t: float = 0.0
        self._duration: float = 4.5
        # BLOQUE 81: the enlarged frames, by clip frame index.
        self._art_cache: dict[int, pygame.Surface] = {}

    def on_enter(self) -> None:
        self._t = 0.0
        # BLOQUE 58.23: reuse the game's existing audio engine.
        # The previous code did `AudioEngine()` here, which calls
        # `_prebake_all()` and re-renders EVERY SFX + BGM from scratch.
        # That took ~1.2s, blocking the game loop right at the
        # moment the wave cleared and the boss intro was supposed
        # to start. Using the shared engine is O(1) instead.
        audio = self._audio
        if audio is None:
            # Fallback: construct one if no shared engine was passed
            # (keeps backward-compat for any callers that don't pass audio).
            try:
                from src.audio.synth import AudioEngine
                audio = AudioEngine()
            except Exception:
                return
        try:
            audio.play_sfx("boss_warning", volume=0.9)
        except Exception:
            pass

    def update(self, dt: float) -> None:
        self._t += dt
        for event in pygame.event.get(pygame.KEYDOWN):
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self._transition_to(GameState.BOSS_FIGHT)
        if self._t >= self._duration:
            self._transition_to(GameState.BOSS_FIGHT)

    def _boss_art(self) -> Optional[pygame.Surface]:
        """BLOQUE 81: one frame of the boss's own idle clip, enlarged.

        None when this boss ships no art (only GOLIATH does) or the
        manifest cannot be read: the caller then falls back to the BLOQUE
        50 placeholder, so a build without the assets still draws a
        warning instead of nothing.

        The frames are cached by index: the clip is 10 frames and the
        enlargement is an integer nearest-neighbour scale, so the pixels
        are the game's own, only bigger.
        """
        if self._boss_name.upper() != "GOLIATH":
            return None
        player = get_clip_player()
        if player is None or "phase1_idle" not in player.set.clips:
            return None
        frame = player.frame_at("phase1_idle", self._t)
        cached = self._art_cache.get(frame)
        if cached is not None:
            return cached
        raw = player.surface("phase1_idle", frame)
        if raw is None:
            return None
        art = _silhouette(
            pygame.transform.scale(
                raw,
                (raw.get_width() * BOSS_INTRO_ART_SCALE,
                 raw.get_height() * BOSS_INTRO_ART_SCALE),
            ),
            BOSS_INTRO_SILHOUETTE,
        )
        self._art_cache[frame] = art
        return art

    def draw(self, target: pygame.Surface) -> None:
        w, h = target.get_size()
        # Phase 1: white flash burst (first 0.2s)
        if self._t < 0.2:
            target.fill((255, 255, 255))
            return
        # BLOQUE 50: fast alarm pulse (8 Hz — twice the old 6 Hz feel)
        pulse = 0.5 + 0.5 * math.sin(self._t * 8.0)
        # BLOQUE 50: deep red background that intensifies with the pulse
        bg_r = int(60 + pulse * 80)   # 60-140 (was 40-70)
        bg_g = int(0)
        bg_b = int(0)
        target.fill((bg_r, bg_g, bg_b))
        # BLOQUE 50: alarm diagonal stripes overlay (subtle, alarm-style)
        stripe_alpha = int(30 + pulse * 30)
        stripe = pygame.Surface((w, h), pygame.SRCALPHA)
        stripe_spacing = 12
        for y in range(-h, h * 2, stripe_spacing * 2):
            pygame.draw.line(stripe, (255, 60, 60, stripe_alpha),
                             (0, y), (w, y + 40), 2)
        target.blit(stripe, (0, 0))
        # BLOQUE 81: the portrait is drawn BEFORE the title, so the
        # boss slides in behind the WARNING instead of over it.
        # Phase 3: Boss portrait slides down from top (1.0s+)
        if self._t > 0.8:
            boss_size = 36
            # Slide in: y starts at -boss_size, settles at 180
            target_y = 180
            start_y = -boss_size
            t_slide = min(1.0, (self._t - 0.8) / 0.8)
            t_eased = 1.0 - (1.0 - t_slide) ** 3  # ease-out
            boss_y = int(start_y + (target_y - start_y) * t_eased)
            boss_x = w // 2
            art = self._boss_art()
            if art is not None:
                # BLOQUE 81: the real boss, playing its own idle clip.
                target.blit(art, (boss_x - art.get_width() // 2,
                                  boss_y - art.get_height() // 2))
            else:
                # No art for this boss, or the assets are not bundled: the
                # BLOQUE 50 placeholder, unchanged.
                # BLOQUE 50: bigger red glow under boss (pulsing)
                glow_size = boss_size + 20
                glow = pygame.Surface((glow_size, glow_size), pygame.SRCALPHA)
                pygame.draw.rect(glow, (255, 40, 40, 80 + int(60 * pulse)),
                                 (0, 0, glow_size, glow_size), border_radius=4)
                target.blit(glow, (boss_x - glow_size // 2, boss_y - glow_size // 2))
                # Boss body (darker red — almost black-red)
                boss_rect = pygame.Rect(boss_x - boss_size // 2, boss_y - boss_size // 4,
                                        boss_size, boss_size // 2)
                pygame.draw.rect(target, (140, 30, 30), boss_rect)
                # Inner darker rectangle
                inner = boss_rect.inflate(-max(2, boss_size // 3), -max(1, boss_size // 6))
                pygame.draw.rect(target, (80, 20, 20), inner)
                # Boss eye (white, glowing red border)
                eye_w = 14
                eye_h = 3
                pygame.draw.rect(target, (255, 80, 80),
                                 (boss_x - eye_w // 2 - 1, boss_y - eye_h // 2 - 1,
                                  eye_w + 2, eye_h + 2))
                pygame.draw.rect(target, (255, 255, 255),
                                 (boss_x - eye_w // 2, boss_y - eye_h // 2, eye_w, eye_h))
                # Phase border (bright red, flashing)
                border_color = (255, 40, 40) if pulse > 0.5 else (180, 20, 20)
                pygame.draw.rect(target, border_color, boss_rect, 1)
        # Phase 2: BIG RED WARNING text (slides + flashes)
        font = pygame.font.Font(None, 32)
        # Slide: text appears 0.2-1.0s
        text_alpha = min(1.0, max(0.0, (self._t - 0.2) / 0.4))
        # BLOQUE 50: red WARNING with boss name on second line
        warning_text = "!! WARNING !!"
        # BLOQUE 50: alarm flash — text toggles between bright red and dim red
        if int(self._t * 6) % 2 == 0:
            text_color = (255, 60, 60)
            glow_color = (200, 30, 30)
        else:
            text_color = (200, 30, 30)
            glow_color = (120, 20, 20)
        warn_surf = font.render(warning_text, True, text_color)
        warn_surf.set_alpha(int(255 * text_alpha))
        # Outer red glow (multi-layer)
        for i, alpha_mul in enumerate([0.7, 0.4, 0.2]):
            glow_surf = font.render(warning_text, True, glow_color)
            glow_surf.set_alpha(int(120 * alpha_mul * text_alpha))
            off = i + 1
            for ox, oy in [(-off, 0), (off, 0), (0, -off), (0, off)]:
                target.blit(glow_surf,
                            (w // 2 - warn_surf.get_width() // 2 + ox,
                             60 - warn_surf.get_height() // 2 + oy))
        target.blit(warn_surf,
                    (w // 2 - warn_surf.get_width() // 2,
                     60 - warn_surf.get_height() // 2))
        # Boss name (under the WARNING, in white with red glow)
        font_name = pygame.font.Font(None, 16)
        name_surf = font_name.render(self._boss_name, True, (255, 240, 220))
        name_surf.set_alpha(int(255 * text_alpha))
        # Red name glow
        for ox, oy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            g = font_name.render(self._boss_name, True, (255, 60, 60))
            g.set_alpha(int(100 * text_alpha))
            target.blit(g, (w // 2 - name_surf.get_width() // 2 + ox,
                            90 + oy))
        target.blit(name_surf, (w // 2 - name_surf.get_width() // 2, 90))
        # Bottom: "INCOMING HOSTILE" subtitle (red, blinking)
        font2 = pygame.font.Font(None, 12)
        sub = font2.render("!! INCOMING HOSTILE !!", True, (255, 80, 80))
        if int(self._t * 4) % 2 == 0 and self._t > 0.5:
            _center_blit(target, sub, 284)
        # Progress bar (fills over duration, red)
        bar_w = 200
        bar_h = 4
        bar_x = (w - bar_w) // 2
        bar_y = 320
        pygame.draw.rect(target, (80, 20, 20), (bar_x, bar_y, bar_w, bar_h), 1)
        progress = min(1.0, self._t / self._duration)
        pygame.draw.rect(target, (255, 60, 60),
                         (bar_x + 1, bar_y + 1, int(bar_w * progress) - 2, bar_h - 2))
        # "PRESS ENTER TO SKIP" hint
        if self._t > 1.0:
            font3 = pygame.font.Font(None, 10)
            hint = font3.render("PRESS ENTER TO SKIP", True, (200, 160, 160))
            _center_blit(target, hint, 340)


class SubBossIntroScene(Scene):
    """SUB_BOSS_INTRO — BLOQUE 50: YELLOW WARNING intro for the mid-wave
    sub-boss. Same structure as BossIntroScene but with a yellow/amber
    palette and shorter duration (2.5s). The sub-boss is fast, hard to
    hit, and shoots a lot — the warning tells the player "incoming
    threat, but not as bad as a real boss".
    """

    def __init__(self, transition_to: TransitionFn,
                 audio: Optional["AudioEngine"] = None) -> None:
        self._transition_to = transition_to
        self._audio = audio
        self._t: float = 0.0
        self._duration: float = 5.0  # BLOQUE 58.7x: even longer so the
                                       # player has time to react + position
                                       # themselves before the dart spawns.
        # BLOQUE 81: the enlarged ship art, loaded once.
        self._ship_art_cache: Optional[pygame.Surface] = None

    def on_enter(self) -> None:
        self._t = 0.0
        # BLOQUE 58.23: reuse the shared audio engine (see BossIntroScene).
        # Creating a new AudioEngine() here would re-bake all SFX + BGM
        # (~1.2s freeze) right when the sub-boss warning is supposed
        # to start playing.
        audio = self._audio
        if audio is None:
            try:
                from src.audio.synth import AudioEngine
                audio = AudioEngine()
            except Exception:
                return
        try:
            audio.play_sfx("boss_warning", volume=0.9)  # BLOQUE 58.6y: louder so the warning is obvious
        except Exception:
            pass

    def update(self, dt: float) -> None:
        self._t += dt
        # BLOQUE 58.7ab: ENTER/SPACE skip removed — the sub-boss warning
        # must play for the full 5s duration so the player can NOT
        # accidentally skip it. Player must wait.
        if self._t >= self._duration:
            self._transition_to(GameState.GAMEPLAY)

    def _draw_sub_boss(self, target: pygame.Surface, cx: int, cy: int) -> None:
        """BLOQUE 81: the sub-boss ship as a flat, very dark silhouette.

        `Assets/sprites/sub_boss_down.png` is the Wolfen's art, nose down
        -- the way the ship enters the screen. Only its SHAPE is drawn:
        one flat colour, no shading, no palette.

        If the art is missing from the build, the ship the game draws by
        code takes its place and is flattened the same way: a warning
        screen must never show nothing.
        """
        art = self._ship_art()
        if art is None:
            art = self._drawn_ship()
        target.blit(art, (cx - art.get_width() // 2,
                          cy - art.get_height() // 2))

    def _ship_art(self) -> Optional[pygame.Surface]:
        """The enlarged PNG as a flat silhouette, built once."""
        if self._ship_art_cache is not None:
            return self._ship_art_cache
        raw = _load_sprite(SUB_BOSS_INTRO_SPRITE)
        if raw is None:
            return None
        art = _silhouette(
            pygame.transform.scale(
                raw,
                (raw.get_width() * SUB_BOSS_INTRO_SCALE,
                 raw.get_height() * SUB_BOSS_INTRO_SCALE),
            ),
            SUB_BOSS_INTRO_SILHOUETTE,
        )
        self._ship_art_cache = art
        return art

    def _drawn_ship(self) -> pygame.Surface:
        """The fallback: the ship the game draws by code, flattened."""
        from src.entities.enemies.enemy import ENEMY_CONFIGS, EnemyKind
        from src.ui.sub_boss_art import draw_sub_boss_sprite

        cfg = ENEMY_CONFIGS[EnemyKind.SUB_BOSS]
        scratch = pygame.Surface(
            (SUB_BOSS_INTRO_SCRATCH, SUB_BOSS_INTRO_SCRATCH), pygame.SRCALPHA)
        scratch.fill((0, 0, 0, 0))
        half = SUB_BOSS_INTRO_SCRATCH // 2
        draw_sub_boss_sprite(
            scratch, half, half,
            cfg.width * SUB_BOSS_INTRO_SCALE,
            cfg.height * SUB_BOSS_INTRO_SCALE,
            self._t,
        )
        return _silhouette(scratch, SUB_BOSS_INTRO_SILHOUETTE)

    def draw(self, target: pygame.Surface) -> None:
        w, h = target.get_size()
        # White flash for the first 0.15s
        if self._t < 0.15:
            target.fill((255, 255, 255))
            return
        # Yellow background, gentler pulse than boss (5 Hz)
        pulse = 0.5 + 0.5 * math.sin(self._t * 5.0)
        bg_r = int(60 + pulse * 50)
        bg_g = int(50 + pulse * 30)
        bg_b = int(0)
        target.fill((bg_r, bg_g, bg_b))
        # Yellow diagonal stripes (subtler than boss red)
        stripe_alpha = int(20 + pulse * 20)
        stripe = pygame.Surface((w, h), pygame.SRCALPHA)
        for y in range(-h, h * 2, 14):
            pygame.draw.line(stripe, (255, 200, 60, stripe_alpha),
                             (0, y), (w, y + 40), 2)
        target.blit(stripe, (0, 0))
        # WARNING text — yellow, flashing
        font = pygame.font.Font(None, 28)
        text_alpha = min(1.0, max(0.0, (self._t - 0.15) / 0.4))
        if int(self._t * 5) % 2 == 0:
            text_color = (255, 220, 80)
            glow_color = (200, 160, 40)
        else:
            text_color = (200, 160, 40)
            glow_color = (140, 110, 20)
        warn_surf = font.render("! WARNING !", True, text_color)
        warn_surf.set_alpha(int(255 * text_alpha))
        # Yellow glow
        for off in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            g = font.render("! WARNING !", True, glow_color)
            g.set_alpha(int(120 * text_alpha))
            target.blit(g, (w // 2 - warn_surf.get_width() // 2 + off[0],
                            80 - warn_surf.get_height() // 2 + off[1]))
        target.blit(warn_surf,
                    (w // 2 - warn_surf.get_width() // 2,
                     80 - warn_surf.get_height() // 2))
        # Sub-boss label below WARNING
        font_sub = pygame.font.Font(None, 14)
        sub = font_sub.render("HOSTILE FRENETIC", True, (255, 230, 140))
        sub.set_alpha(int(255 * text_alpha))
        _center_blit(target, sub, 110)
        # BLOQUE 81: the sub-boss's own ship art (the Wolfen, nose down).
        if self._t > 0.4:
            ship_y_target = 200
            t_slide = min(1.0, (self._t - 0.4) / 0.5)
            t_eased = 1.0 - (1.0 - t_slide) ** 3
            ship_y = int(-30 + (ship_y_target - -30) * t_eased)
            # Small animation: the ship sways like the frenetic target it
            # is, on top of the bob / engine / eye pulses it already has.
            weave = int(round(math.sin(self._t * SUB_BOSS_INTRO_WEAVE_HZ
                                       * 2.0 * math.pi)
                              * SUB_BOSS_INTRO_WEAVE_PX))
            ship_x = w // 2 + weave
            # Yellow halo around the enlarged ship
            halo = pygame.Surface((SUB_BOSS_INTRO_HALO_W, SUB_BOSS_INTRO_HALO_H),
                                  pygame.SRCALPHA)
            halo_alpha = 60 + int(40 * pulse)
            pygame.draw.ellipse(halo, (255, 200, 80, halo_alpha),
                                (0, 0, SUB_BOSS_INTRO_HALO_W,
                                 SUB_BOSS_INTRO_HALO_H), 1)
            target.blit(halo, (ship_x - SUB_BOSS_INTRO_HALO_W // 2,
                               ship_y - SUB_BOSS_INTRO_HALO_H // 2))
            self._draw_sub_boss(target, ship_x, ship_y)
        # Progress bar (yellow, fills faster)
        bar_w = 200
        bar_h = 3
        bar_x = (w - bar_w) // 2
        bar_y = 320
        pygame.draw.rect(target, (100, 80, 30), (bar_x, bar_y, bar_w, bar_h), 1)
        progress = min(1.0, self._t / self._duration)
        pygame.draw.rect(target, (255, 220, 80),
                         (bar_x + 1, bar_y + 1, int(bar_w * progress) - 2, bar_h - 2))
        # "PRESS ENTER TO SKIP" hint
        if self._t > 0.5:
            font3 = pygame.font.Font(None, 10)
            hint = font3.render("PRESS ENTER TO SKIP", True, (220, 200, 140))
            _center_blit(target, hint, 340)


class BossFightScene(Scene):
    """BOSS_FIGHT — boss arena. Delegates to GameplayRuntime in boss mode."""

    def __init__(self, transition_to: "TransitionFn", act: int = 1,
                 audio: Optional["AudioEngine"] = None,
                 get_session_score: "Optional[Callable[[], int]]" = None,
                 set_session_score: "Optional[Callable[[int], None]]" = None,
                 boss_id: Optional["BossId"] = None) -> None:
        self._transition_to = transition_to
        self._act = act
        # BLOQUE 58.46: callbacks for the cross-scene session score.
        self._get_session_score = get_session_score
        self._set_session_score = set_session_score
        from src.ui.gameplay_runtime import GameplayRuntime
        self._rt = GameplayRuntime(transition_to, is_boss=True, act=act, audio=audio,
                                    boss_id=boss_id)

    def on_enter(self) -> None:
        # BLOQUE 73.6: apply the user-chosen background variant before
        # any runtime tick draws a frame, so the boss arena shows the
        # variant selected on the title (or the default purple_dusk if
        # --boss skipped the title).
        game = getattr(self, "_game", None)
        if game is not None:
            from src.systems.parallax import _STRIP_VARIANT_THEMES
            idx = max(0, min(len(_STRIP_VARIANT_THEMES) - 1, game.bg_variant_idx))
            bg = getattr(self._rt, "_bg", None)
            if bg is not None:
                bg.set_theme(_STRIP_VARIANT_THEMES[idx])
        # BLOQUE 76: the RUNTIME needs the back-reference too, not only
        # the scene. GameplayRuntime is not a Scene, so the injection that
        # `_register_with_back_ref` does for scenes never reached it --
        # the same trap BLOQUE 73.6 fixed for the gameplay scene, still
        # open on the boss path. Today it is harmless (the boss draw
        # ignores bg_mode); the day the boss path reads ANY field of the
        # Game, `--boss` and the normal flow would diverge.
        self._rt._game = game  # type: ignore[attr-defined]
        self._rt.on_enter()
        # BLOQUE 58.46: override the fresh scoring system with the player's
        # accumulated score from gameplay so the HUD doesn't reset to 0.
        if self._get_session_score is not None:
            self._rt._scoring.score = self._get_session_score()
        # BLOQUE 58.45/53: gameplay music keeps playing through boss fights.
        # Now `play_gameplay_music` is idempotent — it won't restart the
        # track if it's already the current track.
        from src.audio import music
        if music.get_current_track() != "gameplay":
            music.play_gameplay_music(force=True)
        # BLOQUE 58.59: voice clip removed per user request (was "Jefe")

    def on_exit(self) -> None:
        # BLOQUE 58.46: push the boss score back to the session so the
        # GAME_OVER / ACT_CLEARED scenes can read the right number.
        if self._set_session_score is not None:
            self._set_session_score(self._rt._scoring.score)
        self._rt.on_exit()

    def update(self, dt: float) -> None:
        # BLOQUE 58.47: do NOT drain events here. The runtime handles ESC
        # and ALL other inputs (LSHIFT, B, etc.) via its own event loop.
        # Previously this scene called `pygame.event.get(KEYDOWN)` to handle
        # ESC, which CONSUMED the entire event queue before the runtime saw
        # it — so B (missile) and LSHIFT (propulsion) silently failed in
        # the boss. Symptom: "solo dash funciona, ni misiles ni propulsor".
        # BLOQUE 76: the boss arena plays the same gameplay BGM, so the
        # filtered copy has to be able to join here too.
        from src.audio import music
        music.update()
        self._rt.update(dt)

    def draw(self, target: pygame.Surface) -> None:
        self._rt.draw(target)

    def get_pause_stats(self) -> dict:
        """BLOQUE 58.14: forward to the runtime so PauseScene can read live stats."""
        return self._rt.get_pause_stats()


class ActClearedScene(Scene):
    """ACT_CLEARED — act boss defeated, +25000 pts, act transition."""

    # BLOQUE 58.46: bonus added to the session score when an act is cleared.
    ACT_CLEAR_BONUS: int = 25000

    def __init__(self, transition_to: TransitionFn,
                 get_session_score: "Optional[Callable[[], int]]" = None,
                 set_session_score: "Optional[Callable[[int], None]]" = None) -> None:
        self._transition_to = transition_to
        self._t: float = 0.0
        self._duration: float = 4.0
        # BLOQUE 58.46: when this scene starts, add the clear bonus to the
        # session score so it carries over to the next act.
        self._get_session_score = get_session_score
        self._set_session_score = set_session_score

    def on_enter(self) -> None:
        self._t = 0.0
        # BLOQUE 58.46: commit the act-clear bonus to the session score.
        if (self._get_session_score is not None
                and self._set_session_score is not None):
            self._set_session_score(
                self._get_session_score() + self.ACT_CLEAR_BONUS,
            )
        # BLOQUE 58.59: voice clip removed per user request (was "Acto completado")
        from src.audio import music
        # (no voice call; gameplay music keeps playing through the cleared screen)

    def update(self, dt: float) -> None:
        self._t += dt
        if self._t >= self._duration:
            self._transition_to(GameState.ACT_INTRO)
        for event in pygame.event.get(pygame.KEYDOWN):
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self._transition_to(GameState.ACT_INTRO)

    def draw(self, target: pygame.Surface) -> None:
        target.fill((0, 0, 0))
        # 28px fits "ACT CLEARED!" (12 chars) in 240px
        font = pygame.font.Font(None, 28)
        text = font.render("ACT CLEARED!", True, (255, 220, 100))
        _center_blit(target, text, 100)
        font2 = pygame.font.Font(None, 18)
        sub = font2.render("+25000 PTS", True, (255, 180, 40))
        _center_blit(target, sub, 200)


class GameOverScene(Scene):
    """GAME_OVER — 0 lives, end of run."""

    def __init__(self, transition_to: TransitionFn,
                 get_session_score: "Optional[Callable[[], int]]" = None,
                 set_session_score: "Optional[Callable[[int], None]]" = None) -> None:
        self._transition_to = transition_to
        self._t: float = 0.0
        self._duration: float = 5.0
        # BLOQUE 58.46: keep a snapshot of the final score for the display
        # and reset the session score so the next run starts at 0.
        self._get_session_score = get_session_score
        self._set_session_score = set_session_score
        self._final_score: int = 0

    def on_enter(self) -> None:
        self._t = 0.0
        # BLOQUE 58.46: snapshot the final score for display, then reset
        # the session so the next run starts fresh.
        if self._get_session_score is not None:
            self._final_score = self._get_session_score()
        if self._set_session_score is not None:
            self._set_session_score(0)

    def update(self, dt: float) -> None:
        self._t += dt
        if self._t >= self._duration:
            self._transition_to(GameState.TITLE)
        for event in pygame.event.get(pygame.KEYDOWN):
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self._transition_to(GameState.TITLE)

    def draw(self, target: pygame.Surface) -> None:
        target.fill((40, 0, 0))
        # 32px fits "GAME OVER" (9 chars) in 240px
        font = pygame.font.Font(None, 32)
        text = font.render("GAME OVER", True, (255, 60, 40))
        _center_blit(target, text, 140)
        # BLOQUE 58.46: show the player's final score so they know what
        # they scored before dying.
        font2 = pygame.font.Font(None, 18)
        score_text = font2.render(
            f"FINAL SCORE: {self._final_score:06d}", True, (255, 200, 80),
        )
        _center_blit(target, score_text, 200)


class VictoryScene(Scene):
    """VICTORY — final boss defeated, runs after NEMESIS dies."""

    def __init__(self, transition_to: TransitionFn) -> None:
        self._transition_to = transition_to
        self._t: float = 0.0
        self._duration: float = 6.0

    def on_enter(self) -> None:
        self._t = 0.0

    def update(self, dt: float) -> None:
        self._t += dt
        if self._t >= self._duration:
            self._transition_to(GameState.CREDITS)

    def draw(self, target: pygame.Surface) -> None:
        target.fill((40, 30, 0))
        # 40px fits "VICTORY!" (8 chars) in 240px
        font = pygame.font.Font(None, 40)
        text = font.render("VICTORY!", True, (255, 220, 100))
        _center_blit(target, text, 140)


class CreditsScene(Scene):
    """CREDITS — final roll, "PRESS ENTER FOR TITLE"."""

    def __init__(self, transition_to: TransitionFn) -> None:
        self._transition_to = transition_to
        self._t: float = 0.0

    def update(self, dt: float) -> None:
        self._t += dt
        for event in pygame.event.get(pygame.KEYDOWN):
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self._transition_to(GameState.TITLE)

    def draw(self, target: pygame.Surface) -> None:
        target.fill((0, 0, 0))
        # Title (small)
        title_font = pygame.font.Font(None, 20)
        title = title_font.render("VOID HUNTER", True, (255, 220, 100))
        _center_blit(target, title, 30)
        # Body — wrap to fit 240px
        body_font = pygame.font.Font(None, 12)
        body_lines = [
            "A shmup by Lerius",
            "",
            "Built on Pygame 2.6 + Python 3.11",
            "120 FPS lock",
            "Zero external deps",
            "(numpy/scipy prohibited)",
            "",
            "Thanks to: Cave, Touhou, Ikaruga,",
            "DoDonPachi, Gradius, R-Type,",
            "Metal Slug, Devil May Cry",
            "",
            f"Run time: {int(self._t)}s",
            "",
            "PRESS ENTER FOR TITLE",
        ]
        y = 70
        for line in body_lines:
            text = body_font.render(line, True, (200, 200, 220))
            _center_blit(target, text, y)
            y += 16


class PauseScene(Scene):
    """BLOQUE 58.41: PAUSE overlay with interactive control reference.

    BLOQUE 58.14: now also shows
      - 8-frame rotating player ship sprite (left side, spinning)
      - Player stats panel (right side): HP bar, lives, bombs, dash heat,
        gold rings, score.

    Layout (centered on screen):
      - "PAUSED" header at top
      - Ship + stats row (BLOQUE 58.14)
      - Control reference panel below (categorized)
      - "ESC to resume" footer
    """

    # 8-frame rotating ship sprite filenames (BLOQUE 58.14). AI-generated
    # PNGs, 16x16 each, transparent BG. Full turntable (0..315 deg / 45 deg
    # steps). Loaded once into `_player_rotation_frames` on first draw.
    PLAYER_ROTATION_FRAMES = (
        "frame_00.png", "frame_01.png", "frame_02.png", "frame_03.png",
        "frame_04.png", "frame_05.png", "frame_06.png", "frame_07.png",
    )
    PLAYER_ROTATION_DIR = "player_rotation"
    PLAYER_ROTATION_FPS = 6.0   # one full turn every ~1.33s

    # BLOQUE 58.14: 5 selectable player ships, each with 5 animations
    # × 8 frames. Assets/sprites/player_ships/ship_NN/{anim}/frame_NN.png.
    PLAYER_SHIP_IDS: tuple = (1, 2, 3, 4, 5)
    PLAYER_SHIP_ANIMATIONS: tuple = (
        "rotating", "idle", "propulsion", "charging", "damage",
    )
    # Default ship + animation shown in the pause screen
    DEFAULT_SHIP_ID: int = 1
    DEFAULT_SHIP_ANIMATION: str = "rotating"

    def __init__(self, transition_to: TransitionFn,
                 get_pause_stats: Optional[Callable[[], dict]] = None) -> None:
        self._transition_to = transition_to
        self._t: float = 0.0
        self._selected: int = 0  # for future interactive nav (BLOQUE 58.42)
        # BLOQUE 58.14: optional callback to read live player stats. May be
        # None (e.g. pause opened from non-gameplay scene) — we fall back
        # to an empty dict so the panel renders without error.
        self._get_pause_stats: Optional[Callable[[], dict]] = get_pause_stats
        # Cached rotation frames (loaded lazily on first draw)
        self._player_rotation_frames: list[pygame.Surface] = []
        self._player_rotation_dir: Optional[Path] = None
        # BLOQUE 58.14: ship selector (1..5) and animation selector.
        # Updated via LEFT/RIGHT (ship) and UP/DOWN (anim) during pause.
        self._ship_id: int = self.DEFAULT_SHIP_ID
        self._ship_anim: str = self.DEFAULT_SHIP_ANIMATION
        # Cached ship frames: dict[anim] -> list[8 surfaces]
        self._ship_frames: dict[str, list[pygame.Surface]] = {}

    def _ensure_player_rotation_loaded(self) -> None:
        """BLOQUE 58.14: load the 8 rotating-ship frames (legacy, single ship)."""
        if self._player_rotation_frames:
            return
        sprites_dir = _find_sprites_dir()
        if sprites_dir is None:
            return
        rot_dir = sprites_dir / self.PLAYER_ROTATION_DIR
        if not rot_dir.is_dir():
            return
        self._player_rotation_dir = rot_dir
        for name in self.PLAYER_ROTATION_FRAMES:
            path = rot_dir / name
            if not path.is_file():
                continue
            try:
                surf = pygame.image.load(str(path)).convert_alpha()
                self._player_rotation_frames.append(surf)
            except pygame.error:
                pass

    def _ensure_ship_frames_loaded(self) -> None:
        """BLOQUE 58.14: load the 5x8 frames for the current ship."""
        cache_key = f"ship_0{self._ship_id}"
        if cache_key in self._ship_frames:
            return
        sprites_dir = _find_sprites_dir()
        if sprites_dir is None:
            return
        ship_dir = sprites_dir / "player_ships" / cache_key
        if not ship_dir.is_dir():
            return
        frames: dict[str, list[pygame.Surface]] = {}
        for anim in self.PLAYER_SHIP_ANIMATIONS:
            anim_dir = ship_dir / anim
            anim_frames: list[pygame.Surface] = []
            if anim_dir.is_dir():
                for i in range(8):
                    p = anim_dir / f"frame_{i:02d}.png"
                    if p.is_file():
                        try:
                            anim_frames.append(
                                pygame.image.load(str(p)).convert_alpha()
                            )
                        except pygame.error:
                            pass
            frames[anim] = anim_frames
        self._ship_frames[cache_key] = frames

    def on_enter(self) -> None:
        self._t = 0.0
        # BLOQUE 58.14: keep the gameplay BGM playing but LOWPASS-FILTERED
        # (sounds like "music in the next room" — muffled through a wall).
        # The filtered file is generated lazily on first pause; subsequent
        # pauses swap instantly via the cached file.
        from src.audio import music
        ok = music.enter_pause_lowpass()
        if not ok:
            # Fallback: if lowpass unavailable (numpy missing, no BGM, etc.)
            # just keep the original BGM playing as a graceful degradation.
            pass

    def on_exit(self) -> None:
        # BLOQUE 58.14: leaving pause = swap back to the unfiltered BGM at
        # the saved position (no audible gap, no restart from 0).
        from src.audio import music
        ok = music.exit_pause_lowpass()
        if not ok:
            # Fallback: if exit_pause_lowpass failed (e.g. enter was never
            # called, or the BGM channel was stolen), DO NOT restart the
            # music — just leave whatever is currently playing alone. The
            # user would rather hear the filtered version end abruptly
            # than have the song restart from 0.
            try:
                with open("logs/_audio_status.log", "a", encoding="utf-8") as _f:
                    _f.write("PauseScene.on_exit: exit_pause_lowpass returned False; NOT restarting music\n")
            except Exception:
                pass
            # Last resort: make sure the BGM channel isn't playing the
            # filtered overlay anymore. We just stop the filtered channel
            # if it's still around — the BGM channel will resume on its
            # own if it was paused, or stay playing if it wasn't.
            try:
                if music._filtered_channel is not None:
                    music._filtered_channel.stop()
                if music._bgm_channel is not None and music._is_paused:
                    music._bgm_channel.unpause()
                    music._is_paused = False
            except Exception:
                pass

    def update(self, dt: float) -> None:
        self._t += dt
        for event in pygame.event.get(pygame.KEYDOWN):
            if event.key == pygame.K_ESCAPE:
                self._transition_to(GameState.GAMEPLAY)  # will pop overlay
                return
            # C: CREDITS from pause (was on title)
            if event.key == pygame.K_c:
                self._transition_to(GameState.CREDITS)
                return
            # BLOQUE 58.14: ship selector (LEFT/RIGHT) and animation
            # selector (UP/DOWN). LEFT/RIGHT cycle through 5 ships.
            if event.key == pygame.K_RIGHT:
                idx = self.PLAYER_SHIP_IDS.index(self._ship_id)
                self._ship_id = self.PLAYER_SHIP_IDS[
                    (idx + 1) % len(self.PLAYER_SHIP_IDS)
                ]
                # Invalidate cache for this ship so it loads fresh
                self._ship_frames.pop(f"ship_0{self._ship_id}", None)
            elif event.key == pygame.K_LEFT:
                idx = self.PLAYER_SHIP_IDS.index(self._ship_id)
                self._ship_id = self.PLAYER_SHIP_IDS[
                    (idx - 1) % len(self.PLAYER_SHIP_IDS)
                ]
                self._ship_frames.pop(f"ship_0{self._ship_id}", None)
            # UP/DOWN cycle through the 5 animations
            elif event.key == pygame.K_UP:
                idx = self.PLAYER_SHIP_ANIMATIONS.index(self._ship_anim)
                self._ship_anim = self.PLAYER_SHIP_ANIMATIONS[
                    (idx - 1) % len(self.PLAYER_SHIP_ANIMATIONS)
                ]
            elif event.key == pygame.K_DOWN:
                idx = self.PLAYER_SHIP_ANIMATIONS.index(self._ship_anim)
                self._ship_anim = self.PLAYER_SHIP_ANIMATIONS[
                    (idx + 1) % len(self.PLAYER_SHIP_ANIMATIONS)
                ]

    def draw(self, target: pygame.Surface) -> None:
        # BLOQUE 58.14: full-opacity dim so the gameplay underneath is
        # hidden (otherwise the player's ship + bullets show through the
        # controls panel and look like they belong to the pause UI).
        dim = pygame.Surface(target.get_size(), pygame.SRCALPHA)
        dim.fill((0, 0, 0, 230))
        target.blit(dim, (0, 0))
        # PAUSED header
        font = pygame.font.Font(None, 36)
        text = font.render("PAUSED", True, (255, 240, 100))
        _center_blit(target, text, 16)
        # BLOQUE 58.14: rotating ship on the left, stats panel on the right
        self._draw_rotating_ship_and_stats(target)
        # Control reference panel (kept below the new ship/stats row)
        self._draw_controls_panel(target)
        # Footer
        font2 = pygame.font.Font(None, 12)
        footer = font2.render("ESC: resume  |  C: credits", True, (160, 160, 180))
        _center_blit(target, footer, INTERNAL_H - 16)

    def _draw_rotating_ship_and_stats(self, target: pygame.Surface) -> None:
        """BLOQUE 58.14: rotating player sprite (left) + stats panel (right).

        Uses the 5-ship sprite sheet system. LEFT/RIGHT cycles ships
        1..5, UP/DOWN cycles through the 5 animations (rotating/idle/
        propulsion/charging/damage).
        """
        # Lazy-load the ship frames for the current selection
        self._ensure_ship_frames_loaded()
        # Decide which frame based on time (8 FPS for all animations)
        frame_idx = int(self._t * 8.0) % 8
        ship_w, ship_h = 64, 64
        ship_x = 24
        ship_y = 70
        # Soft glow box behind the ship
        glow = pygame.Surface((ship_w + 12, ship_h + 12), pygame.SRCALPHA)
        pygame.draw.rect(glow, (30, 40, 80, 180), (0, 0, ship_w + 12, ship_h + 12),
                          border_radius=4)
        pygame.draw.rect(glow, (80, 100, 160, 200), (0, 0, ship_w + 12, ship_h + 12),
                          1, border_radius=4)
        target.blit(glow, (ship_x - 6, ship_y - 6))
        # Get the current frame from the 5x8 sheet
        cache_key = f"ship_0{self._ship_id}"
        frames_for_anim = self._ship_frames.get(cache_key, {}).get(self._ship_anim, [])
        if frames_for_anim:
            sprite = frames_for_anim[frame_idx]
            scaled = pygame.transform.scale(sprite, (ship_w, ship_h))
            target.blit(scaled, (ship_x, ship_y))
        else:
            # Fallback: draw a placeholder ship polygon
            cx, cy = ship_x + ship_w // 2, ship_y + ship_h // 2
            pygame.draw.polygon(target, (210, 230, 250), [
                (cx, cy - 20), (cx + 14, cy + 14), (cx, cy + 6), (cx - 14, cy + 14),
            ])
            pygame.draw.polygon(target, (255, 220, 140), [
                (cx, cy - 12), (cx + 6, cy - 4), (cx, cy + 4), (cx - 6, cy - 4),
            ])
        # Caption: "SHIP 03 — ROTATING" + LEFT/RIGHT/UP/DOWN hint
        cap_font = pygame.font.Font(None, 10)
        cap_str = f"SHIP {self._ship_id:02d}  {self._ship_anim.upper()}"
        cap = cap_font.render(cap_str, True, (140, 160, 200))
        target.blit(cap, (ship_x + (ship_w - cap.get_width()) // 2,
                          ship_y + ship_h + 4))
        hint = cap_font.render("</> ship  ^v anim", True, (100, 120, 160))
        target.blit(hint, (ship_x + (ship_w - hint.get_width()) // 2,
                            ship_y + ship_h + 16))
        # Right column: stats panel
        stats_x = 100
        stats_y = 70
        stats_w = INTERNAL_W - stats_x - 8
        # Read live stats (fallback to empty dict if no callback)
        stats: dict = {}
        if self._get_pause_stats is not None:
            try:
                stats = self._get_pause_stats() or {}
            except Exception:
                stats = {}
        self._draw_stats_panel(target, stats_x, stats_y, stats_w, 130, stats)

    def _draw_stats_panel(self, target: pygame.Surface,
                           x: int, y: int, w: int, h: int,
                           stats: dict) -> None:
        """BLOQUE 58.14: render the player's live stats as a 2-column grid.

        Left column (narrow): HP bar + dash heat bar + ring stack.
        Right column (narrow): lives, bombs, score (text only).
        The columns are placed side-by-side without overlap.
        """
        # Panel background
        panel = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(panel, (15, 15, 30, 180), (0, 0, w, h), border_radius=4)
        pygame.draw.rect(panel, (60, 60, 100, 200), (0, 0, w, h), 1, border_radius=4)
        target.blit(panel, (x, y))
        # Header
        head_font = pygame.font.Font(None, 12)
        head = head_font.render("SHIP STATUS", True, (180, 200, 240))
        target.blit(head, (x + 4, y + 4))
        pygame.draw.line(target, (100, 130, 180),
                          (x + 4, y + 4 + head.get_height() + 1),
                          (x + 4 + head.get_width(), y + 4 + head.get_height() + 1),
                          1)
        body_font = pygame.font.Font(None, 11)
        label_font = pygame.font.Font(None, 10)
        # Two columns, each ~half the panel width. Right column starts
        # at the midpoint and the left column is constrained to fit the
        # bars without spilling into the right column.
        col_w = (w - 12) // 2
        col_left_x = x + 4
        col_right_x = x + 4 + col_w + 4
        # Helper: render a label + value on a row
        def row(rx: int, ry: int, label: str, value: str,
                value_color: tuple[int, int, int] = (220, 220, 240)) -> None:
            ls = label_font.render(label, True, (160, 170, 200))
            vs = body_font.render(value, True, value_color)
            target.blit(ls, (rx, ry))
            target.blit(vs, (rx + ls.get_width() + 4, ry - 1))
        # ---- LEFT COLUMN: HP bar + HEAT bar + RINGS ----
        bar_x = col_left_x + 28
        bar_w = col_w - 32
        row_y = y + 22
        hp = int(stats.get("hp", 0))
        hp_max = max(1, int(stats.get("hp_max", 1)))
        hp_color = (100, 255, 140) if hp > hp_max * 0.5 else (
            (255, 200, 80) if hp > hp_max * 0.25 else (255, 90, 90))
        row(col_left_x, row_y, "HP", f"{hp}/{hp_max}", hp_color)
        self._draw_bar(target, bar_x, row_y, bar_w, 5,
                         hp / hp_max, hp_color)
        row_y += 14
        dh = float(stats.get("dash_heat", 0.0))
        dh_max = max(1.0, float(stats.get("dash_heat_max", 1.0)))
        dh_color = (255, 240, 100) if dh < dh_max * 0.75 else (255, 100, 80)
        row(col_left_x, row_y, "HEAT", f"{int(dh)}", dh_color)
        self._draw_bar(target, bar_x, row_y, bar_w, 5,
                         min(1.0, dh / dh_max), dh_color)
        row_y += 14
        # RINGS (gold ring stack) — drawn as 3 small RING SHAPES
        # (outer circle + inner cutout) so empty rings are visibly empty
        # rings, not just solid dots.
        rings = int(stats.get("gold_rings", 0))
        rings_color = (255, 220, 100)
        ring_label = label_font.render("RINGS", True, (160, 170, 200))
        ring_value = body_font.render(f"{rings}", True, rings_color)
        target.blit(ring_label, (col_left_x, row_y))
        target.blit(ring_value, (col_left_x + ring_label.get_width() + 4, row_y - 1))
        for i in range(3):
            cx = bar_x + i * 9
            cy = row_y + 4
            filled = i < min(rings, 3)
            if filled:
                # Filled ring: solid gold circle
                pygame.draw.circle(target, (255, 220, 100), (cx, cy), 3)
            else:
                # Empty ring: just an outline (no fill)
                pygame.draw.circle(target, (140, 150, 180), (cx, cy), 3, 1)
        row_y += 14
        # HP doubled badge
        if stats.get("hp_doubled"):
            tag = label_font.render("HP 2x", True, (255, 200, 80))
            target.blit(tag, (col_left_x, row_y))
        # ---- RIGHT COLUMN: lives, bombs, score ----
        rr_y = y + 22
        lives = int(stats.get("lives", 0))
        lives_max = int(stats.get("lives_max", 0))
        lives_color = (140, 220, 255) if lives > 0 else (255, 90, 90)
        # "VIDA 3/3" — value to the right of the label, ship icons go
        # BELOW the value so they don't overlap with the "3/3" text.
        label_surf = label_font.render("VIDA", True, (160, 170, 200))
        value_str = f"{lives}/{lives_max}"
        value_surf = body_font.render(value_str, True, lives_color)
        target.blit(label_surf, (col_right_x, rr_y))
        target.blit(value_surf, (col_right_x + label_surf.get_width() + 4, rr_y - 1))
        # Tiny ship icons for the lives count (right side, NOT overlapping)
        for i in range(min(lives, 3)):
            sx = col_right_x + col_w - 30 + i * 8
            pygame.draw.polygon(target, (140, 220, 255), [
                (sx, rr_y), (sx + 4, rr_y + 6), (sx, rr_y + 4), (sx - 4, rr_y + 6),
            ])
        rr_y += 14
        bombs = int(stats.get("bombs", 0))
        bombs_max = int(stats.get("bombs_max", 0))
        bombs_color = (255, 180, 100) if bombs > 0 else (120, 120, 140)
        label_surf = label_font.render("BOMB", True, (160, 170, 200))
        value_str = f"{bombs}/{bombs_max}"
        value_surf = body_font.render(value_str, True, bombs_color)
        target.blit(label_surf, (col_right_x, rr_y))
        target.blit(value_surf, (col_right_x + label_surf.get_width() + 4, rr_y - 1))
        # Bomb dots — small, evenly spaced, on the right side
        for i in range(min(bombs, 4)):
            bx = col_right_x + col_w - 32 + i * 6
            pygame.draw.circle(target, (255, 180, 100), (bx, rr_y + 4), 2)
            pygame.draw.circle(target, (180, 100, 40), (bx, rr_y + 4), 2, 1)
        rr_y += 14
        score = int(stats.get("score", 0))
        score_str = f"{score:06d}"
        row(col_right_x, rr_y, "PTS", score_str, (255, 240, 140))

    def _draw_bar(self, target: pygame.Surface, x: int, y: int,
                   w: int, h: int, fill: float, color: tuple[int, int, int]) -> None:
        """Draw a thin progress bar. fill is 0..1."""
        fill = max(0.0, min(1.0, fill))
        # Background
        pygame.draw.rect(target, (40, 40, 60), (x, y, w, h))
        # Fill
        if fill > 0:
            fw = max(1, int(w * fill))
            pygame.draw.rect(target, color, (x, y, fw, h))
        # Border
        pygame.draw.rect(target, (90, 100, 140), (x, y, w, h), 1)

    def _draw_controls_panel(self, target: pygame.Surface) -> None:
        """Draw the categorized control reference panel (compact, 2-col)."""
        # 4 categories — split across 2 columns so each has 2 cats
        categories = [
            ("MOVEMENT", [
                ("WASD", "move"),
                ("Mouse", "aim"),
            ]),
            ("SHOOTING", [
                ("LMB", "charge"),
                ("RMB", "rapid"),
                ("B", "missile"),
            ]),
            ("TACTICAL", [
                ("Shift", "dash"),
            ]),
            ("SYSTEM", [
                ("ESC", "pause"),
                ("C", "credits"),
            ]),
        ]
        # BLOQUE 58.14: pushed down to make room for the new ship/stats row
        # above. 2x2 grid (2 categories per column) is more compact than
        # the previous single-column-per-category layout.
        panel_x = 12
        panel_y = 210
        panel_w = INTERNAL_W - 24
        panel_h = INTERNAL_H - panel_y - 24  # leave room for footer
        # Panel background (subtle)
        panel = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        pygame.draw.rect(panel, (15, 15, 30, 180),
                          (0, 0, panel_w, panel_h), border_radius=4)
        pygame.draw.rect(panel, (60, 60, 100, 200),
                          (0, 0, panel_w, panel_h), 1, border_radius=4)
        target.blit(panel, (panel_x, panel_y))
        # 2x2 grid: pair up categories (0,1) in col 0; (2,3) in col 1
        font_header = pygame.font.Font(None, 12)
        font_key = pygame.font.Font(None, 11)
        font_desc = pygame.font.Font(None, 11)
        col_w = panel_w // 2
        col_x_left = panel_x + 4
        col_x_right = panel_x + 4 + col_w
        # Each column gets a 2-cat stack; each cat is ~14 (header) + items*12
        max_items_per_cat = max(len(items) for _, items in categories)
        cat_h = (panel_h - 8) // 2  # split column in half
        for col_idx in range(2):
            col_x = col_x_left if col_idx == 0 else col_x_right
            # Two categories per column
            cat_a = categories[col_idx * 2]
            cat_b = categories[col_idx * 2 + 1]
            for cat_idx, (cat_name, items) in enumerate([cat_a, cat_b]):
                cat_y = panel_y + 4 + cat_idx * cat_h
                # Header
                header_surf = font_header.render(cat_name, True, (180, 200, 240))
                target.blit(header_surf, (col_x, cat_y))
                pygame.draw.line(target, (100, 130, 180),
                                  (col_x, cat_y + header_surf.get_height() + 1),
                                  (col_x + header_surf.get_width(),
                                   cat_y + header_surf.get_height() + 1), 1)
                # Items
                row_h = (cat_h - 16) // max(max_items_per_cat, 1)
                row_h = max(10, min(14, row_h))
                for i, (key, desc) in enumerate(items):
                    item_y = cat_y + 16 + i * row_h
                    if item_y + row_h > panel_y + panel_h - 2:
                        break  # don't spill past panel bottom
                    key_surf = font_key.render(key, True, (255, 220, 100))
                    target.blit(key_surf, (col_x, item_y))
                    desc_surf = font_desc.render(desc, True, (200, 200, 220))
                    target.blit(desc_surf,
                                (col_x + key_surf.get_width() + 4, item_y))


# BLOQUE 58.14: tiny ship icon used in the "VIDA" (lives) row of the
# pause screen. Built once on import and cached.
_MINI_SHIP_SURF: Optional[pygame.Surface] = None


def _mini_ship_surf(font: pygame.font.Font) -> pygame.Surface:
    """Return a small 8x8 cyan arrow used as a life icon. Cached."""
    global _MINI_SHIP_SURF
    if _MINI_SHIP_SURF is None:
        s = pygame.Surface((8, 8), pygame.SRCALPHA)
        pygame.draw.polygon(s, (140, 220, 255), [
            (4, 0), (7, 7), (4, 5), (1, 7),
        ])
        _MINI_SHIP_SURF = s
    return _MINI_SHIP_SURF
