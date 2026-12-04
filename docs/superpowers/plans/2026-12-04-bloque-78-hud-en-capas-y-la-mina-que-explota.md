# BLOQUE 78 — el HUD en 4 capas y la mina que explota: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** El HUD pasa de una capa a cuatro (`hud_hp`, `hud_overheat`, `hud_missiles`, `hud_score`) sin mover un píxel, y la mina deja de morir en silencio: ahora muestra su clip `death` durante 0,3 s antes de desaparecer del pool.

**Architecture:** Dos partes independientes que comparten el mismo BLOQUE porque las dos son "la capa que no existe". La Parte A es una reorganización del orden de dibujo: las filas de la columna izquierda pasan a tener su `y` en un helper puro (`left_column_y`), el HUD se abre en cuatro capas de la pila y `HUD.draw()` sigue vivo como API pública. La Parte B es un reloj de muerte en la entidad: `Enemy.death_timer` lo inicializa `apply_damage` **sólo para la mina**, lo descuenta `Enemy.update()` antes de la rama de la mina, y el runtime dibuja el clip `death` mientras sigue `DYING`. Ninguna de las dos partes toca un PNG.

**Tech Stack:** Python 3.11.16 (el venv del proyecto) + pygame 2.6.1 (runtime sólo stdlib + pygame; numpy no se toca). pytest 9.1.1. La pila de capas es `src/render/layer.py` (`LayerStack`, `Layer(id, z, draw)`), y el orden vive como DATO en `src/ui/gameplay_layers.py`.

**Spec:** `docs/superpowers/specs/2026-12-04-bloque-78-hud-en-capas-y-la-mina-que-explota-design.md` (commit `542738e`). Las 13 decisiones (D1-D13), los 10 riesgos y las 6 garantías con su contraposición viven ahí; este plan las implementa.

---

## Global Constraints

Copiados del spec y de la casa. Cada task los cumple:

- **R1**: ni un byte de arte cambia. Los PNG de `Assets/` son intocables. La prueba es `git diff --stat 542738e -- '*.png'` → vacío.
- **R4**: el runtime usa sólo stdlib + pygame. `numpy` queda para el lowpass del pause y no se toca.
- **R7**: headless y determinista. Todo test nuevo arranca con `SDL_VIDEODRIVER=dummy` y `SDL_AUDIODRIVER=dummy`.
- **L1**: sin tablas inline. **L5**: excepts estrechos. **L7**: los tests nunca escriben en el repo.
- **El `z` es contiguo**: `tuple(layer.z for layer in stack.layers) == tuple(range(33))`. No hay huecos ni repetidos.
- **El juego corre a 120 FPS**: el `dt` de un tick es `1.0 / 120.0` (`tests/test_gameplay_runtime.py:327-329`).
- **Commits**: `feat:/fix:/docs:/test:/build:/chore:` + `BLOQUE 78 - <asunto>`, cuerpo en español, sin trailers, autor `Lerius <lerius700@gmail.com>`, **paths explícitos** (nunca `-A`, nunca `git add .`).
- **Antes de cada commit**: `pytest tests --tb=no` + `tools/sprite_pipeline/gate_ci.py` + `audit_sf_sm.py . --perfil=lite`.
- **En una rama de feature, `test_status_block_is_fresh` es ROJO POR CONSTRUCCIÓN** (compara la fila `Rama` del bloque STATUS: commiteada `bloquec-67-goliath-port`, calculada `bloquec-78-hud-capas-mina (en curso; ...)`). **NO se regenera el bloque STATUS en esta rama**: al mergear, la rama vuelve a ser la de release y el bloque quedaría viejo.
- **Rama**: `bloquec-78-hud-capas-mina` (worktree `F:\AI\MM\void-hunter\.worktrees\bloquec-78-hud-capas-mina`). Nunca `master`, nunca el worktree de otro agente.
- **El `.exe` NO se reconstruye** (P4.3: sólo con bump de versión).
- **Cada garantía se prueba con la mutación que la rompe**, y el rojo se deja escrito (regla de la casa).

## Mapa de archivos

| Archivo | Parte | Qué cambia |
|---|---|---|
| `src/ui/hud.py` | A | + `left_column_y(row)` (helper puro de módulo); + 4 métodos públicos por elemento; `draw()` usa el helper |
| `src/ui/gameplay_layers.py` | A | `hud` → 4 capas; el `z` renumerado 0..32; + 4 entradas en `_RuntimeLike`; − la entrada `_draw_hud` |
| `src/ui/gameplay_runtime.py` | A, B | A: − `_draw_hud`, + `_draw_hud_hp/_overheat/_missiles/_score` y `_hud_kill_ratio()`. B: `_enemy_pipeline_clip` devuelve el clip `death`; `_draw_enemy_scaled` no aplica overlay a una mina `DYING`; `_handle_collisions` salta `DYING` en los DOS loops; `_on_enemy_killed` es idempotente y no libera a la mina |
| `src/core/settings.py` | B | + `MINE_DEATH_DURATION_S = 0.3` |
| `src/entities/enemies/enemy.py` | B | + `death_timer`; `apply_damage`/`hit()` rechazan `DYING`; `update()` lo descuenta y marca `DEAD`; `animation_path` devuelve el clip `death` |
| `tests/test_hud_layers.py` | A | **nuevo** — el helper y los 4 métodos |
| `tests/test_hud_is_four_layers.py` | A | **nuevo** — 4 capas, `z` contiguo, `_draw_hud` muerto |
| `tests/test_layer_stack_order.py` | A | `EXPECTED` pasa de 30 a 33 ids |
| `tests/test_mine_death_plays_its_clip.py` | B | **nuevo** — el reloj, el clip, el overlay limpio, el puntaje una vez, el release diferido |

**No se toca**: ningún PNG de `Assets/`, `tools/golden/` (los 6 frames tienen que seguir byte a byte iguales), el clip `death` de los otros 7 sets, `build.spec`, `main.py` (el conteo de capas sale de `len(LAYER_BODIES)`), ni ningún test existente salvo los tres que pinean un literal que el BLOQUE 78 cambia:

- `tests/test_layer_stack_order.py`: el `EXPECTED` pasa de 30 ids a 33.
- `tests/test_hud_position.py`: mira el **fuente** de `HUD.draw()` y exigía el literal `y = INTERNAL_H - left_col_h`; ahora exige `y = left_column_y(0)` (mismo estilo, misma intención: el HUD anclado abajo).
- `tests/test_check_pipeline_command.py`: pineaba `layers: 30`; ahora exige `layers: 33` e importa `LAYER_BODIES`, que es el idioma que el propio archivo usa para los sets (BLOQUE 76).

---

# Parte A — El HUD en 4 capas

## Task A1: El helper de la columna izquierda y los 4 métodos del HUD

**Files:**
- Modify: `src/ui/hud.py` — el módulo (helper) y la clase `HUD` (`draw()` y los 4 métodos nuevos)
- Test: `tests/test_hud_layers.py` (crear)

**Interfaces:**
- Consumes: nada (esta task no depende de otra).
- Produces:
  - `src.ui.hud.left_column_y(row: int) -> int` — el `y` de la fila `row` de la columna izquierda (0 = HP, 1 = overheat, 2 = misiles).
  - `HUD.draw_hp(target: pygame.Surface, player: Player, t: float) -> None`
  - `HUD.draw_overheat(target: pygame.Surface, player: Player, t: float) -> None`
  - `HUD.draw_missiles(target: pygame.Surface, player: Player, t: float) -> None`
  - `HUD.draw_score(target: pygame.Surface, scoring: ScoringSystem, kill_ratio: float, t: float) -> None`

Los cuatro métodos públicos son los que las capas van a llamar. Los sub-métodos privados (`_draw_hp_bar`, `_draw_overheat_bar`, `_draw_missiles`, `_draw_score`) **no cambian de firma** (D2/D3): los públicos los envuelven.

- [ ] **Step 1: Write the failing test**

Crea `tests/test_hud_layers.py`:

```python
"""BLOQUE 78: la columna izquierda tiene UN solo `y`.

La aritmetica de las tres filas estaba metida en `HUD.draw()`, asi que una
capa por elemento no tendria de donde sacar su `y`. Este test fija el helper
puro: una sola definicion, usada por `draw()` y por las tres capas.

Ademas fija que los cuatro elementos tengan su propio metodo publico: las
capas los llaman a ellos, no a `draw()` (D2).
"""
from __future__ import annotations

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.core.settings import INTERNAL_H  # noqa: E402
from src.ui.hud import HUD, HUD_MARGIN, ROW_H, left_column_y  # noqa: E402


def test_the_helper_is_the_only_definition_of_the_column_arithmetic():
    """La columna arranca ABAJO: la fila 0 es la de HP."""
    assert left_column_y(0) == INTERNAL_H - (3 * ROW_H + HUD_MARGIN)
    assert left_column_y(0) == 444
    assert left_column_y(1) == 455
    assert left_column_y(2) == 466


def test_each_row_is_exactly_one_row_below_the_previous():
    assert left_column_y(1) == left_column_y(0) + ROW_H
    assert left_column_y(2) == left_column_y(1) + ROW_H


def test_every_hud_element_has_its_own_public_method():
    """D2: `HUD.draw()` no se borra, pero las capas llaman a los metodos."""
    for name in ("draw", "draw_hp", "draw_overheat", "draw_missiles", "draw_score"):
        assert hasattr(HUD, name), name
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_hud_layers.py -v`

Expected: FAIL — `ImportError: cannot import name 'left_column_y' from 'src.ui.hud'` (el módulo entero no se puede collectear).

- [ ] **Step 3: Write minimal implementation**

En `src/ui/hud.py`, **después** del bloque de constantes (`SCORE_FONT_SIZE`/`LABEL_FONT_SIZE`, línea 45) y **antes** de `score_color_for_ratio`, agrega el helper de módulo:

```python
def left_column_y(row: int) -> int:
    """BLOQUE 78: el `y` de una fila de la columna izquierda.

    UNA sola definicion de la aritmetica. La columna arranca abajo (BLOQUE
    58.7ab: el HUD no tapa las naves que bajan) y las filas suben: la 0 es la
    barra de HP, la 1 la de overheat, la 2 la de misiles.

    `HUD.draw()` la usa, y las tres capas de la columna la usan a traves de
    `draw_hp` / `draw_overheat` / `draw_missiles`.
    """
    return INTERNAL_H - (3 * ROW_H + HUD_MARGIN) + row * ROW_H
```

Y en la clase `HUD`, reemplaza el cuerpo de `draw()` (líneas 129-139) por:

```python
        self._ensure_fonts()
        # BLOQUE 58.7ab: HUD moved to BOTTOM. Ships + sub-boss spawn at
        # the top of the screen, so the HUD was covering them.
        # Left column starts at the bottom and stacks upward.
        # BLOQUE 78: el `y` de la columna sale del helper puro.
        y = left_column_y(0)
        y = self._draw_hp_bar(target, player, y, t)
        y = self._draw_overheat_bar(target, player, y, t)
        y = self._draw_missiles(target, player, y, t)
        # Right column: score at the BOTTOM
        self._draw_score(target, scoring, kill_ratio, t)
```

Y agrega los cuatro métodos públicos, justo **después** de `_draw_score` (fin de la clase, antes de la clase `DamagePopup`):

```python
    # ------------------------------------------------------------------
    # BLOQUE 78: un metodo publico por elemento del HUD
    #
    # El HUD era UNA capa que dibujaba los cuatro elementos. Ahora son
    # cuatro capas, y cada una llama a SU elemento. Los sub-metodos
    # privados no cambian de firma: estos los envuelven.
    # ------------------------------------------------------------------
    def draw_hp(self, target: pygame.Surface, player: Player, t: float) -> None:
        """La capa `hud_hp` (z=23): la barra de HP."""
        self._ensure_fonts()
        self._draw_hp_bar(target, player, left_column_y(0), t)

    def draw_overheat(self, target: pygame.Surface, player: Player, t: float) -> None:
        """La capa `hud_overheat` (z=24): la barra de overheat."""
        self._ensure_fonts()
        self._draw_overheat_bar(target, player, left_column_y(1), t)

    def draw_missiles(self, target: pygame.Surface, player: Player, t: float) -> None:
        """La capa `hud_missiles` (z=25): la fila de misiles."""
        self._ensure_fonts()
        self._draw_missiles(target, player, left_column_y(2), t)

    def draw_score(self, target: pygame.Surface, scoring: ScoringSystem,
                   kill_ratio: float, t: float) -> None:
        """La capa `hud_score` (z=26): el puntaje."""
        self._ensure_fonts()
        self._draw_score(target, scoring, kill_ratio, t)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_hud_layers.py tests/test_hud.py tests/test_hud_font_cache.py tests/test_hud_position.py -v`

Expected: PASS. Los tres archivos que llaman `HUD.draw()` (`test_hud.py`, `test_hud_font_cache.py`, `test_gameplay_runtime.py`) y `tools/sprite/sprite_forge.py:748` siguen funcionando: `draw()` no cambió de firma.

- [ ] **Step 5: Commit**

```bash
git commit -m "feat: BLOQUE 78 - el HUD tiene un solo helper de columna y un metodo por elemento" -m "La aritmetica de las tres filas de la columna izquierda estaba metida en HUD.draw(), asi que una capa por elemento no tendria de donde sacar su y. Ahora left_column_y(row) es la unica definicion, y cada elemento tiene su metodo publico para que las capas lo llamen sin tocar los sub-metodos privados." -- src/ui/hud.py tests/test_hud_layers.py
```

---

## Task A2: Las 4 capas, el `z` renumerado y el fin de `_draw_hud`

**Files:**
- Modify: `src/ui/gameplay_layers.py:48-79` (`_LAYERS`), `:151-165` (el bloque de helpers `(target)` del Protocol), y el docstring de `build_layers` (línea 169)
- Modify: `src/ui/gameplay_runtime.py:4244-4253` (`_draw_hud` → 4 métodos + `_hud_kill_ratio`)
- Modify: `tests/test_layer_stack_order.py:24-55` (`EXPECTED`)
- Test: `tests/test_hud_is_four_layers.py` (crear)

**Interfaces:**
- Consumes: `HUD.draw_hp/draw_overheat/draw_missiles/draw_score` y `src.ui.hud.left_column_y` de la Task A1.
- Produces: cuatro métodos del runtime, todos con aridad 1 (`target`):
  - `GameplayRuntime._draw_hud_hp(self, target: pygame.Surface) -> None`
  - `GameplayRuntime._draw_hud_overheat(self, target: pygame.Surface) -> None`
  - `GameplayRuntime._draw_hud_missiles(self, target: pygame.Surface) -> None`
  - `GameplayRuntime._draw_hud_score(self, target: pygame.Surface) -> None`
  - `GameplayRuntime._hud_kill_ratio(self) -> float`

  Y **desaparece** `GameplayRuntime._draw_hud` (sus únicos llamadores eran la entrada `hud` de `_LAYERS` y su propia declaración en el Protocol).

- [ ] **Step 1: Write the failing test**

Crea `tests/test_hud_is_four_layers.py`:

```python
"""BLOQUE 78: el HUD son 4 capas, no una.

El HUD dibujaba cuatro elementos desde UNA capa. Este test fija que sean
cuatro capas con su `z` contiguo, y que el metodo viejo haya muerto: un
metodo sin llamadores es codigo muerto, y este BLOQUE no crea codigo muerto.
"""
from __future__ import annotations

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402


@pytest.fixture(scope="module")
def display():
    import pygame

    pygame.init()
    pygame.display.set_mode((320, 480))
    yield


def _stack():
    from src.ui.gameplay_layers import build_layers
    from src.ui.gameplay_runtime import GameplayRuntime

    runtime = GameplayRuntime(lambda *a, **k: None, is_boss=False, act=1, audio=None)
    return build_layers(runtime)


def test_the_frame_has_thirty_three_layers(display):
    stack = _stack()
    assert len(stack.layers) == 33


def test_the_hud_is_four_layers_in_order(display):
    stack = _stack()
    ids = [layer.id for layer in stack.layers]
    assert ids[23:27] == ["hud_hp", "hud_overheat", "hud_missiles", "hud_score"]
    assert [layer.z for layer in stack.layers][23:27] == [23, 24, 25, 26]


def test_the_z_of_every_layer_is_contiguous(display):
    stack = _stack()
    assert tuple(layer.z for layer in stack.layers) == tuple(range(33))


def test_the_old_single_hud_layer_is_gone(display):
    stack = _stack()
    assert "hud" not in [layer.id for layer in stack.layers]


def test_the_old_draw_hud_method_is_gone(display):
    from src.ui.gameplay_runtime import GameplayRuntime

    assert not hasattr(GameplayRuntime, "_draw_hud")


def test_hud_draw_still_exists_for_its_public_callers(display):
    """D2: `HUD.draw()` no se borra: 3 archivos de test y sprite_forge lo usan."""
    from src.ui.hud import HUD

    assert hasattr(HUD, "draw")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_hud_is_four_layers.py -v`

Expected: FAIL — `test_the_frame_has_thirty_three_layers` da 30 != 33, y `test_the_hud_is_four_layers_in_order` da `['pattern_banner', ...]` != `['hud_hp', ...]`.

- [ ] **Step 3: Write minimal implementation**

**3a. `src/ui/gameplay_layers.py`** — en `_LAYERS` (líneas 48-79), reemplaza la entrada `hud` y renumera las seis que van detrás:

```python
    ("hud_hp", "_draw_hud_hp", 23, _PLAIN),
    ("hud_overheat", "_draw_hud_overheat", 24, _PLAIN),
    ("hud_missiles", "_draw_hud_missiles", 25, _PLAIN),
    ("hud_score", "_draw_hud_score", 26, _PLAIN),
    ("pattern_banner", "_draw_pattern_banner", 27, _PLAIN),
    ("screen_flash", "_draw_screen_flash", 28, _PLAIN),
    ("charge_release_flash", "_draw_charge_release_flash", 29, _PLAIN),
    ("pickup_flash", "_draw_pickup_flash", 30, _PLAIN),
    ("level_up_flash", "_draw_level_up_flash", 31, _PLAIN),
    ("speed_lines", "_draw_speed_lines_pass", 32, _PLAIN),
```

En el Protocol `_RuntimeLike`, en el bloque "los helpers que toman el target only" (líneas 151-165), reemplaza

```python
    def _draw_hud(self, target: pygame.Surface) -> None: ...
```

por

```python
    def _draw_hud_hp(self, target: pygame.Surface) -> None: ...
    def _draw_hud_overheat(self, target: pygame.Surface) -> None: ...
    def _draw_hud_missiles(self, target: pygame.Surface) -> None: ...
    def _draw_hud_score(self, target: pygame.Surface) -> None: ...
```

Y en el docstring de `build_layers` (línea 169), cambia "The thirty layers of the gameplay frame" por "The thirty-three layers of the gameplay frame".

**3b. `src/ui/gameplay_runtime.py`** — reemplaza `_draw_hud` (líneas 4244-4253) por:

```python
    def _hud_kill_ratio(self) -> float:
        """BLOQUE 78: el ratio de muertes de la capa `hud_score`.

        Vive con nombre propio (D5) para que un test lo pueda fijar: el
        puntaje se pone ROJO con 100% de muertes y blanco con pocas.
        """
        if self._enemies_spawned_total <= 0:
            return 1.0
        return min(1.0, self._scoring.kills / self._enemies_spawned_total)

    def _draw_hud_hp(self, target: pygame.Surface) -> None:
        """Layer `hud_hp` (z=23): la barra de HP."""
        self._hud.draw_hp(target, self._player, self._t)

    def _draw_hud_overheat(self, target: pygame.Surface) -> None:
        """Layer `hud_overheat` (z=24): la barra de overheat."""
        self._hud.draw_overheat(target, self._player, self._t)

    def _draw_hud_missiles(self, target: pygame.Surface) -> None:
        """Layer `hud_missiles` (z=25): la fila de misiles."""
        self._hud.draw_missiles(target, self._player, self._t)

    def _draw_hud_score(self, target: pygame.Surface) -> None:
        """Layer `hud_score` (z=26): el puntaje."""
        self._hud.draw_score(target, self._scoring, self._hud_kill_ratio(), self._t)
```

**3c. `tests/test_layer_stack_order.py`** — el `EXPECTED` pasa de 30 ids a 33: la entrada `"hud"` se reemplaza por las cuatro, en el mismo lugar:

```python
EXPECTED = (
    "ambient_dust",
    "player_damage_flash",
    "powerups",
    "enemies",
    "asteroids_and_powerups",
    "leader_glows",
    "boss",
    "boss_spears",
    "shield_laser",
    "shockwaves",
    "bomb_bursts",
    "bullets",
    "missiles",
    "tron_trail",
    "player_afterimage",
    "player",
    "continuous_laser",
    "reticle",
    "bomb_flash",
    "particles",
    "score_popups",
    "wave_indicator",
    "play_area_frame",
    "hud_hp",
    "hud_overheat",
    "hud_missiles",
    "hud_score",
    "pattern_banner",
    "screen_flash",
    "charge_release_flash",
    "pickup_flash",
    "level_up_flash",
    "speed_lines",
)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_hud_is_four_layers.py tests/test_layer_stack_order.py -v`

Expected: PASS (6 + 3 tests). El test de aridad (`test_every_helper_arity_matches_the_factory`) compara la aridad real del método con la de la capa: los cuatro métodos nuevos toman `(target)` y sus capas son `_PLAIN`, así que cuadra.

- [ ] **Step 5: Commit**

```bash
git commit -m "feat: BLOQUE 78 - el HUD se abre en 4 capas y _draw_hud desaparece" -m "El HUD era una capa (z=23) que dibujaba cuatro elementos. Ahora son cuatro capas: hud_hp (23), hud_overheat (24), hud_missiles (25) y hud_score (26); las seis capas que venian despues suben tres y quedan en 27..32, con el orden relativo intacto. _draw_hud se borra: sus unicos llamadores eran la entrada de _LAYERS y su declaracion en el Protocol." -- src/ui/gameplay_layers.py src/ui/gameplay_runtime.py tests/test_layer_stack_order.py tests/test_hud_is_four_layers.py
```

---

## Task A3: Los 6 goldens no se mueven un píxel

**Files:** ninguno (es una verificación).
**Test:** `tools/capture/layerstack_frames.py` (los 6 goldens de `tools/golden/layerstack/`).

**Interfaces:**
- Consumes: la pila de 33 capas de la Task A2.
- Produces: la prueba de que la reorganización no movió un píxel (G2).

- [ ] **Step 1: Capturar y comparar contra los goldens commiteados**

Run: `python tools/capture/layerstack_frames.py --check`

Expected: `GOLDENS MATCH: boss, enemies, firing, hud, mine_open, shake` — los 6 frames, byte a byte igual que los commiteados. Si alguno difiere, el HUD se movió: volvé a la Task A1 y revisá `left_column_y` (un `y` corrido es el único way de mover un píxel acá).

- [ ] **Step 2: El conteo de capas que reporta el pipeline**

Run: `python main.py --check-pipeline`

Expected: exit 0 y `layers: 33`. El número sale de `len(LAYER_BODIES)` (`main.py:320`), así que `main.py` no se toca.

- [ ] **Step 3: La suite entera**

Run: `python -m pytest tests --tb=no`

Expected: **2 failed** (los dos de `tests/test_status_block_is_fresh.py`, rojo por construcción en una rama de feature: la fila `Rama` y la fila `Tests`; ver Global Constraints) y el resto en verde. Si aparece **otro** fallo, es de esta parte.

- [ ] **Step 4: R1 — ni un byte de arte**

Run: `git diff --stat 542738e -- '*.png'`

Expected: vacío.

- [ ] **Step 5: Los gates**

Run: `python tools/sprite_pipeline/gate_ci.py`

Expected: `PHASE 1 GATE OK` y `PHASE 2 GATE OK`, y ningún `GATE SKIPPED`.

Run: `python C:\Users\Lerius\.minimax\skills\sf-sm-doctor\scripts\audit_sf_sm.py . --perfil=lite`

Expected: `SF COMPLIANCE (lite): 7/7`.

**Esta task no commitea nada**: su entregable es la prueba. Si el `layerstack_frames.py --check` escribiera frames nuevos, `git status` los mostraría como modificados en `tools/golden/` — **eso sería un fallo**: los goldens no se tocan (R1); lo que se compara es el frame FRESCO contra el commiteado.

---

# Parte B — La mina que explota

## Task B1: El reloj de la muerte (0,3 s) y la mina que ya no se puede golpear

**Files:**
- Modify: `src/core/settings.py:319-320` (+ `MINE_DEATH_DURATION_S`)
- Modify: `src/entities/enemies/enemy.py` — el campo de clase, `on_spawn()`, `hit()`, `apply_damage()`, `update()`, `animation_path`
- Test: `tests/test_mine_death_plays_its_clip.py` (crear)

**Interfaces:**
- Consumes: nada de la Parte A.
- Produces:
  - `src.core.settings.MINE_DEATH_DURATION_S: float = 0.3`
  - `Enemy.death_timer: float` — 0.0 mientras vive; el reloj corre sólo en una mina `DYING`.
  - `Enemy.state` pasa a `EnemyState.DEAD` cuando el reloj llega a 0.

- [ ] **Step 1: Write the failing test**

Crea `tests/test_mine_death_plays_its_clip.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_mine_death_plays_its_clip.py -v`

Expected: FAIL — `ImportError: cannot import name 'MINE_DEATH_DURATION_S' from 'src.core.settings'`.

- [ ] **Step 3: Write minimal implementation**

**3a. `src/core/settings.py`** — después de `HIT_FLASH_OPACITY` (línea 320):

```python
# BLOQUE 78: how long the mine shows its death clip before it is culled.
# The mine does NOT disappear the frame it dies: it explodes for this long.
MINE_DEATH_DURATION_S: float = 0.3
```

**3b. `src/entities/enemies/enemy.py`** — el import (línea 26) pasa a ser:

```python
from src.core.settings import INTERNAL_H, INTERNAL_W, FIXED_DT, MINE_DEATH_DURATION_S
```

**El campo de clase**, junto a `mine_fire_cooldown` (línea 443):

```python
    # BLOQUE 78: the clock of the mine's death. It runs ONLY while the mine
    # is DYING: `apply_damage` starts it, `update()` counts it down, and
    # when it reaches 0 the mine is DEAD (and the cull takes it out).
    death_timer: float = 0.0
```

**`on_spawn()`** (después de `self.mine_fire_cooldown = 0.0`, línea 518):

```python
        # BLOQUE 78: reset the death clock on respawn
        self.death_timer = 0.0
```

**`hit()`** — el guard va **ANTES** de `self.hit_timer = HIT_FLASH_DURATION_S` (línea 595), porque ese `hit_timer` es el flash blanco que lavaste el sprite:

```python
        from src.core.settings import HIT_FLASH_DURATION_S
        # BLOQUE 78: una mina que ya esta explotando no se vuelve a golpear,
        # y NO se lava en blanco: el clip `death` es toda la visual. El guard
        # va ANTES del `hit_timer` de mas abajo, o el golpe la dejaria
        # lavada en blanco los primeros 0,15 s de sus 0,3 s.
        if self.state == EnemyState.DYING:
            return False
        self.hit_timer = HIT_FLASH_DURATION_S
```

**`apply_damage()`** — el guard (línea 638) pasa a rechazar también `DYING`:

```python
        if not self.active or self.state in (EnemyState.DEAD, EnemyState.DYING):
            return False
```

Y en la rama del golpe mortal (líneas 652-659), el reloj arranca **sólo** para la mina:

```python
        if self.hp <= 0:
            self.state = EnemyState.DYING
            # BLOQUE 59: trigger the death animation
            self.animation_state = "death"
            self.animation_frame = 0
            self.animation_timer = 0.0
            self.on_death = True
            # BLOQUE 78: the mine starts its death clock. ONLY the mine:
            # the other 9 kinds already have their own death path (the
            # `death` animation, and `update()` returns them to `idle`).
            if self.kind == EnemyKind.MINE_ASTEROID:
                self.death_timer = MINE_DEATH_DURATION_S
            return True
```

**`update()`** — el reloj se descuenta **antes** de la rama de la mina (que es la que hoy se salta el tick de animación), así que una mina `DYING` sigue contando pero no hace nada más. Va después del decremento de `hit_timer` (líneas 685-686) y antes de `if self.kind == EnemyKind.MINE_ASTEROID:` (línea 694):

```python
        # BLOQUE 78: the mine's death clock. It runs BEFORE the MINE branch
        # below (which returns early and never ticks the animation), so a
        # DYING mine keeps counting but does NOTHING else: no drift, no
        # fire, no state transition. When it reaches 0 the mine is DEAD,
        # and the cull that already exists in `_update_enemies` (:2157)
        # takes it out of the pool.
        if self.kind == EnemyKind.MINE_ASTEROID and self.state == EnemyState.DYING:
            self.death_timer = max(0.0, self.death_timer - dt)
            if self.death_timer <= 0.0:
                self.state = EnemyState.DEAD
            return
```

**`animation_path`** (D13) — dentro de la rama `mine_asteroid` (después de la línea 459):

```python
        if kind_value == "mine_asteroid":
            # BLOQUE 78: a DYING mine shows its `death` clip, so the legacy
            # path and the pipeline say the SAME thing (D13).
            if self.state == EnemyState.DYING:
                return "enemies/mine_asteroid/death/frame_00.png"
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_mine_death_plays_its_clip.py -v`

Expected: PASS (5 tests).

**Y los tests que ya existían no se rompen** — corré estos, porque tocan justo lo que cambia:

Run: `python -m pytest tests/test_enemies.py tests/test_mine_asteroid.py tests/test_mine_hit_flash.py tests/test_bloque_64_asteroid_polish.py tests/test_redesign_sprites.py tests/test_enemy_hit_timer.py -v`

Expected: PASS. Estos fijan el camino de muerte de los otros kinds (`test_enemies.py:150-154` exige `DYING` tras el golpe mortal; `test_redesign_sprites.py:243-247` exige `animation_state == "death"`), el de la mina (`test_mine_hit_flash.py:86` exige `e.alive is False` al morir) y el flash (`test_mine_hit_flash.py`).

- [ ] **Step 5: Commit**

```bash
git commit -m "feat: BLOQUE 78 - la mina tiene un reloj de muerte de 0,3 s" -m "La mina murio sin explosion porque el release era inmediato y el clip death nunca se llegaba a dibujar. Ahora apply_damage arranca death_timer (solo para la mina: los otros 9 kinds ya tienen su camino de muerte), update() lo descuenta antes de la rama de la mina y la marca DEAD al vencer. Una mina DYING no deriva, no dispara y no se puede volver a golpear: el guard de hit() va antes del hit_timer, para que el flash del golpe mortal no lave la explosion en blanco." -- src/core/settings.py src/entities/enemies/enemy.py tests/test_mine_death_plays_its_clip.py
```

---

## Task B2: El clip de la explosión y el overlay limpio

**Files:**
- Modify: `src/ui/gameplay_runtime.py` — `_enemy_pipeline_clip` (5564-5594) y `_draw_enemy_scaled` (5462-5559)
- Test: `tests/test_mine_death_plays_its_clip.py` (agregar)

**Interfaces:**
- Consumes: `Enemy.state == DYING` y `Enemy.death_timer` de la Task B1.
- Produces: `GameplayRuntime._enemy_pipeline_clip(e)` devuelve `("death", 0)` para una mina `DYING`; el overlay blanco no se aplica a una mina `DYING`.

- [ ] **Step 1: Write the failing test**

Agrega al final de `tests/test_mine_death_plays_its_clip.py`:

```python
# ---------------------------------------------------------------------------
# B2: el clip de la explosion y el overlay limpio
# ---------------------------------------------------------------------------
def test_a_dying_mine_draws_its_death_clip():
    """D12: el clip se elige por el estado, no por `mine_state`."""
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    e.apply_damage(1)
    assert rt._enemy_pipeline_clip(e) == ("death", 0)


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


def test_the_explosion_is_drawn_without_the_white_overlay():
    """D11: la explosion se dibuja LIMPIA.

    La MISMA mina (mismo clip `death`), con y sin el flash del golpe mortal:
    los pixeles tienen que ser IDENTICOS. Con el overlay puesto, el primer
    caso tendria la mina lavada en blanco.
    """
    rt = _make_runtime()
    e = _spawn_open_mine(rt)
    e.apply_damage(1)
    e.hit_timer = 0.15
    with_flash = pygame.Surface((320, 480))
    rt._draw_enemy_scaled(with_flash, e, 0, 0)

    e.hit_timer = 0.0
    rt._enemy_flash.pop(id(e), None)
    without_flash = pygame.Surface((320, 480))
    rt._draw_enemy_scaled(without_flash, e, 0, 0)

    assert (
        pygame.image.tostring(with_flash, "RGB")
        == pygame.image.tostring(without_flash, "RGB")
    )
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_mine_death_plays_its_clip.py -v -k "death_clip or legacy or overlay"`

Expected: FAIL — `test_a_dying_mine_draws_its_death_clip` da `("open3", 0)` != `("death", 0)`; `test_the_legacy_path_agrees_with_the_pipeline` da el path de `open3`; `test_the_explosion_is_drawn_without_the_white_overlay` falla porque los dos renders difieren (el primero tiene el overlay).

- [ ] **Step 3: Write minimal implementation**

**3a. `_enemy_pipeline_clip`** — dentro de la rama `mine_asteroid` (después de la línea 5585):

```python
        if kind_value == "mine_asteroid":
            # BLOQUE 78: a DYING mine shows its `death` clip. The clip has
            # 10 byte-identical frames (`distinct = 1`), so frame 0 fixed
            # is the same picture as any frame -- and it does not depend on
            # the animation tick that `_update_mine_asteroid` skips.
            if e.state.name == "DYING":
                return "death", 0
            state = e.mine_state
```

**3b. `_draw_enemy_scaled`** — el overlay se apaga mientras la mina explota. En el bloque que calcula los tres fuentes de flash (líneas 5497-5501):

```python
            flash_t = self._enemy_flash.get(id(e), 0.0)
            mine_flash = (e.kind == EnemyKind.MINE_ASTEROID and e.hit_timer > 0.0)
            generic_flash = e.hit_timer > 0.0  # any enemy with hit_timer
            # BLOQUE 78: a DYING mine is drawn CLEAN: the explosion clip is
            # the whole visual, with no white wash on top of it (neither
            # the legacy `_enemy_flash` nor the `hit_timer` of the killing
            # blow). The `elif drawn is None:` below still runs, so a
            # pipeline that could not draw the body still blits it.
            if e.state.name == "DYING":
                flash_t = 0.0
                mine_flash = False
                generic_flash = False
            w, h = sprite.get_size()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_mine_death_plays_its_clip.py -v`

Expected: PASS (9 tests en total).

- [ ] **Step 5: Commit**

```bash
git commit -m "feat: BLOQUE 78 - la mina moribunda dibuja su clip death, sin overlay" -m "_enemy_pipeline_clip ramificaba por mine_state y nunca consultaba animation_state, asi que una mina DYING seguia dibujando open3: cero frames de explosion. Ahora una mina DYING devuelve el clip death (frame 0 fijo: los 10 frames son byte-identicos) y el overlay blanco se apaga, porque el clip death es toda la visual." -- src/ui/gameplay_runtime.py tests/test_mine_death_plays_its_clip.py
```

---

## Task B3: El bookkeeping una sola vez, el release diferido y los dos guards

**Files:**
- Modify: `src/ui/gameplay_runtime.py` — `_on_enemy_killed` (2795-2902), `_handle_collisions` (`:2518` y `:2617`)
- Test: `tests/test_mine_death_plays_its_clip.py` (agregar)

**Interfaces:**
- Consumes: `Enemy.state == DYING` de la Task B1.
- Produces: `_on_enemy_killed` es idempotente (limpia `e.on_death` al entrar) y difiere el release de la mina; `_handle_collisions` salta a los enemigos `DYING` en los DOS loops.

- [ ] **Step 1: Write the failing test**

Agrega al final de `tests/test_mine_death_plays_its_clip.py`:

```python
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
    assert rt._enemy_pipeline_clip(e) == ("death", 0)   # y explotando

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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_mine_death_plays_its_clip.py -v -k "counted_once or released_only or does_not_damage"`

Expected: FAIL —
- `test_the_score_is_counted_once`: el flag `on_death` sigue en `True` (el `_on_enemy_killed` de hoy no lo limpia) → el assert de `on_death` falla, y el puntaje se cuenta dos veces.
- `test_the_mine_is_released_only_when_it_is_dead`: `e.active` es `False` (hoy se libera en el acto) → el assert de "todavia esta en el pool" falla.
- `test_a_dying_mine_does_not_damage_the_player`: el jugador pierde vida → falla.

- [ ] **Step 3: Write minimal implementation**

**3a. `_on_enemy_killed`** — el flag se limpia **al entrar** (idempotencia, D9). Al principio del método (después de la línea 2795):

```python
    def _on_enemy_killed(self, e: Enemy) -> None:
        # BLOQUE 78: the idempotence. The flag is cleared ON ENTRY: the
        # bullet path calls this method WITHOUT clearing `on_death`, so
        # with the mine's deferred release the flag stayed alive and the
        # next tick of `_update_enemies` called this method again: double
        # score, double drop, double wave count.
        e.on_death = False
        score = _ENEMY_SCORE.get(e.kind, 50)
```

**3b. `_on_enemy_killed`** — el release final (línea 2902) se difiere para la mina:

```python
        # Free
        # BLOQUE 78: the mine is NOT released here. Its `death_timer` marks
        # it DEAD and the cull that already exists in `_update_enemies`
        # (:2157) takes it out of the pool when the explosion ends. The
        # other kinds are released in the act, as they always were.
        if e.kind != EnemyKind.MINE_ASTEROID:
            self._enemies.release(e)
```

**3c. `_handle_collisions`** — el guard de los **DOS** loops. En la línea 2518 (balas ↔ enemigos) y en la línea 2617 (enemigos ↔ jugador):

```python
                if not e.active or e.state.name in ("DEAD", "DYING"):
                    continue
```

(en el segundo loop, la indentación es de 12 espacios, no de 16: es el `for e in self._enemies.pool:` del bloque "Enemies ↔ player (Kamikaze / contact)".)

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_mine_death_plays_its_clip.py -v`

Expected: PASS (13 tests en total).

- [ ] **Step 5: Run the whole suite (the bookkeeping is shared)**

Run: `python -m pytest tests --tb=no`

Expected: **2 failed** (los dos de `test_status_block_is_fresh.py`: la fila `Rama` y la fila `Tests`, rojo por construcción en una rama de feature) y el resto en verde.

Prestá atención a estos, que llaman `_on_enemy_killed` directo y no se tocan: `tests/test_bloque_50_1.py:125`, `tests/test_gameplay_runtime.py:303`, `:316`, `:1000`, `:1061`, `:1062`, `:1076`. Los 7 tienen que seguir dando el mismo resultado (D9 no puede cambiarles la respuesta).

- [ ] **Step 6: Commit**

```bash
git commit -m "feat: BLOQUE 78 - la mina se libera al morir y el bookkeeping se cobra una vez" -m "_on_enemy_killed libera al enemigo en la misma llamada, asi que la mina desaparecia en el frame en que moria. Ahora la mina NO se libera aca: su death_timer la marca DEAD y el cull que ya existe en _update_enemies la saca del pool. Y el metodo limpia on_death al entrar, porque el camino de la bala no lo limpiaba y el tick siguiente cobraba el puntaje dos veces. El guard de DYING va en los dos loops de _handle_collisions: sin el del contacto, la mina moribunda seguia danando al jugador." -- src/ui/gameplay_runtime.py tests/test_mine_death_plays_its_clip.py
```

---

## Task B4: El PNG que confirma la explosión

**Files:**
- Create (gitignored): `tools/playtest_out/capture_mine_death.py` y `tools/playtest_out/bloque_78_mina_explosion.png`
- Test: la confirmación del usuario (no es automática).

**Interfaces:**
- Consumes: la mina que explota de la Task B3.
- Produces: un PNG que el usuario mira y confirma (R3, criterio de aceptación 9).

**El riesgo R3 es real y conocido**: el clip `death` de la mina tiene `canvas = [32, 32]` contra el `[64, 64]` del set, así que la explosión se dibuja a la mitad del tamaño del cuerpo de la mina, centrada en la posición de la mina (`pivot = "fixed"`). Eso lo decide el usuario, no el agente.

- [ ] **Step 1: Write the capture script**

Crea `tools/playtest_out/capture_mine_death.py`:

```python
"""BLOQUE 78: captura la explosion de la mina (BLOQUE 78, R3).

El script es de un solo uso y vive en tools/playtest_out/ (gitignored).
Dibuja la mina en 4 momentos: viva, y con su reloj de muerte en 0.25 s, 0.15 s
y 0.05 s, y los junta en una tira PNG para que el usuario la confirme.
"""
from __future__ import annotations

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

import pygame

pygame.init()
pygame.display.set_mode((320, 480))

from src.entities.enemies import EnemyKind
from src.ui.gameplay_runtime import GameplayRuntime


def _noop_transition(state) -> None:
    pass


def main() -> int:
    rt = GameplayRuntime(transition_to=_noop_transition, is_boss=False, act=1)
    rt.on_enter()

    strip = pygame.Surface((320 * 4, 480))
    frames = []
    for index, remaining in enumerate((None, 0.25, 0.15, 0.05)):
        e = rt._enemies.spawn(EnemyKind.MINE_ASTEROID, 160.0, 240.0)
        e.mine_state = "open3"
        e.hp = 1
        if remaining is not None:
            e.apply_damage(1)
            # El reloj se pone a mano para ver tres momentos distintos.
            # OJO: `update()` con dt=0 no hace nada (corta en `dt <= 0.0`),
            # asi que el reloj se setea DESPUES, no con un tick.
            e.death_timer = remaining
        target = pygame.Surface((320, 480))
        rt._draw_enemy_scaled(target, e, 0, 0)
        frames.append(target)
        strip.blit(target, (320 * index, 0))

    out = Path(__file__).resolve().parent / "bloque_78_mina_explosion.png"
    pygame.image.save(strip, str(out))
    print(f"OK: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
```

- [ ] **Step 2: Run it**

Run: `python tools/playtest_out/capture_mine_death.py`

Expected: imprime `OK: ...\bloque_78_mina_explosion.png` y el archivo existe.

- [ ] **Step 3: Read the PNG**

Run: leé el PNG con la herramienta de imágenes y mirá las cuatro columnas: la primera es la mina viva, las otras tres son la explosión en distintos momentos del reloj.

**Qué mirar:** que la explosión aparezca centrada sobre la mina, que se vea el clip `death` (el comando, no `open3`), y que NO esté lavada en blanco (D11).

- [ ] **Step 4: The user confirms**

Mostrale el PNG al usuario y esperá su veredicto. Si dice que la explosión se ve mal (muy chica, descentrada, o lavada), **pará acá** y ajustá con su guía: el arte no se regenera, y el `canvas = [32, 32]` del clip es lo que produce el tamaño.

- [ ] **Step 5: Commit (sólo si el PNG confirmo el diseño)**

El PNG vive en `tools/playtest_out/` (gitignored), así que **no se commitea**. Si el usuario，调整 y hay un cambio de código, ese cambio va en su propio commit con el prefijo que corresponda.

---

## Task final: Verificación y cierre

**Files:**
- Modify: `.synapse` (el estado de la rama)

**Interfaces:**
- Consumes: todo lo anterior.
- Produces: la rama verificada y el `.synapse` al día.

- [ ] **Step 1: La suite entera**

Run: `python -m pytest tests --tb=no`

Expected: **2 failed**: los dos de `tests/test_status_block_is_fresh.py` (la fila `Rama` y la fila `Tests`), rojo por construcción en una rama de feature, y el resto en verde. Medido el 2026-12-04: **3229 pass + 2 fail + 6 skip + 1 xfail = 3238**.

- [ ] **Step 2: Los dos gates**

Run: `python tools/sprite_pipeline/gate_ci.py`

Expected: `PHASE 1 GATE OK` y `PHASE 2 GATE OK`, ningún `GATE SKIPPED`.

- [ ] **Step 3: La auditoría SF+SM**

Run: `python C:\Users\Lerius\.minimax\skills\sf-sm-doctor\scripts\audit_sf_sm.py . --perfil=lite`

Expected: `SF COMPLIANCE (lite): 7/7`.

- [ ] **Step 4: R1 y los goldens**

Run: `git diff --stat 542738e -- '*.png'`
Expected: vacío.

Run: `python tools/capture/layerstack_frames.py --check`
Expected: `GOLDENS MATCH` con los 6 frames.

Run: `python main.py --check-pipeline`
Expected: exit 0 y `layers: 33`.

- [ ] **Step 5: Actualizar el `.synapse`**

El `.synapse` es CRLF en el working tree: se edita con un script Python que replacement por bytes (`read_bytes` / `decode` / `replace` / `write_bytes`), nunca con un editor de texto. Cambiá `current_objective` para que diga:

- qué se implementó (las 4 capas del HUD y la mina que explota 0,3 s),
- los commits de la rama (con su SHA),
- que el PNG de la explosión quedó confirmado por el usuario,
- que la suite da 1 fallo por construcción (la fila `Rama` del STATUS) y que el STATUS **no** se regenera en esta rama.

Y agregá el `.synapse` al `active_context_pointers` si el plan no está primero.

Verificá el round-trip: el archivo tiene que seguir siendo JSON válido con `indent=2, ensure_ascii=False` y CRLF.

- [ ] **Step 6: Commit del `.synapse`**

```bash
git commit -m "docs: BLOQUE 78 - el HUD en 4 capas y la mina que explota quedan implementados" -m "El .synapse registra que la rama implementa el spec del BLOQUE 78: las cuatro capas del HUD (z 23..26, el z renumerado a 0..32) y la mina que muestra su clip death durante 0,3 s antes de ser liberada por el cull. Suite: 3208 pass + 6 skip + 1 xfail y 1 fail por construccion (la fila Rama del bloque STATUS, que no se regenera en una rama de feature). Los dos gates OK y SF+SM 7/7." -- .synapse
```

- [ ] **Step 7: El handoff**

Si el BLOQUE 78 se cierra, escribí `docs/handoffs/HANDOFF-BLOQUE-78-HUD-CAPAS-MINA-2026-12-04.md` con el mapa autoritativo (qué cambió, con qué SHA, qué queda pendiente) y rutealo desde el `CONTEXT.md` del silo y el `.synapse`. **No** lo commitees sin que el usuario lo pida.

---


---

# Parte C — La explosión de la mina, como partícula

*Fase 2,decideda por el usuario el 2026-12-04 18:11:* quitar el cuadrado blanco, más grande, y
que funcione e interactúe como una partícula.

| Task | Qué | Archivo |
|---|---|---|
| **C1** | El recorte del matte: `strip_white_matte()`, flood fill desde el borde | `src/anim/matte.py` (nuevo) |
| **C2** | El sprite de la explosión: recortado y ampliado x3, cacheado | `src/systems/mine_explosion.py` (nuevo) |
| **C3** | El motor aprende a llevar arte: `P_EXPLOSION`, `set_kind_surface()`, `_scaled_for_radius()`, `emit(expand=...)` | `src/systems/particle_engine.py` |
| **C4** | El runtime: la mina `DYING` no dibuja cuerpo; al morir emite la partícula | `src/ui/gameplay_runtime.py` |
| **C5** | Los tests: 15 nuevos + los 3 reescritos + los 2 del conteo de tipos | `tests/` |
| **C6** | Las contraposiciones, EJECUTADAS (mutación → rojo → verde) | `tools/playtest_out/c6_contraposiciones.py` |
| **C7** | Los gates, los goldens, el diff de PNG y el PNG de confirmación | — |

## Task C1: el recorte del matte

```python
# src/anim/matte.py
MIN_LIGHT = 200
MAX_WARMTH = 6

def is_matte_pixel(rgb) -> bool:
    r, g, b = rgb[0], rgb[1], rgb[2]
    return min(r, g, b) >= MIN_LIGHT and (r - b) <= MAX_WARMTH

def strip_white_matte(surface) -> pygame.Surface:
    """Copia de la superficie sin el fondo blanco (flood fill desde el borde)."""
```

La regla del calor es lo que separa el fondo del humo: el humo de la explosión es **cálido**
(`r - b >= 8`), el fondo es **neutro** (`r - b <= 6`).

## Task C2: el sprite de la explosión

```python
# src/systems/mine_explosion.py
def explosion_surface() -> pygame.Surface | None:
    """La superficie de la explosión, o None si el arte no está."""
```

`load_player_for_kind("mine_asteroid").surface("death", 0)` → `strip_white_matte()` →
`pygame.transform.scale(cut, (96, 96))` (NEAREST). Cacheado a nivel de módulo.

## Task C3: el motor de partículas

```python
P_EXPLOSION = 19    # the mine's death art, as a particle
P_KIND_COUNT = 20

_RADIUS_SCALED_KINDS = frozenset({P_SHOCKWAVE, P_RING_FILL, P_RING_THICK, P_EXPLOSION})
_SPRITE_KINDS = frozenset({P_EXPLOSION})

def set_kind_surface(self, kind: int, surface: pygame.Surface) -> None: ...
def _scaled_for_radius(self, kind, radius, base=None) -> pygame.Surface | None: ...
```

`emit()` gana `expand: float | None = None`.

## Task C4: el runtime

```python
def _emit_mine_explosion(self, x: float, y: float) -> None:
    surface = explosion_surface()
    if surface is None:
        return
    self._particles.set_kind_surface(P_EXPLOSION, surface)
    self._particles.emit(
        P_EXPLOSION, x, y,
        life=MINE_DEATH_DURATION_S,
        radius=MINE_EXPLOSION_RADIUS_PX,
        expand=MINE_EXPLOSION_GROW_PX_PER_S,
    )
```

Y en `_draw_enemy_scaled`, al principio:

```python
if e.kind == EnemyKind.MINE_ASTEROID and e.state.name == "DYING":
    return
```

## Task C6: las contraposiciones, ejecutadas

```powershell
python tools/playtest_out/c6_contraposiciones.py
```

Cada mutación rompe una garantía, el test tiene que ponerse rojo, y después todo vuelve a verde.
La salida real queda en `tools/playtest_out/c6_contraposiciones.txt`.

## Lo que este plan NO hace

- **No** cambia ni un byte de arte: los PNG de `Assets/` son intocables (R1).
- **No** reconstruye el `.exe` ni toca `VERSION` (P4.3).
- **No** toca el clip `death` de los otros 7 sets, ni su tiempo de vida.
- **No** cambia ningún test que llame `HUD.draw()` (D2): `draw()` no cambia de firma.
- **No** regenera el bloque STATUS (el fallo de `test_status_block_is_fresh` es por construcción en una rama de feature).
- **No** arregla el residuo de `pyproject.toml` (4 rangos más y `numpy` sin declarar).
- **No** toca el 4.8 (la cache del lowpass): es audio y la regla de la casa es preguntar antes.
- **No** decide la tanda 6 (código muerto) ni el 1.12 (prefijo `ci:`).
