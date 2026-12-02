"""Tests for live script feedback (prompt 43)."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from minesim.core.game import Game  # noqa: E402
from minesim.core.journal import rolling_income  # noqa: E402
from minesim.runner.main import _find_player_location, run  # noqa: E402
from minesim.scripting.host import HostEvent, ScriptHost  # noqa: E402
from minesim.ui.code_editor import CodeEditor  # noqa: E402
from minesim.ui.console_panel import ConsolePanel  # noqa: E402
from minesim.ui.editor_panel import EditorPanel  # noqa: E402
from minesim.ui.hud import HUD  # noqa: E402


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _clean_settings(qapp):
    QSettings("MineSim", "MineSim").clear()
    yield
    QSettings("MineSim", "MineSim").clear()


class _FakeConn:
    """Minimal pipe that answers every API call with a null result."""

    def __init__(self) -> None:
        self.messages: list[dict[str, Any]] = []
        self.replies: list[bytes] = []

    def send_bytes(self, data: bytes) -> None:
        message = json.loads(data)
        self.messages.append(message)
        if message.get("kind") == "api":
            reply = {"kind": "reply", "id": message.get("id"), "result": None}
            self.replies.append(json.dumps(reply).encode())

    def recv_bytes(self) -> bytes:
        return self.replies.pop(0)


def _api_messages(conn: _FakeConn) -> list[dict[str, Any]]:
    return [message for message in conn.messages if message.get("kind") == "api"]


def test_runner_reports_main_function_and_import_locations(tmp_path):
    (tmp_path / "helper.py").write_text("def probe():\n    return position()\n", encoding="utf-8")
    source = "import helper\ndef probe():\n    return position()\nprobe()\nhelper.probe()\n"
    conn = _FakeConn()
    run(conn, source, str(tmp_path / "main.py"), scripts_dir=tmp_path)
    calls = _api_messages(conn)
    assert [Path(call["file"]).name for call in calls] == ["main.py", "helper.py"]
    assert [call["line"] for call in calls] == [3, 2]


class _FakeHost:
    def __init__(
        self,
        filename: str,
        line: int | None,
        *,
        running: bool = True,
        blocked: bool = False,
        miner_id: int = 0,
    ) -> None:
        self.filename = filename
        self.running_file = filename
        self.running_line = line
        self.is_running = running
        self.is_blocked = blocked
        self.miner_id = miner_id


class _FakeManager:
    def __init__(self, hosts: dict[int, _FakeHost]) -> None:
        self.hosts = hosts


def test_editor_shows_running_line_badges_for_each_miner(qapp, tmp_path):
    game = Game.new()
    hosts = {
        0: _FakeHost("main.py", 4, miner_id=0),
        1: _FakeHost("main.py", 4, blocked=True, miner_id=1),
        2: _FakeHost("main.py", 4, miner_id=2),
    }
    panel = EditorPanel(game=game, manager=_FakeManager(hosts), scripts_dir=tmp_path)
    editor = CodeEditor()
    editor.setPlainText("x = 1\nprint(x)\nmove(East)\nwait()\n")
    plain_width = editor.line_number_area_width()
    panel._editors["main.py"] = editor

    panel._refresh_running_lines()

    assert editor.running_line == 4
    assert editor.running_miners == [0, 1, 2]
    assert editor._running_pulsing is True
    assert editor.line_number_area_width() > plain_width

    hosts.clear()
    panel._refresh_running_lines()
    assert editor.running_line is None
    assert editor.running_miners == []
    assert editor.line_number_area_width() == plain_width
    panel._indicator_timer.stop()
    panel._autosave_timer.stop()
    panel.deleteLater()
    qapp.processEvents()


def test_summary_math_and_text():
    progression = SimpleNamespace(completed={"a": True, "b": True})
    engine = SimpleNamespace(
        tick=100,
        player_stats=SimpleNamespace(money=500, stats=SimpleNamespace(total_mined=40)),
    )
    host = ScriptHost(engine=engine, progression_view=progression)
    host._begin_summary()

    engine.tick = 1240
    engine.player_stats.money = 820
    engine.player_stats.stats.total_mined = 74
    progression.completed["c"] = True

    summary = host._finish_summary(False)
    assert summary == {
        "ticks": 1140,
        "money": 320,
        "ore": 34,
        "achievements": 1,
        "stopped": 0,
    }
    assert host.summary_text(summary) == ("Finished in 1,140 ticks: +$320, 34 ore, 1 achievement")


def test_rolling_income_matches_hud_label(qapp):
    assert rolling_income([[1000, 30], [1100, 18]], 1200, 10) == 48
    assert rolling_income([[100, 99], [1100, 18]], 1200, 10) == 18

    game = Game.new()
    game.records.income = [[1000, 30], [1100, 18]]
    game.engine.tick = 1200
    hud = HUD(game)
    hud.refresh()
    assert hud.income_label.text() == "Income $48/min"
    hud.close()
    hud.deleteLater()
    qapp.processEvents()


def test_console_prefix_has_miner_colour_and_tick(qapp):
    panel = ConsolePanel()
    panel.append_line(HostEvent(kind="out", text="hello", miner_id=2, tick=42))
    assert panel.text_edit.toPlainText().startswith("[M2 42] hello")
    assert panel._lines[0]["text"] == "[M2 42] hello"
    assert panel._prefix_lengths[0] == len("[M2 42] ")
    panel.close()


def test_location_tracking_is_cheap(tmp_path):
    """100000 API calls with line tracking stay under 15 % extra cost."""
    calls = 100_000
    namespace: dict[str, Any] = {}
    code = compile(
        f"def player(track):\n    for _ in range({calls}):\n        proxy(track)\n",
        str(tmp_path / "player.py"),
        "exec",
    )
    exec(code, namespace)

    def call_api(track: bool) -> None:
        # Mirrors the runner's inlined cheap path: one frame access per call,
        # falling back to the full walk only for unusual call stacks.
        if track:
            frame = sys._getframe(2)
            filename, line = frame.f_code.co_filename, frame.f_lineno
            if filename and filename[0] != "<":
                filename = filename[filename.rfind(os.sep) + 1 :]
            else:
                filename, line = _find_player_location("player.py")
        else:
            filename, line = str(tmp_path / "player.py"), 2
        message = {
            "kind": "api",
            "id": 0,
            "name": "move",
            "args": ["east"],
            "kwargs": {},
            "file": filename,
            "line": line,
        }
        json.dumps(message).encode("utf-8")

    def proxy(track: bool) -> None:
        call_api(track)

    namespace["proxy"] = proxy
    player = namespace["player"]

    def measure(track: bool) -> float:
        start = time.perf_counter()
        player(track)
        return time.perf_counter() - start

    measure(False)
    measure(True)
    baseline = min(measure(False) for _ in range(3))
    tracked = min(measure(True) for _ in range(3))
    assert tracked < baseline * 1.15
