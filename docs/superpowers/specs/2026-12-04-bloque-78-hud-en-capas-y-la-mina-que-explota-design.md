# BLOQUE 78 — el HUD en capas y la mina que explota

**Fecha:** 2026-12-04 · **Rama:** `bloquec-78-hud-capas-mina` (base `bloquec-67-goliath-port` @ `c57805e`)
**Estado:** diseño aprobado por el usuario el 2026-12-04. Este documento es el spec; el plan sale de `writing-plans`.
**Verificación del 2026-12-04:** el spec se verificó contra el árbol real (suite completa, los dos
gates y la auditoría SF+SM). Esa pasada encontró **7 defectos**, marcados abajo con `⚠ 2026-12-04`:
3 criterios de aceptación que no hacen lo que prometen y 4 decisiones que el código contradice o
deja ambiguas.

Dos cosas, independientes entre sí, que comparten el mismo BLOQUE porque las dos son
"la capa que no existe": el HUD dibuja cuatro elementos desde **una** capa, y la mina
muere **sin** mostrar su clip de explosión. Se pueden implementar y verificar por separado;
el plan las ordena.

---

## 1. El problema, en números

### 1.1 El HUD es una sola capa

- `src/ui/gameplay_layers.py:48-79` declara **30 capas**, `z` 0..29. El HUD es **una**:
  `("hud", "_draw_hud", 23, _PLAIN)` (línea 72).
- `src/ui/hud.py:120` — `HUD.draw()` dibuja **cuatro** elementos: barra de HP (`:141`),
  barra de overheat (`:179`), fila de misiles (`:214`) y puntaje (`:319`).
  `_draw_missile_icon` (`:231`) es un helper del renglón de misiles, **no** un quinto elemento.
- La columna izquierda es una cadena, pero **aritmética pura** (`:133-137`):
  `y0 = INTERNAL_H - (3 * ROW_H + HUD_MARGIN)` = `480 - (3*11 + 3)` = **444**, y cada fila
  devuelve `y + ROW_H` (444 → 455 → 466). No hay estado compartido entre filas: cada una
  puede calcular su propio `y`.
- El puntaje no usa la cadena: `oy = INTERNAL_H - SCORE_FONT_SIZE - HUD_MARGIN - 2`
  = `480 - 16 - 3 - 2` = **459** (`:347` y `:363`).
- `tests/test_layer_stack_order.py:74` exige `tuple(layer.z ...) == tuple(range(len(EXPECTED)))`:
  **contiguo y único**, sin huecos. `:100-105` exige que la aridad de cada método coincida
  con su firma real (`len(params) == arity`). `:83-84` exige que el método exista en el runtime.
- `HUD.draw()` tiene llamadores fuera del runtime: `tests/test_hud.py` (3),
  `tests/test_hud_font_cache.py` (2), `tests/test_gameplay_runtime.py` (2) y
  `tools/sprite/sprite_forge.py:748`.
- El conteo de capas que reporta `main.py --check-pipeline` sale de `len(LAYER_BODIES)`
  (`main.py:320`): no hay ningún `30` hardcodeado que actualizar.

### 1.2 La mina muere sin explosión

- `src/entities/enemies/enemy.py:652-658` — `apply_damage` con `hp <= 0` pone
  `state = DYING`, `animation_state = "death"`, `animation_frame = 0` y `on_death = True`.
- `src/ui/gameplay_runtime.py:5585-5593` — `_enemy_pipeline_clip` ramifica por
  **`mine_state`** y **nunca** consulta `animation_state`. Una mina `DYING` sigue
  dibujando `open3`.
- `src/ui/gameplay_runtime.py:2902` — `_on_enemy_killed` termina con
  `self._enemies.release(e)` (`# Free`). El enemigo se libera **en la misma llamada**.
- Consecuencia medida: todo enemigo muestra **1 frame** de su clip `death` y desaparece
  (la colisión ocurre después de `_update_enemies` en el mismo frame, así que alcanza a
  dibujarse una vez). La mina muestra **1 frame de `open3`**: cero frames de explosión.
- El clip `death` de la mina (`Assets/sprites/enemies/mine_asteroid/manifest.toml:70-79`):
  **10 frames**, `distinct = 1` (los 10 son byte-idénticos), `mode = "archive"`,
  `loop = false`, `on_end = "hold"`, `canvas = [32, 32]` — la mitad del canvas del set
  (`[meta] canvas = [64, 64]`). El `[[parts]] id = "body"` del set lleva `scale = [1.05, 1.05]`.
- `enemy.py:992` — `_update_mine_asteroid` **no** consulta `state`: una mina moribunda
  sigue derivando y, en `open3`, sigue disparando (`on_fire = True` cada
  `MINE_FIRE_INTERVAL_S`, `:1090-1101`).
- `enemy.py:638` — `apply_damage` sólo bloquea `DEAD`: una mina `DYING` **se puede volver
  a golpear** (y `on_death` volvería a `True`).
- `enemy.py:595` — `hit()` setea `hit_timer` **siempre**, incluso en un golpe inmune: un
  golpe sobre una mina moribunda la lavaría en blanco **encima** de la explosión.
- `gameplay_runtime.py:5497-5501` — `_draw_enemy_scaled` aplica el overlay blanco si
  `flash_t > 0` **o** `e.hit_timer > 0`, y **no** consulta `animation_state`. Una mina
  `DYING` dibujaría la explosión con un overlay blanco al 70 % encima.
- Los llamadores de `_on_enemy_killed` son **seis**: colisión de bala (`:2545`),
  láser (`:1057`), misil (`:1383`), bomba (`:1552`), kamikaze (`:2624`, incondicional) y el
  flag `on_death` que consume `_update_enemies` (`:2147-2149`).
- ⚠ 2026-12-04 — `hit()` setea `self.hit_timer = HIT_FLASH_DURATION_S` en `enemy.py:595`,
  **antes** de cualquier guarda, y recién después llama a `apply_damage` (`:611`). Un guard
  de `DYING` puesto al final no evita el flash: tiene que ir **antes** de `:595`.
- ⚠ 2026-12-04 — `hit()` pone `self.alive = False` al matar (`:611-613`) y hay un test que lo
  asserts (`tests/test_mine_hit_flash.py:86` `test_mine_open3_destroyed_at_zero_hp`, `:92`).
  `alive` y `active` son atributos distintos: `_update_enemies` sólo salta `not e.active`
  (`:2119-2120`) y `Enemy.update()` corta en `not self.active` / `DEAD` (`:678`), así que una
  mina con `alive == False` **sigue tickeando**, llega a `DEAD` y el cull de `:2157` la
  libera. D6/D8 funcionan: **no** hay que agregar un guard por `alive`.
- ⚠ 2026-12-04 — hay **dos** guards de `DEAD` en `_handle_collisions`, no uno: `:2518`
  (balas ↔ enemigos) y `:2617` (enemigos ↔ jugador). El segundo es el que hace daño al
  jugador por contacto (`:2620`), y el kamikaze de `:2622-2624` llama `apply_damage(99)` +
  `_on_enemy_killed` **sin condición**.
- ⚠ 2026-12-04 — `_on_enemy_killed` también se llama **desde los tests**, en 7 sitios:
  `tests/test_bloque_50_1.py:125` y `tests/test_gameplay_runtime.py:303`, `:316`, `:1000`,
  `:1061`, `:1062`, `:1076`. Ninguno mata una mina, pero son la red de regresión del
  bookkeeping: D9 no puede cambiarles el resultado.

---

## 2. Decisiones

**D1 — El HUD se abre en 4 capas.** `hud_hp`, `hud_overheat`, `hud_missiles`, `hud_score`,
en ese orden, en `z` 23..26. Las 6 capas que hoy están en 24..29 suben **3** y quedan en
27..32. Total: **33 capas, `z` 0..32**, orden relativo idéntico.
*(El resumen de la sesión anterior decía "34 capas, z 0..33" y "el HUD toma 23-27": es un
error de aritmética — 30 − 1 + 4 = 33, y 4 capas ocupan 23..26.)*

**D2 — `HUD.draw()` no se borra.** Sigue siendo la API pública que usan 3 archivos de test
y `sprite_forge`. Las 4 capas llaman a los 4 sub-métodos, no a `draw()`.

**D3 — El `y` de cada fila sale de UN helper puro.** `left_column_y(row)` en `hud.py`, usado
por `draw()` **y** por las 3 capas de la columna izquierda. Una sola definición de la
aritmética (la misma regla que `enemies_root` y `_is_set` en el BLOQUE 76).

**D4 — Cuatro métodos nuevos en el runtime, aridad 1.** `_draw_hud_hp`,
`_draw_hud_overheat`, `_draw_hud_missiles`, `_draw_hud_score`, cada uno `(target)`. Se
declaran en el Protocol `_RuntimeLike` de `gameplay_layers.py`. **`_draw_hud` se borra**:
verificado que sus únicos llamadores son la entrada `hud` de `_LAYERS` y su propia
declaración en el Protocol (`gameplay_layers.py:72` y `:159`) — sacada la capa, queda
código muerto, y este BLOQUE no crea código muerto. Su entrada del Protocol se borra con él.

**D5 — El ratio del puntaje queda en un helper con nombre.** `_hud_kill_ratio()` en el
runtime, con la lógica que hoy vive en `_draw_hud` (`:4249-4251`: `ratio = 1.0`, y
`min(1.0, kills / spawned)` sólo si `spawned > 0`). Un solo llamador
(`_draw_hud_score`), pero la regla es una regla y no un detalle de la capa del puntaje:
así un test la puede fijar.

**D6 — La mina explota 0,3 s.** `MINE_DEATH_DURATION_S = 0.3` en `src/core/settings.py` y un
campo nuevo `death_timer` en `Enemy`, que `apply_damage` inicializa al matar **sólo si
`self.kind == EnemyKind.MINE_ASTEROID`**. El timer se
descuenta en `Enemy.update()`, **antes** de la rama de la mina (que es la que hoy se salta
el tick de animación), así que una mina `DYING` sigue contando pero no hace nada más:
**no** deriva, **no** dispara, **no** transiciona de estado y **no** puede recibir un golpe.
Cuando `death_timer` llega a 0, `update()` la marca `DEAD`.

⚠ 2026-12-04 — **el "sólo la mina" no es opcional.** Los otros 9 kinds ya tienen su camino
de muerte: `update()` avanza `animation_frame` y al llegar a 10 vuelve a `idle`
(`enemy.py:703-717`), y hay tests que lo fijan (`tests/test_enemies.py:150-154` exige
`state == EnemyState.DYING` tras el golpe mortal; `tests/test_redesign_sprites.py:243-247`
exige `animation_state == "death"` y `animation_frame == 0`). Un `death_timer` genérico les
cambiaría el camino sin que el BLOQUE 78 lo pida. (Ojo con las dos cuentas, que no son la
misma: el enum tiene **10 arquetipos** —`tests/test_enemies.py:29`— y por eso aquí son 9 los
otros; los **sets de sprites** son 8, y por eso D8 habla de 7 sets.)

**D7 — El bookkeeping no se postpone.** Puntaje, drop de powerup, popup, SFX, progreso de
oleada y cadena siguen pasando **al morir**, dentro de `_on_enemy_killed`. Sólo el *release*
se difiere.

**D8 — El release se difiere sólo para la mina, y sin código nuevo en el runtime.**
`_on_enemy_killed` no libera a una mina `DYING` (`:2902` queda condicionado). La liberación
la hace el cull que **ya existe** en `_update_enemies` (`:2157`, `e.state.name == "DEAD"`):
la mina llega a `DEAD` cuando vence su timer y el cull la saca del pool. Los otros 7 sets
siguen liberándose en el acto (no se tocan).

**D9 — `_on_enemy_killed` es idempotente.** Limpia `e.on_death` al entrar. **Sin esto**, con
el release diferido el flag quedaría vivo y el tick siguiente de `_update_enemies` volvería
a llamar `_on_enemy_killed`: doble puntaje, doble drop, doble conteo de oleada.

⚠ 2026-12-04 — la idempotencia tiene que aguantar **dos** caminos, no uno: el del flag
(`:2147-2149`) y el **directo e incondicional** del kamikaze (`:2622-2624`, que llama
`apply_damage(99)` y `_on_enemy_killed` sin mirar si el enemigo ya está muerto). Hoy el
release inmediato tapa el segundo. Y los 7 llamada desde tests (§1.2) tienen que seguir
dando el mismo resultado: `_on_enemy_killed` no puede empezar a devolver otra cosa.

⚠ 2026-12-04 — **el mecanismo son dos piezas, no una.** Limpiar `on_death` corta el camino del
flag (`:2147-2149`) y nada más. Los otros tres caminos directos están **verificados** como
`if killed:` — láser (`:1056-1057`), misil (`:1382-1383`) y bomba (`:1551-1552`) — así que el
que los frena es el guard de `DYING` de **D10** (`apply_damage` / `hit()` devuelven `False`),
no D9. **D9 sin D10 no alcanza**: con el release diferido, una mina que sigue 0,3 s en el pool
puede recibir la bomba y cobrar dos veces. El único llamador incondicional es el kamikaze
(`:2622-2624`), y es de `EnemyKind.KAMIKAZE`, que se libera en el acto: no aplica. La
contraposición de esto es **G5**.

**D10 — El hitbox se apaga, en los DOS loops.** `_handle_collisions` salta a los enemigos
`DYING` igual que hoy salta a los `DEAD`, y eso hay que hacerlo en **`:2518` (balas ↔
enemigos) y en `:2617` (enemigos ↔ jugador)**. Y `apply_damage` / `hit()` devuelven `False`
para `DYING` sin tocar `hit_timer` (defensa en profundidad: el misil, la bomba y el láser
también llaman a estos métodos).

⚠ 2026-12-04 — el guard de `hit()` va **antes** de `enemy.py:595` (donde se setea
`hit_timer`), no después: si va después, el golpe inmune igual lava el sprite en blanco.
⚠ 2026-12-04 — sin el guard de `:2617`, una mina `DYING` **sigue dañando al jugador por
contacto** (`:2620`) durante sus 0,3 s de explosión. Es un cambio de comportamiento, y como
tal lleva test: una mina moribunda que toca al jugador no le saca vida.

**D11 — La explosión se dibuja limpia.** Mientras está `DYING`, la mina no lleva overlay de
flash: ni `_enemy_flash` ni `hit_timer`. El clip `death` es toda la visual. Esto incluye el
flash del **golpe mortal**: `hit()` setea `hit_timer` antes de delegar en `apply_damage`
(`enemy.py:595`), así que sin esta regla la explosión se vería lavada en blanco durante los
primeros 0,15 s de sus 0,3 s.

**D12 — El clip se elige por el estado.** `_enemy_pipeline_clip` devuelve `("death", 0)`
para una mina con `state == DYING`. **Frame 0 fijo**: los 10 frames son byte-idénticos
(`distinct = 1`), así que avanzar no cambia un píxel, y fijar el frame 0 no depende del tick
de animación que `_update_mine_asteroid` se salta.

**D13 — El camino legacy dice lo mismo.** `Enemy.animation_path` devuelve
`enemies/mine_asteroid/death/frame_00.png` para una mina `DYING`, para que el pipeline y la
ruta vieja no se contradigan.

---

## 3. File map

| Archivo | Qué cambia |
|---|---|
| `src/core/settings.py` | + `MINE_DEATH_DURATION_S = 0.3` |
| `src/ui/hud.py` | + `left_column_y(row)`; `draw()` lo usa; los 4 sub-métodos no cambian de firma |
| `src/ui/gameplay_layers.py` | `hud` → 4 capas; `z` renumerado; + 4 métodos en `_RuntimeLike`; − la entrada `_draw_hud` del Protocol |
| `src/ui/gameplay_runtime.py` | + `_draw_hud_hp/_overheat/_missiles/_score` y `_hud_kill_ratio()`; − `_draw_hud` (queda sin llamadores); `_enemy_pipeline_clip` devuelve el clip `death`; `_handle_collisions` salta `DYING`; `_on_enemy_killed` es idempotente y no libera a la mina; `_draw_enemy_scaled` no aplica overlay a una mina `DYING` |
| `src/entities/enemies/enemy.py` | + `death_timer` (lo inicializa `apply_damage`, lo descuenta `update()` y marca `DEAD` al vencer); `apply_damage` y `hit()` rechazan `DYING`; `_update_mine_asteroid` se detiene en `DYING`; `animation_path` devuelve el clip `death` |
| `tests/test_layer_stack_order.py` | `EXPECTED` pasa de 30 a 33 ids, con los 4 del HUD en el lugar del `hud` |
| `tests/` (nuevos) | `test_hud_is_four_layers.py`, `test_mine_death_plays_its_clip.py` |
| `tests/` (existentes, no se editan) | los 7 llamada a `_on_enemy_killed` (§1.2) y los que fijan el camino de muerte de los otros kinds (`test_enemies.py:150-154`, `test_redesign_sprites.py:243-247`) |

**No se toca:** ni un PNG de `Assets/` (R1), ni `tools/golden/` (los 6 goldens tienen que
seguir byte a byte iguales), ni el clip `death` de los otros 7 sets, ni `build.spec`, ni
`main.py` (el conteo de capas sale de `LAYER_BODIES`).

---

## 4. Riesgos

| # | Riesgo | Mitigación |
|---|---|---|
| R1 | El HUD en 4 capas mueve un píxel y rompe el golden | El golden `hud.png` + su `SHA256SUMS` son la prueba: el plan corre `tools/capture/layerstack_frames.py --check` y los 6 frames tienen que dar `GOLDENS MATCH` |
| R2 | El renumerado del `z` rompe el orden | `test_layer_stack_order.py` exige `z == range(33)`; el diff del orden relativo se revisa a mano (es una traslación, no un reordenamiento) |
| R3 | El clip `death` tiene `canvas = [32, 32]` contra el `[64, 64]` del set: el compositor podría centrarlo mal o escalarlo distinto | Se captura un PNG y **lo confirma el usuario** (regla de la casa: los cambios visuales se confirman con un frame explícito) |
| R4 | El doble llamado a `_on_enemy_killed` (D9) | Test que mata a la mina por bala y verifica que el puntaje sube **una** vez |
| R5 | La mina sigue disparando durante la explosión | Test que verifica `on_fire` en `False` y que no aparece ningún `BULLET_ENEMY_MINE` nuevo en los 0,3 s |
| R6 | Los 3 archivos de test que llaman `HUD.draw()` se rompen | `draw()` no cambia de firma (D2) |
| R7 | El `.exe` publicado queda desactualizado | **Decidido:** el `.exe` sólo se reconstruye con bump de versión (P4.3). Este BLOQUE no reconstruye nada |
| R8 | ⚠ 2026-12-04 — la mina `DYING` sigue dañando al jugador por contacto (`:2617-2620`) | El guard de `DYING` va en los **dos** loops de `_handle_collisions`, no sólo en `:2518` (D10) |
| R9 | ⚠ 2026-12-04 — un `death_timer` genérico cambia el camino de muerte de los otros 9 kinds | `death_timer` se inicializa **sólo** para `MINE_ASTEROID` (D6) |
| R10 | ⚠ 2026-12-04 — el implementador regenera el STATUS en la rama de feature y deja la línea de release roja | Criterio 1: la excepción está documentada; el bloque no se regenera fuera de la línea de release |

---

## 5. Aceptación

1. `python -m pytest tests --tb=no` → 0 fallos, **salvo una excepción conocida**: en una rama
   de feature, `tests/test_status_block_is_fresh.py` es rojo **por construcción**, porque el
   bloque STATUS describe la **línea de release**, no la rama en curso. Son **dos** tests
   rojos, no uno: `test_the_committed_block_says_what_the_generator_would_say` (la fila `Rama`,
   que el generador calcula como `bloquec-78-hud-capas-mina (en curso; la línea de release es
   bloquec-67-goliath-port)` mientras el bloque commiteado dice `bloquec-67-goliath-port`) y
   `test_the_committed_test_count_is_the_number_of_tests` (la fila `Tests`: el bloque dice
   3216 y la rama colecta más). Las filas de LOC también se mueven con la rama. Medido el
   2026-12-04: **2 failed, 3229 passed, 6 skipped, 1 xfailed**.
   **El bloque NO se regenera en la rama de feature**: al mergear, la rama vuelve a ser
   `bloquec-67-goliath-port` y el bloque quedaría viejo en la fila `Rama`. Se regenera **en
   la línea de release, después del merge** (`python tools/regen_status.py`): ahí las filas de
   `Rama`, `Tests` y LOC son las correctas.
2. `python tools/sprite_pipeline/gate_ci.py` → `PHASE 1 GATE OK` **y** `PHASE 2 GATE OK`, y
   ningún `GATE SKIPPED`. ⚠ 2026-12-04 — `gate.py` corre **una** fase por invocación
   (`--phase`, default 1, `gate.py:571-581`): con `gate.py` a secas se ve `PHASE 1 GATE OK`
   y la fase 2 queda **sin mirar**, que es un verde falso. El que itera las dos es `gate_ci.py`
   (`args.phase or PHASES`, `gate_ci.py:186`).
3. `python tools/capture/layerstack_frames.py --check` → `GOLDENS MATCH` con los 6 frames.
4. `git diff --stat c57805e -- '*.png'` → **vacío** (R1; `c57805e` es el punto de la rama).
5. `tuple(layer.z for layer in stack.layers) == tuple(range(33))` y los ids en el orden esperado.
6. Una mina golpeada hasta `hp <= 0` dibuja el clip `death` durante **0,3 s** (≈36 frames a
   120 Hz, que es la tasa real del juego: `tests/test_gameplay_runtime.py:327-329` tickea
   `rt.update(1.0 / 120.0)`) y después desaparece del pool. El test mide el **tiempo
   transcurrido**, no un conteo exacto de frames. ⚠ 2026-12-04 — el "≈18 frames a 60 Hz" que
   decía este criterio era un error: el juego corre a 120 FPS.
7. Durante esos 0,3 s: `on_fire` es `False`, ninguna bala nueva de la mina, `apply_damage`
   devuelve `False`, `hit()` devuelve `False` sin tocar `hit_timer`, y el overlay de flash no
   se dibuja.
8. El puntaje, el drop y el conteo de oleada suben **una** vez, en el tick de la muerte.
9. Un PNG de la explosión, confirmado por el usuario.
10. `python main.py --check-pipeline` → exit 0 y `layers: 33`. El número sale de
    `len(LAYER_BODIES)`, así que `main.py` no se toca; los documentos que dicen `layers: 30`
    (notas de v1.9.0 y v1.10.0, changelog) son registro histórico y no se editan.

---

## 6. Garantías y contraposiciones

La regla de la casa: *una garantía que el check no puede ver no es una garantía, es una
hipótesis*. Cada garantía se prueba con la mutación que la rompe, y el rojo se deja escrito.

| # | Garantía | Contraposición (la mutación que la rompe) |
|---|---|---|
| G1 | El HUD son 4 capas, `z` contiguo 0..32 y orden relativo intacto | Dejar una sola capa `hud` en `_LAYERS` → `test_layer_stack_order` rojo (ids y `z`) |
| G2 | El HUD en 4 capas no mueve un píxel | Cambiar el `y` de una fila → `layerstack_frames.py --check` rojo y el fingerprint del golden no coincide |
| G3 | La mina `DYING` dibuja el clip `death`, no `open3` | Quitar la rama `DYING` de `_enemy_pipeline_clip` → el test del clip rojo |
| G4 | La explosión dura 0,3 s y después la mina se libera | Poner `MINE_DEATH_DURATION_S = 0` → el test de la duración rojo |
| G5 | Ni un golpe, ni un disparo, ni un overlay durante la explosión | Sacar el guard de `DYING` en `apply_damage` → el test del doble pago rojo |
| G6 | El bookkeeping pasa una sola vez | Sacar la limpieza de `on_death` en `_on_enemy_killed` → el test del puntaje rojo (puntaje doble) |

---

## 7. Lo que NO hace

- **No** cambia ni un byte de arte: los PNG de `Assets/` son intocables (R1).
- **No** reconstruye el `.exe` ni toca `VERSION` (P4.3).
- **No** toca el clip `death` de los otros 7 sets, ni su tiempo de vida.
- **No** cambia ningún test que llame `HUD.draw()` (D2).
- **No** arregla el residuo de `pyproject.toml` (4 rangos más y `numpy` sin declarar).
- **No** toca el 4.8 (la cache del lowpass): es audio y la regla de la casa es preguntar antes.
- **No** decide la tanda 6 (código muerto) ni el 1.12 (prefijo `ci:`).


---

## 8. Fase 2 — la explosión de la mina, como partícula

*Decisión del usuario (2026-12-04 18:11):* «obviamente debemos quitar el cuadrado blanco. la
explosión debe ser borderless y debe funcionar e interactuar como una partícula. también has que
ser más grande.»

Las tres cosas, una por una.

**D14 — El fondo se recorta EN MEMORIA, y el PNG del repo no se toca.**
El recorte es un *flood fill desde el borde* (`src/anim/matte.py`): sólo se va el blanco
**neutro y claro** (`min(r,g,b) >= 200` y `r - b <= 6`) que **toca el borde**. El humo de la
explosión es **cálido** (su sombreado va de `r` a `b`), así que el calor lo salva del recorte; y
el núcleo a blanco vivo del fuego está **encerrado** por las rocas y el humo, así que el
recorte — que sólo come lo que toca el borde — no lo alcanza. Medido: 532 px de fondo fuera (el
borde entero de la explosión queda transparente), el núcleo intacto.

⚠ 2026-12-04 — **por qué NO se arreglan los 10 PNG.** El gate del pipeline (**P2-G5**) mide
`git diff e619527..HEAD -- '*.png'` y falla si cambia **un solo byte** del arte; y `e619527` es
un ancestro de esta rama, así que arreglar el PNG pone el gate en rojo. Abrir una "Fase 3" del
gate es un cambio de arquitectura que nadie pidió. El recorte va en el **runtime**, que es donde
el sprite se prepara. El PNG sigue con su matte en disco, y un test lo deja escrito
(`test_the_art_on_disk_is_untouched`).

**D15 — La explosión es UNA partícula, y el motor aprende a llevar arte.**
Nuevo tipo `P_EXPLOSION` (19) en `src/systems/particle_engine.py`: el primero cuya superficie
base **no** es una forma procedural. El runtime registra el arte con `set_kind_surface()`, el
radio lo escala (como los anillos) y **el motor no lo tiñe**: el arte tiene sus propios colores,
y tintarlo dejaría el fuego de naranja a rojo.

**D16 — La mina `DYING` no dibuja cuerpo.** La explosión la dibuja la capa `particles` (z=19), por
encima de la capa `enemies` (z=3). Si la mina siguiera dibujándose, su arte quedaría **debajo**
del fuego. `_enemy_pipeline_clip` devuelve `None` para una mina `DYING` (no hay clip) y
`_draw_enemy_scaled` no dibuja nada.

**D17 — La explosión es más grande que la mina.** El arte es 32×32 y se dibuja a **96×96**
(`MINE_EXPLOSION_SCALE = 3`): más grande que el cuerpo de la mina (64×64), porque una explosión
tiene que ser más grande que lo que explotó. Medido: **84×81 px** visibles al aparecer (la mina
viva: 64×62), creciendo hasta 95×95 mientras se apaga.

**D18 — La vida de la explosión es la de la mina.** `MINE_DEATH_DURATION_S = 0.3`: la partícula
vive lo mismo que la mina `DYING`, y se desvanece con su vida (`fade`) mientras **crece**
(`expand = 30 px/s`).

**D19 — El radio deriva de la escala.** `MINE_EXPLOSION_RADIUS_PX = 16.0 * MINE_EXPLOSION_SCALE`:
el radio **es** la mitad del arte dibujado, así que la explosión llena su círculo exacto y no hay
dos verdades.

**D20 — `expand` se puede pedir por partícula.** `emit(..., expand=...)` acepta el crecimiento:
así el número vive en UN solo sitio (los settings) y la config del tipo queda como default.

### 8.1 File map de la Fase 2

| Archivo | Qué |
|---|---|
| `src/anim/matte.py` | **nuevo** — `strip_white_matte(surface)`: el flood fill desde el borde |
| `src/systems/mine_explosion.py` | **nuevo** — `explosion_surface()`: el arte recortado y ampliado, cacheado |
| `src/systems/particle_engine.py` | + `P_EXPLOSION` (19), `P_KIND_COUNT = 20`, `set_kind_surface()`, `_scaled_for_radius()`, `emit(expand=...)` |
| `src/core/settings.py` | + `MINE_EXPLOSION_SCALE`, `MINE_EXPLOSION_RADIUS_PX`, `MINE_EXPLOSION_GROW_PX_PER_S` |
| `src/ui/gameplay_runtime.py` | + `_emit_mine_explosion()`; la mina `DYING` no dibuja cuerpo; `_enemy_pipeline_clip` devuelve `None` |
| `tests/test_mine_explosion_is_a_particle.py` | **nuevo** — 15 tests |
| `tests/test_mine_death_plays_its_clip.py` | 3 tests reescritos (el clip `death` ya no es un clip del enemigo) |
| `tests/test_particle_engine.py`, `tests/test_bloque_58_8_3.py` | el conteo de tipos: 19 → 20 |

### 8.2 Riesgos de la Fase 2

| # | Riesgo | Qué se hizo |
|---|---|---|
| R-2.1 | Arreglar el PNG rompe el gate P2-G5 | el recorte es en memoria (D14); `git diff --stat 542738e -- '*.png'` vacío |
| R-2.2 | El recorte se come el núcleo del fuego | el flood fill sólo come lo que toca el borde, y el núcleo está encerrado (D14) |
| R-2.3 | El motor tiñe el arte y el fuego queda rojo | los tipos con sprite no se tiñen (D15), y hay un test que lo fija |
| R-2.4 | La mina sigue dibujándose debajo del fuego | el guard en `_draw_enemy_scaled` (D16) |
| R-2.5 | La explosión cambia los goldens | los 6 goldens siguen dando `GOLDENS MATCH`: la mina del golden está `open3`, no `DYING` |
| R-2.6 | El upscale del arte se ve borroso | `pygame.transform.scale` es NEAREST al ampliar (medido: un patrón de 2×2 ampliado a 8×8 conserva los 4 colores) |

### 8.3 Garantías de la Fase 2 (con su contraposición)

| # | Garantía | La mutación que la rompe | Test |
|---|---|---|---|
| G7 | El sprite de la explosión no tiene cuadrado blanco | desactivar `is_matte_pixel` | `test_the_explosion_sprite_has_no_white_square` |
| G8 | La mina `DYING` no dibuja cuerpo | sacar el guard de `_draw_enemy_scaled` | `test_a_dying_mine_draws_no_body` |
| G9 | La mina `DYING` no tiene clip | devolver `("death", 0)` | `test_a_dying_mine_has_no_pipeline_clip` |
| G10 | Al morir la mina hay UNA partícula de explosión | quitar la llamada a `_emit_mine_explosion` | `test_the_mine_emits_one_explosion_particle` |
| G11 | La explosión crece mientras se apaga | `expand = 0` (las DOS fuentes) | `test_the_explosion_grows` |
| G12 | La explosión se desvanece | `fade = False` | `test_the_explosion_fades` |
| G13 | El motor no tiñe el arte | sacar la rama de `_SPRITE_KINDS` | `test_the_engine_does_not_tint_the_art_of_the_explosion` |

Las 7 contraposiciones se EJECUTARON (mutación → rojo escrito → verde), con la salida real en
`tools/playtest_out/c6_contraposiciones.txt`.
