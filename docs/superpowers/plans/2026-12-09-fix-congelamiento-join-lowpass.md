# Fix del congelamiento en "new game" (el join del lowpass) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Que la primera corrida de un `.exe` recién copiado no congele el juego: `music.update()` deja de llamar `Channel.play(..., start=...)` —un argumento que pygame 2.6.1 no tiene— y la suite deja de validar esa garantía con un canal falso que sí lo aceptaba.

**Architecture:** El defecto es de una sola línea con efecto acumulativo: `music.update()` se llama como **primera** instrucción de cada frame de gameplay (`src/ui/scenes.py:1340`), y su `TypeError` sube hasta `main.py:546`, donde el `except` aborta el frame completo (update + draw + present) y vuelve a intentarlo en el siguiente. El arreglo no emula el "join a mitad de canción" (pygame no ofrece seek en `Channel`): lo elimina, y la copia filtrada entra en sincronía en el próximo arranque de `play_gameplay_music()`, que es donde los dos canales ya arrancan juntos desde 0. Ojo con lo que eso significa: `src/ui/scenes.py:1324` y `:1835` sólo llaman a esa función `if music.get_current_track() != "gameplay"`, así que **durante la sesión en curso no se la vuelve a llamar** — la copia se une en la próxima sesión, o después de volver al título. La parte de tests es la mitad del trabajo: el fake de la suite tenía una firma que pygame no tiene, y por eso el bug llegó verde hasta el `.exe`.

**Tech Stack:** Python 3.11.16 (venv del proyecto) + pygame 2.6.1 (SDL 2.28.4). Runtime sólo stdlib + pygame; `numpy` no se toca (queda para el lowpass del pause). pytest. Sin dependencias nuevas.

**Spec:** no hay spec previo; este plan es el documento de diseño. El diagnóstico con la evidencia medida está en `## El problema, en números`.

---

## El problema, en números

Todo esto está medido en esta máquina, no inferido:

| Dato | Valor | De dónde sale |
|---|---|---|
| Firma real de `pygame.mixer.Channel.play` | `play(Sound, loops=0, maxtime=0, fade_ms=0)` | `pygame.mixer.Channel.play.__doc__`, pygame 2.6.1 |
| Llamada con `start=` | `TypeError: 'start' is an invalid keyword argument for this function` | ejecutado contra el `Channel` real |
| Dónde está la llamada | `src/audio/music.py:549-551` | lectura del código |
| Quién la dispara y cuándo | `music.update()` en `src/ui/scenes.py:1340` (GameplayScene) y `:1856` (BossFightScene), **una vez por frame** | lectura del código |
| Qué pasa con la excepción | `src/core/scene_manager.py:160` no la captura; `main.py:551` la captura y **aborta el frame** (no hay draw ni present) | lectura del código |
| Copia filtrada del BGM | 60,9 MB (`..._lp600.wav`), generada sobre un WAV de 91,4 MB en ~6 s | `release/_vh_cache`, `Assets/` |
| Corrida del usuario (9/12) | `_vh_cache` creado 01:25:10, `lp600` escrito 01:25:16; último frame lento registrado 01:25:15,5 | `Get-Item` + `release/logs/frame_times.csv` |
| Reproducción desde el código | gameplay a los 4,4 s; primer `TypeError` a los 10,6 s; 32 `SCENE ERROR` en los 13 s siguientes; **el proceso siguió vivo hasta `--duration`** (exit 0 a los 23,8 s) | corrida con `VOID_HUNTER_LP_HZ=700`, `SDL_VIDEODRIVER=dummy`, `SDL_AUDIODRIVER=dummy` |
| Por qué sólo la primera vez | con la copia en disco, `play_gameplay_music()` arranca los dos canales y pone `_filtered_in_sync = True`, así que `update()` sale antes de tocar nada | `src/audio/music.py:244-272` |

**Por qué la suite no lo vio:** `tests/test_lowpass_generation_is_backgrounded.py:60` declara `def play(self, sound, loops=0, start=0)`. El test de la línea 217 (`test_the_copy_joins_the_bgm_at_the_position_the_song_is_at`) verifica una garantía que el pygame real hace imposible, y estaba verde.

---

## Global Constraints

- **Base**: `afcf556` (`feat: BLOQUE 81 - las pantallas de warning muestran al enemigo real`). Este fix es **sobre BLOQUE 81**, no un BLOQUE nuevo: el prefijo de commit es `fix: BLOQUE 81 - <asunto>`.
- **Rama y worktree**: `bloquec-67-goliath-port` en `F:\AI\MM\void-hunter\.worktrees\bloquec-67-goliath-port`. Nunca `master`, nunca el worktree de otro agente.
- **R1**: ni un byte de arte cambia. Ningún PNG de `Assets/` se toca.
- **R4**: el runtime usa sólo stdlib + pygame. `numpy` no se toca.
- **R7**: headless y determinista. Todo test nuevo arranca con `SDL_VIDEODRIVER=dummy` y `SDL_AUDIODRIVER=dummy` (el archivo de tests ya lo hace en las líneas 33-34).
- **L5**: excepts estrechos. **L7**: los tests nunca escriben en el repo.
- **Commits**: `fix:/test:/docs:` + `BLOQUE 81 - <asunto>`, cuerpo en español ASCII, sin trailers, autor `Lerius <lerius700@gmail.com>`, **paths explícitos** (nunca `-A`, nunca `git add .`).
- **Cada commit se hace sólo con OK explícito del usuario** (regla de la casa, `CLAUDE.md`). Los pasos de commit de este plan están escritos, pero no se ejecutan sin ese OK.
- **El `.exe` NO se reconstruye** salvo con OK explícito (Task 5, que está detrás de ese gate).
- **Cada garantía se prueba con la mutación que la rompe, y el rojo se deja escrito** (regla de la casa): las 3 contraposiciones de `## Contraposiciones` son parte de la aceptación, no un extra.
- **Los archivos de `src/` son CRLF**: `edit`/`write` no matchean. El parche se aplica con un script Python que preserva el EOL:

```python
raw = PATH.read_bytes()
eol = "\r\n" if b"\r\n" in raw else "\n"
text = raw.decode("utf-8").replace("\r\n", "\n")
assert text.count(OLD) == 1, f"{PATH.name}: el ancla aparece {text.count(OLD)} veces"
PATH.write_bytes(text.replace(OLD, NEW).replace("\n", eol).encode("utf-8"))
```

- **Línea base de la suite en `afcf556`, medida el 2026-12-09**: `2 failed, 3311 passed, 6 skipped, 1 xfailed in 121.39s` (3320 tests colectados). Los 2 fallos son `tests/test_status_block_is_fresh.py::test_the_committed_block_says_what_the_generator_would_say` (el bloque dice 30547 LOC, el generador calcula 31510) y `::test_the_committed_test_count_is_the_number_of_tests` (el bloque dice 3216 tests, la suite colecta 3320). **No se regenera el bloque STATUS en esta rama.**

---

## Decisiones

- **D1**: el "join a mitad de canción" se elimina, no se emula. `Channel.play` no tiene `start` y pygame no ofrece seek sobre un `Sound` ya cargado; no hay API que lo reemplace.
- **D2**: la copia filtrada entra en sincronía en el próximo `play_gameplay_music()`, donde los dos canales arrancan juntos desde 0 (`src/audio/music.py:265-272`). Es el camino que ya existe y que la suite cubre.
  **Cuándo ocurre eso, exactamente:** `GameplayScene.on_enter` y `BossFightScene.on_enter` sólo llaman a esa función `if music.get_current_track() != "gameplay"` (`src/ui/scenes.py:1324`, `:1835`), y `get_current_track()` devuelve `_current_track` (`src/audio/music.py:816-817`), que queda en `"gameplay"` mientras la canción siga sonando. Reentrar a gameplay o al jefe **no** la vuelve a llamar. Con la opción B, entonces, la copia se une en la **próxima sesión** (o después de un `stop_music()` —que deja `_current_track = None`, `src/audio/music.py:812`— o de volver al título, que lo deja en `"title"`), nunca durante la sesión en curso.
- **D3**: `update()` **no** carga la copia de 60,9 MB en el hilo principal. Cargarla ahí sería un hitch nuevo de varios cientos de ms en mitad del gameplay, y el fix no puede cambiar un congelamiento por un tirón.
- **D4**: el canal falso de la suite usa la firma real y **no** acepta `**kwargs`. Un fake que acepta lo que el pygame rechaza es lo que dejó pasar el bug.
- **D5**: se agrega un test que usa el `Channel` **real** y verifica que `start=` levanta `TypeError`. Es el pin: si una versión futura de pygame lo agrega, ese test se pone rojo y la decisión se revisa a propósito.
- **D6**: **decisión abierta del usuario, con recomendación.** Qué hacer con la primera sesión de una instalación fresca, donde la copia todavía no existe:
  - **B (recomendada, la que implementa la Task 2)**: sin reinicio. La copia se une en el próximo arranque del BGM, que es la **próxima sesión** (ver D2); durante toda esa primera sesión la pausa queda sin lowpass, que es la degradación que el propio módulo ya documenta (`enter_pause_lowpass` es un no-op si el canal filtrado no está sonando, `src/audio/music.py:656-663`). Cero cambio audible.
  - **A (alternativa)**: reinicio sincronizado. Cuando la copia llega, se reinician los dos canales desde 0 con `_start_both_channels()` (`src/audio/music.py:614-634`), que ya existe. La pausa con lowpass funciona desde esa misma sesión, pero **se oye un salto de la canción** a los ~6 s del primer "new game".
  - Si el usuario elige A, la Task 2 cambia el cuerpo de `update()` por la llamada a `_start_both_channels()` y sus dos tests por los equivalentes (ver `## Si elegís A`).
- **D7**: la Task 3 (pre-calentar la copia en el título) es **opcional** y está separada a propósito: si la copia está lista antes del "new game" —lo normal, porque título → cinemática → menú ya consume varios segundos— los dos canales arrancan juntos y la primera sesión conserva el lowpass de la pausa, sin ningún salto audible. A costa de mover el trabajo de ~6 s (un core + ~500 MB de RAM) del arranque del gameplay a la pantalla de título. Si el usuario llega al "new game" antes de que el filtro termine, aplica D6-B como siempre.
- **D8**: **fuera de alcance, documentado**: `src/audio/music.py:229-232` arranca la copia filtrada desde 0 mientras el original ya va por la mitad (quedaría desincronizada). Hoy es inalcanzable —el juego siempre llama con `force=True` (`src/ui/scenes.py:1325`, `:1836`)— y no se toca en este fix.
- **D9**: **fuera de alcance, documentado**: después del fix, `_bgm_position_seconds()` queda sin lectores (`src/audio/music.py:490-512`; su único llamador era `update()`). No se borra: el fixture de la suite pinea `_bgm_started_at` y `_filtered_ready_path` (`tests/test_lowpass_generation_is_backgrounded.py:91-94`) y borrarlos agranda el diff sin arreglar nada. Follow-up aparte.

---

## Mapa de archivos

| Archivo | Task | Qué cambia |
|---|---|---|
| `tests/test_lowpass_generation_is_backgrounded.py` | 1, 2 | El fake pasa a la firma real; se borran las 2 garantías imposibles; se actualiza la lectura de `calls`; + 4 tests nuevos |
| `src/audio/music.py` | 2 | `update()` (líneas 515-559) deja de hacer el join y deja de lanzar |
| `src/audio/music.py` | 3 | + `prewarm_filtered_bgm()`; `play_title_music()` (líneas 197-204) lo llama |
| `tests/test_lowpass_prewarm.py` | 3 | **nuevo** — arrancar el BGM del título arranca el worker de la copia |
| `docs/superpowers/CONTEXT.md` | 4 | + la fila de este plan en la tabla del silo |

**No se toca**: ningún PNG de `Assets/`, `build.spec`, `main.py`, `src/core/settings.py`, `src/ui/scenes.py`, los goldens de `tools/golden/`, el hilo generador (`_ensure_filtered_bgm`, `_start_filtered_generation`), ni la lógica de `enter_pause_lowpass` / `exit_pause_lowpass`.

---

## Contraposiciones

Las tres se ejecutan de verdad y el rojo se deja escrito (en el cuerpo del commit o en el handoff). Un test verde no prueba nada hasta que se lo puso rojo con la mutación que rompe la garantía.

| # | Garantía | Mutación que la rompe | Test que debe ponerse rojo |
|---|---|---|---|
| C1 | `music.update()` nunca lanza | restaurar `_filtered_channel.play(_filtered_sound, loops=-1, start=_bgm_position_seconds())` en `src/audio/music.py` | `test_update_never_raises_when_the_copy_arrives_late` |
| C2 | La suite no puede validar un join que pygame no tiene | devolver al fake el parámetro `start` (o un `**kwargs`) | `test_the_fake_channel_cannot_accept_what_pygame_rejects` |
| C3 | La copia queda lista antes del gameplay (Task 3) | borrar la llamada a `prewarm_filtered_bgm()` de `play_title_music()` | `test_the_title_music_starts_the_filter_generation` |

---

## Aceptación

1. `pytest tests/test_lowpass_generation_is_backgrounded.py` → verde.
2. Suite completa `pytest tests --tb=line -p no:cacheprovider` → **sin fallos nuevos** respecto de la línea base medida (`2 failed, 3311 passed, 6 skipped, 1 xfailed`, 2:01). Los 2 fallos tienen que seguir siendo los dos de `test_status_block_is_fresh.py` y ningún otro.
3. Reproducción con la caché fría: **0** líneas `SCENE ERROR` en el delta de `logs/crash.log`, exit 0, **y `logs/patterns.log` con entradas nuevas** (el juego siguió corriendo). El `0 SCENE ERROR` solo no alcanza: ver Task 4 Step 1.
4. `python main.py --check` → `VOID HUNTER check OK — 15 scenes, 18 waves, 4 bosses`.
5. Las 3 contraposiciones ejecutadas, con su salida roja escrita.
6. El worktree queda sin artefactos: el `..._lpNNN.wav` que genera la reproducción se borra con `rm --`.

---

# Task 1: el canal falso deja de mentir

**Files:**
- Modify: `tests/test_lowpass_generation_is_backgrounded.py` (el fake en las líneas 52-73; los tests de las líneas 217-269 y 325-353)
- Test: el mismo archivo

**Interfaces:**
- Consumes: nada.
- Produces:
  - `_FakeChannel.play(self, sound, loops=0, maxtime=0, fade_ms=0) -> None` — la firma real, **sin** `**kwargs`. Registra `("play", sound, loops, maxtime, fade_ms)`.
  - `tests/test_lowpass_generation_is_backgrounded.py` deja de afirmar el join a mitad de canción.

- [x] **Step 1: Arreglar la firma del fake**

En `tests/test_lowpass_generation_is_backgrounded.py`, reemplazar la clase `_FakeChannel` (líneas 52-73) por:

```python
class _FakeChannel:
    """A Channel that records its calls.

    The signature is the REAL one: `pygame.mixer.Channel.play(Sound, loops=0,
    maxtime=0, fade_ms=0)`. There is no `start`.

    An earlier version of this fake accepted `start`, which is how a
    `TypeError` that froze the game on every frame stayed green in this
    suite: the test asserted a guarantee the real pygame cannot provide.
    No `**kwargs` on purpose -- an argument pygame rejects must make the
    test fail, not be swallowed.
    """

    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.busy = False
        self.volume = 1.0

    def play(self, sound, loops=0, maxtime=0, fade_ms=0) -> None:
        self.calls.append(("play", sound, loops, maxtime, fade_ms))
        self.busy = True

    def stop(self) -> None:
        self.calls.append(("stop",))
        self.busy = False

    def set_volume(self, volume) -> None:
        self.calls.append(("set_volume", volume))
        self.volume = volume

    def get_busy(self) -> bool:
        return self.busy
```

- [x] **Step 2: Correr el archivo y mirar qué se pone rojo**

Run: `pytest tests/test_lowpass_generation_is_backgrounded.py -v`

Expected: **2 fallos**, los dos con `TypeError: 'start' is an invalid keyword argument for this function`:
`test_the_copy_joins_the_bgm_at_the_position_the_song_is_at` y `test_the_copy_joins_only_once`.

Ese rojo es la evidencia de que la garantía nunca existió. **Guardar la salida**: va al cuerpo del commit.

- [x] **Step 3: Borrar las dos garantías imposibles**

Borrar del archivo, completos:
- `test_the_copy_joins_the_bgm_at_the_position_the_song_is_at` (líneas 217-245)
- `test_the_copy_joins_only_once` (líneas 248-269)

No se reemplazan acá: la Task 2 escribe los tests que sí se pueden sostener.

También hay que corregir el docstring del módulo (líneas 1-24): hoy promete en
el punto 2 que "the copy joins the BGM IN SYNC (at the position the song is at,
not at zero)". Esa promesa es la que no se puede sostener. Reemplazar ese punto
por:

```
  2. the copy joins the BGM at the NEXT `play_gameplay_music()` start, where
     both channels start together from 0 -- `Channel.play` has no `start`, so
     a mid-song join is impossible in pygame;
```

- [x] **Step 4: Actualizar el test que leía `start` desde `calls`**

`test_with_the_copy_cached_both_channels_start_together` (líneas 325-353) leía `bgm_plays[0][3] == 0.0`, que con el fake viejo era el `start` y ahora es `maxtime`. Reemplazar ese bloque de aserciones por:

```python
    bgm_plays = [c for c in bgm.calls if c[0] == "play"]
    filt_plays = [c for c in filtered.calls if c[0] == "play"]
    assert len(bgm_plays) == 1, f"el BGM no arranco una sola vez: {bgm.calls}"
    assert len(filt_plays) == 1, f"la copia no arranco una sola vez: {filtered.calls}"
    # los dos arrancan juntos y el filtrado va en silencio hasta la pausa
    assert filtered.volume == 0.0
    assert bgm.volume == music._music_volume
    # y no hizo falta ningun worker
    assert music._filtered_thread is None or not music._filtered_thread.is_alive()
```

- [x] **Step 5: Agregar el pin del API real y el guard del fake**

Agregar al final del archivo (y `import inspect` junto a los imports de la línea 27):

```python
# ---------------------------------------------------------------------------
# 4. El pin: el fake no puede aceptar lo que pygame rechaza.
# ---------------------------------------------------------------------------
def test_the_real_channel_rejects_start() -> None:
    """`pygame.mixer.Channel.play` no tiene `start` (pygame 2.6.1).

    Este es el pin. Si una version futura de pygame lo agrega, este test se
    pone rojo y la decision de no hacer join se revisa a proposito, en vez
    de seguir verde por inercia.
    """
    import pygame

    if not pygame.mixer.get_init():
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
    pygame.mixer.set_num_channels(8)
    sound = pygame.mixer.Sound(b"\x00\x00\x00\x00" * 4410)
    channel = pygame.mixer.Channel(0)
    with pytest.raises(TypeError):
        channel.play(sound, loops=-1, start=1.0)


def test_the_fake_channel_cannot_accept_what_pygame_rejects() -> None:
    """El fake espeja la firma real: ni `start` ni `**kwargs`."""
    params = inspect.signature(_FakeChannel.play).parameters
    assert "start" not in params, "el fake volvio a aceptar un argumento que pygame no tiene"
    assert not any(
        p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values()
    ), "el fake traga argumentos desconocidos: un bug de firma volveria a pasar"
```

- [x] **Step 6: Correr el archivo y verificar que queda verde**

Run: `pytest tests/test_lowpass_generation_is_backgrounded.py -v`

Expected: PASS en todos. En particular `test_the_real_channel_rejects_start` y `test_the_fake_channel_cannot_accept_what_pygame_rejects` en verde.

- [x] **Step 7: Contraposición C2**

Mutar el fake devolviéndole el parámetro `start`:

```python
    def play(self, sound, loops=0, start=0) -> None:
```

Run: `pytest tests/test_lowpass_generation_is_backgrounded.py::test_the_fake_channel_cannot_accept_what_pygame_rejects -v`

Expected: **FAIL** con `AssertionError: el fake volvio a aceptar un argumento que pygame no tiene`.

Deshacer la mutación y volver a correr el archivo completo: verde. **Guardar la salida roja.**

- [x] **Step 8: Commit (con OK del usuario)**

```bash
git add tests/test_lowpass_generation_is_backgrounded.py
git commit -m "test: BLOQUE 81 - el canal falso espeja la firma real de pygame"
```

Cuerpo: el `TypeError` del Step 2 y el `AssertionError` del Step 7, textuales.

---

# Task 2: `update()` deja de hacer el join y nunca lanza

**Files:**
- Modify: `src/audio/music.py` — `update()` (líneas 515-559)
- Test: `tests/test_lowpass_generation_is_backgrounded.py`

**Interfaces:**
- Consumes: el `_FakeChannel` de la firma real (Task 1).
- Produces: `src.audio.music.update() -> None` — un hook que **no** lanza, **no** reproduce nada y **no** carga la copia en el hilo principal. `_filtered_in_sync` queda como está.

- [x] **Step 1: Escribir los tests que fallan**

Agregar al final de `tests/test_lowpass_generation_is_backgrounded.py`:

```python
# ---------------------------------------------------------------------------
# 5. El hook por frame no puede matar el frame.
# ---------------------------------------------------------------------------
def test_update_never_raises_when_the_copy_arrives_late(monkeypatch) -> None:
    """La copia llega a mitad de cancion: el hook no lanza y no reproduce.

    `music.update()` es la PRIMERA instruccion de cada frame de gameplay
    (`src/ui/scenes.py:1340`). Una excepcion suya aborta el frame entero
    (update + draw + present) y se repite en el frame siguiente: el juego
    queda congelado con el proceso vivo. Eso es lo que paso el 9/12.
    """
    bgm, filtered = _fake_channels()
    sound = _FakeSound("track.wav", length=300.0)
    monkeypatch.setattr(music, "_load_sound", lambda p: sound)
    music._original_sound = sound
    music._filtered_sound = None
    music._filtered_in_sync = False
    music._filtered_ready_path = "filtered.wav"
    music._bgm_started_at = time.monotonic() - 42.0
    bgm.busy = True

    music.update()  # no debe lanzar

    assert [c for c in filtered.calls if c[0] == "play"] == [], (
        f"la copia se unio a mitad de cancion: {filtered.calls}"
    )
    assert music._filtered_in_sync is False


def test_update_does_not_load_the_copy_on_the_main_thread(monkeypatch) -> None:
    """El hook no carga 60,9 MB en el hilo principal.

    Cargarla ahi seria cambiar un congelamiento por un tiron de varios
    cientos de ms en mitad del gameplay.
    """
    bgm, _filtered = _fake_channels()
    bgm.busy = True
    music._original_sound = _FakeSound("track.wav", length=300.0)
    music._filtered_sound = None
    music._filtered_in_sync = False
    music._filtered_ready_path = "filtered.wav"

    def _boom(_path):
        raise AssertionError("update() cargo la copia en el hilo principal")

    monkeypatch.setattr(music, "_load_sound", _boom)

    music.update()
```

- [x] **Step 2: Correr los tests y verificar que fallan**

Run: `pytest tests/test_lowpass_generation_is_backgrounded.py -k update -v`

Expected: **FAIL** en los dos, por motivos distintos:

- `test_update_never_raises_when_the_copy_arrives_late` → `TypeError: 'start' is an invalid keyword argument for this function` (el `play` de `src/audio/music.py:549`).
- `test_update_does_not_load_the_copy_on_the_main_thread` → `AssertionError: update() cargo la copia en el hilo principal` (el `_load_sound` de `src/audio/music.py:535`).

**Guardar las dos salidas.**

- [x] **Step 3: Implementar el fix**

En `src/audio/music.py`, reemplazar `update()` completo (líneas 515-559) por:

```python
def update() -> None:
    """Called once per frame by the gameplay / boss scenes.

    It does NOT join the filtered copy to the BGM. `pygame.mixer.Channel.play`
    has no `start` argument -- its signature is
    `play(Sound, loops=0, maxtime=0, fade_ms=0)` -- and pygame offers no seek
    on an already-loaded `Sound`, so a copy that arrives mid-song cannot be
    started at the position the song is at.

    The previous version called `play(..., start=...)`. That raises
    `TypeError`, and because the gameplay scene calls this hook BEFORE
    anything else (`src/ui/scenes.py:1340`), the exception aborted the whole
    frame -- update, draw and present -- on EVERY frame: the window froze
    with the process alive. Reproduced on 2026-12-09 with a cold lowpass
    cache: first `TypeError` 6,2 s into gameplay, then one per frame until
    the process was killed.

    The copy joins at the next `play_gameplay_music()` start, where both
    channels start together from 0. Until then the pause happens WITHOUT the
    lowpass: `enter_pause_lowpass` is a no-op while the filtered channel is
    not playing, which is the documented graceful degradation.

    This hook never loads the copy either: reading 60,9 MB on the main
    thread would trade the freeze for a multi-hundred-millisecond hitch.
    """
    return
```

- [x] **Step 4: Correr los tests y verificar que pasan**

Run: `pytest tests/test_lowpass_generation_is_backgrounded.py -v`

Expected: PASS en todos.

- [x] **Step 5: Contraposición C1**

Mutar `src/audio/music.py` restaurando el join dentro de `update()`:

```python
def update() -> None:
    global _filtered_sound, _filtered_in_sync
    if _filtered_in_sync:
        return
    path = _filtered_ready_path or _filtered_cache_lookup()
    if path is None:
        return
    if _filtered_sound is None:
        _filtered_sound = _load_sound(Path(path))
    if _filtered_channel is None or _bgm_channel is None:
        return
    if _original_sound is None or not _bgm_channel.get_busy():
        return
    _filtered_channel.set_volume(0.0)
    _filtered_channel.play(_filtered_sound, loops=-1, start=_bgm_position_seconds())
    _filtered_in_sync = True
```

Run: `pytest tests/test_lowpass_generation_is_backgrounded.py -k update -v`

Expected: **FAIL** en `test_update_never_raises_when_the_copy_arrives_late` con `TypeError: 'start' is an invalid keyword argument for this function`.

Deshacer la mutación y volver a correr el archivo: verde. **Guardar la salida roja.**

- [x] **Step 6: Commit (con OK del usuario)**

```bash
git add src/audio/music.py tests/test_lowpass_generation_is_backgrounded.py
git commit -m "fix: BLOQUE 81 - el hook del lowpass ya no congela el juego"
```

Cuerpo: el `TypeError` del Step 2, el `TypeError` del Step 5, y la línea de reproducción (0 `SCENE ERROR` con la caché fría, ver Task 4).

---

## Si elegís A (reinicio sincronizado)

Sólo cambia el Step 3 de la Task 2. El cuerpo de `update()` pasa a ser:

```python
def update() -> None:
    """Called once per frame by the gameplay / boss scenes.

    When the filtered copy arrives mid-song, BOTH channels restart together
    from 0 so the pause swap stays aligned. `Channel.play` has no `start`,
    so a mid-song join is impossible; restarting both is the only way to
    keep them in sync. The cost is one audible jump of the song, once, on a
    cold-cache first run.
    """
    global _filtered_sound, _filtered_in_sync, _bgm_started_at
    if _filtered_in_sync:
        return
    path = _filtered_ready_path or _filtered_cache_lookup()
    if path is None:
        return
    if _filtered_sound is None:
        loaded = _load_sound(Path(path))
        if loaded is None:
            return
        _filtered_sound = loaded
    if _original_sound is None:
        return
    if _start_both_channels():
        _bgm_started_at = time.monotonic()
        _filtered_in_sync = True
```

Y los dos tests del Step 1 se reemplazan por uno que afirme que `update()` reinicia **los dos** canales y deja `_filtered_in_sync is True`. La contraposición C1 sigue siendo la misma mutación.

---

# Task 3 (opcional): pre-calentar la copia desde el BGM del título

**Files:**
- Modify: `src/audio/music.py` — + `prewarm_filtered_bgm()` (después de `_start_filtered_generation`, línea 487) y una llamada desde `play_title_music()` (líneas 197-204)
- Test: `tests/test_lowpass_prewarm.py` (crear)

**Interfaces:**
- Consumes: `src.audio.music._start_filtered_generation()` (líneas 467-487).
- Produces: `src.audio.music.prewarm_filtered_bgm() -> None` — arranca el worker si no hay uno vivo; idempotente.

**Por qué es opcional:** sin esto, la primera sesión de una instalación fresca se queda sin lowpass en la pausa (D6-B). Con esto, la copia suele estar lista antes del "new game" y los dos canales arrancan juntos desde 0, sin salto. El costo es mover ~6 s de un core y ~500 MB de RAM del arranque del gameplay a la pantalla de título. El pico total de memoria no cambia: es el mismo trabajo, más temprano.

**Por qué en `play_title_music()` y no en `TitleScene.on_enter`:** el título ya llama a esa función (`src/ui/scenes.py:481`), así que el cambio no toca `src/ui/scenes.py`; y el test puede ejercitarlo sin construir un `TitleScene`, cuyo `on_enter` escribe `logs/_audio_status.log` (L7: los tests nunca escriben en el repo) y carga el WAV de título de 67,6 MB.

**Límite de la verificación:** el pre-calentamiento no se ejercita en la reproducción de la Task 4, porque `--act 1` salta el título. Su efecto se prueba con los dos tests de esta task, no end-to-end.

- [x] **Step 1: Escribir el test que falla**

Crear `tests/test_lowpass_prewarm.py`:

```python
"""BLOQUE 81: la copia filtrada se genera mientras el usuario esta en el titulo.

Sin esto, la primera sesion de una instalacion fresca arranca el gameplay con
la copia todavia generandose (~6 s sobre un WAV de 91 MB) y la pausa de esa
sesion se queda sin lowpass. Arrancando el worker con el BGM del titulo, la
copia suele estar lista antes del "new game" y los dos canales arrancan juntos
desde 0.
"""
from __future__ import annotations

import os
import threading
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pytest  # noqa: E402

from src.audio import music  # noqa: E402


class _FakeSound:
    def __init__(self, path: str = "fake.wav") -> None:
        self.path = path


class _FakeChannel:
    """La firma real de `pygame.mixer.Channel.play`: sin `start`, sin `**kwargs`."""

    def __init__(self) -> None:
        self.calls: list[tuple] = []
        self.busy = False
        self.volume = 1.0

    def play(self, sound, loops=0, maxtime=0, fade_ms=0) -> None:
        self.calls.append(("play", sound, loops, maxtime, fade_ms))
        self.busy = True

    def stop(self) -> None:
        self.calls.append(("stop",))
        self.busy = False

    def set_volume(self, volume) -> None:
        self.calls.append(("set_volume", volume))
        self.volume = volume

    def get_busy(self) -> bool:
        return self.busy


@pytest.fixture(autouse=True)
def _restore_music_state():
    """El modulo de musica guarda su estado en globales de modulo.

    Este test pisa `_bgm_channel`, `_current_track` y `_filtered_thread`: si no
    se restauran, el resto de la suite encuentra un canal o un worker que no
    espera (este repo ya tiene fallos por contaminacion de estado entre
    tests). Es el mismo fixture que usa
    `tests/test_lowpass_generation_is_backgrounded.py`.
    """
    saved = {
        "_bgm_channel": music._bgm_channel,
        "_filtered_channel": music._filtered_channel,
        "_original_sound": music._original_sound,
        "_filtered_sound": music._filtered_sound,
        "_current_track": music._current_track,
        "_is_paused": music._is_paused,
        "_filtered_thread": music._filtered_thread,
        "_filtered_ready_path": music._filtered_ready_path,
        "_filtered_in_sync": music._filtered_in_sync,
        "_bgm_started_at": music._bgm_started_at,
    }
    cache_before = dict(music._pause_filter_cache)
    yield
    thread = music._filtered_thread
    if thread is not None and thread.is_alive():
        thread.join(timeout=10.0)
    for name, value in saved.items():
        setattr(music, name, value)
    music._pause_filter_cache.clear()
    music._pause_filter_cache.update(cache_before)


def test_the_title_music_starts_the_filter_generation(monkeypatch) -> None:
    """Arrancar el BGM del titulo arranca el worker de la copia."""
    started = threading.Event()

    def _generation() -> str:
        started.set()
        return "filtered.wav"

    channel = _FakeChannel()
    monkeypatch.setattr(music, "_ensure_mixer", lambda: True)
    monkeypatch.setattr(music, "_find_track", lambda name: Path("track.wav"))
    monkeypatch.setattr(music, "_load_sound", lambda p: _FakeSound(str(p)))
    monkeypatch.setattr(music, "_ensure_filtered_bgm", _generation)
    monkeypatch.setattr(music.pygame.mixer, "Channel", lambda index: channel)
    music._bgm_channel = None
    music._filtered_thread = None
    music._current_track = None

    assert music.play_title_music() is True
    assert started.wait(timeout=5.0), "el BGM del titulo no arranco la generacion"


def test_prewarm_is_idempotent(monkeypatch) -> None:
    """Con un worker vivo, una segunda llamada no arranca otro."""
    started = threading.Event()
    release = threading.Event()

    def _generation() -> str:
        started.set()
        release.wait(timeout=5.0)
        return "filtered.wav"

    monkeypatch.setattr(music, "_ensure_filtered_bgm", _generation)
    music._filtered_thread = None

    music.prewarm_filtered_bgm()
    first = music._filtered_thread
    assert first is not None
    assert started.wait(timeout=5.0), "el worker no arranco"

    music.prewarm_filtered_bgm()  # el worker sigue vivo: no debe arrancar otro
    assert music._filtered_thread is first, "se lanzo un segundo worker"

    release.set()
    first.join(timeout=5.0)
```

- [x] **Step 2: Correr el test y verificar que falla**

Run: `pytest tests/test_lowpass_prewarm.py -v`

Expected: **FAIL** en los dos. `test_prewarm_is_idempotent` con `AttributeError: module 'src.audio.music' has no attribute 'prewarm_filtered_bgm'`; `test_the_title_music_starts_the_filter_generation` con `AssertionError: el BGM del titulo no arranco la generacion` (la función todavía no lo llama).

- [x] **Step 3: Implementar el envoltorio**

En `src/audio/music.py`, después de `_start_filtered_generation()` (línea 487):

```python
def prewarm_filtered_bgm() -> None:
    """Start generating the filtered copy NOW, off the main thread.

    Called when the title BGM starts, so the copy is usually ready by the
    time the user starts a game: then `play_gameplay_music()` finds it in
    the cache and starts both channels together from 0, in sync.

    Idempotent: `_start_filtered_generation` returns early while a worker is
    alive, so two workers never write the same file.
    """
    _start_filtered_generation()
```

- [x] **Step 4: Llamarlo desde el BGM del título**

En `src/audio/music.py`, `play_title_music()` (líneas 200-204). El ancla exacta es:

```python
    ok = _play_on_channel(sound, _bgm_channel, loops=loops, volume=_music_volume)
    if ok:
        _current_track = "title"
        _is_paused = False
    return ok
```

Y se reemplaza por:

```python
    ok = _play_on_channel(sound, _bgm_channel, loops=loops, volume=_music_volume)
    if ok:
        _current_track = "title"
        _is_paused = False
    # BLOQUE 81: el titulo es el momento de generar la copia filtrada del BGM
    # de gameplay. El usuario tarda mas en llegar al "new game" que lo que
    # tarda el filtro (~6 s), y asi los dos canales arrancan juntos desde 0
    # en vez de quedarse sin lowpass en la pausa de la primera sesion.
    prewarm_filtered_bgm()
    return ok
```

- [x] **Step 5: Correr los tests y verificar que pasan**

Run: `pytest tests/test_lowpass_prewarm.py -v`

Expected: PASS en los dos.

- [x] **Step 6: Contraposición C3**

Borrar la llamada `prewarm_filtered_bgm()` de `play_title_music()`.

Run: `pytest tests/test_lowpass_prewarm.py::test_the_title_music_starts_the_filter_generation -v`

Expected: **FAIL** con `AssertionError: el BGM del titulo no arranco la generacion`.

Restaurar la llamada y volver a correr el archivo: verde. **Guardar la salida roja.**

- [x] **Step 7: Commit (con OK del usuario)**

```bash
git add src/audio/music.py tests/test_lowpass_prewarm.py
git commit -m "feat: BLOQUE 81 - la copia del lowpass se genera desde el titulo"
```

# Task 4: verificación end-to-end y registro del plan

**Files:**
- Modify: `docs/superpowers/CONTEXT.md` — + la fila de este plan en la tabla `## Contenido del silo`

**Interfaces:**
- Consumes: las Tasks 1-3.
- Produces: nada que otra task consuma.

- [x] **Step 1: Reproducción con la caché fría — debe salir limpia**

Elegir un cutoff que **no** esté en `_vh_cache` (verificar con `Get-ChildItem _vh_cache`), y correr:

```powershell
$ErrorActionPreference='Continue'
$env:PYTHONUTF8='1'; $env:PYTHONDONTWRITEBYTECODE='1'
$b='F:\AI\MM\void-hunter\.worktrees\bloquec-67-goliath-port'
$py='F:\AI\MM\void-hunter\.venv\Scripts\python.exe'
Set-Location -LiteralPath $b
$cl = Join-Path $b 'logs\crash.log'
$before = if (Test-Path -LiteralPath $cl) { (Get-Item -LiteralPath $cl).Length } else { 0 }
$pl = Join-Path $b 'logs\patterns.log'
$pl_before = if (Test-Path -LiteralPath $pl) { (Get-Item -LiteralPath $pl).Length } else { 0 }
$env:VOID_HUNTER_LP_HZ='900'
$env:SDL_VIDEODRIVER='dummy'
$env:SDL_AUDIODRIVER='dummy'
& $py main.py --act 1 --duration 20 --scale 1
Write-Output ("exit={0}" -f $LASTEXITCODE)
$after = (Get-Item -LiteralPath $cl).Length
$fs=[IO.File]::Open($cl,'Open','Read','ReadWrite'); $null=$fs.Seek($before,'Begin')
$sr=New-Object IO.StreamReader($fs); $new=$sr.ReadToEnd(); $sr.Close(); $fs.Close()
Write-Output ("SCENE ERROR: {0}" -f ([regex]::Matches($new,'SCENE ERROR')).Count)
Write-Output ("TypeError: {0}" -f ([regex]::Matches($new,'TypeError')).Count)
$pl_after = if (Test-Path -LiteralPath $pl) { (Get-Item -LiteralPath $pl).Length } else { 0 }
Write-Output ("patterns.log: {0} bytes nuevos" -f ($pl_after - $pl_before))
```

Expected: `exit=0`, `SCENE ERROR: 0`, `TypeError: 0`, **y `patterns.log` con bytes nuevos**.

La segunda condición no es decorativa: con el driver de audio `dummy` el canal del BGM casi nunca está ocupado, así que el defecto sólo se dispara en algunos frames. Un `SCENE ERROR: 0` sin la prueba positiva no distingue "arreglado" de "el juego se colgó antes de llegar al error". `patterns.log` sólo crece si las oleadas se siguen generando, es decir si el loop sigue vivo.

Antes del fix esta misma corrida daba `exit=0` con `SCENE ERROR: 32` y `TypeError: 64`. **Guardar la salida.**

- [x] **Step 2: Borrar el artefacto de la reproducción**

El paso anterior deja un `..._lp900.wav` de ~61 MB en `_vh_cache` (gitignored). Borrarlo:

```powershell
rm -- "F:\AI\MM\void-hunter\.worktrees\bloquec-67-goliath-port\_vh_cache\keep kept - Lerius - soundtrack gameplay_lp900.wav"
```

Expected: `mavis-trash: moved to trash`.

**`rm --` tiene que ser el único comando de la invocación.** Combinado con otros comandos en el mismo `bash`, el runtime lo rechaza con «Windows recoverable-delete plan requires the targets-only trash marker» — es un error de la herramienta, no del archivo. Si falla, **no** se bypassa con `Remove-Item` ni con un script: se reporta y se deja el archivo.

- [x] **Step 3: Suite completa**

Run: `pytest tests --tb=line -p no:cacheprovider`

Expected: los mismos 2 fallos preexistentes del bloque STATUS, 6 skipped, 1 xfailed, y **ningún fallo nuevo**. Los tests nuevos de las Tasks 1-3 en verde.

- [x] **Step 4: `--check`**

Run: `python main.py --check`

Expected: `VOID HUNTER check OK — 15 scenes, 18 waves, 4 bosses`.

- [x] **Step 5: Registrar el plan en el silo**

En `docs/superpowers/CONTEXT.md`, agregar a la tabla `## Contenido del silo`:

```
| `plans/2026-12-09-fix-congelamiento-join-lowpass.md` | Plan | Fix del congelamiento en el primer "new game": `music.update()` llamaba `Channel.play(start=...)`, un argumento que pygame 2.6.1 no tiene, y el `TypeError` abortaba cada frame (update + draw + present) con el proceso vivo. El canal falso de la suite aceptaba `start`, así que la garantía estaba verde sin existir. 4 tasks + 3 contraposiciones |
```

- [x] **Step 6: Commit (con OK del usuario)**

```bash
git add docs/superpowers/CONTEXT.md
git commit -m "docs: BLOQUE 81 - plan del fix del congelamiento del lowpass"
```

---

# Task 5: reconstruir el `.exe` (GATE: requiere OK explícito)

**No se ejecuta sin que el usuario lo pida.** `CLAUDE.md` prohíbe reconstruir el `.exe` sin permiso.

**Files:**
- Modify: `F:\AI\MM\void-hunter\release\void-hunter-bloque81.exe` (fuera del repo; es el artefacto que el usuario corre)

**Interfaces:**
- Consumes: el árbol con las Tasks 1-4 aplicadas.
- Produces: el binario con el fix.

- [x] **Step 1: Build en `release/`, sin tocar `dist/`**

```powershell
$ErrorActionPreference='Continue'
$env:PYTHONUTF8='1'; $env:PYTHONDONTWRITEBYTECODE='1'
$b='F:\AI\MM\void-hunter\.worktrees\bloquec-67-goliath-port'
$py='F:\AI\MM\void-hunter\.venv\Scripts\python.exe'
Set-Location -LiteralPath $b
& $py -m PyInstaller build.spec --clean --noconfirm --distpath 'F:\AI\MM\void-hunter\release'
& $py -c "import os; os.rename(r'F:\AI\MM\void-hunter\release\void-hunter.exe', r'F:\AI\MM\void-hunter\release\void-hunter-bloque81.exe')"
```

Expected: exit 0. `dist/` queda intacto (el presupuesto de `tests/test_repo_budget.py` no cuenta `release/`).

- [x] **Step 2: Verificar el bundle**

```powershell
& $py "$b\tools\playtest_out\b85_verify_bloque81_bundle.py"
& $py -c "import subprocess; r=subprocess.run([r'F:\AI\MM\void-hunter\release\void-hunter-bloque81.exe','--check'], capture_output=True, text=True); print(r.returncode); print(r.stdout)"
```

Expected: los 9 sets con `manifest.toml` + `anchors.toml`, el `anchors.toml` de GOLIATH byte a byte idéntico al disco, y `--check` → `VOID HUNTER check OK — 15 scenes, 18 waves, 4 bosses` (exit 0).

- [x] **Step 3: Probar el camino frío en el binario (requiere decisión del usuario)**

Para verificar el fix en el `.exe` hay que dejar la caché fría, y eso significa **borrar** `F:\AI\MM\void-hunter\release\_vh_cache\..._lp600.wav` (60,9 MB, regenerable). Es un archivo del usuario: se pide el OK antes de borrarlo. Con la caché tibia, el binario no reproduce el defecto y la prueba no dice nada.

---

## Riesgos

| # | Riesgo | Mitigación |
|---|---|---|
| R1 | La primera sesión de una instalación fresca se queda sin lowpass en la pausa | Es la degradación ya documentada (`enter_pause_lowpass` es un no-op si el canal filtrado no suena). La Task 3 la evita en la mayoría de los casos |
| R2 | La Task 3 mueve ~6 s de CPU y ~500 MB de RAM a la pantalla de título | El pico total no cambia; es el mismo trabajo, antes. Si el usuario corre el juego junto a otra app pesada, el título va más lento, no el gameplay |
| R3 | Alguien reintroduce un join a mitad de canción | El pin del API real (Task 1, Step 5) y el guard del fake lo dejan rojo en la suite |
| R4 | El bloque inalcanzable de `src/audio/music.py:229-232` arranca la copia desde 0 con el original a mitad de canción | Hoy es inalcanzable (el juego siempre usa `force=True`). Documentado en D8; si alguna vez se llama con `force=False`, hay que arreglarlo aparte |
| R5 | `_bgm_position_seconds()` queda sin lectores | Documentado en D9. No se borra en este fix: el fixture de la suite pinea `_bgm_started_at` y `_filtered_ready_path` |
| R6 | El plan se ejecuta sobre una base que no es `afcf556` | Verificar `git log --oneline -1` antes de empezar: tiene que decir `afcf556` |
