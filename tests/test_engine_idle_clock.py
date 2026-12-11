"""The engine servers count their idle time on a clock that is never set: under WSL the wall clock jumps when it is
synced, which would end a container early or late. Loaded with stand-ins for what only their images have."""
from __future__ import annotations

import importlib.util
import sys
import threading
import time
from collections.abc import Callable
from types import ModuleType
from unittest.mock import MagicMock

import pytest

from tts_suite.constants import DOCKER_TTS_DIR

KEEP_ALIVE_MINUTES = 45
SET_FORWARD_S = 10 * 3600.0


def _load(engine: str, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    for name in ("flask", "soundfile", "torch"):
        monkeypatch.setitem(sys.modules, name, MagicMock())
    monkeypatch.setenv("XTTS_KEEP_ALIVE", str(KEEP_ALIVE_MINUTES))
    monkeypatch.setenv("QWEN3_KEEP_ALIVE", str(KEEP_ALIVE_MINUTES))
    monkeypatch.setenv("XTTS_EAGER_LOAD", "0")
    monkeypatch.setenv("QWEN3_EAGER_LOAD", "0")
    # The idle watcher ends its own process: not in the test's.
    monkeypatch.setattr(threading.Thread, "start", lambda self: None)
    spec = importlib.util.spec_from_file_location(f"engine_server_{engine}", DOCKER_TTS_DIR / engine / "server.py")
    assert spec is not None and spec.loader is not None
    server = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(server)
    return server


@pytest.mark.parametrize(("engine", "request_arrives"), [
    ("xtts", lambda server: server._reset_restart_timer()),
    ("qwen3-tts", lambda server: server._touch()),
])
def test_a_wall_clock_set_forward_does_not_use_up_the_idle_time(
        engine: str, request_arrives: Callable[[ModuleType], None], monkeypatch: pytest.MonkeyPatch) -> None:
    server = _load(engine, monkeypatch)
    request_arrives(server)
    later = time.time() + SET_FORWARD_S
    monkeypatch.setattr(time, "time", lambda: later)
    assert server._idle_remaining_s() == pytest.approx(KEEP_ALIVE_MINUTES * 60, abs=5)
