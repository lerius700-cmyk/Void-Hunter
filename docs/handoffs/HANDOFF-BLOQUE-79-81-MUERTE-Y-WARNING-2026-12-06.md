# HANDOFF — BLOQUES 79, 80, 80.1 y 81: la muerte de una nave y las pantallas de warning

**Fecha:** 2026-12-06
**Rama:** `bloquec-78-hud-capas-mina` → mergeada por fast-forward a `bloquec-67-goliath-port`
**Base de la revisión:** `c57805e` (la línea de release)
**Release publicada anterior:** v1.10.0 — **este trabajo NO publica release** (ver §7)

---

## 1. Qué se cambió

### BLOQUE 79 — el clip `death` es el reloj de la muerte

`src/entities/enemies/enemy.py`, `src/ui/gameplay_runtime.py`

* Cuando `animation_state == "death"` llega al frame 10, la nave pasa a `DEAD` y
  el cull que ya existía en `_update_enemies` la libera. **No hay un segundo
  reloj** que pueda derivar del clip.
* Una nave `DYING` **sólo anima**: no deriva, no apunta, no dispara, no cuenta
  como escapada, no acepta golpes.
* El release se difiere **sólo** para los kinds que tienen clip `death` (las 7
  naves). `CARRIER` y `SUB_BOSS` siguen liberándose en el frame del kill.
* El guard de escuadrón (`e.squadron_id >= 0 and e.state.name != "DYING"`) evita
  que la formación se lleve la explosión fuera de pantalla.

### BLOQUE 80 — la nave se corta en pedazos

`src/systems/ship_debris.py` (nuevo), `src/core/settings.py`

* El corte se hace sobre la **caja opaca** del sprite, en una grilla 3×2; las
  celdas vacías se descartan.
* 16 pasos de rotación horneados y cacheados por `(kind, clip, frame)`, con
  **tope 24** (LRU por inserción): en régimen no se aloja ninguna superficie
  por frame.
* Cada pedazo arranca **en su celda** y sale girando hacia afuera; el fade se
  aplica sobre una **copia** del paso compartido (mutarlo los fundiría todos).
* Se dibuja en la capa `particles` (z=19), por encima del fuego.
* 13 constantes `SHIP_DEBRIS_*` en `settings.py` (las 12 del BLOQUE + la semilla
  del RNG propio, ver §3).

### BLOQUE 80.1 — la explosión es una explosión

`src/ui/gameplay_runtime.py`

* Una nave `DYING` **no dibuja su cuerpo**: el clip `death` es la silueta de la
  nave rellena de fuego, y el usuario pidió una explosión normal.
* `_emit_ship_explosion(x, y)` emite `P_EXPLOSION` con el arte de la mina
  (`explosion_surface()`), a escala de nave.
* `_draw_leader_glows` excluye a los enemigos `DYING`.

### BLOQUE 81 — las pantallas de warning muestran al enemigo real

`src/ui/scenes.py`, `src/ui/sub_boss_art.py` (nuevo)

* **Roja** (`BossIntroScene`): el rectángulo rojo con ojo blanco fue reemplazado
  por el arte real de GOLIATH (`phase1_idle`, a 2×), con **fallback** al
  placeholder de BLOQUE 50 si el boss no tiene arte (sólo GOLIATH lo tiene).
* **Amarilla** (`SubBossIntroScene`): el dardo de `pygame.draw.polygon` fue
  reemplazado por el PNG real del subjefe, `Assets/sprites/sub_boss_down.png`
  (el Wolfen con la nariz hacia el jugador), a **5×**, con fallback al dibujo
  por código.
* Ambas figuras se dibujan como **silueta plana de un solo color muy oscuro**
  (`_silhouette()` con `pygame.mask.from_surface`), conservando el alfa del arte.
* El retrato se dibuja **antes** del título (el jefe entra por detrás del
  `!! WARNING !!`) y se eliminó la línea duplicada `!! INCOMING HOSTILE !!`.
* El Wolfen se mudó de `GameplayRuntime` a `src/ui/sub_boss_art.py`, generado
  **mecánicamente** desde el método original. En juego `px == 1`, así que el
  render es **pixel-idéntico** al anterior: hay un hash de 7 relojes en la suite
  que lo fija (`test_the_wolfen_the_player_fights_did_not_change`).

---

## 2. Lo que decidió el usuario

| Decisión | Resultado |
|---|---|
| El look de las warnings (siluetas planas) | Aprobado con «perfecto» |
| Los 2 goldens que cambiaban el 100% de sus píxeles | **RNG propio para los pedazos + goldens regenerados** |
| Los 2 arreglos menores que dejó BLOQUE 79 | **Los dos** |
| Alcance del release | Commits + merge + push de las dos ramas. **Sin tag, sin release, sin `.exe`** |
| Granularidad | 2 commits de feature + 1 de docs |

---

## 3. El hallazgo que cambió los goldens (gstack `/review`, CRITICAL)

Los goldens `firing.png` y `shake.png` cambiaban **153.600 de 153.600 píxeles**
(el 100% del frame). La causa probada **no** era el cambio visual: `ship_debris`
consumía el `random` **global** (6+ draws por pedazo), así que la primera muerte
desplazaba el stream y todo lo que se dibujaba después en el frame cambiaba.

Consecuencia: los goldens dejaban de probar «0 píxeles movidos» para todo lo
posterior a la primera muerte, y una regresión ajena se escondía detrás del ruido.

**Fix (BLOQUE 80.2):** `ShipDebris` usa su propio `random.Random(SHIP_DEBRIS_SEED)`
— el mismo patrón que `self._asteroid_rng` — y los goldens se regeneraron.

**Medido, contra los goldens de `HEAD`:**

```
firing     207 de 153600 píxeles distintos
shake      207 de 153600 píxeles distintos
hud          0
enemies      0
boss         0
mine_open    0
```

Los 207 píxeles son el cambio real de producto (la explosión + los pedazos). Los
otros cuatro goldens no se movieron ni un píxel.

---

## 4. La revisión `gstack /review` completa

**Candidato:** `c57805e` → working tree (12 commits + el trabajo sin commitear).
**Resultado:** 2 CRITICAL + 10 INFORMATIONAL. Los 2 críticos se corrigieron; de los
10 informacionales se aplicaron 6 y quedaron 4 documentados como pendientes (§6).

Corregido en esta sesión:

* **RNG propio del debris** (§3).
* **Guard de `DYING` en el spawn de hijos**: un HEAVY moribundo soltaba sus 3
  drones 0,8 s después, encima de la explosión.
* **El test que fijaba un contrato muerto** (`_enemy_pipeline_clip(e) == ("death", 0)`
  para una nave muriendo: esa rama ya no llega a pantalla) ahora fija el contrato
  vivo: una nave `DYING` no deja **ni un blit** en la capa `enemies`.
* **4 docstrings que dejaron de ser ciertos**: el de `_emit_mine_explosion` (decía
  64×64 y dibuja 96×96), el de `gameplay_layers` («thirty layers» con 33), el de
  `sprite_forge` (19 kinds con 20) y el de `sub_boss_art` (4× con 5×).
* **La lista de kinds copiada en 3 tests** ahora se deriva de
  `src.anim.sets.ENEMY_SETS` menos la mina, con la razón escrita en el propio
  archivo (una copia es una segunda verdad que se queda stale en silencio).

Gate scan (`gstack-gate-diff`): 15 hunks listados, 14 elegibles, **14 leídos, 0 sin
leer**; 7 etiquetados `RH-13` (pragmas `# noqa: E402` de los tests nuevos, leídos y
justificados: el `sys.path.insert` y los `SDL_*` van antes de los imports).
`gstack-banned-terms`: none. `gstack-approval-classes`: none.

**Nota de entorno:** el toolchain bash de gstack (`gstack-skill-start`,
`gstack-review-log`, `gstack-learnings-log`, `gstack-skill-end`) **no se pudo
ejecutar**: esta máquina no tiene Git Bash y la instalación vive en
`C:\Users\Lerius\gstack` sin el cableado `~/.hermes`. Se aplicó la metodología de
la skill en modo degradado (checklist + gate scan + Fix-First) y **no se persistió
el registro en el log propio de gstack**.

---

## 5. Números reales (medidos en esta sesión)

| Comprobación | Resultado |
|---|---|
| `python -m pytest tests --tb=line` | **3309 pass + 4 fail + 6 skipped + 1 xfailed** (3320 recolectados) |
| Los 4 fallos | 2 gates de arte (los PNG sin commitear) + 2 del bloque STATUS (§7) |
| `tools/capture/layerstack_frames.py --check` | `REPRODUCIBLE` + `GOLDENS MATCH: boss, enemies, firing, hud, mine_open, shake` |
| `main.py --check` | `VOID HUNTER check OK` — 15 scenes, 18 waves, 4 bosses |
| `main.py --check-pipeline` | `layers: 33  missing methods: none` |
| Auditoría SF+SM (lite) | **7/7**, 0 findings |
| `git status --porcelain -- Assets/` | **vacío** — ni un byte del arte cambió |
| Contraposiciones del BLOQUE 81 | **18/18 en rojo** + árbol restaurado verde |

Las contraposiciones de los BLOQUES 79, 80 y 80.1 (12/12 y 6/6) se ejecutaron en
la sesión anterior; su salida está en `tools/playtest_out/b80_contraposiciones.txt`
y `b80_1_contraposiciones.txt`. **No se re-ejecutaron en esta sesión** (el
toolchain las corre contra el árbol mutado).

---

## 6. Lo que NO se hizo (y por qué)

* **El `.exe` no se reconstruyó.** El usuario eligió explícitamente «sin tag, sin
  release, sin `.exe`». El binario publicado (v1.10.0) **no** lleva nada de este
  trabajo.
* **No hay tag ni release.** La última publicada sigue siendo v1.10.0.
* **Los PNG del Wolfen siguen sin cargarse en la pelea**: en la pelea el subjefe
  se sigue dibujando por código (`src/ui/sub_boss_art.py`). Sólo la pantalla de
  warning usa `sub_boss_down.png`.
* **Los otros 3 bosses (HYDRA / PHANTOM / NEMESIS) siguen con el placeholder de
  BLOQUE 50**: no tienen arte, y no se muestra GOLIATH por un boss que no es.
* **La pantalla de warning no se redujo a sólo la silueta**: texto, franjas, anillo
  y barra siguen ahí. Se ofreció y el usuario aprobó el estado actual.
* **Pendientes del review: 1 aplicado (BLOQUE 82) y 3 sin aplicar.**
  1. **Margen de cull de partículas** (confianza 7/10, medido): una explosión
     emitida con `y ∈ (496, 510]` se libera antes de dibujarse, mientras que el
     cull del enemigo llega a `y = 510`. Una mina o una nave que muere en esa
     franja desaparece **sin explosión**. Fix propuesto: emitir con
     `y = min(e.y, INTERNAL_H - 16)` o ampliar el margen del cull de partículas.
     **APLICADO el 2026-12-07 (BLOQUE 82, commit `de1648f`):** se amplió el
     margen del cull de partículas al radio propio de la partícula para los 4
     kinds que escalan con él (shockwave, ring_fill, ring_thick, explosión), con
     `PARTICLE_CULL_MARGIN_PX` (16) de piso para el resto. Así se libera sólo lo
     que ya está entero fuera de pantalla, en los cuatro bordes y no sólo abajo.
     8 tests nuevos en `tests/test_particle_cull_keeps_a_visible_explosion.py` y
     las 2 contraposiciones ejecutadas, con la salida real en
     `tools/playtest_out/b82_contraposiciones.txt`.
  2. `_drawn_ship()` (el fallback de la warning amarilla) **no cachea**, a
     diferencia de `_ship_art()`: crea una superficie de 256×256 y recalcula la
     máscara por frame. Hoy es ruta muerta (el PNG existe), pero es la que toma un
     build sin el asset.
  3. `hasattr(e.kind, "value")` es siempre `True` para un `Enum`: la rama
     `str(e.kind)` es inalcanzable en `_has_death_clip`, `_on_enemy_killed` y
     `ship_debris.emit`. Es limpieza, no un defecto.
  4. `Enemy.animation_path` devuelve el clip `death` para una mina `DYING`, pero
     su único consumidor es inalcanzable en ese estado: la mina `DYING` no dibuja
     cuerpo desde BLOQUE 78. El comentario que dice «el camino legacy y el pipeline
     dicen lo MISMO» no se cumple en producción.

---

## 7. El bloque STATUS y los 2 tests rojos

`tests/test_status_block_is_fresh.py` falla en la rama de feature **por
construcción**: el bloque dice 30.547 LOC / 3.216 tests y el generador calcula
31.497 / 3.320. **No se regenera en la rama**: se regenera **en la línea de
release**, después del merge, con `python tools/regen_status.py` (es la regla que
dejó escrita el handoff del BLOQUE 78).

Los otros 2 fallos son los gates de arte (`G11` y `P2-G5`), que se quejan de los
PNG **sin commitear** del working tree. Su mitad de rango excluye `tools/golden/`
(`gate.py`: `:!tools/golden/`), así que **se apagan al commitear los goldens**.
Verificado después del commit.

---

## 8. Mapa de archivos

| Archivo | BLOQUE | Rol |
|---|---|---|
| `src/entities/enemies/enemy.py` | 79 | el reloj de la muerte y el `DYING` que sólo anima |
| `src/ui/gameplay_runtime.py` | 79 / 80 / 80.1 | release diferido, emisión de pedazos y de la explosión, guard de escuadrón y de spawn de hijos |
| `src/systems/ship_debris.py` | 80 | el corte, los pasos horneados y el RNG propio |
| `src/core/settings.py` | 80 / 80.1 | 13 constantes `SHIP_DEBRIS_*` + 3 `SHIP_EXPLOSION_*` |
| `src/ui/scenes.py` | 81 | las dos pantallas de warning |
| `src/ui/sub_boss_art.py` | 81 | el Wolfen, movido y con escalado paramétrico |
| `tests/test_enemy_death_clip_plays.py` | 79 | el reloj, el release diferido y el contrato vivo |
| `tests/test_ship_debris_flies_out.py` | 80 | el corte, los pedazos, el fade y el tope de caché |
| `tests/test_ship_explosion_is_a_real_explosion.py` | 80.1 | la explosión es una partícula y la nave no dibuja cuerpo |
| `tests/test_warning_screens_show_the_real_enemy.py` | 81 | 14 tests pixel-exactos contra el arte |
| `tools/golden/layerstack/{firing,shake}.png` + `SHA256SUMS` | 80.2 | regenerados: 207 px, el cambio real |

---

## 9. Para retomar

```powershell
$py = 'F:\AI\MM\void-hunter\.venv\Scripts\python.exe'
& $py -m pytest tests --tb=line                      # 3309 pass + 4 fail + 6 skip + 1 xfail
& $py tools/capture/layerstack_frames.py --check     # REPRODUCIBLE + GOLDENS MATCH
& $py main.py --check                                # 15 scenes, 18 waves, 4 bosses
& $py tools/playtest_out/b81_contraposiciones.py     # 18/18 en rojo + arbol verde
```

Los scripts de la sesión viven en `tools/playtest_out/` (gitignored):
`b81_*` (las 18 contraposiciones, la captura y el GIF), `b80_*`, `b79_*`,
`review_autofix*.py`, `review_fix_rng.py` y `measure_golden_diff.py` (el que mide
los 207 px).
