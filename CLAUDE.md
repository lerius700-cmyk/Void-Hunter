# 🏛️ VOID HUNTER — Project Identity

**Perfil SF/SM:** Lite
**Schema target:** `.synapse` 2.2.0 (acepta 2.1.0 legacy)
**Versión actual:** v1.11.0 publicada — el binario publicado es el de esta rama (BLOQUES 78-82 + el fix del congelamiento del lowpass + la Task 3 + `de1648f`, el fix del cull de partículas). Se reconstruyó el 13/12 desde `7fd369a` y se republicó en la release `v1.11.0`.
**Tipo:** CODE (Python + pygame 2.6, stdlib only + numpy para lowpass audio)
**Test count:** 3.325 pass + 0 fail + 1 xfail (fallo conocido) + 6 skipped (3.332 total)

---

## ¿Qué ES / Qué NO ES

**ES:** un shmup vertical 8-bit pixelart portrait 320×480 a 120 FPS, con 4 bosses (GOLIATH / HYDRA / PHANTOM / NEMESIS), modo roguelike con seed/RNG, formación Star Fox 64 + bezier paths, 24 SFX procedurales, 2 BGMs streaming, pausa con lowpass, selector de 5 naves × 5 animaciones × 8 frames, 4 videos cinemáticos (2 standalone 9:16 + 2 in-game), galería in-game de spritesheets + videos, **menú post-cinematica** (NEW GAME / BOSS TIME / BACKGROUND), **GOLIATH con el escudo medido sobre su placa** (brazo derecho, óvalo invisible, capa de calor + parpadeo, láser naranja grueso), **el fondo morado del "Asteroid Approach" de v1.4.0** (6 tiles en `Assets/background/tiles/act1/`), un **pipeline de sprites** (BLOQUE 74) que hornea las anclas de GOLIATH en build time: `src/anim/` (manifiesto + medición + compositor) y `tools/sprite_pipeline/` (auditor + reparación), y un **motor de capas del frame** (BLOQUE 75 Fase 2): `src/render/` (`Layer`, `LayerStack`, `DrawContext`, genérico sin imports del juego) compone el frame en 30 capas con `z` explícito, y los enemigos los dibuja el compositor del pipeline (pivote `fixed` y escala 1.05 declaradas por los manifests) — con **0 píxeles movidos** frente a la prueba de 6 goldens. 31,509 LOC en 101 archivos Python + 35,499 LOC de tests en 159 archivos de test.

**NO ES:** un MMO, un roguelike 2D con vista top-down, un juego online, un servicio con backend, un proyecto que requiere Truth Anchors de runtime (puertos localhost, ss, pgrep). Es una app standalone pygame que se compila con PyInstaller.

**LÍNEA DE TRABAJO (importante):** esta rama es la **línea v1.4.0** (BLOQUE 71) + el trabajo de GOLIATH y el menú. **v1.4.0 NO tiene sistema de armas**: ni 4 tipos de arma, ni los 4 cuadros de slots en el HUD, ni remap de input de armas. `master` es otra línea (v1.6.3) con features que esta línea **no** tiene.

---

## 🏢 Mapa del Edificio

```
L1  CLAUDE.md            ← identidad + reglas globales (ESTE ARCHIVO)
L1.5 CONTEXT.md          ← Switch de contexto (ADUANA + silos + Token Budget)

L2  src/                 ← código fuente (31.5K LOC, 101 archivos, 11 subsistemas)
L2  tests/               ← 3,324 tests pytest (159 archivos de test)
L2  Assets/              ← binarios (sprites, audio, galaxy panels, tiles, BGM, video)
L2  tools/               ← scripts de captura / debug / generación (incl. video_gen/, tiles/, sprite_pipeline/)
L2  build.spec           ← PyInstaller onefile
L2  main.py              ← entry point

L3  docs/arch/           ← arquitectura + roadmap + GDD
L3  docs/changelog/      ← changelog v1.x + raíz
L3  docs/bloques/        ← checklists de BLOQUE (mega + user prompts)
L3  docs/session-reports/← reportes de sesión
L3  docs/handoffs/       ← handoffs cross-session (cierre formal de BLOQUE)
L3  docs/superpowers/    ← planes y specs de features grandes
L3  docs/design/         ← game design (GDD, etc.)
L3  docs/references/     ← assets de referencia (sprites, paneles)
```

**Regla:** Entrar por L1 (`CLAUDE.md`) → L1.5 (`CONTEXT.md`) → identificar silo → leer `CONTEXT.md` del silo → trabajar.

---

## 📜 Sovereignty Matrix

| Capa | Archivos | Regla | Token Budget |
|------|----------|-------|--------------|
| Código | `src/**/*.py` | ES el producto | L (LOAD) |
| Tests | `tests/**/*.py` | Cubren BLOQUEs documentados | L (LOAD) |
| Assets binarios | `Assets/**/*.{png,wav,mp4}` | No editar a mano — regenerar con `tools/` | R (REFERENCE) |
| Videos cinemáticos | `Assets/video/{title,zoom}/frames/*.png` | No editar a mano — regenerar con `tools/video_gen/` | R (REFERENCE) |
| Sprite sheets | `Assets/sprites/player_ships/ship_*_spritesheet.png` | No editar a mano — regenerar con `tools/sprites/build_sprite_sheet.py` | R (REFERENCE) |
| Audio dev | `tools/*.{py,ps1,bat}` | Captura / debug / generación, no productiva | R (REFERENCE) |
| Video gen | `tools/video_gen/**` | Genera assets de video. No es productiva del juego | R (REFERENCE) |
| Manifiesto de animación | `Assets/sprites/bosses/*/manifest.toml` | Se edita **a mano**: es la spec del set (canvas, clips, tolerancias, reglas de detección). Lo valida `src/anim/manifest.py` | R (REFERENCE) |
| Anclas horneadas | `Assets/sprites/bosses/*/anchors.toml` | **Generado** por `python tools/sprite_pipeline/run.py <set> --fix`. NUNCA editar a mano | R (REFERENCE) |
| Pipeline de sprites | `tools/sprite_pipeline/**` | Auditor + reparación + generación de `anchors.toml` + `verify_contract.py` (guard de contrato). Dev-only, no es productiva del juego | R (REFERENCE) |
| Builds | `dist/`, `build/` | Output PyInstaller, gitignored | S (SKIP) |
| Release artifacts | `release/` | Output deliverables (videos standalone, etc.), gitignored | S (SKIP) |
| Caché | `.mypy_cache/`, `.ruff_cache/`, `.pytest_cache/`, `__pycache__/` | Gitignored | S (SKIP) |

**Decisiones arquitectónicas no negociables:**

1. **No numpy/scipy en runtime del juego** (GDD §0). Excepción única documentada: `apply_lowpass_to_wav` para el lowpass del pause (user-explicit, BLOQUE 58.14).
2. **Coordenadas internas 320×480** portrait; el escalado a display lo hace `Game._present()`. No hardcodear tamaños de ventana.
3. **Default mode = `--roguelike`** (BLOQUE 58); testing = `--patterns 1`. Mantener consistencia.
4. **Commits con prefijo de BLOQUE**: `feat: BLOQUE N` / `fix: BLOQUE N` / `chore: BLOQUE N`.
5. **Sub-boss (BLOQUE 50) = "Wolfen" dart**, NO un boss real. Los 4 bosses reales son GOLIATH/HYDRA/PHANTOM/NEMESIS.
6. **"minijefe" = sub-boss** en el español del usuario. "canción" = BGM de 5:30. GOLIATH aparece al menos a los 3:40 (220s).
7. **La base de esta línea es v1.4.0 (BLOQUE 71).** Una feature de BLOQUE 72+ entra **sólo por pedido explícito del usuario**, nunca porque "master la tenía". `master` es otra línea con otras features: portarlas "para no perder nada" mete features que la base no tiene (y puede **borrar** features de la base — BLOQUE 73 Fase A eliminaba el láser de carga del LMB de v1.4.0). Referencia: el commit `1c9170d` (sistema de 4 armas) se revirtió en `8634b17`.
8. **El escudo de GOLIATH se MIDE, no se posiciona a ojo.** `scenes.get_sprite_shield_ellipse()` lee la silueta real de la placa del brazo derecho por frame. Visual, hitbox y origen del láser leen **la misma** medición (`_goliath_shield_ellipse`): no pueden desincronizarse. Constantes: `GOLIATH_SHIELD_DX/DY` = ajuste del centro medido (0/3), `RX/RY/R` = half-size de fallback (11/17/11).
9. **El óvalo del escudo es INVISIBLE**: no se dibujan el cuerpo, el borde ni el remache. Solo la **capa de calor** (roja al primer impacto, se calienta al cargar) y la **capa de impacto** (parpadeo de 0.30 s por disparo). `GOLIATH_SHIELD_HIT_FLASH_S = 0.30`.
10. **`build.spec` bundlea la raíz de `Assets/` con un glob**, no con una lista a mano. Un asset suelto en la raíz (ej. `imagen fondo del juego.jpg`, el fondo pintado del boss fight) se quedaba afuera del `.exe` y hacía que la pelea se viera **negra con estrellas**. Cubierto por `tests/test_build_spec_assets.py`.
11. **Los tiles del "Asteroid Approach"** (`Assets/background/tiles/act1/`, 6 PNG, 78 KB) están commiteados: nunca se commitearon y por eso v1.4.0 crasheaba al arrancar. No regenerar con AI — son los originales, pintados a mano.
12. **El runtime NO mide el arte (BLOQUE 74).** La medición de las features de cada frame (ojo, placa del escudo, silueta) se hace **en build time** y se hornea en `Assets/sprites/bosses/<set>/anchors.toml`; el juego solo lee esa tabla. El manifiesto (`manifest.toml`) es la **spec** del set y se edita a mano: canvas, clips (id ↔ dir), fps, tolerancias y reglas de detección. `src/anim/` no importa `tools/`; `tools/sprite_pipeline/` sí importa `src/anim/`.
13. **Un solo umbral para el re-pad.** `CORTADO_MARGIN` (`src/anim/measure.py`) es el margen que el auditor marca por debajo y el que la reparación persigue: dos umbrales distintos dejaban frames que el auditor marcaba y la reparación no podía arreglar (para siempre).

---

## 🤖 Identidad del Agente

**Rol esperado:** Asistente de desarrollo del juego. Conoce el dominio (shmup / Star Fox 64 / bezier paths / audio continuo), mantiene continuity entre BLOQUEs, sabe navegar la base de código.

**Expertise clave:** pygame internals (Sound/Channel, mixer.music.set_pos = no-op para WAV), render 8-bit, profile-aware de SF+SM, memoria cross-session.

**Patrón de decisión:** Antes de cambiar algo, leer el BLOQUE relacionado en `docs/changelog/CHANGELOG_v1.x.md` para saber qué se intentó antes. Si un usuario muestra una imagen de referencia, **usar esa imagen** (no regenerar con AI/otra técnica) — el usuario ya invirtió en que esa imagen sea la correcta.

---

## 🧠 Reglas de Inferencia

**PUEDE asumir automáticamente:**

- Tests en `tests/` siguen convención `test_*.py` y usan pytest.
- Código en `src/` sigue convenciones PEP 8 + type hints (verificado por ruff).
- Background scroll = top→bottom, HUD = bottom.
- Audio usa `Sound + Channel` (no `mixer.music` para pause/resume posicional).
- User-facing language = español; código / commits / docs técnicas = inglés.
- El título de la ventana dice `VOID HUNTER v1.4.0 (BLOQUE 71)` (`src/core/settings.py:WINDOW_TITLE`). Es el rótulo de la base; la release va por tag de git, no por ese string.

**DEBE preguntar:**

- "¿Querés que commitee?" antes de cualquier commit (BLOQUE 58.14 user feedback explícito).
- Cambios visuales antes de "listo" (user confirms con frame PNG explícito).
- Cambios al `.exe` (PyInstaller) — preguntar antes de rebuildear.
- Cualquier cambio que toque audio / music — preguntar antes de tocar la implementación.
- **Antes de portar una feature que existe en `master` pero no en la base v1.4.0** — preguntar si entra. (El usuario corrigió esto el 2026-10-25: "la version 1.4 no tenia armas extra... nada de armas nuevas").

---

## 📁 Estructura del Proyecto

```
void-hunter/
├── CLAUDE.md                   ← L1 (este archivo)
├── CONTEXT.md                  ← L1.5 Switch
├── README.md                   ← R (REFERENCE) — public doc
├── main.py                     ← entry point
├── build.spec                  ← PyInstaller spec
├── requirements.txt            ← runtime deps
├── requirements-dev.txt        ← dev/test deps
├── pyproject.toml              ← tool config (ruff, mypy, pytest)
│
├── src/                        ← L2 código (101 archivos, 31.5K LOC)
│   ├── core/                   ← game loop, settings, scene_manager
│   ├── audio/                  ← synth + music + lowpass_cache (BLOQUE 58.14 / 75)
│   ├── systems/                ← parallax, wave_manager, bezier, tile_manager, etc.
│   ├── entities/               ← player, enemy, boss, projectile
│   ├── ui/                     ← scenes, gameplay_runtime, HUD, video_player
│   ├── anim/                   ← manifiesto + medición + compositor de animaciones (BLOQUE 74)
│   ├── movement/               ← formation, paths
│   ├── roguelike/              ← seed, level_gen, form_gen, replay
│   └── utils/                  ← palette, easing
│
├── tests/                      ← L2 (3,324 tests, BLOQUE 1-81)
│
├── Assets/                     ← L2 binarios
│   ├── background/             ← galaxy_panel_*.png, galaxy_sprite_*.png
│   │   └── tiles/act1/         ← 6 tiles del "Asteroid Approach" (BLOQUE 64)
│   ├── sprites/                ← ship sprites, enemy sprites, GOLIATH frames, VFX
│   │   └── bosses/goliath/     ← 60 frames + manifest.toml (spec) + anchors.toml (horneado)
│   ├── *.wav                   ← BGM + voice clips
│   └── keep kept - Lerius - soundtrack gameplay_lp600.wav
│
├── tools/                      ← L2 dev-only (no productiva)
│   ├── capture/                ← scripts de screenshot
│   ├── sprite_pipeline/        ← pipeline de sprites: audit.py, run.py, repair.py, verify_contract.py (BLOQUE 74)
│   ├── tiles/                  ← pipeline del fondo Asteroid Approach (generate_tiles.py + ai_gen/)
│   ├── regen_status.py         ← regenera el bloque STATUS de CLAUDE.md desde los truth anchors
│   ├── repo_budget.py          ← mide el peso del repo y lo contrasta con 3 techos (BLOQUE 75)
│   ├── verify_clean_copy.py    ← prueba que una copia del árbol no está contaminada (BLOQUE 75)
│   ├── debug/                  ← debug tools
│   ├── checks/                 ← smoke tests y verificaciones ad-hoc
│   ├── migrations/             ← one-shot de migración (BLOQUE 60, SF+SM, BLOQUE 83)
│   ├── sprites/                ← generación y post-proceso de sprites
│   ├── release/                ← scripts de release (create_v1_*_release.py)
│   └── playtest_out/           ← screenshots de verificación
│
├── docs/                       ← L3 silos de documentación
│   ├── arch/                   ← arquitectura + roadmap
│   ├── changelog/              ← changelog
│   ├── bloques/                ← checklists
│   ├── session-reports/        ← reportes
│   ├── handoffs/               ← handoffs cross-session
│   ├── superpowers/            ← planes + specs
│   ├── design/                 ← GDD
│   └── references/             ← assets de referencia
│
├── dist/                       ← S (SKIP) — output PyInstaller
├── build/                      ← S (SKIP) — output PyInstaller
└── logs/                       ← S (SKIP) — _audio_status.log, etc.
```

---

## 🛡️ Patrones y Protocolos

| Protocolo | Cuándo usar | Dónde vive |
|-----------|-------------|------------|
| **sf-sm-doctor** (System Folder + Synapse Method) | Auditar / remediar estructura del proyecto | `C:\Users\Lerius\.minimax\skills\sf-sm-doctor\` |
| **sf-sm-audit** (alias de sf-sm-doctor) | Auditar compliance sin remediar | `C:\Users\Lerius\.minimax\skills\sf-sm-audit\` |
| **gstack-review** | Review pre-landing del diff contra la base | `C:\Users\Lerius\.minimax\skills\gstack-review\` |
| **synapse-compact** (Consolidación de sesión) | Fin de sesión, capturar objetivo + última acción | Mavis skill |
| **synapse-deep** (Actualización documental) | Cuando hubo cambios de arquitectura / reglas / conceptos | Mavis skill |
| **sre-protocol** (SRE Protocol / Puente Roto) | Diagnosticar y reparar bridges runtime caídos (5 pasos: Symptom → Map Bridge → Execution → Verify → Document). Soporta HTTP, DB, GPU, Storage. | Mavis skill |
| **breach_autorizado** (Breach Autorizado) | Acceso cross-silo explícito (5 pasos: Declaration → Min Action → Closure → Validation → Registration) | Mavis skill |
| **test-driven-development** (TDD) | Antes de implementar feature nueva | Mavis skill |
| **systematic-debugging** (Debugging) | Ante bug, test failure, o comportamiento inesperado | Mavis skill |
| **verification-before-completion** (Verify) | Antes de decir "listo" o crear PR | Mavis skill |
| **brainstorming** | Antes de trabajo creativo (features, componentes, comportamiento nuevo) | Mavis skill |

---

## 🤝 Trabajo multi-agente

En este repo puede haber **más de un agente trabajando a la vez, en la misma
máquina**. Reglas:

1. **Un worktree y una rama por agente.** Nunca dos agentes en el mismo
   directorio: se pisan el índice, el `HEAD` y los archivos.
   ```
   F:\AI\MM\void-hunter\                                    → master        (v1.6.3, OTRA línea)
   F:\AI\MM\void-hunter\.worktrees\bloquec-67-goliath-port   → bloquec-67-…  (la línea de release; acá trabajo yo)
   F:\AI\MM\void-hunter\.worktrees\bloquec-76-contenido      → bloquec-76-contenido       (e9d2f15)
   F:\AI\MM\void-hunter\.worktrees\bloquec-77-escudo-goliath → bloquec-77-escudo-goliath (6ea95c9)
   F:\AI\MM\void-hunter\.worktrees\bloquec-78-hud-capas-mina → bloquec-78-hud-capas-mina (61d9649)
   ```
2. **La base de todo trabajo nuevo es `bloquec-67-goliath-port`**, nunca
   `master`. `master` es la línea vieja (v1.6.3) y no recibe merges.
3. **El repo es el único canal.** Si el próximo agente lo necesita, está
   commiteado y enrutado en `CONTEXT.md`. La carpeta `.worktrees/_srcrefs/`
   es scratch por agente: **no es un canal** y no se versiona.
   El prompt que produce el spec de este diseño (y la ruta de todo lo que
   sigue) está en
   `docs/superpowers/prompts/2026-10-29-bloque-75-migration-spec-prompt.md`,
   y su spec en
   `docs/superpowers/specs/2026-10-29-agent-context-handoff-design.md`.
4. **El estado vive en tres lugares, en este orden de autoridad:** los
   commits (la verdad) → el handoff de `docs/handoffs/` (el resumen legible)
   → el `.synapse` (el puntero). El `.synapse` lleva **rutas**, no
   afirmaciones: si la ruta no existe, el error se ve.
5. **Antes de arrancar, verificá la línea base:** `git log --oneline -1` y
   `Select-String -Path CLAUDE.md -Pattern 'Versión actual'`. Si la versión
   no es la esperada, estás en la línea equivocada.

### Estado actual (2026-12-13)

| Línea | Versión | Qué es |
|---|---|---|
| `bloquec-67-goliath-port` (este worktree) | **v1.11.0 publicada** | BLOQUES 78-82 + el fix del congelamiento del lowpass + la Task 3. La punta remota ya está integrada. El binario publicado —224.547.017 bytes, SHA256 `07C8E8E3…613288`— se reconstruyó el 13/12 desde `7fd369a` y **sí** lleva `de1648f`, el fix del cull. El binario anterior (224.543.966 bytes, `CADCC1EB…D89064`) quedó en `release/_backup/`. |
| `origin/bloquec-67-goliath-port` | v1.11.0 | La punta remota: BLOQUES 78-82, con `de1648f`. Ya integrada en esta rama. El tag `v1.11.0` apunta a `a24aaa8`. |
| `master` | v1.6.3 | Línea vieja. 8 commits sin pushear. **No tocar.** |

**El binario que nombra el STATUS no es el publicado:** la fila `Build .exe` del bloque de métricas apunta a `dist/void-hunter-v1.11.0.exe` (214,1 MB, SHA256 `02F17EE4…`), que es el build del 7/12 de la punta remota: no tiene la Task 3 y su `update()` todavía hace el join a mitad de canción que congelaba el juego. El que se descarga es `void-hunter-bloque81.exe` (SHA256 `07C8E8E3…613288`). La fila no se reapunta: `BINARY_REL` está fijado por `tests/test_status_truth_anchors.py:127` y `dist/` es compartido con el otro agente.

**Después de esto:** partir `gameplay_runtime.py` (6.700 líneas, 57 métodos `_draw_`), que depende de la decisión de alcance del owner (`docs/bloques/BLOQUE_75_CHECKLIST.md` §P4).

---

## 🚀 Quickstart para Nuevos Agentes

Pasos del **P.N.D. (Protocolo de Navegación Determinista)**:

1. **BOOT** — Leer este `CLAUDE.md` completo (es corto, ~250 líneas).
2. **ADUANA** — Leer `CONTEXT.md` (Switch) para saber qué silos existen.
3. **ROUTE** — Identificar el silo relevante al task.
4. **SYNC** — Leer el `CONTEXT.md` del silo destino + su `.synapse` si existe.
5. **ISOLATE** — Trabajar SOLO dentro del silo (no tocar otros sin `breach_autorizado`).
6. **ACT** — Hacer el cambio, con TDD si es código / con `verification-before-completion` siempre.
7. **VALIDATE** — Correr tests (Lite: `pytest tests/ -q`), verificar visual (PNG), committear.

---

## 📊 Métricas del Proyecto

<!-- STATUS:GENERATED — auto-block. Do not edit by hand.
     Re-generated by tools/regen_status.py (each row names the command that
     measures it). sf-sm-doctor AUDITS this structure; it has no write mode. -->

| Métrica | Valor | Fuente (Truth Anchor) |
|---------|-------|------------------------|
| Líneas de código (src/) | 31534 | `python -c "import pathlib; print(sum(len(p.read_text(encoding='utf-8',errors='ignore').splitlines()) for p in pathlib.Path('src').rglob('*.py')))"` |
| Archivos Python (src/) | 101 | `Get-ChildItem -Recurse -Filter *.py src/ \| Measure-Object` |
| Tests (tests/) | 3.325 pass + 0 fail + 1 xfail (fallo conocido) + 6 skipped (release/videos/ not found) (3.332 total) | `python -m pytest tests/ --tb=no -rs` |
| LOC tests/ | 35731 | `python -c "import pathlib; print(sum(len(p.read_text(encoding='utf-8',errors='ignore').splitlines()) for p in pathlib.Path('tests').rglob('*.py')))"` |
| Silos SF+SM | 9 (Lite) | `Get-ChildItem docs -Directory \| Measure-Object` |
| Compliance SF | 7/7 (Lite perfil) | `audit_sf_sm.py --perfil=lite` (exit 0) |
| Versión | v1.11.0 (BLOQUES 78-82 — el HUD en capas, la mina y la nave que explotan, las warnings con el enemigo real y el cull de partículas) | `python -c "import sys; sys.path.insert(0,'tools'); from regen_status import VERSION; print(VERSION)"` |
| Rama | bloquec-67-goliath-port | `git branch --show-current` |
| Remote | github.com/lerius700-cmyk/Void-Hunter | `git remote -v` |
| Build .exe | **reconstruido** para v1.11.0 (214.1 MB) en `dist/void-hunter-v1.11.0.exe` — el path congelado (`<_MEIPASS>/Assets/sprites`) verificado con los 9 sets (GOLIATH + 8 enemigos), manifest y anchors dentro del bundle; SHA256 `02F17EE40FDE9C6A18D7DEE01BEF0CE9814ADA78316A65D384202DB24CC4A67B` | `python -c "import sys; sys.path.insert(0,'tools'); from regen_status import REPO_ROOT, BINARY_REL; print(REPO_ROOT / BINARY_REL)"` (`dist/void-hunter-v1.11.0.exe`, en la raiz del repo) |
| Peso del arbol trackeado | 205.6 MB | `python tools/repo_budget.py` |
| Salida de build (dist/) | 1197.0 MB | `python tools/repo_budget.py` |
| Historia (.git/) | 354.3 MB | `python tools/repo_budget.py` |
| Tiles Asteroid Approach | 6 PNG (320×480) en `Assets/background/tiles/act1/` | `Get-ChildItem Assets/background/tiles/act1/*.png` |
| Frames GOLIATH | 60 PNG (6 anim × 10) en `Assets/sprites/bosses/goliath/` | `Get-ChildItem Assets/sprites/bosses/goliath/*/frame_*.png` |
| Manifiesto + anclas de GOLIATH | 1 `manifest.toml` (spec) + 1 `anchors.toml` (horneado) | `Get-ChildItem Assets/sprites/bosses/goliath/*.toml` |
| Videos cinemáticos (standalone) | 4 mp4 (1080×1920 + 540×960) en `release/videos/` | `Get-ChildItem release/videos/*.mp4` |
| Videos cinemáticos (in-game) | 660 PNG frames en `Assets/video/{title,zoom}/frames/` | `Get-ChildItem Assets/video/*/frames/frame_*.png` |
| Sprite sheets (in-game) | 5 PNGs en `Assets/sprites/player_ships/ship_*_spritesheet.png` | `Get-ChildItem Assets/sprites/player_ships/*_spritesheet.png` |

> **Nota:** los 2 tests que fallan son **preexistentes** y los dos son el
> bloque de métricas stale: `tests/test_status_block_is_fresh.py`
> (el bloque dice `30547 LOC / 3216 tests`; el generador calcula `31509 / 3324`).
> Se regenera sobre la línea integrada con el remoto, no acá — ver «Estado actual».
>
> Los 8 tests que fallaban en la línea v1.7.2 (5 de `test_sub_boss_*` + 2
> de `test_asteroid_sprites.py`) eran contaminación de estado entre tests:
> el fixture `tests/conftest.py` los arregló, así que hoy fallan 0 de 8.
>
> Esta rama es la **línea v1.4.0** (BLOQUE 71) + BLOQUE 67 + BLOQUE 74.
> `master` es otra línea (v1.6.3) y tiene features que esta línea no tiene
> — ver la decisión 7 en "Decisiones arquitectónicas no negociables".
>
> **Regla:** si una métrica cambia, regenerar este bloque con el comando de la columna "Fuente". NUNCA editar a mano.


---

## Historial de cambios estructurales (post-SF+SM)

- **2026-08-17 (remediación inicial)** — sf-sm-doctor primera pasada: 1/7 → 7/7. Tree Integrity fixed (CHANGELOG.md movido a `docs/changelog/`), 7 silos creados, Token Budget L/S/R presente, `.synapse` schema 2.2.0 en root.
- **2026-08-17 (deep audit + fix)** — sf-sm-doctor deep audit reveló drift entre documentos y realidad. Fixes aplicados:
  - C-1: 6 archivos físicos movidos de `docs/` raíz a subcarpetas silo (`docs/arch/`, `docs/bloques/`, `docs/session-reports/`, `docs/changelog/`).
  - C-2: STATUS:GENERATED regenerado con métricas reales (22,981 LOC, 75 files en `src/`, 14,485 LOC en `tests/`).
  - C-3: `sre-protocol` + `synapse-deep` agregados a la tabla de protocolos en L1.
- **2026-08-25 (BLOQUE 58.59 + 58.60 — videos + gallery)** — Cinemáticos pixel-art integrados:
  - 4 videos: V1-S/V2-S standalone 9:16 mp4 (`release/videos/`) + V1-G/V2-G in-game 240×360 PNG (`Assets/video/`)
  - `src/ui/video_player.py` (sprite-sheet player, 80 LOC)
  - `src/ui/scenes.py` (`CinematicScene`, el GameState.CINEMATIC entre TITLE y ACT_INTRO — en esta línea vive en `scenes.py`, no en un módulo propio)
  - `src/ui/gallery_scene.py` (2 nuevas scenes: GALLERY_SPRITE + GALLERY_VIDEO, hotkeys S/V en title)
  - `tools/video_gen/` (pipeline procedural con PIL: paleta, pixel_grid, effects, ship_overlay, composition, pixel_font)
  - `tools/sprites/build_sprite_sheet.py` (genera 5 spritesheets desde `ship_NN_base.png`)
  - 14 ships_NN_spritesheet.png (5 ships × animaciones)
  - 45 nuevos tests pytest (test_video_player, test_video_assets, test_cinematic_scene, test_video_mp4_export, test_gallery_scene)
  - 660 frames PNG bundleados en `Assets/video/`
  - STATUS:GENERATED regenerado: 24,757 LOC / 79 files en `src/`, 1,630 tests pass
  - `docs/superpowers/specs/2026-08-25-void-hunter-videos-design.md` (spec de la feature)
- **2026-10-25 (BLOQUE 67 — línea v1.4.0 + GOLIATH + menú post-cinematica, v1.7.0 → v1.7.2)** — Partiendo de `d70b8da` (v1.4.0, BLOQUE 71) en el worktree `.worktrees/bloquec-67-goliath-port`:
  - **GOLIATH (BLOQUE 66)**: 60 frames restaurados de `ac53596` + el re-padding de `6c71e1b`; el escudo se **mide** sobre la silueta de la placa del brazo derecho (`scenes.get_sprite_shield_ellipse()`), el **óvalo es invisible** y solo se ven la capa de calor (roja al primer impacto) y el parpadeo de impacto; láser del escudo **naranja y grueso**; el **láser del ojo sale del ojo** (y lo sigue cuando GOLIATH se mueve).
  - **Menú post-cinematica (BLOQUE 73.7)**: `GameState.MENU` + `MainMenuScene` (NEW GAME / BOSS TIME / BACKGROUND) + `Game.bg_mode`.
  - **Fondo ASTEROID NEBULA real de v1.4.0**: los 6 tiles del "Asteroid Approach" (BLOQUE 64) **recuperados** de dos copias locales del repo (MD5 idéntico) y commiteados (78 KB). Nunca se commitearon, por eso v1.4.0 crasheaba al arrancar.
  - **BLOQUE 73.1**: `TileManager` degrada graceful sin los tiles (v1.4.0 crasheaba al arrancar: `FileNotFoundError`).
  - **`--boss` deja de ser stub**: camina `TITLE → ACT_INTRO → GAMEPLAY → BOSS_INTRO → BOSS_FIGHT`.
  - **`build.spec`**: la raíz de `Assets/` se bundlea con un **glob**. `imagen fondo del juego.jpg` (el fondo pintado del boss fight) no entraba al `.exe` y la pelea se veía **negra con estrellas**. Cubierto por `tests/test_build_spec_assets.py`.
  - **Revertido**: el sistema de 4 armas (BLOQUE 72 + 73 Fase A/B/C) — la base v1.4.0 **no tiene armas** (ni 4 tipos, ni los 4 cuadros de slots, ni el remap de input) y el port además arrastraba `d43f7be`, que **borraba** el láser de carga del LMB de v1.4.0.
  - **Releases**: v1.7.0 (`.exe` sin el fondo del boss fight) → v1.7.1 (con el sistema de armas de más) → **v1.7.2 (la correcta)**.
  - **Handoff**: `docs/handoffs/HANDOFF-GOLIATH-PORT-V140-2026-10-23.md`.
  - STATUS:GENERATED regenerado: 27,694 LOC / 86 files en `src/`, 22,773 LOC en `tests/`, 2,787 tests, 9 silos.
- **2026-10-27 (BLOQUE 74 — pipeline de sprites, sin bump de versión)** — Worktree `.worktrees/bloquec-74-sprite-pipeline`, sobre la línea v1.7.2. El runtime **deja de medir el arte**: la medición se hace en build time y se hornea.
  - **Nuevo subsistema `src/anim/`** (6 archivos): `manifest.py` (manifiesto declarativo + validación), `measure.py` (medición por píxel: silueta, centroide, elipse creíble), `parts.py` (reglas de detección declaradas), `anchors.py` (lector de la tabla horneada), `clip.py` (compositor: manifiesto + anclas + caché de frames), `__init__.py`.
  - **Nuevo tool `tools/sprite_pipeline/`**: `audit.py` (7 estados: COLAPSADO / CORTADO / LADO_EQUIVOCADO / FIRMA_AMBIGUA / AUSENTE / FUERA_DE_RANGO / ESCALADO), `repair.py` (reparaciones deterministas e idempotentes), `run.py` (validate → audit → repair → re-audit → anchors → report), `verify_contract.py` (guard: todo frame resuelve, 0 FAIL, determinismo, freshness, y la tabla de hallazgos medida).
  - **`Assets/sprites/bosses/goliath/manifest.toml`** (spec, editada a mano) + **`anchors.toml`** (generado): el canvas, los 6 clips (id ↔ dir), los fps, las tolerancias y las reglas de detección viven en el manifiesto; la medición de los 60 frames vive en la tabla horneada.
  - **El runtime lee las anclas horneadas** (`src/ui/scenes.py`): el ojo, la placa del escudo y el centroide son lookups, no escaneos de píxeles (3.9 ms por frame → un lookup).
  - **Umbral único `CORTADO_MARGIN`** (`src/anim/measure.py`): el auditor marca por debajo y la reparación persigue exactamente el mismo valor. Con dos umbrales, un frame marcado podía no ser reparable nunca y `run.py --fix` exiting 1 para siempre.
  - **El camino congelado se resuelve perezoso**: `src/anim/manifest.py` no calcula la raíz del repo al importar, y el set se parsea una sola vez (`loaded_set`).
  - **La ruta del sprite y el canvas salen del manifiesto**: `Boss.animation_path` usa `clip.dir` y el runtime usa `meta.canvas` — el canvas es una propiedad del set, no una constante del juego.
  - **Auditoría del branch completo**: "Ready to merge: With fixes" (0 Critical, 3 Important, 8 Minor). Los Important y los Minor de esta ola están cerrados: umbral único, documentación del BLOQUE ausente, clip `"idle"` inexistente en `tools/capture/capture_goliath_phase1.py` y `tests/test_goliath_sprite.py`, memoización de `_clip_id_for_dir`, directorio del clip desde el manifiesto, canvas desde el manifiesto, docstring obsoleto, test del pipeline contra el árbol real y `ROOT` calculado al importar.
  - **Release v1.8.0**: el `.exe` se reconstruyó sobre el tag `v1.8.0` (278 MB) y el path congelado (`<_MEIPASS>/Assets/sprites/bosses`) quedó verificado con el `manifest.toml` y el `anchors.toml` dentro del bundle. La versión SÍ se bumpea a v1.8.0 en esta release.
  - **Handoff**: `docs/handoffs/HANDOFF-SPRITE-PIPELINE-2026-10-27.md`. **Session report**: `docs/session-reports/SESSION_REPORT_BLOQUE_74.md`.
  - STATUS:GENERATED regenerado: 28,953 LOC / 92 files en `src/`, 25,552 LOC en `tests/`, 2,893 tests, 9 silos.
- **2026-11-04 (BLOQUE 75 Fase 2 — el motor de capas del frame, sin bump de versión)** — Worktree `.worktrees/bloquec-75-phase2-layers`, sobre `bloquec-67-goliath-port` @ `e619527`. Merge `ca813a5`, **0 conflictos**, árbol mergeado byte-idéntico a la punta de la rama.
  - **Nuevo subsistema `src/render/`** (2 archivos, genérico, **sin imports del juego**): `layer.py` con `Layer`, `LayerStack` y `DrawContext`; `__init__.py`. `SceneManager` **no se tocó** (`src/core/` sin cambios).
  - **30 capas con `z` explícito** (`src/ui/gameplay_layers.py`): los helpers de dibujo del runtime se extrajeron **verbatim** a wrappers `*_pass` y el orden del frame pasó a ser una lista de datos. Los wrappers existen porque los guards del frame son MÁS fuertes que los de los helpers (el jefe se dibujaba inactivo, el láser sin temporizador, el jugador y la retícula muerto, las speed lines en la banda `60 < |vx| <= 80`).
  - **Los enemigos los dibuja el compositor del pipeline** (`src/ui/gameplay_runtime.py`): el runtime ya no blitea el cuerpo; el pivote `fixed` (centrado) y la escala `1.05` los **declaran los 8 manifests** (`scale = [1.05, 1.05]`), y el flash queda como overlay (solo el overlay cuando el pipeline no pudo dibujar el cuerpo).
  - **La prueba: 6 goldens pixel-exactos** (`tools/golden/layerstack/`), con un arnés reproducible (`tools/capture/layerstack_frames.py`) y **spies** que prueban que el enemigo pasó por el compositor — porque los goldens son ciegos al camino.
  - **`mode`/`on_end` tienen vocabulario exigido** y las CLI resuelven un set por `sprite_pipeline/sets.py`.
  - **Gate de Fase 2**: `python tools/sprite_pipeline\gate.py --phase 2` → `PHASE 2 GATE OK`, con 6 checks (P2-G1..G6) y 7 corridas en rojo probadas.
  - **9 reviews por tarea + 1 review final de la fase = 15 defectos**, 14 míos (briefs, specs y plan) y 1 del implementador (el pathspec del gate G5). **Reglas que la fase produjo**: un brief se escribe UNA vez y se congela; el código gana contra el brief, pero el implementador REPORTA la desviación; todo check nuevo tiene que poder fallar (mutación + rojo); nunca dos implementadores commiteando en el mismo worktree.
  - **PENDIENTE DE CI**: el gate de Fase 2 **no está cableado** en `.github/workflows/test.yml` (que corre solo pytest, en `master` y `bloquec-67-goliath-port`), y el `timeout-minutes: 15` (900 s) del job es **menor** que el presupuesto peor caso del gate (1380 s): hay que subirlo a 25 minutos y cablear los DOS gates.
  - **Handoff**: `docs/handoffs/HANDOFF-BLOQUE-75-PHASE2-2026-11-04.md`. **Log de correcciones** (cada defecto de cada brief, de la implementación y de las reviews): `docs/superpowers/plans/2026-11-03-bloque-75-phase2-layers.md`.
  - STATUS:GENERATED regenerado: 30,036 LOC / 96 files en `src/`, 30,382 LOC en `tests/`, 3,108 tests, 9 silos. **R1**: 0 PNGs modificados en `773cf08..HEAD` y digest idéntico de los 1,768 PNGs de `Assets/` (los 6 PNGs agregados son los goldens, que son fixtures de prueba).
- **2026-11-05 (BLOQUE 75 — release v1.9.0: el pipeline de sprites y el motor de capas del frame)** — Publicada la v1.9.0 sobre la línea `bloquec-67-goliath-port` (tag anotado `v1.9.0`, zip de 220,2 MB con el `.exe`): los ocho sets de enemigos pasaron al mismo pipeline de manifests que GOLIATH (`manifest.toml` + `anchors.toml` por set) y el frame del gameplay pasó de ser código a ser datos — 30 capas con `z` explícito, dibujadas por `src/render/`, un motor genérico que no importa nada del juego.
  - **Para quien juega, nada visual**: cero píxeles movidos, verificado con seis frames de referencia comparados byte a byte. El `.exe` pesa 220,2 MB (35 KB más que el de la v1.8.1, que son los nueve manifests que ahora viajan dentro) y el self-test sigue reportando 15 escenas, 18 olas y 4 bosses.
  - **Para quien desarrolla**: los manifests de enemigos pasaron a ser load-bearing — un build que no los lleve caería al camino viejo sin ningún error (el juego correría, los enemigos se verían, y nada lo reportaría). Con esta release eso se verifica adentro del propio binario: `--check-pipeline` sale con exit 0 y reporta los ocho sets en `pivot=fixed scale=(1.05, 1.05)` y `layers: 30`.
  - **El cierre de la entrega**: `tools/sprite_pipeline/gate_ci.py` decide qué gates aplican a la rama y los corre (Fase 1 `G1..G13`, Fase 2 `P2-G1..P2-G6`), y el CI de la línea de release corre los dos en `windows-latest`. El bundle congelado se verifica contra los nueve sets: el binario de la v1.8.1 llevaba 1 de 9, este lleva los 9.
  - **Suite**: 3.130 tests, 0 fallos (3.123 pass + 6 skipped + 1 xfail) y los dos gates `GATE OK`.
- **2026-11-10 (BLOQUE 76 — contenido de primera clase: la lista canónica de los sets y las fotos con huella)** — Worktree `.worktrees/bloquec-76-contenido`, rama `bloquec-76-contenido`, sobre `bloquec-67-goliath-port` @ `a0c6f6f`. **Sin bump de versión y sin reconstruir el `.exe`**: no cambia ni un píxel del bundle.
  - **La lista de los 8 sets de enemigos deja de estar escrita en 14 archivos** y pasa a estar en **UNO**: `src/anim/sets.py`, con **DOS verdades que no se mezclan** — `ENEMY_SETS` (la **expectativa**, hardcodeada, porque si fuera derivada del disco el gate no tendría contra qué comparar) y `discover_enemy_sets()` (el **descubrimiento**, memoizado, que es lo que pregunta el runtime). La **puerta** que las une es `enemy_sets_mismatch()`, y el gate la exige: **G0**.
  - **Los consumidores se reparten**: el gate usa las dos, `--check-pipeline` y `BUNDLED_SETS` usan la expectativa, el runtime usa el descubrimiento (dibuja lo que hay; si un set falta en el bundle, el enemigo cae al procedural, que es la degradación que ya existía), y los 10 archivos de test que parametrizaban sobre los 8 dejaron de hardcodear la lista.
  - **La sonda de la raíz de enemigos tiene UNA definición** (`src/anim/sets.py::enemies_root`); `src/anim/clip.py` la re-exporta como alias y `tools/sprite_pipeline/sets.py` re-exporta `_is_set` (la **misma función**, no una copia).
  - **Las 6 fotos de referencia del frame llevan huella**: `tools/golden/layerstack/SHA256SUMS` (versionado, formato `sha256sum`, LF) con el SHA256 de cada foto. El harness escribe el archivo junto a las fotos; el check compara. Un cambio **deliberado** del arte muestra el hash viejo y el nuevo en el diff; uno **accidental** deja la foto sin su hash y el gate se pone rojo.
  - **Un test nuevo garantiza que la lista esté en un solo lugar** (`tests/test_enemy_sets_are_canonical.py`, con AST): recorre `src/`, `tools/`, `tests/` y `main.py` y falla si algún otro archivo declara la lista.
  - **Las dos contraposiciones, ejecutadas a mano y con la salida real en el handoff**: (1) un set en disco sin declarar → el gate se pone rojo y **lo nombra** (`G0: … : zz_test_set`); (2) una foto cambiada sin actualizar el `SHA256SUMS` → el gate se pone rojo **con los dos hashes**. La primera contraposición **encontró un defecto que el spec no tenía**: el gate crasheaba con el `FileNotFoundError` del auditor en vez de dictaminar; ahora `G1`/`G2` reportan el fallo.
  - **Un defecto del spec que el test nuevo encontró**: la lista estaba escrita en **14** archivos, no en 13 — el décimo archivo de test (`test_enemy_clip_semantics.py`) también la tenía y quedó derivado de la canónica.
  - **Suite**: 3.186 tests, 0 fallos (3.179 pass + 6 skipped + 1 xfail) y los dos gates `GATE OK`. **R1**: 0 PNGs modificados. `audit_sf_sm` 7/7.
  - **Handoff**: `docs/handoffs/HANDOFF-BLOQUE-76-CONTENIDO-PRIMERA-CLASE-2026-11-10.md`. **Spec**: `docs/superpowers/specs/2026-11-10-bloque-76-contenido-de-primera-clase-design.md`.
  - STATUS:GENERATED regenerado: 30,493 LOC / 97 files en `src/`, 32,146 LOC en `tests/`, 3,186 tests, 9 silos. (La fila de `Historia (.git/)` bajó de 507,0 a 351,1 MB: la cifra commiteada estaba **vieja**, y el generador la midió contra el `.git` real.)
- **2026-11-11 (follow-ups del BLOQUE 75 — las puertas que no medían)** — Sobre la misma rama `bloquec-76-contenido`. 10 ítems del plan de las 22 follow-ups (`docs/superpowers/plans/2026-11-08-bloque-75-followups.md`), cada uno con su contraposición ejecutada.
  - **2.1** — `gate_ci.main(argv)` **usaba** sus argumentos: acepta `--phase` y `--base` y tiene seam (`repo`, `runner`). Antes los aceptaba y los tiraba a la basura: quien decidía QUÉ GATES CORREN en el CI no podía decirlo.
  - **2.4** — `_ensure_frame_display()` **devuelve el motivo** del fallo en vez de morir con un traceback; `_pipeline_report` lo convierte en exit 1 con mensaje.
  - **3.2 / 3.3** — la regla de destino de `datas` ya no rechaza la entrada legítima `("Assets", "Assets")`, y los 3 tests de mutación **invocan la función principal** en vez de assertar sobre el predicado compartido.
  - **3.6** — el bundle llevaba **7,3 MB** de archivos que nadie lee: `Assets/sprites/redesign/`, el staging area del pipeline (465 archivos, salidas de AI que post-procesan `tools/redesign_*/`; **nada en `src/` lo abre**). El árbol de sprites se toma ahora **por subárbol** y el staging no viaja. El agujero que eso abre (un subárbol nuevo sin declarar) lo cierra `test_every_sprite_file_is_carried_by_some_entry`: **cada archivo** del árbol tiene que estar cubierto por alguna entrada.
  - **7.a** — el cálculo de las filas del STATUS salió a `rows_for(root)`, **puro** (lee y calcula; nunca escribe): así un test puede preguntar *"¿qué diría el generador hoy?"* sin escribir en el repo (L7). `tests/test_status_block_is_fresh.py` compara el bloque commiteado contra eso.
  - **7.6** — la fila `Tests` **nombra los skips** (`+ 6 skipped (release/videos/ not found)`): el número era el de la máquina y no se distinguía un test salteado de uno que dejó de correr.
  - **7.7** — el anchor de `Build .exe` **corre desde el árbol que lleva el bloque** (pregunta al generador dónde está el binario, como la fila `Versión`); antes decía `Get-Item dist/...`, que en un worktree resuelve a un `dist/` que no existe.
  - **1.13** — el runtime **no tiene ninguna ruta absoluta**: el log del sub-boss se resuelve desde `Path(__file__)`. Antes caía en `D:/AI/void-hunter/logs/...`, la máquina de otro BLOQUE.
  - **4.6** — el generador **se niega** a escribir si `VH_WT` no apunta a un árbol de este repo.
  - **Suite**: 3.205 tests, 0 fallos (3.198 pass + 6 skipped + 1 xfail) y los dos gates `GATE OK`. **R1**: 0 PNGs modificados. `audit_sf_sm` 7/7.
  - **Pendientes de tu OK** (tocan el repo compartido): 2.9 (el job `gates` es un no-op verde en `master`), 1.10 (borrar las ramas viejas) y 1.11 (`target_commitish` del release). **Pendientes con motivo escrito**: los 90 KB de 3.6 (excluirlos abriría un agujero en el bundle del jefe por el 0,04% de la descarga), 4.2, 4.3, 4.8 y la tanda 6.
  - **Handoff**: `docs/handoffs/HANDOFF-BLOQUE-75-FOLLOWUPS-PUERTAS-2026-11-11.md`.
- **2026-12-10 (sf-sm-doctor — la identidad dice la verdad de esta rama)** — Auditoría SF+SM: el motor da 7/7 (Lite), pero el contenido estaba viejo. Corregidos: la versión y el conteo de tests del header, los números del mapa y de la estructura, el path del changelog (apuntaba a la raíz de `docs/` en vez de `docs/changelog/`), la entrada del historial que nombraba un módulo `cinematic_scene.py` que en esta línea no existe (`CinematicScene` vive en `src/ui/scenes.py`), la nota de tests fallidos, la tabla de worktrees (listaba uno que no existe y omitía dos que sí) y la sección «Estado actual». **No se regeneró el bloque de métricas auto-generado**: el generador estamparía `v1.10.0` y la fila del `.exe` de `dist/` del repo raíz, que no es el binario publicado.
