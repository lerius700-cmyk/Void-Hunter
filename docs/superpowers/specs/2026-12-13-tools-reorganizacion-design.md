# Reorganización de `tools/` — diseño

**Fecha:** 2026-12-13 · **Rama:** `bloquec-67-goliath-port` · **Estado:** diseño aprobado por el usuario; revisado con evidencia en 3ª pasada (referencias vivas rehechas desde cero); pendiente de plan de implementación

---

## 1. Problema, con números

`tools/` tiene **343 archivos en disco y 155 trackeados**. La diferencia es `tools/playtest_out/` (188 archivos, 3,6 MB, gitignored) y los `__pycache__`.

De los 155 trackeados, **59 están sueltos en la raíz**; el resto vive en 11 subcarpetas. La raíz mezcla nueve grupos distintos:

| Familia | Sueltos | ¿Ya existe carpeta? |
|---|---|---|
| `capture_*` | 10 | sí — `tools/capture/` ya tiene 29 |
| sprites (`process_*`, `generate_*`, `postprocess_*`, `tint_*`, `extract_*`, `make_contact_sheet`, `build_sprite_sheet`, `fix_sprite_padding_*`, `manifest_*.json`) | 15 | no |
| `create_v1_*_release.py` | 9 | no |
| `debug_*` | 2 | no |
| `test_*` / `smoke*` / `verify_*` | 12 | no |
| one-shot de migración | 3 | no |
| notas de release `.md` | 4 | no — van a `docs/changelog/` |
| carga-bearing (no se mueven) | 3 | — |
| infra de build (no se mueve) | 1 | — |

Por qué importa: quien busca "el script que genera los sprite sheets" tiene que abrir 59 archivos para encontrarlo. Y cuatro notas de release viven fuera de `docs/changelog/` y con otro prefijo (`release_notes_v1.7.0.md` contra `release-notes-v1.9.0.md`).

## 2. Por qué esto no puede romper el juego

Verificado, no supuesto:

- **`build.spec` no empaqueta `tools/`.** El `Analysis` arranca en `main.py` y los `datas` son sólo `Assets/`. La única mención a `tools/` es una línea de icono comentada. **El `.exe` no puede cambiar por esto, y no hay que reconstruirlo.**
- **Ningún módulo de `src/` importa `tools/`.** `grep '^\s*(from|import)\s+tools'` sobre `src/` no devuelve nada. Las únicas referencias son comentarios: `src/systems/parallax.py:43` y `src/ui/gameplay_runtime.py:5362` y `:5370`.
- **Ningún módulo de `src/` ni de `tests/` importa un archivo movido** (barrido de importaciones: 0). Lo que `tests/` usa de `tools/` son los 3 módulos y los 3 paquetes que se quedan.
- **Los tests dependen de 3 módulos y 3 paquetes, y ninguno se mueve**: `regen_status.py` (4 tests), `repo_budget.py` (1), `verify_clean_copy.py` (1), y los paquetes `sprite_pipeline/`, `redesign_ships/`, `redesign_bosses/`.
- **`sprite_pipeline/` no importa nada de la raíz de `tools/`**: sólo `src.*` y `sprite_pipeline.*`. Su único acoplamiento con el resto de `tools/` es `gate.py:266`, que invoca `tools/capture/layerstack_frames.py` — y ese archivo ya vive en `tools/capture/` y no se mueve.
- **`regen_status.py` importa `repo_budget`, que se queda**, y su ancla de STATUS (`sys.path.insert(0,'tools')`) sigue siendo válida.
- **`.github/workflows/test.yml` sólo corre `tools/sprite_pipeline/gate_ci.py`**, que no se muda. No hay CI que invoque un script movido.
- **`pyproject.toml` fija `testpaths = ["tests"]`**, así que los 5 `test_*.py` sueltos no forman parte de la suite: moverlos no cambia el conteo (3325).

## 3. Decisiones

1. **Mudanza con `git mv`, en un solo commit**, para que git registre el rename y el diff sea legible.
2. **Se quedan en la raíz**: `regen_status.py`, `repo_budget.py` y `verify_clean_copy.py` (los importan los tests), y `setup_build_venv.bat` (resuelve el repo con `cd /d %~dp0..`: moverlo exige editarlo, y verificarlo exige reconstruir el venv de build).
3. **Seis carpetas destino**: `capture/`, `sprites/`, `release/`, `debug/`, `checks/`, `migrations/`.
   - `migrations/` **no estaba en el diseño aprobado**: los 3 one-shot (`_bloque60_layering_fix.py`, `_bloque60_layering_fix.js`, `apply_sf_sm_deep_fix.py`) no entraban en ninguna de las cinco. Es una carpeta más, no un archivo más.
4. **Las 4 notas de release van a `docs/changelog/`** y se renombran a `release-notes-v1.7.0.md`, `release-notes-v1.7.1.md`, `release-notes-v1.7.2.md` y `release-notes-v1.8.0.md` — el nombre que ya usan las de v1.9.0, v1.10.0 y v1.11.0. Ninguna de las cuatro existe todavía con ese nombre: verificado, no hay colisión.
5. **El fix de profundidad es por archivo, no un reemplazo global.** 30 `.py` cambian de profundidad: 28 con `Path(__file__).resolve().parent.parent` → `.parent.parent.parent`, y 2 con `os.path.dirname(os.path.dirname(os.path.abspath(__file__)))` → un `dirname` más. Es la convención que ya usan los 29 de `tools/capture/` y los 8 de `tools/sprite_pipeline/`. `_bloque60_layering_fix.js` pasa de `path.resolve(__dirname, '..', 'src', ...)` a `path.resolve(__dirname, '..', '..', 'src', ...)`.
6. **Un archivo no admite un fix ciego.** `postprocess_mine_asteroid.py` tiene dos expresiones con significados distintos: resuelve el repo con `Path(__file__).resolve().parent.parent` (línea 40) y carga un hermano con `Path(__file__).parent / "redesign_ships" / "02_postprocess.py"` (línea 50). Las dos cambian de profundidad, con valores distintos.
7. **Se arregla un bug preexistente**: `tools/capture/capture_dash.py:11` usa `parent.parent` dentro de una subcarpeta, así que hoy resuelve `tools/` en vez del repo. Es el único archivo de `tools/capture/` que no sigue la convención.
8. **Referencias en docs**: se actualizan sólo en los docs vivos — `CLAUDE.md`, `CONTEXT.md`, `README.md`, `docs/arch/`, `docs/bloques/`, `docs/design/`, `docs/references/`. **No se tocan** `docs/changelog/CHANGELOG_v1.x.md`, `docs/handoffs/`, `docs/session-reports/` ni los planes y specs de `docs/superpowers/`: son registros de lo que existía entonces.
9. **No se borra, no se archiva, no se toca `tools/playtest_out/`** (8 handoffs enlazan archivos de ahí) y **no se consolidan los 9 `create_v1_*_release.py`** (reproducen releases pasadas).
10. **Una referencia cruzada cambia con la mudanza, y no es un fix de profundidad.** `generate_mine_asteroid_bases.py:89` resuelve `PROJECT_ROOT / "tools" / "manifest_mine_asteroid.json"`; el manifest se muda a `tools/sprites/`, así que la expresión tiene que pasar a `PROJECT_ROOT / "tools" / "sprites" / "manifest_mine_asteroid.json"`. La expresión resuelve **igual** antes y después: lo que cambia es el archivo destino. Es el único caso en todo `tools/` — barrido de los 59 sueltos y de las 11 subcarpetas: los demás scripts que nombran a otro script lo hacen en un docstring o en un comentario, nunca en una ruta que se lea.
11. **Los docstrings y comentarios de los scripts de `tools/` también se actualizan**: 12 referencias en 10 archivos. Nueve de esos archivos se mudan; el décimo, `tools/redesign_ships/03_build_sheets.py`, **no se muda** y nombra a `tools/build_sprite_sheet.py`, que sí. Ninguna es funcional. Los comentarios de `src/` y `tests/` van aparte, en §4.

## 4. File map

**55 archivos se mueven, 4 se quedan.** La columna "rutas" dice si el archivo necesita el fix de profundidad.

| Origen (raíz de `tools/`) | Destino | Rutas |
|---|---|---|
| `capture_bullet_vfx.py` | `tools/capture/` | sí |
| `capture_strip_variants.py` | `tools/capture/` | sí |
| `capture_galaxy_v2.py` | `tools/capture/` | no (ruta absoluta) |
| `capture_new_waves.py` | `tools/capture/` | no (ruta absoluta) |
| `capture_scenery.py` | `tools/capture/` | no (ruta absoluta) |
| `capture_sprites_preview.py` | `tools/capture/` | no (ruta absoluta) |
| `capture_bloque_69_mine_with_line.py` | `tools/capture/` | no |
| `capture_choreo.py` | `tools/capture/` | no (ruta absoluta) |
| `capture_mine_opening.py` | `tools/capture/` | no |
| `capture_verify.py` | `tools/capture/` | no (ruta absoluta) |
| `build_sprite_sheet.py` | `tools/sprites/` | sí |
| `generate_mine_asteroid_bases.py` | `tools/sprites/` | sí — **y la ruta del manifest** (§3.10) |
| `generate_mine_asteroid_intermediates_bloque_65.py` | `tools/sprites/` | sí |
| `generate_player_ship_sheets.py` | `tools/sprites/` | sí |
| `postprocess_mine_asteroid.py` | `tools/sprites/` | sí — **dos expresiones** |
| `postprocess_mine_asteroid_bloque_65.py` | `tools/sprites/` | sí |
| `process_galaxy_sprites_v2.py` | `tools/sprites/` | sí |
| `process_galaxy_sprites.py` | `tools/sprites/` | no (ruta absoluta) |
| `extract_galaxy_sprite.py` | `tools/sprites/` | no |
| `fix_sprite_padding_bloque73.py` | `tools/sprites/` | no (`ROOT = Path(".")`) |
| `make_contact_sheet.py` | `tools/sprites/` | no |
| `manifest_mine_asteroid.json` | `tools/sprites/` | no (rutas absolutas dentro del JSON) |
| `process_sprite_sheets.py` | `tools/sprites/` | no |
| `process_sprites.py` | `tools/sprites/` | no |
| `tint_galaxy_sprites.py` | `tools/sprites/` | no |
| `create_v1_1_0_release.py` … `create_v1_4_0_release.py` (9) | `tools/release/` | sí, los 9 |
| `debug_lowpass.py`, `debug_pause_music.py` | `tools/debug/` | sí, los 2 |
| `smoke.py`, `smoke_test_composed_wire.py`, `test_gameplay_bg.py`, `test_gameplay_runtime_v123.py`, `test_music_continuous_lowpass.py`, `test_nebula_render.py`, `verify_bloque_71_e2e.py`, `verify_spawn_ratio.py` | `tools/checks/` | sí, los 8 |
| `test_channel_pause_unpause.py`, `test_video_integration.py`, `verify_mine_1hz.py`, `verify_mine_end_to_end.py` | `tools/checks/` | no |
| `_bloque60_layering_fix.py`, `_bloque60_layering_fix.js`, `apply_sf_sm_deep_fix.py` | `tools/migrations/` | sí, los 3 |
| `release_notes_v1.7.0.md` … `release_notes_v1.8.0.md` (4) | `docs/changelog/release-notes-v*.md` | no |
| `regen_status.py`, `repo_budget.py`, `verify_clean_copy.py`, `setup_build_venv.bat` | **se quedan** | — |

**Total de archivos que necesitan editar rutas: 31** (30 `.py` + 1 `.js`), más `tools/capture/capture_dash.py` por el bug preexistente. Uno de los 31 (`generate_mine_asteroid_bases.py`) lleva además un segundo edit: la ruta del manifest (§3.10).

**Referencias a actualizar fuera de `tools/`: 19**, en 13 archivos. Ninguna es funcional: son rutas en docs, comentarios en `src/` y docstrings en `tests/`.

| Archivo movido | Refs | Dónde |
|---|---|---|
| `build_sprite_sheet.py` | 8 | `CLAUDE.md:56` y `:316`, `CONTEXT.md:128`, `README.md:130` (árbol), `src/ui/gameplay_runtime.py:5362` y `:5370` (comentarios), `tests/test_player_sprite_sheet.py:138` y `tests/test_ship_perspective.py:336` (docstrings) |
| `generate_player_ship_sheets.py` | 2 | `CLAUDE.md:159` (árbol), `CONTEXT.md:122` |
| `process_galaxy_sprites_v2.py` | 2 | `CLAUDE.md:158` (árbol), `CONTEXT.md:121` |
| `test_nebula_render.py` | 2 | `CONTEXT.md:124`, `docs/references/CONTEXT.md:31` |
| `tint_galaxy_sprites.py` | 1 | `src/systems/parallax.py:43` (comentario) |
| `smoke.py` | 1 | `tests/test_enemy_art_is_untouched.py:32` (comentario) |
| `test_music_continuous_lowpass.py` | 1 | `CONTEXT.md:123` |
| `test_video_integration.py` | 1 | `CONTEXT.md:129` |
| `tools/capture_*.py` (glob) | 1 | `docs/bloques/USER_PROMPTS_CHECKLIST.md:133` — deja de matchear cuando los 10 `capture_*` entran en `tools/capture/` |

Por superficie: 13 en docs vivos (4 en `CLAUDE.md`, 6 en `CONTEXT.md`, 1 en `README.md`, 1 en `docs/references/CONTEXT.md`, 1 en `docs/bloques/USER_PROMPTS_CHECKLIST.md`), 3 comentarios en `src/` y 3 en `tests/`. Las 4 de `CLAUDE.md` están fuera del bloque `STATUS:GENERATED` (que arranca en la línea 259), así que se editan a mano sin romper `test_status_block_is_fresh.py`.

**Además, dos árboles de `tools/` se reescriben** — no son referencias puntuales sino la estructura misma:

- `CLAUDE.md:149-160`: hoy lista en la raíz `debug_*.py`, `test_*.py`, `process_galaxy_sprites_v2.py` y `generate_player_ship_sheets.py`. Tras la mudanza esas entradas no existen; el bloque pasa a mostrar las seis carpetas nuevas y los 4 archivos que se quedan.
- `README.md:126-132`: idem, con `debug_*.py`, `build_sprite_sheet.py` y `create_v*_*_release.py`.

**Docstrings y comentarios dentro de `tools/` (12 referencias, 10 archivos)**: `create_v1_4_0_release.py:13`, `create_v1_2_6_release.py:17`, `generate_player_ship_sheets.py:26`, `postprocess_mine_asteroid.py:32`, `postprocess_mine_asteroid_bloque_65.py:31` y `:37`, `build_sprite_sheet.py:24` y `:25`, `capture_strip_variants.py:9`, `verify_spawn_ratio.py:11`, `_bloque60_layering_fix.py:8` y `redesign_ships/03_build_sheets.py:5` (el único que no se muda). Además `smoke.py` documenta en su docstring `Run with: python smoke.py or python -m smoke`; las dos invocaciones cambian.

**Verificado que no hay que tocar**: `main.py`, `build.spec`, `pyproject.toml` y `.gitignore` no nombran ningún archivo movido (`build.spec` sólo menciona en comentarios `tools/redesign_*/` y `tools/playtest_out/`, que no se mudan); `docs/arch/` y `docs/design/` tampoco. Los 6 `.pyc` de `tests/__pycache__/` que mencionan `build_sprite_sheet.py` son artefactos compilados y gitignored.

## 5. Verificación

**El invariante que hace comprobable el "no romper nada"**: para cada archivo movido, el conjunto de rutas absolutas que resuelven sus expresiones de ruta tiene que ser **idéntico antes y después** de la mudanza. Un `parent.parent` sin corregir cambia el conjunto, y el chequeo falla.

Las expresiones que el chequeo tiene que cubrir:

- `Path(__file__).resolve().parent…`, `Path(__file__).parent…` y `os.path.dirname(os.path.abspath(__file__))` en Python.
- `path.resolve(__dirname, …)` en el `.js`.
- `%~dp0` en `.bat` (sólo `setup_build_venv.bat`, que no se mueve: sirve de control).

**Segundo invariante, de referencias colgantes**: toda expresión de ruta de un archivo de `tools/` que apunte a un archivo **dentro de `tools/`** tiene que seguir apuntando a un archivo que existe. El primero no lo cubre: en el caso del manifest (§3.10) la expresión resuelve idéntica antes y después, y lo que se rompe es el destino. Por eso el chequeo tiene que resolver también las expresiones compuestas — `PROJECT_ROOT / "tools" / "manifest_mine_asteroid.json"` — y no sólo las que cuelgan de `__file__`.

**Contraposiciones** — una garantía no está probada porque un test la cubre, sino cuando ese test se puso rojo con la mutación que la rompe:

- **C1**: mover un archivo con `parent.parent` **sin** el fix → el invariante de rutas tiene que fallar, nombrando el archivo.
- **C2**: el mismo archivo con el fix → el invariante pasa y el conjunto de rutas es idéntico.
- **C3**: `tests/test_handoff_routing.py` y `tests/test_status_block_is_fresh.py` siguen verdes (son los que leen rutas del repo).
- **C4**: mover `manifest_mine_asteroid.json` **sin** tocar `generate_mine_asteroid_bases.py` → el invariante de colgantes se pone rojo nombrando el archivo; con el fix de §3.10 → verde.

## 6. Aceptación

1. El invariante de rutas pasa para los 55 archivos movidos, el de colgantes pasa para todo `tools/`, C1 falla cuando se revierte un fix de profundidad y C4 falla cuando se revierte el del manifest.
2. Suite completa: 3325 passed, 6 skipped, 1 xfailed, exit 0.
3. Audit SF+SM perfil lite: 7/7 (Tree Integrity cuenta archivos y silos).
4. `python tools/regen_status.py` deja el bloque fresco y `tests/test_status_block_is_fresh.py` pasa.
5. `git status` limpio, un solo commit, y `git diff --stat -M` muestra los 55 como renames.
6. `src/` y `tests/` sin cambios funcionales: sólo 3 comentarios en `src/` (`parallax.py:43`, `gameplay_runtime.py:5362` y `:5370`) y 3 docstrings/comentarios en `tests/` (`test_player_sprite_sheet.py:138`, `test_ship_perspective.py:336`, `test_enemy_art_is_untouched.py:32`).
7. El `.exe` publicado no se toca y no se reconstruye.

## 7. Riesgos

- **Conflicto con la rama del otro agente.** El commit toca 53 archivos dentro de `tools/` (51 mudanzas, `capture_dash.py` y el `README.md` nuevo), 4 notas que se van a `docs/changelog/`, 5 docs vivos, 3 comentarios en `src/` y 3 en `tests/`. Si el otro agente está trabajando en `tools/`, hay conflicto. Mitigación: un solo commit, `git mv` (git registra el rename) y avisar antes de pushear.
- **18 archivos con rutas absolutas a `D:\AI\void-hunter`**, no 6: los 4 `capture_*` con `ROOT = Path("D:/AI/void-hunter")`, los 3 con `sys.path.insert(0, r'D:\AI\void-hunter')` (`capture_choreo.py`, `capture_verify.py`, `test_video_integration.py`), `process_galaxy_sprites.py`, los 9 `create_v1_*_release.py` y las rutas `out_path` dentro de `manifest_mine_asteroid.json`. Ya están rotos en esta máquina (el repo vive en `F:\AI\MM\void-hunter`); la mudanza no los arregla ni los empeora. Los 9 `create_v1_*` reciben igual su fix de profundidad: lo que se corrige es el `cwd` del subprocess (`Path(__file__).resolve().parent.parent`), no sus rutas absolutas.
- **`smoke.py` cambia de invocación**: `python tools/checks/smoke.py`, y `python -m smoke` deja de funcionar desde la raíz salvo con `PYTHONPATH=tools/checks`. Se actualizan su docstring y su **única** referencia viva, que es un comentario en `tests/test_enemy_art_is_untouched.py:32`. Una sonda anterior le atribuía 10 referencias en `ARCHITECTURE.md`, `CONTEXT.md`, `USER_PROMPTS_CHECKLIST.md` y el GDD: no existen — esos hits eran "smoke test", "engine smoke" y el kind de partícula `smoke`.
- **Los docs históricos quedan con las rutas viejas.** Es aceptado por la decisión 8: un changelog de 2026 que diga `tools/smoke.py` está diciendo la verdad de su momento. Incluye `docs/session-reports/SESSION_REPORT_BLOQUE_67.md:82` y `docs/handoffs/HANDOFF-GOLIATH-PORT-V140-2026-10-23.md:434`, que nombran `tools/release_notes_v1.7.{0,1,2}.md`, y `docs/handoffs/HANDOFF-ASTEROIDES-2026-09-09.md:277`, que dice `tools/verify_*.py`: dejan de ser enlaces vivos y quedan como registro.

## 8. Fuera de alcance

`src/ui/gameplay_runtime.py` (6.752 LOC, 148 métodos, 60 de ellos `_draw_*`), el silo `docs/superpowers/` (85% de la documentación) y `tools/playtest_out/` (188 archivos, 3,6 MB, gitignored). Se pueden atacar en sesiones siguientes, cada uno con su propio diseño.
