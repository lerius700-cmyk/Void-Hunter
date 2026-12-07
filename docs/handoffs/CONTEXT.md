# Silo: handoffs (Handoffs Cross-Session)

**Propósito:** Cierre formal de un BLOQUE. Un handoff es el documento que
deja una sesión para que otra (humana o de un agente) pueda retomar el
trabajo sin reconstruir el contexto: qué se cambió, qué NO se portó, y
los números reales de la suite.

---

## Contenido del silo

| Archivo | Tipo | Descripción |
|---------|------|-------------|
| `HANDOFF-ASTEROIDES-2026-09-09.md` | Handoff | Cierre del rework de asteroides (BLOQUE 70 → v1.3.0) |
| `HANDOFF-GOLIATH-PORT-V140-2026-10-23.md` | Handoff | Port de GOLIATH + menú post-cinematica a la línea v1.4.0 (BLOQUE 67 → v1.7.2). Incluye los 3 bugs de packaging y el revert del sistema de armas |
| `HANDOFF-SPRITE-PIPELINE-2026-10-27.md` | Handoff | BLOQUE 74: pipeline de sprites (manifiesto + auditor + anclas horneadas). Incluye qué es el pipeline, los 7 estados, los truth anchors y lo que NO está hecho (el `.exe` no se reconstruyó, el camino congelado no se ejercitó) |
| `HANDOFF-BLOQUE-75-2026-11-02.md` | Handoff | BLOQUE 75: el cache del lowpass de pausa que sobrevive a la sesión, el WAV generado fuera del bundle (278 → 220 MB), el presupuesto de disco con test, y el handoff entre agentes con su spec y su plan de Fase 1 |
| `HANDOFF-BLOQUE-75-PHASE2-2026-11-04.md` | Handoff | BLOQUE 75 Fase 2: el motor de capas del frame (`src/render/`, 30 capas, dos checkpoints) y los enemigos dibujados por el compositor del pipeline, con 0 píxeles movidos. Incluye las 5 garantías y cómo se prueban, la regla de los briefs congelados, y el **pendiente de CI**: el gate de Fase 2 no está cableado y el `timeout-minutes` del job es menor que su presupuesto |
| `HANDOFF-BLOQUE-75-RELEASE-2026-11-04.md` | Handoff | BLOQUE 75: la release **v1.9.0** (publicada). Qué se publica (binario, SHA256, CI en verde) y cómo se verifica (los comandos con su salida esperada). **Cierra el pendiente de CI** de la Fase 2: el job `gates` ya corre los dos gates en `windows-latest`. Incluye **qué NO se hizo**: el motor de capas cubre una escena de quince, el clip `death` de la mina nunca se reproduce, `CARRIER` no tiene set, la rama legacy de `_get_enemy_sprite` **no se puede borrar** (es la red de seguridad de la paridad de píxeles), y la salida de build se mide contra un techo de 1200 MB (la cifra vive en la fila `Salida de build (dist/)` del STATUS, que produce `python tools/repo_budget.py`). Incluye los **13 follow-ups** de la revisión final |
| `HANDOFF-BLOQUE-75-GSTACK-REVIEW-2026-11-07.md` | Handoff | La revisión `gstack-review` de la línea de release (diff `d70b8da..61c08d9`): los **3 CRITICAL** que encontró y corrigió (el gate pasaba en verde con un rango vacío; `--boss phantom` anunciaba PHANTOM y spawneaba NEMESIS; `--act N` se perdía en silencio), los 18 fixes mecánicos con sus contraposiciones, y las **3 decisiones que le pertenecen al usuario** (branch protection, los 6,1 s del lowpass, la rotación del AccessKey de Aliyun) |
| `HANDOFF-SECURITY-2026-11-08.md` | Handoff | **Seguridad.** La AccessKey ID de Aliyun que quedó publicada en el historial (`7d315aa`): los hechos verificados (el secret nunca estuvo en el repo, las URLs prefirmadas vencieron con 403), el **runbook de rotación de 5 pasos** para la consola de RAM, **CERRADO el 2026-11-18**: el usuario decidio no rotarla y aceptarla como riesgo, **por qué NO hay que reescribir el historial** (el tag de la release, el repo compartido, y que rotar ya vuelve la exposición inerte), la postura de seguridad del repo con los **8 hallazgos del especialista de seguridad y su estado**, y la regla para que una credencial no se versione nunca |
| `HANDOFF-BLOQUE-76-CONTENIDO-PRIMERA-CLASE-2026-11-10.md` | Handoff | BLOQUE 76: **la lista canónica de los 8 sets de enemigos** (estaba escrita a mano en 14 archivos) pasa a estar en `src/anim/sets.py`, con la puerta G0 del gate entre la **expectativa** y el **descubrimiento**; y las **6 fotos de referencia del frame con huella digital** (`tools/golden/layerstack/SHA256SUMS`), para que un cambio deliberado del arte y uno accidental se vean distinto. Incluye las **dos contraposiciones ejecutadas a mano con su salida real** (y el defecto que encontró la primera: el gate crasheaba en vez de dictaminar), el **defecto que el spec no listaba** (una décima copia de la lista) y las **3 copias parciales que quedan sin tocar** y por qué |
| `HANDOFF-BLOQUE-75-FOLLOWUPS-PUERTAS-2026-11-11.md` | Handoff | Los **follow-ups del BLOQUE 75 que cierran las puertas que no medían**: 2.1 (`gate_ci.main` ignoraba su `argv`), 2.4 (el check de display moría con un traceback), 3.2/3.3 (la regla de `datas` y los 3 tests de mutación), **3.6 (el bundle llevaba 7,3 MB de staging area que nadie lee — 80× más que los 90 KB que pedía el plan)**, 7.a/7.6/7.7 (la frescura del bloque STATUS, los skips nombrados y el anchor que no corría desde el worktree), 1.13 y 4.6. Con las contraposiciones de cada uno y **lo que NO se hizo y por qué** |
| `HANDOFF-BLOQUE-77-ESCUDO-GOLIATH-2026-11-11.md` | Handoff | BLOQUE 77: **el escudo de GOLIATH**. El diagnóstico (en 7 de los 60 frames el óvalo caía en la panza en vez de en la placa, porque la regla de detección tiene columnas absolutas y hay frames cuyo arte está corrido dentro de su canvas) y el fix (medir sobre el sprite **registrado** + el rango de `rx` que acepta la placa de canto): 7 escudos inventados → **2**, que son los frames donde el haz horneado cruza la placa (el arte, y el arte no se toca). Incluye la medición que prueba que **ninguna pieza de GOLIATH está cortada** (margen mínimo 2 px en los 60 frames, y el canvas se mueve entero), las contraposiciones de los 5 tests nuevos, y **ni un byte de arte ni un píxel de los goldens se movió** |
| `HANDOFF-BLOQUE-78-HUD-CAPAS-MINA-2026-12-04.md` | Handoff | BLOQUE 78: el HUD en **4 capas** (z 23..26, el `z` renumerado a 0..32, `_draw_hud` borrado, **0 píxeles movidos**: los 6 goldens siguen byte a byte iguales) y la mina que **explota 0,3 s** (reloj propio `death_timer` que es sólo de la mina, clip `death` por estado, overlay apagado, el bookkeeping cobrado una vez y el release diferido al cull que ya existía). **Fase 2 (R3 RESUELTO)**: la explosión es **una partícula** — el fondo blanco se recorta **en memoria** (el PNG del repo no se toca: el gate P2-G5 prohíbe cambiar un byte del arte), el arte se dibuja a 96×96 (más grande que la mina) y vive en el pool de partículas con vida, fade y crecimiento. Incluye las **7 contraposiciones ejecutadas** (dos hubo que arreglarlas antes de que probaran algo) y la regla de que **en una rama de feature el bloque STATUS se ensucia** (2 tests rojos por construcción) y se regenera **al mergear, en la línea de release** |
| `HANDOFF-BLOQUE-77-RELEASE-2026-11-17.md` | Handoff | La release **v1.10.0** (publicada): el **contenido como clase primera** (BLOQUE 76 + los follow-ups que cierran las puertas que no median) y el **escudo de GOLIATH sobre su placa** (BLOQUE 77). Los dos assets con su SHA256, los comandos para verificar que el binario lleva la medición **arreglada** (leyendo el archivo PyInstaller, no creyendo), y **qué NO se hizo**: los 2 frames donde el haz horneado cruza la placa (es el arte), el check `FIRMA_AMBIGUA` que se salta, `Part.on_missing` sin leerse, los 90 KB de 3.6, la rotación de la AccessKey (que es del usuario) y el push directo con bypass de admin |
| `HANDOFF-BLOQUE-79-81-MUERTE-Y-WARNING-2026-12-06.md` | Handoff | BLOQUES 79, 80, 80.1 y 81: la nave destruida **reproduce su clip `death`** (el clip es el reloj de la muerte), se **corta en pedazos** que salen girando, y su explosion es **una particula**; y las dos pantallas de warning muestran **al enemigo real** (GOLIATH a 2x, el Wolfen a 5x) como silueta plana. Incluye el hallazgo del review que cambio los goldens (**el debris consumia el `random` global**: 153.600 px -> **207 px**), los 2 CRITICAL y los 10 INFORMATIONAL de `gstack /review`, las **18 contraposiciones**, los 4 pendientes sin aplicar y **lo que NO se hizo** (sin tag, sin release, sin `.exe`) |
| `HANDOFF-BLOQUE-82-RELEASE-2026-12-07.md` | Handoff | La release **v1.11.0** (publicada): el **HUD en 4 capas** (0 píxeles movidos), la **mina que explota 0,3 s**, la **nave destruida** que reproduce su clip `death` y se corta en pedazos, las **dos pantallas de warning con el enemigo real**, y el **cull de partículas** que ya no descarta una explosión visible (BLOQUES 78-82). Los dos assets con su SHA256, los comandos para verificar el binario **leyendo el archivo PyInstaller**, y **qué NO se hizo**: el binario no fue jugado por el usuario, los 3 pendientes del review, los PNG del Wolfen sin cargarse en la pelea, los otros 3 bosses sin arte, y que `dist/` queda a 64 MB del techo |

---

## Token Budget

| Archivo/Pattern | Clasificación | Razón |
|-----------------|---------------|-------|
| `CONTEXT.md` | L (LOAD) | Misión del silo |
| `HANDOFF-*.md` | R (REFERENCE) | Cierre de un BLOQUE — leer al retomar ese BLOQUE, no de entrada |

> Las tres marcas `L (LOAD)`, `S (SKIP)`, `R (REFERENCE)` aparecen literalmente.

---

## Bridges

| Bridge | Recurso | Truth Anchor |
|--------|---------|-------------|
| `HANDOFF-*.md` → `src/` | Lo que el handoff dice haber tocado | `git log --oneline --grep='BLOQUE N'` + `git show --stat` |
| `HANDOFF-*.md` → suite | Los números que el handoff declara | `python -m pytest tests/ --tb=no` (NO agregar `-q`: pyproject ya lo pone) |
| `HANDOFF-*.md` → release | El tag que el handoff dice haber publicado | `git tag --list 'v*' \| sort -V` |

> Cada bridge necesita un Truth Anchor verificable: comando shell real, no la frase suelta.

---

## Cuándo entrar a este silo

- Retomar un BLOQUE a medio hacer.
- "¿Qué quedó sin portar?" antes de dar por cerrado un trabajo.
- Antes de mergear una línea de release: leer el handoff del BLOQUE que lajordan.
- Verificar los números de suite que un handoff declara.

## Cuándo NO entrar

- Implementar features → ir a `src/`.
- Decisiones de diseño → ir a `docs/arch/`.
- Historia completa de versiones → ir a `docs/changelog/`.

---

## Regla de oro: un handoff declara lo que NO se hizo

La parte más valuable de un handoff es la lista de **lo que quedó sin
portar** y **por qué**. Un handoff que solo dice "listo" es ruido; uno que
documenta "esto NO se portó porque X, y el costo de portarlo es Y" es lo
que evita que la próxima sesión repita el mismo error.

Referencia: `HANDOFF-GOLIATH-PORT-V140-2026-10-23.md` §4 documenta por qué no
se portaron 3 tests de la rama BLOQUE 66 (necesitaban APIs que no existen
ni en v1.4.0 ni en master) y §7 deja escrita la regla que evitó el
error de la v1.7.1: *la línea de este trabajo es v1.4.0; una feature de
BLOQUE 72+ entra sólo por pedido explícito*.
