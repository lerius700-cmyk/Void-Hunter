# HANDOFF — BLOQUE 78: el HUD en 4 capas y la mina que explota

**Fecha:** 2026-12-04 · **Rama:** `bloquec-78-hud-capas-mina` (base `bloquec-67-goliath-port` @ `c57805e`)
**Spec:** `docs/superpowers/specs/2026-12-04-bloque-78-hud-en-capas-y-la-mina-que-explota-design.md` (`542738e`)
**Plan:** `docs/superpowers/plans/2026-12-04-bloque-78-hud-en-capas-y-la-mina-que-explota.md` (`fc11ecd`)

Dos cosas que comparten BLOQUE porque las dos son "la capa que no existe": el HUD
dibujaba cuatro elementos desde **una** capa, y la mina moría **sin** mostrar su
clip de explosión.

---

## 1. Qué se cambió, commit por commit

| Commit | Qué |
|---|---|
| `542738e` | El spec (13 decisiones, file map, 10 riesgos, 10 criterios, 6 garantías con su contraposición). Antes de escribirlo se verificó contra el árbol y se corrigieron **7 defectos** del propio spec |
| `fc11ecd` | El plan (8 tasks, dos partes, cada paso con su código y su comando) |
| `65d6568` | **A1** — `left_column_y(row)`: UNA sola definición de la aritmética de la columna izquierda. Los 4 métodos públicos del HUD (`draw_hp` / `draw_overheat` / `draw_missiles` / `draw_score`) que las capas van a llamar |
| `fecce81` | **A2** — Las 4 capas (`hud_hp` z=23, `hud_overheat` 24, `hud_missiles` 25, `hud_score` 26); las 6 capas de detrás suben 3 y quedan en 27..32; **33 capas, z 0..32**; `_draw_hud` **borrado**; `_hud_kill_ratio()` con nombre propio |
| `2622548` | **B1** — `MINE_DEATH_DURATION_S = 0.3`; `Enemy.death_timer` que arranca `apply_damage` **sólo para la mina** y lo descuenta `update()` **antes** de la rama de la mina; los guards de `DYING` en `hit()` (antes del `hit_timer`) y `apply_damage()` |
| `c9ba050` | **B2** — `_enemy_pipeline_clip` devuelve `("death", 0)` para una mina `DYING`; el overlay blanco se apaga mientras explota; `animation_path` devuelve el mismo clip (la ruta vieja y la del pipeline no se contradicen) |
| `5276e40` | **B3** — `_on_enemy_killed` limpia `on_death` **al entrar** (idempotencia) y **no** libera a la mina; el guard de `DYING` en los **dos** loops de `_handle_collisions` (`:2518` y `:2617`) |
| `4ed6e3f` | **F2** — La explosión de la mina es **una partícula**: el fondo se recorta en memoria (`src/anim/matte.py`, flood fill desde el borde), el arte se dibuja a 96×96 (`P_EXPLOSION`, el primer tipo de partícula que lleva arte), la mina `DYING` deja de dibujar cuerpo, y el motor de partículas gana `set_kind_surface()` + `emit(expand=...)` |

### Los números (2026-12-04, en esta rama)

- **Suite:** `3247 pass + 2 fail + 6 skip + 1 xfailed = 3256`.
  Los 2 fallos son los de `tests/test_status_block_is_fresh.py`, **por construcción** (§4.1).
- **Gates:** `PHASE 1 GATE OK` y `PHASE 2 GATE OK` (por `tools/sprite_pipeline/gate_ci.py`; `gate.py` corre **una** fase por invocación).
- **Goldens:** `GOLDENS MATCH` en los 6 frames — **el HUD partido en 4 capas no movió un píxel**.
- **Pipeline:** `main.py --check-pipeline` → `layers: 33, missing methods: none`.
- **SF+SM:** `7/7`.
- **R1:** `git diff --stat 542738e -- '*.png'` → vacío. Ni un byte de arte — **tampoco en la Fase 2**, que recorta el fondo en memoria (§3).

### Tests nuevos

- `tests/test_hud_layers.py` (3) — el helper y los 4 métodos.
- `tests/test_hud_is_four_layers.py` (6) — 4 capas, `z` contiguo, `_draw_hud` muerto, `HUD.draw()` vivo.
- `tests/test_mine_death_plays_its_clip.py` (13) — el reloj, el clip, el overlay limpio, el puntaje una vez, el release diferido, los dos guards.
- `tests/test_mine_explosion_is_a_particle.py` (15) — el sprite sin fondo, el núcleo del fuego intacto, la explosion más grande que la mina, la mina sin cuerpo, la partícula (vida, fade, crecimiento, cull) y que el motor no tiñe el arte.

**5 tests existentes se actualizaron** (pinea un literal o un contrato que el BLOQUE cambia; la intención de cada uno se conserva):

| Test | Qué pineaba | Qué ahora |
|---|---|---|
| `tests/test_layer_stack_order.py` | `EXPECTED` con 30 ids | 33 ids, con los 4 del HUD en el lugar del `hud` |
| `tests/test_hud_position.py` | el literal `y = INTERNAL_H - left_col_h` en el **fuente** de `HUD.draw()` | `y = left_column_y(0)` (el valor, 444 = abajo, lo fija `test_hud_layers.py`) |
| `tests/test_check_pipeline_command.py` | el literal `layers: 30` | `layers: 33` + importa `LAYER_BODIES` (el idioma que el propio archivo usa para los sets) |
| `tests/test_particle_engine.py`, `tests/test_bloque_58_8_3.py` | `P_KIND_COUNT == 19` | `== 20` (el tipo `P_EXPLOSION` se sumó a la tabla) |
| `tests/test_mine_death_plays_its_clip.py` | la mina `DYING` dibuja el clip `death` | la mina `DYING` **no** dibuja cuerpo ni tiene clip: su explosión es una partícula (Fase 2) |

---

## 2. Lo que NO se hizo, y por qué

- **No** se reconstruye el `.exe` ni se toca `VERSION` (P4.3: el binario sólo se rehace con bump de versión).
- **No** se cambia ni un byte de arte: los PNG de `Assets/` son intocables (R1), **incluido** el clip `death` de la mina, que sigue con su fondo blanco opaco **en disco**. Lo que se hizo fue quitar ese fondo **en memoria**, al preparar el sprite (§3) — porque el gate del pipeline (P2-G5) falla si cambia un byte del arte.
- **No** se regenera el bloque STATUS en esta rama: ver §4.1. Se regenera **al mergear**, en la línea de release.
- **No** se toca el clip `death` de los otros 7 sets, ni su tiempo de vida.
- **No** se arregla el residuo de `pyproject.toml` (4 rangos más y `numpy` sin declarar).
- **No** se toca el 4.8 (la cache del lowpass): es audio, y la regla de la casa es preguntar antes.
- **No** se decide la tanda 6 (código muerto) ni el 1.12 (prefijo `ci:`).
- **No** se toca `main.py`: el conteo de capas sale de `len(LAYER_BODIES)`.

---

## 3. R3 — RESUELTO: la explosión de la mina es una partícula

*Decisión del usuario (2026-12-04 18:11):* «obviamente debemos quitar el cuadrado blanco. la
explosión debe ser borderless y debe funcionar e interactuar como una partícula. también has que
ser más grande.»

**Lo que se hizo (Fase 2 del BLOQUE 78):**

| Lo que pidió | Cómo quedó | Medido |
|---|---|---|
| sin cuadrado blanco | el fondo se recorta **en memoria** (flood fill desde el borde) | el borde entero de la explosión es transparente; 532 px de matte fuera |
| más grande | el arte (32×32) se dibuja a 96×96 | **84×81 px** visibles (la mina viva: 64×62) |
| como una partícula | tipo `P_EXPLOSION` en el motor de partículas: vida, fade, crecimiento, pool, cull | vive 0,3 s, se apaga mientras crece, y la dibuja la capa `particles` (z=19) |

**Lo que NO se hizo, y por qué:** no se arreglaron los 10 PNG del clip `death`. El gate del
pipeline (**P2-G5**) falla si cambia **un solo byte** del arte (`git diff e619527..HEAD --
'*.png'`), y `e619527` es un ancestro de esta rama: arreglar el PNG lo ponía en rojo, y abrir
una "Fase 3" del gate es un cambio de arquitectura que nadie pidió. El recorte va en el runtime,
que es donde el sprite se prepara; el PNG sigue con su matte en disco y un test lo deja escrito
(`test_the_art_on_disk_is_untouched`).

**Lo que cambió en el contrato anterior:** la mina `DYING` ya **no** dibuja su cuerpo ni tiene
clip (`_enemy_pipeline_clip` devuelve `None`). Los 3 tests que fijaban el contrato viejo se
reescribieron conservando su intención.

**✅ Confirmado por el usuario (2026-12-04 22:04).** Con el frame
`tools/playtest_out/bloque_78_f2_explosion_particula_x2.png` (la mina viva y la explosión en
tres momentos, x2), el usuario confirmó que **la explosión queda x3 — más grande que la mina**.
Es decir: `MINE_EXPLOSION_SCALE = 3` es lo aprobado, **no** lo bajen a 2 (que era el tamaño
del cuerpo de la mina) pensando que era un descuido: la explosión tiene que ser más grande que
lo que explotó.

---

## 4. Lo que hay que saber al retomar

### 4.1 En una rama de feature, el bloque STATUS se ensucia — y NO se regenera

El bloque STATUS de `CLAUDE.md` describe **la línea de release**, no la rama en curso. En esta rama hay **2** tests rojos de `tests/test_status_block_is_fresh.py`:

| Test | Por qué |
|---|---|
| `test_the_committed_block_says_what_the_generator_would_say` | la fila `Rama`: el bloque commiteado dice `bloquec-67-goliath-port`, el generador calcula `bloquec-78-hud-capas-mina (en curso; la línea de release es bloquec-67-goliath-port)` |
| `test_the_committed_test_count_is_the_number_of_tests` | la fila `Tests`: el bloque dice 3216 y la rama colecta más (y las filas de LOC también se movieron) |

**Regla: no regenerar el bloque en la rama de feature.** Al mergear, la rama vuelve a ser `bloquec-67-goliath-port` y un bloque regenerado acá quedaría viejo en la fila `Rama`. **Al mergear, en la línea de release:** `python tools/regen_status.py` (una vez), y ahí las tres filas quedan correctas.

### 4.2 La idempotencia de `_on_enemy_killed` depende de D10

`e.on_death = False` al entrar corta el camino del **flag** (`:2147-2149`). Los otros tres caminos directos (láser `:1056`, misil `:1382`, bomba `:1551`) están dentro de `if killed:` — verificado — así que los frena el guard de `DYING` de `apply_damage`/`hit()`. **D9 sin D10 no alcanza.** El único llamador incondicional es el kamikaze (`:2622-2624`), y es de `EnemyKind.KAMIKAZE`, que se libera en el acto.

### 4.3 Dos desviaciones del plan, y por qué no rompen nada

El plan listaba los tests que no se tocan, pero faltaban dos que **pinean un literal que el BLOQUE cambia**. Los dos se actualizaron conservando la intención de cada uno (§1).

### 4.4 Truth anchors

| Lo que dice este handoff | Cómo se verifica |
|---|---|
| los commits | `git log --oneline --grep='BLOQUE 78'` en la rama `bloquec-78-hud-capas-mina` |
| los números de la suite | `python -m pytest tests --tb=no` (NO agregar `-q`: el `pyproject.toml` ya lo pone) |
| los goldens | `python tools/capture/layerstack_frames.py --check` → `GOLDENS MATCH` |
| el conteo de capas | `python main.py --check-pipeline` → `layers: 33` |
| R1 | `git diff --stat 542738e -- '*.png'` → vacío |
| los gates | `python tools/sprite_pipeline/gate_ci.py` → los dos `GATE OK` y ningún `GATE SKIPPED` |

---

## 5. La regla de oro de este handoff

*Una garantía que el check no puede ver no es una garantía, es una hipótesis.*
Cada una de las garantías del spec se probó con la mutación que la rompe, y el
rojo quedó escrito:

| # | Garantía | Contraposición (la mutación que la rompe) | Dónde |
|---|---|---|---|
| G1 | El HUD son 4 capas, `z` contiguo 0..32 | dejar una sola capa `hud` | `test_hud_is_four_layers.py` |
| G2 | El HUD en 4 capas no mueve un píxel | cambiar el `y` de una fila | `layerstack_frames.py --check` |
| G3 | La mina `DYING` dibuja el clip `death` | sacar la rama `DYING` de `_enemy_pipeline_clip` | `test_mine_death_plays_its_clip.py` |
| G4 | La explosión dura 0,3 s y después se libera | `MINE_DEATH_DURATION_S = 0` | ídem |
| G5 | Ni un golpe, ni un disparo, ni un overlay | sacar el guard de `DYING` en `apply_damage` | ídem |
| G6 | El bookkeeping pasa una sola vez | sacar la limpieza de `on_death` | ídem |

### Las 7 garantías de la Fase 2 (la explosión como partícula)

Las 7 se **ejecutaron** una por una (mutación → rojo escrito → verde), con la salida real en
`tools/playtest_out/c6_contraposiciones.txt`:

| # | Garantía | Contraposición (la mutación que la rompe) | Dónde |
|---|---|---|---|
| G7 | El sprite de la explosión no tiene cuadrado blanco | desactivar `is_matte_pixel` | `test_mine_explosion_is_a_particle.py` |
| G8 | La mina `DYING` no dibuja cuerpo | sacar el guard de `_draw_enemy_scaled` | ídem |
| G9 | La mina `DYING` no tiene clip | devolver `("death", 0)` | ídem |
| G10 | Al morir la mina hay UNA partícula de explosión | quitar la llamada a `_emit_mine_explosion` | ídem |
| G11 | La explosión crece mientras se apaga | `expand = 0` (las DOS fuentes) | ídem |
| G12 | La explosión se desvanece | `fade = False` | ídem |
| G13 | El motor no tiñe el arte | sacar la rama de `_SPRITE_KINDS` | ídem |

⚠ **Dos de estas garantías hubo que arreglarlas antes de que probaran algo.** La mutación de
G11 (la explosión no crece) mataba **una** de las dos fuentes del crecimiento y la otra lo
compensaba: el test seguía en verde. Y el test de G13 leía un píxel **fijo** del arte que, con
el arte x3, ya no era el fuego: pasaba por la razón equivocada. Un test que no se pone rojo
con la mutación que lo rompe no está probando nada.
