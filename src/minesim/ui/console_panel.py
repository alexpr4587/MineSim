"""Console panel: read-only coloured log for script output."""

from __future__ import annotations

import re
from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from minesim.ui.theme import (
    CONSOLE_ERR,
    CONSOLE_INFO,
    CONSOLE_OUT,
    FONT_FAMILY,
    miner_badge_color,
)

__all__ = ["ConsolePanel", "LogPanel"]

_TRACEBACK_RE = re.compile(r"line\s+(\d+)")
_FILE_LINE_RE = re.compile(r'File\s+"[^"]+",\s+line\s+(\d+)')


def _kind_of(value: Any) -> str:
    text = str(value or "out").lower()
    if text in ("err", "error", "stderr", "traceback"):
        return "err"
    if text in ("info", "information", "system"):
        return "info"
    return "out"


class _LogTextEdit(QPlainTextEdit):
    """QPlainTextEdit with a ``toHtml`` helper (like QTextEdit)."""

    def toHtml(self) -> str:  # noqa: N802
        """Return simple HTML containing the log lines in their colours."""
        parts: list[str] = ["<html><body>"]
        doc = self.document()
        plain = self.toPlainText()
        index = 0
        for block_text in plain.split("\n"):
            color = "#e6e6e6"
            if index < doc.characterCount():
                probe = self.textCursor()
                probe.setPosition(index)
                fmt_color = probe.charFormat().foreground().color()
                if fmt_color.isValid():
                    color = fmt_color.name()
            escaped = block_text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            parts.append(f'<p style="color:{color}">{escaped}</p>')
            index += len(block_text) + 1
        parts.append("</body></html>")
        return "".join(parts)


class ConsolePanel(QWidget):
    """Read-only log with coloured out/err/info lines and auto-scroll."""

    line_clicked = Signal(int)
    traceback_line_clicked = Signal(int)
    error_line_clicked = Signal(int)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        parent = kwargs.pop("parent", None)
        editor = kwargs.pop("editor", None) or kwargs.pop("code_editor", None)
        for arg in args:
            if arg is None:
                continue
            if isinstance(arg, QWidget):
                if parent is None:
                    parent = arg
            elif hasattr(arg, "toPlainText"):
                if editor is None:
                    editor = arg
        super().__init__(parent)
        self.editor = editor
        self.code_editor = editor
        self.manager: Any = None
        self.selected_miner: int = 0
        self.formats: dict[str, QTextCharFormat] = {}
        for kind, color in (("out", CONSOLE_OUT), ("err", CONSOLE_ERR), ("info", CONSOLE_INFO)):
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(color))
            self.formats[kind] = fmt
        self._lines: list[dict[str, Any]] = []
        self._block_line_numbers: list[int | None] = []
        self._prefix_lengths: list[int] = []
        self.lines: list[dict[str, Any]] = self._lines

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        header = QHBoxLayout()
        self.clear_button = QPushButton("Clear", self)
        self.clear_button.setObjectName("clear_button")
        self.clear_button.clicked.connect(self.clear)
        self.auto_scroll_checkbox = QCheckBox("Auto-scroll", self)
        self.auto_scroll_checkbox.setObjectName("auto_scroll_checkbox")
        self.auto_scroll_checkbox.setChecked(True)
        self.autoscroll_checkbox = self.auto_scroll_checkbox
        self.auto_scroll_check = self.auto_scroll_checkbox
        self.miner_selector = QComboBox(self)
        self.miner_selector.setObjectName("miner_selector")
        self.miner_selector.setToolTip("Show the console of another miner")
        self.miner_selector.currentIndexChanged.connect(self._on_miner_changed)
        header.addWidget(self.clear_button)
        header.addWidget(self.miner_selector)
        header.addWidget(self.auto_scroll_checkbox)
        header.addStretch(1)
        layout.addLayout(header)

        self.text_edit = _LogTextEdit(self)
        self.text_edit.setObjectName("console_log")
        self.text_edit.setReadOnly(True)
        from PySide6.QtGui import QFont

        self.text_edit.setFont(QFont(FONT_FAMILY))
        self.log = self.text_edit
        self.console = self.text_edit
        self.output = self.text_edit
        self.view = self.text_edit
        self.text_area = self.text_edit
        self.text_edit.installEventFilter(self)
        layout.addWidget(self.text_edit, 1)

    # -- auto-scroll ------------------------------------------------------------

    @property
    def auto_scroll(self) -> bool:
        """Whether the log auto-scrolls to the newest line."""
        return self.auto_scroll_checkbox.isChecked()

    @auto_scroll.setter
    def auto_scroll(self, value: bool) -> None:
        self.auto_scroll_checkbox.setChecked(bool(value))

    def set_auto_scroll(self, value: bool) -> None:
        """Set auto-scroll on/off."""
        self.auto_scroll_checkbox.setChecked(bool(value))

    def _update_extra_selections(self) -> None:
        from PySide6.QtWidgets import QTextEdit

        selections: list[Any] = []
        doc = self.text_edit.document()
        for index, line in enumerate(self._lines):
            if index >= doc.blockCount():
                break
            block = doc.findBlockByNumber(index)
            if not block.isValid():
                continue
            selection = QTextEdit.ExtraSelection()
            cursor = QTextCursor(doc)
            prefix_length = self._prefix_lengths[index] if index < len(self._prefix_lengths) else 0
            cursor.setPosition(block.position() + prefix_length)
            cursor.movePosition(
                QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor
            )
            selection.cursor = cursor
            fmt = QTextCharFormat()
            fmt.setForeground(self.formats[line["kind"]].foreground())
            selection.format = fmt
            selections.append(selection)
        self.text_edit.setExtraSelections(selections)

    def _scroll_to_bottom(self) -> None:
        if not self.auto_scroll:
            return
        scrollbar = self.text_edit.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
        cursor = self.text_edit.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        self.text_edit.setTextCursor(cursor)

    # -- appending ----------------------------------------------------------------

    def _parse_line_number(self, text: str) -> int | None:
        match = _FILE_LINE_RE.search(text) or _TRACEBACK_RE.search(text)
        if match:
            try:
                return int(match.group(1))
            except ValueError:
                return None
        return None

    def append_line(self, text: Any = "", kind: Any = "out", **kwargs: Any) -> None:
        """Append one line (or a HostEvent) to the console."""
        line_kind = kind
        line_text = text
        event = None
        if hasattr(text, "kind") or hasattr(text, "text"):
            event = text
            line_kind = getattr(event, "kind", None) or getattr(event, "type", None) or kind
            line_text = getattr(event, "text", None)
            if line_text is None:
                line_text = getattr(event, "message", "") or str(event)
            if getattr(event, "line_number", None) is not None:
                pass
        if "stream" in kwargs:
            line_kind = kwargs["stream"]
        if "type" in kwargs:
            line_kind = kwargs["type"]
        normalised = _kind_of(line_kind)
        raw = "" if line_text is None else str(line_text)
        prefix = ""
        prefix_format: QTextCharFormat | None = None
        if event is not None and hasattr(event, "miner_id"):
            miner_id = int(getattr(event, "miner_id", 0) or 0)
            tick = int(getattr(event, "tick", 0) or 0)
            prefix = f"[M{miner_id} {tick}] "
            prefix_format = QTextCharFormat()
            prefix_format.setForeground(QColor(miner_badge_color(miner_id)))
        # Multi-line payloads (e.g. a traceback) become one console line each.
        parts = raw.split("\n")
        for index, part in enumerate(parts):
            if index == len(parts) - 1 and part == "" and len(parts) > 1:
                continue
            line_number = self._parse_line_number(part)
            # A HostEvent for a failure may carry the line directly.
            if hasattr(text, "line_number") and text.line_number is not None and index == 0:
                try:
                    line_number = int(text.line_number)
                except Exception:
                    pass
            self._lines.append(
                {
                    "text": prefix + part,
                    "kind": normalised,
                    "line_number": line_number,
                    "prefix_length": len(prefix),
                }
            )
            self._block_line_numbers.append(line_number)
            self._prefix_lengths.append(len(prefix))
            cursor = self.text_edit.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            if prefix and prefix_format is not None:
                cursor.insertText(prefix, prefix_format)
            cursor.insertText(part, self.formats[normalised])
            cursor.insertText("\n")
            self.text_edit.setTextCursor(cursor)
        self.lines = self._lines
        self._update_extra_selections()
        self._scroll_to_bottom()

    def add_line(self, text: Any = "", kind: Any = "out", **kwargs: Any) -> None:
        """Alias for :meth:`append_line`."""
        self.append_line(text, kind, **kwargs)

    def append(self, text: Any = "", kind: Any = "out", **kwargs: Any) -> None:
        """Alias for :meth:`append_line`."""
        self.append_line(text, kind, **kwargs)

    def write(self, text: Any = "", kind: Any = "out", **kwargs: Any) -> None:
        """Alias for :meth:`append_line`."""
        self.append_line(text, kind, **kwargs)

    def print_line(self, text: Any = "", kind: Any = "out", **kwargs: Any) -> None:
        """Alias for :meth:`append_line`."""
        self.append_line(text, kind, **kwargs)

    def log_line(self, text: Any = "", kind: Any = "out", **kwargs: Any) -> None:
        """Alias for :meth:`append_line`."""
        self.append_line(text, kind, **kwargs)

    def add_console_line(self, text: Any = "", kind: Any = "out", **kwargs: Any) -> None:
        """Alias for :meth:`append_line`."""
        self.append_line(text, kind, **kwargs)

    # -- miner selection ----------------------------------------------------------

    def set_manager(self, manager: Any) -> None:
        """Attach a ScriptManager and show miner 0's console."""
        self.manager = manager
        self.selected_miner = 0
        self.refresh_miners()
        self._reload_console()

    def refresh_miners(self) -> None:
        """Rebuild the miner selector when the fleet changes."""
        manager = self.manager
        if manager is None:
            return
        miners = getattr(getattr(manager, "engine", None), "miners", {}) or {}
        miner_ids = sorted(int(miner_id) for miner_id in miners)
        current = [
            int(self.miner_selector.itemData(index)) for index in range(self.miner_selector.count())
        ]
        if miner_ids == current:
            return
        selected = self.selected_miner
        if selected not in miner_ids:
            selected = 0 if 0 in miner_ids else (miner_ids[0] if miner_ids else 0)
        self.miner_selector.blockSignals(True)
        self.miner_selector.clear()
        for miner_id in miner_ids:
            self.miner_selector.addItem(f"Miner {miner_id}", miner_id)
        index = self.miner_selector.findData(selected)
        if index >= 0:
            self.miner_selector.setCurrentIndex(index)
        self.miner_selector.blockSignals(False)
        changed = selected != self.selected_miner
        self.selected_miner = selected
        if changed:
            self._reload_console()

    def set_miner(self, miner_id: int) -> None:
        """Select ``miner_id`` in the console dropdown."""
        target = int(miner_id)
        index = self.miner_selector.findData(target)
        if index < 0:
            self.refresh_miners()
            index = self.miner_selector.findData(target)
        if index >= 0:
            self.miner_selector.setCurrentIndex(index)

    def _on_miner_changed(self, index: int) -> None:
        value = self.miner_selector.itemData(index)
        if value is None:
            return
        try:
            miner_id = int(value)
        except (TypeError, ValueError):
            return
        if miner_id == self.selected_miner:
            return
        self.selected_miner = miner_id
        self._reload_console()

    def _reload_console(self) -> None:
        if self.manager is None:
            return
        self.clear()
        try:
            lines = self.manager.console(self.selected_miner)
        except Exception:
            lines = []
        for event in lines:
            self.append_line(event)

    def append_events(self, events: Any) -> None:
        """Append every HostEvent in ``events`` for the selected miner."""
        for event in events or []:
            if self.manager is not None:
                if int(getattr(event, "miner_id", 0) or 0) != self.selected_miner:
                    continue
            self.append_line(event)

    def add_events(self, events: Any) -> None:
        """Alias for :meth:`append_events`."""
        self.append_events(events)

    def handle_events(self, events: Any) -> None:
        """Alias for :meth:`append_events`."""
        self.append_events(events)

    def clear(self) -> None:
        """Clear the console."""
        self.text_edit.clear()
        self._lines.clear()
        self._block_line_numbers.clear()
        self._prefix_lengths.clear()
        self.lines = self._lines
        self.text_edit.setExtraSelections([])

    def clear_console(self) -> None:
        """Alias for :meth:`clear`."""
        self.clear()

    def to_plain_text(self) -> str:
        """Return the console text."""
        return self.text_edit.toPlainText()

    # -- editor link ----------------------------------------------------------------

    def set_editor(self, editor: Any) -> None:
        """Attach a code editor that traceback clicks should jump to."""
        self.editor = editor
        self.code_editor = editor

    def attach_editor(self, editor: Any) -> None:
        """Alias for :meth:`set_editor`."""
        self.set_editor(editor)

    def set_code_editor(self, editor: Any) -> None:
        """Alias for :meth:`set_editor`."""
        self.set_editor(editor)

    def _jump_to_line(self, line_number: int | None) -> None:
        if line_number is None:
            return
        self.line_clicked.emit(int(line_number))
        self.traceback_line_clicked.emit(int(line_number))
        self.error_line_clicked.emit(int(line_number))
        editor = self.editor
        if editor is not None:
            goto = getattr(editor, "goto_line", None) or getattr(editor, "go_to_line", None)
            if callable(goto):
                goto(int(line_number))
                return
            set_cursor = getattr(editor, "setCursorPosition", None)
            if callable(set_cursor):
                set_cursor(int(line_number), 0)

    def eventFilter(self, obj: Any, event: Any) -> bool:  # noqa: N802
        if obj is self.text_edit and event.type() == event.Type.MouseButtonPress:
            try:
                cursor = self.text_edit.cursorForPosition(event.position().toPoint())
                block_number = cursor.blockNumber()
                if 0 <= block_number < len(self._block_line_numbers):
                    self._jump_to_line(self._block_line_numbers[block_number])
                    # Also try to parse the clicked block text directly.
                    if self._block_line_numbers[block_number] is None:
                        text = cursor.block().text()
                        self._jump_to_line(self._parse_line_number(text))
            except Exception:
                pass
        return super().eventFilter(obj, event)


LogPanel = ConsolePanel
