# 🏛️ Switch de Contexto — VOID HUNTER

**Versión:** v1.11.0 publicada (línea v1.4.0 + BLOQUES 67-82; el binario publicado es el de esta rama, construido antes de integrar el BLOQUE 82)
**Propósito:** Navegación entre silos del proyecto VOID HUNTER.
**Perfil SF/SM:** Lite
**Schema target:** `.synapse` 2.2.0 (acepta 2.1.0 legacy)

---

## ⚠️ ADUANA — Inducción Obligatoria

Antes de trabajar en este proyecto, leer en este orden:

1. `CLAUDE.md` — Identidad del proyecto, reglas globales, soberanía.
2. Este archivo (`CONTEXT.md`) — Switch de contexto + Token Budget global.
3. `docs/<silo>/CONTEXT.md` — Misión y Token Budget del silo destino.

Regla: entrar por L1 → L1.5 → identificar silo → leer CONTEXT.md del silo → trabajar.

---

## 🏢 Mapa del Edificio — Silos

| Piso | Silo | Propósito | Cuándo ir |
|------|------|-----------|-----------|
| **L1** | `CLAUDE.md` | Identidad + reglas globales | Siempre (inducción) |
| **L1.5** | `CONTEXT.md` | Switch de contexto | Antes de cualquier tarea |
| **L2** | `src/` | Código fuente (31.5K LOC, 101 archivos, 11 subsistemas) | Implementar features |
| **L2** | `src/anim/` | Manifiesto + medición + compositor de animaciones (BLOQUE 74) | Tocar el arte de GOLIATH o las anclas |
| **L2** | `tests/` | 3.332 tests pytest (35.7K LOC, 160 archivos de test) | TDD / regression |
| **L2** | `Assets/` | Binarios (sprites, audio, galaxy panels, tiles, video) | Solo lectura, regenerar con `tools/` |
| **L2** | `Assets/sprites/bosses/goliath/` | 60 frames + `manifest.toml` (spec) + `anchors.toml` (horneado) | Cambiar el set de GOLIATH |
| **L2** | `tools/` | Dev-only (captura, debug, generación, video_gen) | Verificar visuales, generar assets |
| **L2** | `tools/sprite_pipeline/` | Pipeline de sprites: `audit.py`, `repair.py`, `run.py` (BLOQUE 74) | Auditar / repara / re-hornear un set |
| **L3** | `docs/arch/CONTEXT.md` | Arquitectura + roadmap + GDD | Decisiones de diseño |
| **L3** | `docs/changelog/CONTEXT.md` | Changelog histórico | "¿qué se intentó antes?" |
| **L3** | `docs/bloques/CONTEXT.md` | Checklists de BLOQUE (mega + user) | Tracking de features |
| **L3** | `docs/session-reports/CONTEXT.md` | Reportes de sesión | Continuity cross-session |
| **L3** | `docs/handoffs/CONTEXT.md` | Handoffs cross-session (cierre formal de BLOQUE) | Retomar un BLOQUE a medio hacer |
| **L3** | `docs/superpowers/CONTEXT.md` | Planes + specs de features grandes | Diseño de features nuevas |
| **L3** | `docs/superpowers/prompts/` | Prompts que producen un spec (su semilla) | Escribir el spec de un BLOQUE |
| **L3** | `docs/design/CONTEXT.md` | Game design (GDD) | Game design questions |
| **L3** | `docs/movement/CONTEXT.md` | Coreografía de naves (FROZEN subsystem) | ANTES de tocar `src/movement/` o `src/systems/wave_patterns/` |
| **L3** | `docs/references/CONTEXT.md` | Assets de referencia (sprites, paneles) | Visual references |

> **Regla:** los silos `docs/*/CONTEXT.md` son **passive hubs** (sin `.synapse`).
> Solo el root tiene `.synapse` (Fase 4 del protocolo sf-sm-doctor).

---

## 📋 Token Budget Global

| Archivo / Pattern | Clasificación | Razón |
|-------------------|---------------|-------|
| `CLAUDE.md` | L (LOAD) | Identidad del proyecto |
| `CONTEXT.md` | L (LOAD) | Switch de contexto |
| `.synapse` | L (LOAD) | Estado del root |
| `docs/*/CONTEXT.md` | L (LOAD) | Misión del silo |
| `docs/superpowers/prompts/**` | L (LOAD) | El prompt que produce el spec |
| `src/**/*.py` | L (LOAD) | Código del producto |
| `src/anim/**/*.py` | L (LOAD) | Manifiesto + medición + compositor (BLOQUE 74) |
| `tests/**/*.py` | L (LOAD) | Tests del producto |
| `docs/arch/ARCHITECTURE.md` | L (LOAD) | Mapa del sistema |
| `docs/changelog/CHANGELOG_v1.x.md` | L (LOAD) | Historia de cambios |
| `main.py` / `build.spec` | L (LOAD) | Entry point + build |
| `Assets/sprites/bosses/*/manifest.toml` | L (LOAD) | La spec del set (editada a mano) |
| `README.md` | R (REFERENCE) | Doc pública |
| `requirements.txt` / `pyproject.toml` | R (REFERENCE) | Configuración |
| `docs/arch/ROADMAP.md` / `docs/bloques/MEGA_BLOQUE_58.8_CHECKLIST.md` | R (REFERENCE) | Roadmap + tracking |
| `Assets/**/*.png` | R (REFERENCE) | Binarios (no editar a mano) |
| `Assets/**/*.wav` | R (REFERENCE) | Audio assets |
| `Assets/video/**/*.png` | R (REFERENCE) | Video frames cinemáticos (no editar) |
| `Assets/sprites/player_ships/*_spritesheet.png` | R (REFERENCE) | Sprite sheets de naves |
| `Assets/sprites/bosses/*/anchors.toml` | R (REFERENCE) | Anclas horneadas (generadas, no editar a mano) |
| `Assets/background/tiles/act1/*.png` | R (REFERENCE) | 6 tiles del fondo Asteroid Approach (no editar a mano) |
| `release/videos/*.mp4` | R (REFERENCE) | Videos standalone (share externos) |
| `tools/**/*.py` | R (REFERENCE) | Dev tools (no productiva) |
| `tools/sprite_pipeline/**` | R (REFERENCE) | Pipeline de sprites (auditor + reparación) |
| `tools/playtest_out/**/*.png` | R (REFERENCE) | Visual proofs |
| `tools/video_gen/**` | R (REFERENCE) | Pipeline de generación de video |
| `tools/tiles/**` | R (REFERENCE) | Pipeline del fondo Asteroid Approach (`generate_tiles.py` + `ai_gen/`) |
| `*.log` | S (SKIP) | Logs de ejecución |
| `dist/` / `build/` | S (SKIP) | Output PyInstaller |
| `release/` (general) | S (SKIP) | Output deliverables (gitignored) |
| `.git/` | S (SKIP) | Control de versiones |
| `.mypy_cache/` / `.ruff_cache/` / `.pytest_cache/` | S (SKIP) | Caché de tools |
| `__pycache__/` / `*.pyc` | S (SKIP) | Python bytecode |
| `venv/` | S (SKIP) | Entorno virtual |

> Las tres marcas `L (LOAD)`, `S (SKIP)`, `R (REFERENCE)` deben aparecer
> literalmente para que la auditoría sf-sm-doctor reconozca el formato.

---

## 🔗 Bridges Iniciales

VOID HUNTER es una **app standalone pygame** — no tiene servicios runtime propios, puertos localhost, ni procesos UP/DOWN que cambien decisiones del agente. Por eso este proyecto está en perfil **Lite** (los Truth Anchors de 3 capas no aplican).

| Bridge | Recurso | Truth Anchor |
|--------|---------|-------------|
| *(ninguno — perfil Lite)* | — | — |

Si en el futuro Void-Hunter pasa a tener un servicio (servidor de replays, leaderboard, etc.), cambiar a perfil **Full** y declarar los bridges aquí con `curl -s -m 3 -o /dev/null -w "%{http_code}" http://localhost:PORT/` o equivalente.

---

## 🔄 Bridges Externos (no-runtime)

Estos no son runtime bridges, son referencias a recursos externos que el agente puede invocar:

| Recurso | Comando | Uso |
|---------|---------|-----|
| Build .exe (onefile) | `python -m PyInstaller build.spec --clean --noconfirm [--distpath <dir>]` | Generar `dist/void-hunter.exe` (~224 MB); `--distpath` lo saca de `dist/` |
| Tests | `python -m pytest tests/ --tb=no` | Validar regresiones (NO agregar `-q`: pyproject ya lo pone) |
| Self-test del juego | `python main.py --check` | Verificar imports + settings sin abrir ventana |
| Pelea directa | `python main.py --boss goliath --easy --duration 60` | Saltar al boss fight (TITLE→ACT_INTRO→GAMEPLAY→BOSS_INTRO→BOSS_FIGHT) |
| Smoke del flujo completo | `python tools/capture/capture_full_flow_v140.py` | Recorrer TITLE→CINEMATIC→MENU→…→BOSS_FIGHT headless |
| Captura del escudo | `python tools/capture/capture_goliath_shield_bloque67.py` | Rampa de carga + láser del escudo |
| Captura del menú | `python tools/capture/capture_main_menu.py` | Los 5 estados del menú |
| Tiles del fondo | `python tools/tiles/generate_tiles.py` | Regenerar los tiles del "Asteroid Approach" |
| Galaxy extraction | `python tools/sprites/process_galaxy_sprites_v2.py` | Regenerar sprites de nebula desde paneles |
| Player ship sheets | `python tools/sprites/generate_player_ship_sheets.py` | Regenerar 5 naves × 5 anims × 8 frames |
| Audio lowpass test | `python tools/checks/test_music_continuous_lowpass.py` | Verificar pause/resume posicional |
| Nebula render test | `python tools/checks/test_nebula_render.py` | Verificar render de nebula headless |
| Generate cinematic V1 (title) | `python tools/video_gen/gen_v1_title.py` | Generar 360 frames V1-G in-game + base para V1-S mp4 |
| Generate cinematic V2 (zoom) | `python tools/video_gen/gen_v2_zoom.py` | Generar 300 frames V2-G in-game + base para V2-S mp4 |
| Encode mp4 from frames | `python tools/video_gen/encode_mp4.py <frames_dir> <out.mp4> <w> <h> <fps>` | Generar mp4 standalone desde PNGs |
| Build ship sprite sheets | `python tools/sprites/build_sprite_sheet.py [ship_id]` | Generar ship_NN_spritesheet.png (5 anims × 8 frames en un PNG) |
| Video integration smoke test | `python tools/checks/test_video_integration.py` | Headless smoke test del VideoPlayer + scenes |
| Auditar un set de sprites | `python tools/sprite_pipeline/audit.py goliath` | 7 estados sobre los 60 frames de GOLIATH (exit 1 si hay FAIL) |
| Auditar un set sin tocar el repo | `python tools/sprite_pipeline/audit.py goliath --root <dir>` | Igual, pero sobre otra copia del set |
| Pipeline completo (repara + re-hornea) | `python tools/sprite_pipeline/run.py goliath --fix` | audit → repair → re-audit → `anchors.toml` → report (dry run: sin `--fix` no escribe nada) |

---

## 🧪 Auditoría SF+SM

Comando canónico para auditar el estado del proyecto:

```bash
$env:PYTHONIOENCODING = "utf-8"
python "C:\Users\Lerius\.minimax\skills\sf-sm-doctor\scripts\audit_sf_sm.py" "F:\AI\MM\void-hunter\.worktrees\bloquec-67-goliath-port" --perfil=lite
```

Target: `7/7` compliance Lite. Si baja, correr remediación.

> Cada agente audita **su** worktree: el path de arriba es el de esta rama.

> La ruta vieja `D:\AI\Hermes SKills\...` ya no existe (skills migradas a
> `C:\Users\Lerius\.minimax\skills\`).

---

## Historial de Breaches

| Fecha | Motivo | Silos | Archivos | Resultado |
|-------|--------|-------|----------|-----------|
| — | — | — | — | — |

---

## Historial de cambios estructurales

- **2026-11-13 (BLOQUES 76 y 77)** — El contenido como clase primera + el escudo de GOLIATH:
  - La lista canónica de los 8 sets de enemigos vive en `src/anim/sets.py`:
    `ENEMY_SETS` es la **EXPECTATIVA** (hardcodeada a propósito: si se derivara
    del disco, la puerta del gate sería tautológica) y `discover_enemy_sets()`
    es el **DESCUBRIMIENTO** (memoizado). 10 archivos de test dejaron de
    hardcodear la lista.
  - Puerta **G0** en el gate: la expectativa y el descubrimiento tienen que
    coincidir, y el gate nombra el set culpable; el gate audita la **unión**
    de ambos, así ningún set queda sin auditar.
  - `tools/golden/layerstack/SHA256SUMS`: las 6 fotos de referencia con su
    huella (6 líneas, formato `sha256sum`, LF). Lo escribe el harness
    (`tools/capture/layerstack_frames.py`).
  - La interpolación de los anclas se hace en el **espacio REGISTRADO** (la
    posición respecto al centroide del cuerpo), no en el del canvas: el óvalo
    del escudo de GOLIATH cae **sobre la placa en los 60 frames** (antes caía
    en la panza en 7 de ellos, y el ancla del ojo de `death/f09` apuntaba al
    vacío, 2 filas por encima de la silueta).
  - El **range de una fase** en el gate **termina donde empieza la siguiente**
    (`773cf08..e619527` para la Fase 1): la promesa es sobre el trabajo de la
    fase, no sobre cada commit que aterrice después.
  - Rutas: `docs/handoffs/HANDOFF-BLOQUE-76-CONTENIDO-PRIMERA-CLASE-2026-11-10.md`,
    `docs/handoffs/HANDOFF-BLOQUE-75-FOLLOWUPS-PUERTAS-2026-11-11.md`,
    `docs/handoffs/HANDOFF-BLOQUE-77-ESCUDO-GOLIATH-2026-11-11.md`.
- **2026-10-27 (BLOQUE 74)** — Pipeline de sprites (el runtime deja de medir el arte):
  - Nuevo subsistema `src/anim/` (manifiesto + medición + compositor) y nuevo tool
    `tools/sprite_pipeline/` (auditor + reparación + pipeline).
  - La tabla de silos suma tres filas de ruteo: `src/anim/`,
    `Assets/sprites/bosses/goliath/` y `tools/sprite_pipeline/`.
  - Tokens: `src/anim/**/*.py` y `Assets/sprites/bosses/*/manifest.toml` pasan a
    L (LOAD); `anchors.toml` y `tools/sprite_pipeline/**` a R (REFERENCE).
  - Bridges externos: `audit.py` y `run.py` (con `--root` para trabajar sobre una
    copia del set).
  - `CLAUDE.md` L1: identidad, mapa del edificio, matriz de soberanía, decisiones
    12 y 13, estructura del proyecto, bloque `STATUS:GENERATED` regenerado e
    historial.
- **2026-10-25 (BLOQUE 67)** — Línea v1.4.0 + GOLIATH + menú post-cinematica (v1.7.2):
  - Silo nuevo `docs/handoffs/` (handoffs cross-session) con su `CONTEXT.md`.
  - `docs/arch/` gana el silo de handoffs en la tabla de silos.
  - Tokens: `Assets/background/tiles/act1/*.png` y `tools/tiles/**` pasan a R (REFERENCE).
  - Bridges externos: comando de build corregido a `python -m PyInstaller build.spec
    --clean --noconfirm` (el spec es **onefile**, no onedir) y se deduplican las
    6 filas repetidas.
  - Ruta de la auditoría corregida a `C:\Users\Lerius\.minimax\skills\...`.
- **2026-08-17** — sf-sm-doctor primera pasada. Compliance `1/7 → 7/7`:
  - Tree Integrity: `CHANGELOG.md` movido de raíz a `docs/changelog/`.
  - `CLAUDE.md` creado con 8 essentials + marcador `**Perfil SF/SM:** Lite` + bloque `STATUS:GENERATED`.
  - `CONTEXT.md` raíz creado con ADUANA + silos + Token Budget L/S/R.
  - 7 silos en `docs/` con `CONTEXT.md` (passive hubs, sin `.synapse`).
  - `.synapse` schema 2.2.0 en root.
- **2026-12-10 (sf-sm-doctor — Fase A)** — Header de versión, tabla de silos (31.5K LOC / 101 archivos / 11 subsistemas; 3,322 tests / 158 archivos de test), comando canónico de auditoría apuntando al worktree de esta rama, y la fila del build con `--distpath`. El bloque `STATUS:GENERATED` sigue stale a propósito (ver `CLAUDE.md` §Estado actual).
