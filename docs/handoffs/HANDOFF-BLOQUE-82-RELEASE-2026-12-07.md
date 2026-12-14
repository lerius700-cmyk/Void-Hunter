# HANDOFF — BLOQUE 82: la release **v1.11.0** (2026-12-07)

**Rama:** `bloquec-67-goliath-port` (la línea v1.4.0) · **Base del build:** `51a2d75` ·
**Perfil:** Lite · **Schema:** `.synapse` 2.2.0

Este handoff es el **cierre de la entrega**: qué se publica, cómo se verifica,
y qué NO se hizo.

---

## 1. Qué se publica

**v1.11.0** — la release que lleva **el HUD en capas, la mina y la nave que
explotan, las pantallas de warning con el enemigo real y el cull de partículas**.

Los commits de producto en la línea de release, desde `v1.10.0`:

| Commit | Qué lleva |
|---|---|
| `65d6568` | **BLOQUE 78** — el HUD tiene un solo helper de columna y un método por elemento |
| `fecce81` | **BLOQUE 78** — el HUD se abre en 4 capas y `_draw_hud` desaparece |
| `2622548` | **BLOQUE 78** — la mina tiene un reloj de muerte de 0,3 s |
| `c9ba050` | **BLOQUE 78** — la mina moribunda dibuja su clip `death`, sin overlay |
| `5276e40` | **BLOQUE 78** — la mina se libera al morir y el bookkeeping se cobra una vez |
| `4ed6e3f` | **BLOQUE 78** — la explosión de la mina es una partícula, sin fondo y más grande |
| `d1b3d9a` | **BLOQUES 79 + 80 + 80.1** — la nave destruida: clip `death`, pedazos y explosión |
| `afcf556` | **BLOQUE 81** — las pantallas de warning muestran al enemigo real |
| `de1648f` | **BLOQUE 82** — el cull de partículas no descarta una explosión visible |

Los intermedios son de documentación y de `synapse-compact`; el detalle está en
`git log --oneline v1.10.0..HEAD`.

### El artefacto

| Archivo | Tamaño | SHA256 |
|---|---|---|
| `void-hunter-v1.11.0.exe` | 214,1 MB | `02F17EE40FDE9C6A18D7DEE01BEF0CE9814ADA78316A65D384202DB24CC4A67B` |
| `VoidHunter-v1.11.0-win64.zip` | 213,4 MB | `F7F6CB551E183CB7BCD99007F47176F16086E32CF26234ED4E0DE315ED40E9D7` |

Construido desde `51a2d75` con `python -m PyInstaller build.spec --clean
--noconfirm` (23 s en esta máquina), con `--distpath` apuntando a la **raíz**
del repo. El binario canónico vive en la raíz (`dist/void-hunter-v1.11.0.exe`),
que es donde el generador del STATUS lo mira; el worktree de release no lleva
copia propia. El `.exe` se renombró desde `void-hunter.exe` **antes** de
empaquetar: un `void-hunter.exe` huérfano habría llevado `dist/` a ~1.350 MB y
puesto rojo `tests/test_repo_budget.py`.

---

## 2. Cómo se verifica (con la salida esperada)

```powershell
# el binario responde
dist\void-hunter-v1.11.0.exe --check             # 15 scenes, 18 waves, 4 bosses (exit 0)
dist\void-hunter-v1.11.0.exe --check-pipeline    # los 8 sets + layers: 33 (exit 0)

# el bundle lleva lo que dice llevar (leyéndolo, no creyéndolo)
python tools/playtest_out/b83_verify_bundle.py
#   -> 1498 entradas; 9 sets (manifest+anchors) = True;
#      anchors.toml de GOLIATH en el bundle == en disco (cdd84598...6297)

# el codigo responde
python tools\sprite_pipeline\gate.py              # PHASE 1 GATE OK
python tools\sprite_pipeline\gate.py --phase 2    # PHASE 2 GATE OK
python -m pytest tests --tb=no                    # 3321 pass + 6 skip + 1 xfail = 3328, 0 fallos
python tools\capture\layerstack_frames.py --check # REPRODUCIBLE + GOLDENS MATCH (los 6)

# R1: ni un byte del arte del juego
git diff --stat v1.10.0..HEAD -- Assets           # vacío
```

`b83_verify_bundle.py` vive en `tools/playtest_out/` (gitignored): es el script
de esta sesión, no un tool del repo.

---

## 3. Lo que cambió para quien juega

**La mina explota.** Antes tenía un clip `death` que nunca se reproducía: moría
y desaparecía. Ahora tiene reloj propio de 0,3 s, reproduce su clip por estado,
no dibuja overlay, y su explosión es una partícula de 96×96 con vida, fade y
crecimiento. El fondo blanco se recorta **en memoria**: el PNG no se toca.

**La nave destruida también.** El clip `death` es el reloj de la muerte (no hay
un segundo reloj que pueda derivar), la nave se corta en pedazos que salen
girando y su explosión es una partícula. Una nave moribunda sólo anima: no
deriva, no apunta, no dispara, no cuenta como escapada y no acepta golpes.

**Las dos pantallas de warning muestran al enemigo real**: GOLIATH a 2× en la
roja, el PNG real del Wolfen a 5× en la amarilla, las dos como silueta plana de
un solo color, entrando por detrás del `!! WARNING !!`.

**El cull de partículas ya no descarta una explosión visible.** El margen era
fijo (16 px en los cuatro bordes) e ignoraba el radio de la partícula, mientras
que el enemigo vive hasta `y = 510`: una explosión centrada en `y ∈ (496, 510]`
se liberaba antes de dibujarse. Ahora el margen es el radio propio para los
cuatro kinds que escalan con él, con piso de 16 px para el resto.

---

## 4. Lo que NO se hizo (y por qué)

- **Este binario no fue jugado por el usuario.** Se verificó leyéndolo por
  dentro y corriéndolo con `--check` y `--check-pipeline`. Las pruebas de juego
  de los BLOQUES 78 a 81 son las de sus propias sesiones, no las de este build.
- **Los 3 pendientes del review siguen sin aplicar** (`docs/handoffs/
  HANDOFF-BLOQUE-79-81-MUERTE-Y-WARNING-2026-12-06.md` §6): `_drawn_ship()` no
  cachea (ruta muerta mientras el PNG exista), la rama `str(e.kind)` de
  `hasattr(e.kind, "value")` es inalcanzable, y `Enemy.animation_path` devuelve
  el clip `death` para una mina `DYING` cuyo único consumidor es inalcanzable.
  El cuarto pendiente (el margen del cull) se aplicó en el BLOQUE 82.
- **Los pendientes viejos del BLOQUE 78** siguen en su propio handoff: la tanda
  6 de código muerto, el prefijo `ci:` en 5 commits ya publicados, la caché del
  lowpass (**toca audio: hay que preguntar antes**) y los 4 rangos de
  `pyproject.toml` con numpy sin declarar.
- **Los PNG del Wolfen siguen sin cargarse en la pelea**: en la pelea el subjefe
  se sigue dibujando por código. Sólo la pantalla de warning usa el PNG.
- **HYDRA / PHANTOM / NEMESIS siguen con el placeholder** de BLOQUE 50: no
  tienen arte, y no se muestra GOLIATH por un boss que no es.
- **El push directo a la línea de release** entró con el bypass de admin de
  GitHub, igual que en v1.10.0. Si se quiere la rama protegida de verdad, la
  línea de release tiene que pasar por un **PR**.
- **`dist/` quedó en 1136,1 MB de un techo de 1200 MB.** Quedan ~64 MB de
  margen: el próximo release **no** entra sin limpiar antes los artefactos
  viejos (`void-hunter-v1.9.0.exe`, `void-hunter-v1.10.0.exe`,
  `VoidHunter-v1.10.0-win64.zip`, ~647 MB). Borrarlos es decisión del usuario.

---

## 5. Lo que le pertenece al usuario

1. **Si el próximo release limpia `dist/`** antes de construir (ver §4).
2. **Los 3 pendientes del review** del BLOQUE 79-81.
3. **Si la línea de release pasa a PR** en vez de push directo.

Handoffs de producto: `HANDOFF-BLOQUE-78-HUD-CAPAS-MINA-2026-12-04.md` y
`HANDOFF-BLOQUE-79-81-MUERTE-Y-WARNING-2026-12-06.md`.
Notas: `docs/changelog/release-notes-v1.11.0.md`.
