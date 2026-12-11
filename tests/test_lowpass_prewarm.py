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
