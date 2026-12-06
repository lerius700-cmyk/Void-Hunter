"""BLOQUE 81: the Wolfen -- the sub-boss ship, drawn in ONE place.

`GameplayRuntime` draws the sub-boss during the fight and
`SubBossIntroScene` draws it on the yellow warning screen: both call this
function, so the warning shows the SAME ship the player fights instead of
a stand-in. The clock is an ARGUMENT (`t`) instead of `self._t` for
exactly that reason -- the warning scene has its own clock.

BLOQUE 81: this is the drawing that used to live in
`GameplayRuntime._draw_sub_boss_sprite`, moved verbatim (the body is
mechanically transformed, not retyped). The in-game pixels are unchanged
and the refactor is proven by a pixel comparison against the pre-move
render.
"""
from __future__ import annotations

import math as _m

import pygame


def draw_sub_boss_sprite(
    target: pygame.Surface, cx: int, cy: int, w: int, h: int, t: float,
) -> None:
    """BLOQUE 58.36d: sub-boss redesign (Star Wolf Wolfen fighter).

    Visual identity (proper Star Fox 64-style 8-bit spaceship, not an
    alien creature):
      - Wide delta-wing silhouette with sharp wing tips at the back
      - 4-step silver shading (highlight, main, mid, dark)
      - Twin menacing red eyes at the body center (Star Wolf style)
      - Cyan glow halos around the eyes
      - Twin large engines at the TOP (purple pulsing)
      - Red Star Wolf accent stripes along the wing leading edges
      - Pink trim at the nose tip
      - 4 panel dots on the body (alien predator DNA)
      - All visuals scale with the hitbox (24x14 = reference)
    """
    wolf_hi     = (210, 220, 235)
    wolf_main   = (160, 175, 200)
    wolf_mid    = (110, 125, 150)
    wolf_dark   = (50,  60,  85)
    wolf_red    = (220, 50,  60)
    wolf_red_d  = (130, 20,  30)
    cyan_eye    = (80,  220, 240)
    cyan_eye_h  = (200, 245, 255)
    pink_nose   = (255, 100, 180)
    sx = w / 24.0
    sy = h / 14.0
    # BLOQUE 81: one "pixel" of the sprite at this size. In game the hitbox
    # is the 24x14 reference, so sx == 1.0 and px == 1: every detail below
    # is then pixel-identical to the ship the player fights (proven against
    # the pre-move render). The warning screen draws the SAME ship at 5x,
    # and the eyes / dots / stripes grow with it instead of staying 1px on
    # a 5x body -- at 5x a fixed 8px eye halo reads as a cockpit window.
    px = max(1, int(round(sx)))
    bob = int(round(_m.sin(t * 2.0 * _m.pi) * 1.0))
    cy_b = cy + bob
    engine_pulse = 0.7 + 0.3 * (0.5 + 0.5 * _m.sin(t * 6.0))
    eye_pulse = 0.85 + 0.15 * _m.sin(t * 3.0)
    body_top_y = cy_b - h // 2
    body_bot_y = cy_b + h // 2
    half_w = max(8, int(round(11 * sx)))
    wing_tip_y = body_top_y + max(1, int(round(2 * sy)))
    shoulder_y = body_top_y + max(2, int(round(3 * sy)))
    pygame.draw.polygon(target, wolf_dark, [
        (cx + half_w, wing_tip_y),
        (cx + 1, shoulder_y),
        (cx + 1, cy_b + 1),
        (cx, body_bot_y),
        (cx - 1, cy_b + 1),
        (cx - 1, shoulder_y),
        (cx - half_w, wing_tip_y),
        (cx, body_top_y),
    ])
    pygame.draw.polygon(target, wolf_main, [
        (cx + half_w - 1, wing_tip_y + 1),
        (cx + 1, shoulder_y + 1),
        (cx + 1, cy_b + 2),
        (cx, body_bot_y - 1),
        (cx - 1, cy_b + 2),
        (cx - 1, shoulder_y + 1),
        (cx - half_w + 1, wing_tip_y + 1),
        (cx, body_top_y + 1),
    ])
    pygame.draw.polygon(target, wolf_hi, [
        (cx, body_top_y + 1),
        (cx + 1, shoulder_y + 1),
        (cx, shoulder_y + 2),
    ])
    pygame.draw.line(target, wolf_hi,
                     (cx - 1, shoulder_y + 1), (cx, body_top_y + 1), px)
    pygame.draw.line(target, wolf_mid,
                     (cx - half_w + 1, wing_tip_y + 1),
                     (cx - 1, shoulder_y + 1), px)
    pygame.draw.line(target, wolf_mid,
                     (cx + half_w - 1, wing_tip_y + 1),
                     (cx + 1, shoulder_y + 1), px)
    pygame.draw.line(target, wolf_dark,
                     (cx, body_top_y + 2), (cx, body_bot_y - 2), px)
    pygame.draw.line(target, wolf_red,
                     (cx - half_w + 1, wing_tip_y + 1),
                     (cx - 1, shoulder_y + 2), px)
    pygame.draw.line(target, wolf_red,
                     (cx + half_w - 1, wing_tip_y + 1),
                     (cx + 1, shoulder_y + 2), px)
    eye_y = cy_b - 1
    eye_x_off = max(1, int(round(2 * sx)))
    for sign in (-1, 1):
        ex = cx + sign * eye_x_off
        halo_size = 8 * px
        eye_halo = pygame.Surface((halo_size, halo_size), pygame.SRCALPHA)
        pygame.draw.circle(eye_halo, (*cyan_eye, 70),
                           (halo_size // 2, halo_size // 2), 3 * px)
        target.blit(eye_halo, (ex - halo_size // 2, eye_y - halo_size // 2))
        r1 = max(1, int(round(2 * eye_pulse))) * px
        pygame.draw.circle(target, wolf_dark, (ex, eye_y), r1 + px)
        pygame.draw.circle(target, wolf_red, (ex, eye_y), r1)
        pygame.draw.circle(target, wolf_red_d, (ex, eye_y), max(0, r1 - px))
        pygame.draw.circle(target, cyan_eye_h, (ex, eye_y - px), px)
    panel_y_off = max(1, int(round(2 * sy)))
    for px_off in (-max(2, int(round(3 * sx))), max(2, int(round(3 * sx)))):
        pygame.draw.circle(target, wolf_dark,
                           (cx + px_off, body_top_y + panel_y_off), px)
    pygame.draw.circle(target, pink_nose, (cx, body_bot_y), px)
    eng_w = max(2, int(round(3 * sx)))
    eng_h = max(2, int(round(2 * sy)))
    eng_y = body_top_y - eng_h
    pygame.draw.rect(target, wolf_dark,
                     (cx - eng_w * 2, eng_y, eng_w, eng_h))
    pygame.draw.rect(target, wolf_dark,
                     (cx + eng_w, eng_y, eng_w, eng_h))
    eng_c = (
        int(255 * engine_pulse),
        int(120 * engine_pulse),
        int(240 * engine_pulse),
    )
    pygame.draw.rect(target, eng_c,
                     (cx - eng_w * 2, eng_y, eng_w, eng_h - 1))
    pygame.draw.rect(target, eng_c,
                     (cx + eng_w, eng_y, eng_w, eng_h - 1))
    halo_a = int(80 * engine_pulse)
    if halo_a > 0:
        for eng_x in (cx - eng_w * 2 + eng_w // 2,
                      cx + eng_w + eng_w // 2):
            eh = pygame.Surface((eng_w * 4, eng_h * 4), pygame.SRCALPHA)
            pygame.draw.circle(eh, (255, 120, 240, halo_a),
                               (eng_w * 2, eng_h * 2), eng_w * 2)
            target.blit(eh,
                        (eng_x - eng_w * 2, eng_y - eng_h))
    halo_w = w + 12
    halo_h = h + 12
    halo_alpha = 35 + int(15 * _m.sin(t * 6))
    # Halo removed in BLOQUE 58.36d — at sprite scale it looked like a
    # force-field bubble. The red menace is communicated by the two
    # red eyes + the red wing stripes.
