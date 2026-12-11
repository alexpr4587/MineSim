"""Main window: HUD on top, world view central, floating panels overlaid."""

from __future__ import annotations

import secrets
import time
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMenuBar,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from minesim import __version__
from minesim.core.game import Game
from minesim.core.save import default_save_path
from minesim.ui.achievements_panel import AchievementsPanel
from minesim.ui.api_panel import ApiPanel
from minesim.ui.base_panel import BasePanel
from minesim.ui.editor_panel import EditorPanel, default_scripts_dir
from minesim.ui.floating_panel import ensure_settings_names
from minesim.ui.game_loop import GameLoop
from minesim.ui.goals_widget import GoalsWidget
from minesim.ui.hud import HUD
from minesim.ui.journal_panel import JournalPanel
from minesim.ui.links import (
    BUG_REPORT_URL,
    FEEDBACK_URL,
    PROJECT_PAGE_URL,
)
from minesim.ui.market_panel import MarketPanel
from minesim.ui.miners_panel import MinersPanel
from minesim.ui.options_panel import OptionsPanel
from minesim.ui.theme import (
    ACCENT,
    FONT_FAMILY,
    HUD_BACKGROUND,
    TEXT,
)
from minesim.ui.toasts import ToastManager
from minesim.ui.tutorial_overlay import TutorialOverlay
from minesim.ui.upgrades_panel import UpgradesPanel
from minesim.ui.wardrobe_panel import WardrobePanel
from minesim.ui.world_view import WorldView

__all__ = ["MainWindow", "NewGameDialog", "SHOWCASE_PRESETS", "default_pictures_dir"]

SHOWCASE_PRESETS: dict[str, tuple[int, int]] = {
    "portrait": (1080, 1920),
    "vertical": (1080, 1920),
    "9:16": (1080, 1920),
    "landscape": (1920, 1080),
    "wide": (1920, 1080),
    "16:9": (1920, 1080),
}


def default_pictures_dir() -> Path:
    """Return the user's Pictures folder (platformdirs, with a fallback)."""
    try:
        from platformdirs import user_pictures_dir

        return Path(user_pictures_dir("MineSim"))
    except Exception:
        return Path.home() / "Pictures" / "MineSim"


_SINGLE_KEYS = {
    Qt.Key.Key_T,
    Qt.Key.Key_E,
    Qt.Key.Key_F,
    Qt.Key.Key_L,
    Qt.Key.Key_U,
    Qt.Key.Key_K,
    Qt.Key.Key_B,
    Qt.Key.Key_M,
    Qt.Key.Key_C,
    Qt.Key.Key_G,
    Qt.Key.Key_H,
    Qt.Key.Key_O,
    Qt.Key.Key_J,
    Qt.Key.Key_Space,
    Qt.Key.Key_1,
    Qt.Key.Key_2,
    Qt.Key.Key_3,
    Qt.Key.Key_4,
    Qt.Key.Key_5,
}


def _get(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


class NewGameDialog(QDialog):
    """Ask for a world seed, with a random and a copy button."""

    def __init__(self, parent: QWidget | None = None, seed: int = 0) -> None:
        super().__init__(parent)
        self.setWindowTitle("New game")
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("World seed:", self))
        row = QHBoxLayout()
        self.seed_edit = QLineEdit(str(int(seed)), self)
        self.seed_edit.setObjectName("new_game_seed")
        row.addWidget(self.seed_edit, 1)
        self.random_button = QPushButton("Random", self)
        self.random_button.setToolTip("Pick a random world seed")
        self.random_button.clicked.connect(self.randomize)
        row.addWidget(self.random_button)
        self.copy_button = QPushButton("Copy", self)
        self.copy_button.setToolTip("Copy the seed to the clipboard")
        self.copy_button.clicked.connect(self.copy_seed)
        row.addWidget(self.copy_button)
        layout.addLayout(row)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            parent=self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def randomize(self) -> None:
        """Put a fresh random seed in the field."""
        self.seed_edit.setText(str(secrets.randbits(63)))

    def copy_seed(self) -> None:
        """Copy the current seed to the clipboard."""
        QApplication.clipboard().setText(self.seed_edit.text())

    def seed(self) -> int | None:
        """Return the entered seed, or None when it is invalid."""
        try:
            return int(self.seed_edit.text().strip())
        except (TypeError, ValueError):
            return None


class MainWindow(QMainWindow):
    """The main MineSim window (WorldView central, HUD on top)."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        game = kwargs.pop("game", None)
        parent = kwargs.pop("parent", None)
        scripts_dir = (
            kwargs.pop("scripts_dir", None)
            or kwargs.pop("script_dir", None)
            or kwargs.pop("scripts_directory", None)
        )
        host = kwargs.pop("host", None) or kwargs.pop("script_host", None)
        manager = kwargs.pop("manager", None) or kwargs.pop("script_manager", None)
        audio = kwargs.pop("audio", None) or kwargs.pop("audio_manager", None)
        audio_cache = kwargs.pop("audio_cache", None)
        editor_panel_arg = kwargs.pop("editor_panel", None) or kwargs.pop("editor", None)
        api_panel_arg = kwargs.pop("api_panel", None) or kwargs.pop("functions_panel", None)
        console_panel_arg = kwargs.pop("console_panel", None) or kwargs.pop("console", None)
        for arg in args:
            if arg is None:
                continue
            if isinstance(arg, QWidget):
                if parent is None:
                    parent = arg
            elif hasattr(arg, "start") and hasattr(arg, "pump"):
                if host is None:
                    host = arg
            elif isinstance(arg, (str, Path)):
                if scripts_dir is None:
                    scripts_dir = arg
            elif game is None:
                game = arg
        if kwargs:
            raise TypeError(f"unexpected arguments: {sorted(kwargs)}")
        if game is None:
            from minesim.core.game import Game

            game = Game.new()
        ensure_settings_names()
        super().__init__(parent)
        self.game = game
        self.setWindowTitle("MineSim")
        self.showcase_mode: bool = False
        self.photo_mode: bool = False
        self.replay_player: Any = None
        self.screenshot_dir: Path | None = None
        self._screenshot_index: int = 0
        self._showcase_restore: dict[str, bool] = {}
        self.world_view = WorldView(game)
        self.hud = HUD(game, world_view=self.world_view)
        self.scripts_dir: Path = (
            Path(scripts_dir) if scripts_dir is not None else default_scripts_dir()
        )
        if manager is None:
            try:
                from minesim.scripting.manager import ScriptManager

                manager = ScriptManager(game, self.scripts_dir)
            except Exception:
                manager = None
        if manager is not None:
            if host is not None:
                try:
                    manager.adopt_host(host)
                except Exception:
                    pass
            else:
                try:
                    host = manager.host(0) or manager.ensure_host(0)
                except Exception:
                    host = None
        elif host is None:
            try:
                from minesim.scripting.host import ScriptHost

                host = ScriptHost(
                    _get(game, "engine"),
                    _get(game, "content"),
                    _get(game, "progression_service") or _get(game, "progression"),
                    self.scripts_dir,
                )
            except Exception:
                host = None
        self.manager = manager
        self.script_manager = manager
        self.host = host
        self.script_host = host

        container = QWidget(self)
        self.container = container
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.hud)
        layout.addWidget(self.world_view, 1)
        self.setCentralWidget(container)
        self.resize(1024, 768)
        self.replay_banner = QLabel("Replay", self.world_view)
        self.replay_banner.setObjectName("replay_banner")
        self.replay_banner.setStyleSheet(
            f"background: {HUD_BACKGROUND}; color: {TEXT};"
            f"border: 1px solid {ACCENT}; padding: 4px 12px;"
            f"font-family: {FONT_FAMILY}; font-size: 13px;"
        )
        self.replay_banner.adjustSize()
        self.replay_banner.move(12, 12)
        self.replay_banner.hide()

        if editor_panel_arg is not None:
            self.editor_panel = editor_panel_arg
            if manager is not None:
                try:
                    self.editor_panel.set_manager(manager)
                except Exception:
                    pass
            elif _get(self.editor_panel, "host") is None and host is not None:
                try:
                    self.editor_panel.set_host(host)
                except Exception:
                    pass
        else:
            self.editor_panel = EditorPanel(
                game=game,
                host=host,
                manager=manager,
                scripts_dir=self.scripts_dir,
                parent=self,
                console_panel=console_panel_arg,
            )
        self.editor = self.editor_panel
        self.code_editor = _get(self.editor_panel, "code_editor") or _get(
            self.editor_panel, "editor"
        )
        try:
            self.editor_panel.editor_changed.connect(self._on_editor_changed)
        except Exception:
            pass
        self.console_panel = _get(self.editor_panel, "console_panel") or console_panel_arg
        self.console = self.console_panel
        if self.console_panel is not None and manager is not None:
            try:
                self.console_panel.set_manager(manager)
            except Exception:
                pass
        self.miners_panel = MinersPanel(
            game=game,
            manager=manager,
            scripts_dir=self.scripts_dir,
            world_view=self.world_view,
            console_panel=self.console_panel,
            parent=self,
        )
        self._wire_miner_selection()
        if api_panel_arg is not None:
            self.api_panel = api_panel_arg
        else:
            self.api_panel = ApiPanel(game=game, host=host, parent=self)
        self.functions_panel = self.api_panel
        self.api_reference = self.api_panel
        self.function_panel = self.api_panel
        self.floating_panels: dict[str, Any] = {
            "editor": self.editor_panel,
            "api": self.api_panel,
            "functions": self.api_panel,
            "miners": self.miners_panel,
        }
        self.panels = self.floating_panels

        # Achievements (L) and upgrades (U) panels.
        self.achievements_panel = AchievementsPanel(
            game=game,
            parent=self,
        )
        self.upgrades_panel = UpgradesPanel(
            game=game,
            parent=self,
        )
        self.wardrobe_panel = WardrobePanel(
            game=game,
            parent=self,
        )
        self.base_panel = BasePanel(
            game=game,
            parent=self,
        )
        self.market_panel = MarketPanel(
            game=game,
            parent=self,
        )
        self.journal_panel = JournalPanel(
            game=game,
            parent=self,
        )
        self.floating_panels["achievements"] = self.achievements_panel
        self.floating_panels["upgrades"] = self.upgrades_panel
        self.floating_panels["wardrobe"] = self.wardrobe_panel
        self.floating_panels["base"] = self.base_panel
        self.floating_panels["market"] = self.market_panel
        self.floating_panels["journal"] = self.journal_panel
        self.miners_panel.hide()
        self.achievements_panel.hide()
        self.upgrades_panel.hide()
        self.wardrobe_panel.hide()
        self.base_panel.hide()
        self.market_panel.hide()
        self.journal_panel.hide()
        self.wardrobe_panel.skin_selected.connect(lambda _skin: self.world_view.update())

        # Toasts for achievement unlocks and script run summaries.
        self.toast_manager = ToastManager(self, game)
        self._subscribe_script_summaries()

        # Next-goals HUD widget (bottom left) and the first-run guide.
        self.goals_widget = GoalsWidget(game, parent=self)
        self.goals_widget.goal_clicked.connect(self.show_achievements_at)
        self.goals_widget.show()
        self.tutorial_overlay = TutorialOverlay(
            game,
            parent=self,
            resolver=self._tutorial_target,
        )
        self.tutorial = self.tutorial_overlay
        self.hud.money_label.setObjectName("hud_money_label")
        try:
            self.run_button = self.editor_panel.run_button
            self.run_button.setObjectName("editor_run_button")
        except Exception:
            self.run_button = None

        # Options panel (O): audio controls now, more sections later.
        self.audio = audio
        self.audio_cache = audio_cache
        self.audio_bridge = None
        self.options_panel = OptionsPanel(game=game, audio=audio, parent=self)
        self.options_panel.set_reset_tutorial_callback(self._reset_tutorial)
        self.options_panel.set_running_line_callback(self.editor_panel.set_show_running_line)
        self.options_panel.hide()
        self.floating_panels["options"] = self.options_panel

        self.game_loop = GameLoop(
            game,
            hud=self.hud,
            world_view=self.world_view,
            host=host,
            manager=manager,
            editor_panel=self.editor_panel,
            console_panel=self.console_panel,
        )
        self.hud.set_game_loop(self.game_loop)
        self.hud.set_audio(audio, self.show_options)
        self.world_view.effects.attach_hud(self.hud)
        self.hud.set_effects(self.world_view.effects)
        self.options_panel.set_effects(self.world_view.effects)
        self.options_panel.set_cozy(self.world_view.cozy)
        self.world_view.effects.set_speed_provider(lambda: self.game_loop.speed)
        self.loop = self.game_loop
        self.game_loop.start()
        if audio is not None:
            self.set_audio(audio, self.audio_cache)

        # Autosave every 30 s of wall-clock time.
        self._autosave_timer = QTimer(self)
        self._autosave_timer.setInterval(30000)
        self._autosave_timer.timeout.connect(self._autosave)
        self._autosave_timer.start()

        # Menu bar (F10): New game, Load, Save, Quit.
        self._build_menu_bar()

        # Show the editor over the world; the functions panel starts hidden.
        try:
            self.editor_panel.show_panel()
        except Exception:
            self.editor_panel.show()
        self.api_panel.hide()
        self.world_view.setFocus()
        self._layout_overlays()
        QTimer.singleShot(0, self._layout_overlays)
        self.tutorial_overlay.start_if_new(game.is_new_game)
        self._goals_timer = QTimer(self)
        self._goals_timer.setInterval(900)
        self._goals_timer.timeout.connect(self._refresh_goals)
        self._goals_timer.start()

    # -- overlays --------------------------------------------------------------

    def _tutorial_target(self, name: str) -> QWidget | None:
        """Resolve the tutorial highlight object names to real widgets."""
        targets = {
            "editor_panel": self.editor_panel,
            "editor_run_button": getattr(self, "run_button", None),
            "world_view": self.world_view,
            "hud_money_label": self.hud.money_label,
            "upgrades_panel": self.upgrades_panel,
            "achievements_panel": self.achievements_panel,
            "hud": self.hud,
        }
        return targets.get(str(name))

    def _subscribe_script_summaries(self) -> None:
        bus = _get(self.game, "events") or _get(self.game, "event_bus")
        if bus is None or not hasattr(bus, "subscribe"):
            return
        try:
            from minesim.core.events import ScriptFinished

            bus.subscribe(ScriptFinished, self._on_script_summary)
        except Exception:
            pass

    def _on_script_summary(self, event: Any) -> None:
        ticks = int(_get(event, "ticks", 0) or 0)
        money = int(_get(event, "money", 0) or 0)
        ore = int(_get(event, "ore", 0) or 0)
        achievements = int(_get(event, "achievements", 0) or 0)
        stopped = bool(_get(event, "stopped", False))
        verb = "Stopped after" if stopped else "Finished in"
        money_text = f"+${money:,}" if money >= 0 else f"-${abs(money):,}"
        achievement_text = f"{achievements} achievement" + ("" if achievements == 1 else "s")
        title = f"{verb} {ticks:,} ticks"
        message = f"{money_text}, {ore} ore, {achievement_text}"
        try:
            self.toast_manager.show_message(title, message)
        except Exception:
            pass

    def _layout_overlays(self) -> None:
        """Keep the goals widget pinned to the bottom left."""
        goals = getattr(self, "goals_widget", None)
        if goals is not None:
            goals.move(12, max(48, self.height() - goals.height() - 36))
            goals.raise_()
        tutorial = getattr(self, "tutorial_overlay", None)
        if tutorial is not None and tutorial.isVisible():
            tutorial.raise_()

    def _refresh_goals(self) -> None:
        self._sync_goals_visibility()
        goals = getattr(self, "goals_widget", None)
        if goals is not None:
            try:
                goals.refresh()
            except Exception:
                pass
            self._layout_overlays()

    def _reset_tutorial(self) -> None:
        """Reset the first-run guide and start it again."""
        try:
            self.game.tutorial.reset()
            self.game.tutorial.start()
        except Exception:
            return
        self.tutorial_overlay.sync()

    def resizeEvent(self, event: Any) -> None:  # noqa: N802 - Qt override name
        super().resizeEvent(event)
        self._layout_overlays()

    def _notify_tutorial(self, action: str) -> None:
        try:
            self.game.tutorial.notify_action(action)
        except Exception:
            pass
        overlay = getattr(self, "tutorial_overlay", None)
        if overlay is not None:
            overlay.sync()

    # -- panel toggles -------------------------------------------------------------

    def _on_editor_changed(self, editor: Any) -> None:
        """Keep the main-window editor aliases on the active tab."""
        self.code_editor = editor
        self.editor = self.editor_panel

    def _sync_view_actions(self) -> None:
        self._sync_goals_visibility()
        for action, panel in (
            (getattr(self, "_editor_action", None), getattr(self, "editor_panel", None)),
            (getattr(self, "_api_action", None), getattr(self, "api_panel", None)),
            (getattr(self, "_miners_action", None), getattr(self, "miners_panel", None)),
            (
                getattr(self, "_achievements_action", None),
                getattr(self, "achievements_panel", None),
            ),
            (getattr(self, "_upgrades_action", None), getattr(self, "upgrades_panel", None)),
            (getattr(self, "_wardrobe_action", None), getattr(self, "wardrobe_panel", None)),
            (getattr(self, "_base_action", None), getattr(self, "base_panel", None)),
            (getattr(self, "_market_action", None), getattr(self, "market_panel", None)),
            (getattr(self, "_journal_action", None), getattr(self, "journal_panel", None)),
            (getattr(self, "_options_action", None), getattr(self, "options_panel", None)),
        ):
            if action is not None and panel is not None:
                try:
                    action.setChecked(bool(panel.isVisible()))
                except Exception:
                    pass

    def toggle_editor(self) -> None:
        """Toggle the editor panel (E)."""
        self.editor_panel.toggle()
        if self.editor_panel.isVisible():
            self._notify_tutorial("editor_opened")
        self._sync_view_actions()

    def toggle_api_panel(self) -> None:
        """Toggle the functions reference panel (F)."""
        self.api_panel.toggle()
        self._sync_view_actions()

    def toggle_functions(self) -> None:
        """Alias for :meth:`toggle_api_panel`."""
        self.toggle_api_panel()

    def toggle_api(self) -> None:
        """Alias for :meth:`toggle_api_panel`."""
        self.toggle_api_panel()

    def toggle_functions_panel(self) -> None:
        """Alias for :meth:`toggle_api_panel`."""
        self.toggle_api_panel()

    def show_editor(self) -> None:
        """Show the editor panel."""
        self.editor_panel.show_panel()
        self._notify_tutorial("editor_opened")
        self._sync_view_actions()

    def hide_editor(self) -> None:
        """Hide the editor panel."""
        self.editor_panel.hide_panel()
        self._sync_view_actions()

    def show_api_panel(self) -> None:
        """Show the functions reference panel."""
        self.api_panel.show_panel()
        self._sync_view_actions()

    def hide_api_panel(self) -> None:
        """Hide the functions reference panel."""
        self.api_panel.hide_panel()
        self._sync_view_actions()

    # -- miners / selection ----------------------------------------------------

    def _wire_miner_selection(self) -> None:
        """Keep the miners panel, world view and console on one selection."""
        try:
            self.miners_panel.miner_selected.connect(
                lambda miner_id: self._sync_miner_selection(miner_id, "panel")
            )
            self.world_view.selected_miner_changed.connect(
                lambda miner_id: self._sync_miner_selection(miner_id, "world")
            )
        except Exception:
            pass
        selector = _get(self.console_panel, "miner_selector")
        if selector is not None and hasattr(selector, "currentIndexChanged"):
            try:
                selector.currentIndexChanged.connect(self._on_console_miner_changed)
            except Exception:
                pass

    def _sync_miner_selection(self, miner_id: int, source: str = "") -> None:
        """Apply ``miner_id`` to every view except the one that emitted it."""
        try:
            miner_id = int(miner_id)
        except (TypeError, ValueError):
            return
        if source != "panel" and _get(self.miners_panel, "selected_miner") != miner_id:
            try:
                self.miners_panel.select_miner(miner_id)
            except Exception:
                pass
        if source != "world" and _get(self.world_view, "selected_miner_id") != miner_id:
            try:
                self.world_view.select_miner(miner_id)
            except Exception:
                pass
        if (
            self.console_panel is not None
            and _get(self.console_panel, "selected_miner") != miner_id
        ):
            try:
                self.console_panel.set_miner(miner_id)
            except Exception:
                pass

    def _on_console_miner_changed(self, _index: int) -> None:
        selected = _get(self.console_panel, "selected_miner")
        if selected is not None:
            self._sync_miner_selection(int(selected), "console")

    def toggle_miners(self) -> None:
        """Toggle the miners panel (T)."""
        self.miners_panel.toggle()
        self._sync_view_actions()

    def show_miners(self) -> None:
        """Show the miners panel."""
        self.miners_panel.refresh()
        self.miners_panel.show_panel()
        self._sync_view_actions()

    def hide_miners(self) -> None:
        """Hide the miners panel."""
        self.miners_panel.hide_panel()
        self._sync_view_actions()

    # -- achievements / upgrades toggles --------------------------------------

    def toggle_achievements(self) -> None:
        """Toggle the achievements panel (L)."""
        self.achievements_panel.toggle()
        if self.achievements_panel.isVisible():
            self._notify_tutorial("achievements_opened")
        self._sync_view_actions()

    def toggle_upgrades(self) -> None:
        """Toggle the upgrades panel (U)."""
        self.upgrades_panel.toggle()
        self._sync_view_actions()

    def show_achievements(self) -> None:
        """Show the achievements panel."""
        self.achievements_panel.show_panel()
        self._notify_tutorial("achievements_opened")
        self._sync_view_actions()

    def hide_achievements(self) -> None:
        """Hide the achievements panel."""
        self.achievements_panel.hide_panel()
        self._sync_view_actions()

    def show_upgrades(self) -> None:
        """Show the upgrades panel."""
        self.upgrades_panel.show_panel()
        self._sync_view_actions()

    def hide_upgrades(self) -> None:
        """Hide the upgrades panel."""
        self.upgrades_panel.hide_panel()
        self._sync_view_actions()

    def toggle_wardrobe(self) -> None:
        """Toggle the wardrobe panel (K)."""
        self.wardrobe_panel.toggle()
        self._sync_view_actions()

    def show_wardrobe(self) -> None:
        """Show the wardrobe panel."""
        self.wardrobe_panel.show_panel()
        self._sync_view_actions()

    def hide_wardrobe(self) -> None:
        """Hide the wardrobe panel."""
        self.wardrobe_panel.hide_panel()
        self._sync_view_actions()

    def toggle_base(self) -> None:
        """Toggle the base panel (B)."""
        self.base_panel.toggle()
        self._sync_view_actions()

    def show_base(self) -> None:
        """Show the base panel."""
        self.base_panel.show_panel()
        self._sync_view_actions()

    def hide_base(self) -> None:
        """Hide the base panel."""
        self.base_panel.hide_panel()
        self._sync_view_actions()

    def toggle_market(self) -> None:
        """Toggle the market panel (M)."""
        self.market_panel.toggle()
        self._sync_view_actions()

    def show_market(self) -> None:
        """Show the market panel."""
        self.market_panel.show_panel()
        self._sync_view_actions()

    def hide_market(self) -> None:
        """Hide the market panel."""
        self.market_panel.hide_panel()
        self._sync_view_actions()

    def toggle_journal(self) -> None:
        """Toggle the journal panel (J)."""
        self.journal_panel.toggle()
        self._sync_view_actions()

    def show_journal(self) -> None:
        """Show the journal panel."""
        self.journal_panel.show_panel()
        self._sync_view_actions()

    def hide_journal(self) -> None:
        """Hide the journal panel."""
        self.journal_panel.hide_panel()
        self._sync_view_actions()

    def _sync_goals_visibility(self) -> None:
        """Hide the goals widget while the journal covers its corner."""
        goals = getattr(self, "goals_widget", None)
        journal = getattr(self, "journal_panel", None)
        if goals is None:
            return
        goals.setVisible(not (journal is not None and journal.isVisible()))

    def show_achievements_at(self, achievement_id: str) -> None:
        """Open the achievements panel centered on ``achievement_id``."""
        try:
            self.achievements_panel.focus_node(str(achievement_id))
        except Exception:
            pass
        self.show_achievements()

    def _on_view_action(self, panel: Any, checked: bool) -> None:
        if panel is None:
            return
        try:
            if checked:
                panel.show_panel()
            else:
                panel.hide_panel()
        except Exception:
            pass
        self._sync_view_actions()

    def _on_terrain_lighting_toggled(self, checked: bool) -> None:
        self.world_view.set_terrain_lighting(checked)

    def _sync_terrain_action(self, enabled: bool) -> None:
        action = getattr(self, "_terrain_action", None)
        if action is None:
            return
        action.blockSignals(True)
        action.setChecked(bool(enabled))
        action.blockSignals(False)

    def toggle_terrain_lighting(self) -> None:
        """Toggle the lit 2.5D terrain renderer (H in the world view)."""
        self.world_view.toggle_terrain_lighting()

    # -- audio / options ------------------------------------------------------

    def set_audio(self, audio: Any, cache: Any = None) -> None:
        """Attach the audio manager and build the event/music bridge."""
        self.audio = audio
        self.audio_cache = cache
        self.options_panel.set_audio(audio)
        self.hud.set_audio(audio, self.show_options)
        if audio is None:
            return
        try:
            from minesim.ui.audio_bridge import AudioBridge

            bridge = AudioBridge(
                self.game,
                audio,
                world_view=self.world_view,
                content=getattr(self.game, "content", None),
            )
        except Exception:
            self.audio_bridge = None
            return
        self.audio_bridge = bridge
        self.hud.set_audio_bridge(bridge)
        self.game_loop.set_audio_bridge(bridge)
        bridge.set_paused(bool(getattr(self.game_loop, "paused", False)))
        self._maybe_show_audio_hint()

    def _maybe_show_audio_hint(self) -> None:
        """Show the one-time first-run audio hint."""
        settings = getattr(self.audio, "settings", None)
        if settings is None or bool(getattr(settings, "hint_shown", True)):
            return
        settings.hint_shown = True
        saver = getattr(settings, "save", None)
        if callable(saver):
            try:
                saver()
            except Exception:
                pass
        QTimer.singleShot(
            1200,
            lambda: self.toast_manager.show_message(
                "Sound", "Music is on. Press O to change the sound."
            ),
        )

    def show_options(self) -> None:
        """Show the options panel (O)."""
        self.options_panel.show_panel()
        self._sync_view_actions()

    def toggle_options(self) -> None:
        """Toggle the options panel (O)."""
        self.options_panel.toggle()
        self._sync_view_actions()

    def _toggle_mute(self) -> None:
        """Mute or unmute all audio (Ctrl+Shift+M)."""
        self.hud.toggle_mute()

    # -- menu bar (F10) -------------------------------------------------------

    def _build_menu_bar(self) -> None:
        menu_bar = QMenuBar(self)
        file_menu = QMenu("&File", self)
        new_action = file_menu.addAction("&New game…")
        new_action.setShortcut(QKeySequence("Ctrl+N"))
        new_action.triggered.connect(self._new_game)
        load_action = file_menu.addAction("&Load…")
        load_action.setShortcut(QKeySequence("Ctrl+O"))
        load_action.triggered.connect(self._load_game)
        save_action = file_menu.addAction("&Save")
        save_action.setShortcut(QKeySequence("Ctrl+S"))
        save_action.triggered.connect(self._save_game)
        export_replay_action = file_menu.addAction("&Export replay…")
        export_replay_action.setShortcut(QKeySequence("Ctrl+Shift+R"))
        export_replay_action.triggered.connect(self._export_replay)
        file_menu.addSeparator()
        quit_action = file_menu.addAction("&Quit")
        quit_action.setShortcut(QKeySequence("Ctrl+Q"))
        quit_action.triggered.connect(self.close)
        menu_bar.addMenu(file_menu)
        view_menu = QMenu("&View", self)
        self._editor_action = view_menu.addAction("&Editor")
        self._editor_action.setCheckable(True)
        self._editor_action.setShortcut(QKeySequence("Ctrl+E"))
        self._editor_action.setToolTip("Toggle editor (E when world focused, Ctrl+E anywhere)")
        self._editor_action.triggered.connect(
            lambda checked=False: self._on_view_action(self.editor_panel, checked)
        )
        self._api_action = view_menu.addAction("&Functions / API")
        self._api_action.setCheckable(True)
        self._api_action.setShortcut(QKeySequence("Ctrl+F"))
        self._api_action.setToolTip("Toggle API panel (F when world focused)")
        self._api_action.triggered.connect(
            lambda checked=False: self._on_view_action(self.api_panel, checked)
        )
        self._achievements_action = view_menu.addAction("&Achievements")
        self._achievements_action.setCheckable(True)
        self._achievements_action.setShortcut(QKeySequence("Ctrl+L"))
        self._achievements_action.setToolTip("Toggle achievements (L when world focused)")
        self._achievements_action.triggered.connect(
            lambda checked=False: self._on_view_action(self.achievements_panel, checked)
        )
        self._upgrades_action = view_menu.addAction("&Upgrades")
        self._upgrades_action.setCheckable(True)
        self._upgrades_action.setShortcut(QKeySequence("Ctrl+U"))
        self._upgrades_action.setToolTip("Toggle upgrades (U when world focused)")
        self._upgrades_action.triggered.connect(
            lambda checked=False: self._on_view_action(self.upgrades_panel, checked)
        )
        self._wardrobe_action = view_menu.addAction("&Wardrobe")
        self._wardrobe_action.setCheckable(True)
        self._wardrobe_action.setShortcut(QKeySequence("Ctrl+K"))
        self._wardrobe_action.setToolTip("Toggle wardrobe (K when world focused)")
        self._wardrobe_action.triggered.connect(
            lambda checked=False: self._on_view_action(self.wardrobe_panel, checked)
        )
        self._base_action = view_menu.addAction("&Base")
        self._base_action.setCheckable(True)
        self._base_action.setShortcut(QKeySequence("Ctrl+B"))
        self._base_action.setToolTip("Toggle base panel (B when world focused)")
        self._base_action.triggered.connect(
            lambda checked=False: self._on_view_action(self.base_panel, checked)
        )
        self._market_action = view_menu.addAction("&Market")
        self._market_action.setCheckable(True)
        self._market_action.setShortcut(QKeySequence("Ctrl+M"))
        self._market_action.setToolTip("Toggle market panel (M when world focused)")
        self._market_action.triggered.connect(
            lambda checked=False: self._on_view_action(self.market_panel, checked)
        )
        self._journal_action = view_menu.addAction("&Journal")
        self._journal_action.setCheckable(True)
        self._journal_action.setShortcut(QKeySequence("Ctrl+J"))
        self._journal_action.setToolTip("Toggle journal (J when world focused)")
        self._journal_action.triggered.connect(
            lambda checked=False: self._on_view_action(self.journal_panel, checked)
        )
        self._miners_action = view_menu.addAction("&Miners")
        self._miners_action.setCheckable(True)
        self._miners_action.setShortcut(QKeySequence("Ctrl+T"))
        self._miners_action.setToolTip("Toggle miners panel (T when world focused)")
        self._miners_action.triggered.connect(
            lambda checked=False: self._on_view_action(self.miners_panel, checked)
        )
        view_menu.addSeparator()
        self._options_action = view_menu.addAction("&Options…")
        self._options_action.setShortcut(QKeySequence("Ctrl+,"))
        self._options_action.setToolTip("Audio and other options (O when world focused)")
        self._options_action.triggered.connect(
            lambda checked=False: self._on_view_action(self.options_panel, checked)
        )
        view_menu.addSeparator()
        self._terrain_action = view_menu.addAction("Terrain &lighting")
        self._terrain_action.setCheckable(True)
        self._terrain_action.setChecked(bool(self.world_view.terrain_lighting))
        self._terrain_action.setToolTip("Toggle lit 2.5D terrain (H when world focused)")
        self._terrain_action.toggled.connect(self._on_terrain_lighting_toggled)
        self.world_view.terrain_lighting_changed.connect(self._sync_terrain_action)
        view_menu.addSeparator()
        self._showcase_action = view_menu.addAction("&Showcase mode")
        self._showcase_action.setCheckable(True)
        self._showcase_action.setShortcut(QKeySequence("F9"))
        self._showcase_action.setToolTip("Hide the UI for screenshots and clips (F9)")
        self._showcase_action.triggered.connect(self.toggle_showcase)
        self._photo_action = view_menu.addAction("&Photo mode")
        self._photo_action.setCheckable(True)
        self._photo_action.setShortcut(QKeySequence("P"))
        self._photo_action.setToolTip("Pause and free the camera (showcase mode)")
        self._photo_action.triggered.connect(self.toggle_photo_mode)
        preset_menu = view_menu.addMenu("Showcase &preset")
        for label, key in (
            ("Portrait 9:16 (1080x1920)", "portrait"),
            ("Widescreen 16:9 (1920x1080)", "landscape"),
        ):
            preset_action = preset_menu.addAction(label)
            preset_action.triggered.connect(
                lambda _checked=False, preset=key: self.set_showcase_preset(preset)
            )
        self._screenshot_action = view_menu.addAction("&Save screenshot")
        self._screenshot_action.setShortcut(QKeySequence("F12"))
        self._screenshot_action.triggered.connect(lambda: self.save_screenshot())
        self._screenshot_clean_action = view_menu.addAction("Save screenshot (&no UI)")
        self._screenshot_clean_action.setShortcut(QKeySequence("Ctrl+F12"))
        self._screenshot_clean_action.triggered.connect(lambda: self.save_screenshot(hide_ui=True))
        menu_bar.addMenu(view_menu)
        self._view_menu = view_menu
        self._build_help_menu(menu_bar)
        self.setMenuBar(menu_bar)
        self._file_menu = file_menu
        # F10 opens the File menu.
        self._f10_shortcut = QShortcut(QKeySequence(Qt.Key.Key_F10), self)
        self._f10_shortcut.activated.connect(self._open_file_menu)
        self._mute_shortcut = QShortcut(QKeySequence("Ctrl+Shift+M"), self)
        self._mute_shortcut.activated.connect(self._toggle_mute)
        self._sync_view_actions()

    def _build_help_menu(self, menu_bar: QMenuBar) -> None:
        """Add the Help menu with bug, feedback, project and About entries."""
        help_menu = QMenu("&Help", self)
        self._report_bug_action = help_menu.addAction("Report a bug")
        self._report_bug_action.setData(BUG_REPORT_URL)
        self._report_bug_action.triggered.connect(
            lambda _checked=False: self._open_url(BUG_REPORT_URL)
        )
        self._feedback_action = help_menu.addAction("Send feedback")
        self._feedback_action.setData(FEEDBACK_URL)
        self._feedback_action.triggered.connect(lambda _checked=False: self._open_url(FEEDBACK_URL))
        self._project_page_action = help_menu.addAction("Open the project page")
        self._project_page_action.setData(PROJECT_PAGE_URL)
        self._project_page_action.triggered.connect(
            lambda _checked=False: self._open_url(PROJECT_PAGE_URL)
        )
        help_menu.addSeparator()
        self._about_action = help_menu.addAction("About MineSim")
        self._about_action.triggered.connect(self.show_about)
        menu_bar.addMenu(help_menu)
        self._help_menu = help_menu

    def _open_url(self, url: str) -> None:
        """Open ``url`` in the user's browser."""
        QDesktopServices.openUrl(QUrl(url))

    def about_text(self) -> str:
        """Return the text shown in the About MineSim dialog."""
        seed = getattr(self.game, "seed", 0)
        return (
            f"MineSim {__version__}\n\n"
            "Automate a mining operation by writing real Python.\n\n"
            f"World seed: {seed}\n"
            "License: MIT\n\n"
            "Player scripts run in a separate subprocess with a restricted\n"
            "namespace. This is not a security sandbox: only run scripts you trust."
        )

    def show_about(self) -> None:
        """Show the About MineSim dialog with version, seed and license."""
        QMessageBox.about(self, "About MineSim", self.about_text())

    def _open_file_menu(self) -> None:
        menu = getattr(self, "_file_menu", None)
        if menu is not None:
            menu.menuAction().trigger()
            menu.show()

    # -- save / load / new ----------------------------------------------------

    def _autosave(self) -> None:
        """Autosave every 30 s of wall-clock time."""
        try:
            self.game.save()
        except Exception:
            pass

    def _save_game(self) -> None:
        try:
            path = self.game.save()
            self._notify(f"Saved to {path}")
        except Exception as exc:
            self._notify(f"Save failed: {exc}")

    def _load_game(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Load game", str(default_save_path().parent), "JSON (*.json)"
        )
        if not path:
            return
        try:
            self._switch_game(Game.load(path))
            self._notify(f"Loaded {path}")
        except Exception as exc:
            self._notify(f"Load failed: {exc}")

    def _new_game(self, seed: Any = None, *, ask: bool = True) -> None:
        """Start a new game, asking for a seed unless one is given."""
        if isinstance(seed, bool):
            seed = None
        if seed is None and ask:
            dialog = NewGameDialog(self, self.game.seed)
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            seed = dialog.seed()
            if seed is None:
                self._notify("The seed must be a whole number")
                return
        try:
            self._switch_game(Game.new(int(seed) if seed is not None else None))
            self._notify(f"New game started (seed {self.game.seed})")
        except Exception as exc:
            self._notify(f"New game failed: {exc}")

    def new_game(self, seed: int | None = None) -> None:
        """Public alias for :meth:`_new_game` (no dialog when ``seed`` is given)."""
        self._new_game(seed, ask=seed is None)

    def _export_replay(
        self,
        duration: int | None = None,
        path: str | Path | None = None,
    ) -> Path | None:
        """Write a replay of the next ``duration`` seconds from the current state."""
        from minesim.core.replay import Replay, ReplayAssignment

        if duration is None:
            seconds, accepted = QInputDialog.getInt(
                self,
                "Export replay",
                "Duration (seconds):",
                20,
                1,
                3600,
                1,
            )
            if not accepted:
                return None
            duration = int(seconds)
        scripts: dict[str, str] = {}
        try:
            for script_path in sorted(self.scripts_dir.glob("*.py")):
                try:
                    scripts[script_path.name] = script_path.read_text(encoding="utf-8")
                except OSError:
                    continue
        except OSError:
            pass
        assignments: list[ReplayAssignment] = []
        manager = self.manager
        if manager is not None:
            for miner_id, host in sorted(manager.hosts.items()):
                if not getattr(host, "is_running", False) or not getattr(host, "source", ""):
                    continue
                name = Path(str(getattr(host, "filename", "") or f"miner_{miner_id}.py")).name
                if not name.endswith(".py"):
                    name = f"{name or 'miner'}_{miner_id}.py"
                scripts.setdefault(name, str(host.source))
                assignments.append(
                    ReplayAssignment(miner_id=int(miner_id), script=name, start_tick=0)
                )
        target = Path(path) if path is not None else self._default_replay_path()
        try:
            replay = Replay.from_game(
                self.game,
                seconds=float(duration),
                scripts=scripts,
                assignments=assignments,
            )
            target = replay.write(target)
        except Exception as exc:
            self._notify(f"Replay export failed: {exc}")
            return None
        self._notify(f"Replay exported to {target}")
        return target

    export_replay = _export_replay

    def _default_replay_path(self) -> Path:
        folder = default_save_path().parent / "replays"
        return folder / f"replay_{self.game.seed}_{self.game.tick}.msreplay"

    # -- showcase / screenshots ----------------------------------------------

    def toggle_showcase(self, enabled: bool | None = None) -> bool:
        """Show or hide the showcase view (F9); return the new state."""
        if isinstance(enabled, bool) and enabled == self.showcase_mode:
            self._sync_showcase_action()
            return self.showcase_mode
        target = not self.showcase_mode if enabled is None else bool(enabled)
        if target:
            self._enter_showcase()
        else:
            self._leave_showcase()
        self._sync_showcase_action()
        return self.showcase_mode

    def _showcase_widgets(self) -> list[tuple[str, QWidget]]:
        widgets: list[tuple[str, QWidget]] = [
            ("hud", self.hud),
            ("editor", self.editor_panel),
            ("goals", self.goals_widget),
            ("tutorial", self.tutorial_overlay),
        ]
        seen = {id(widget) for _, widget in widgets}
        for name, panel in self.floating_panels.items():
            if panel is None or id(panel) in seen:
                continue
            widgets.append((name, panel))
            seen.add(id(panel))
        return widgets

    def _enter_showcase(self) -> None:
        self.showcase_mode = True
        self._showcase_restore = {}
        for name, widget in self._showcase_widgets():
            try:
                self._showcase_restore[name] = not bool(widget.isHidden())
                widget.hide()
            except Exception:
                pass
        try:
            self.menuBar().hide()
        except Exception:
            pass
        try:
            self.world_view.recenter_button.hide()
        except Exception:
            pass
        tutorial = getattr(self, "tutorial_overlay", None)
        if tutorial is not None:
            try:
                tutorial._sync_timer.stop()
                tutorial._pulse_timer.stop()
                tutorial.hide_step()
            except Exception:
                pass
        goals_timer = getattr(self, "_goals_timer", None)
        if goals_timer is not None:
            try:
                goals_timer.stop()
            except Exception:
                pass
        self.world_view.follow_miner = True
        reduce_motion = bool(getattr(self.world_view.effects.settings, "reduce_motion", False))
        self.world_view.set_cinematic(not reduce_motion)
        self.world_view.setFocus()
        self._layout_overlays()

    def _leave_showcase(self) -> None:
        self.showcase_mode = False
        self.photo_mode = False
        self._photo_action.setChecked(False)
        try:
            self.menuBar().show()
        except Exception:
            pass
        for name, widget in self._showcase_widgets():
            try:
                if self._showcase_restore.get(name):
                    widget.show()
                else:
                    widget.hide()
            except Exception:
                pass
        tutorial = getattr(self, "tutorial_overlay", None)
        if tutorial is not None:
            try:
                tutorial._sync_timer.start()
                tutorial.sync()
            except Exception:
                pass
        goals_timer = getattr(self, "_goals_timer", None)
        if goals_timer is not None:
            try:
                goals_timer.start()
            except Exception:
                pass
        self.world_view.set_cinematic(False)
        self.world_view.follow_miner = True
        self.world_view.setFocus()
        self._layout_overlays()

    def _sync_showcase_action(self) -> None:
        action = getattr(self, "_showcase_action", None)
        if action is not None:
            action.setChecked(bool(self.showcase_mode))
        action = getattr(self, "_photo_action", None)
        if action is not None:
            action.setChecked(bool(self.photo_mode))

    def set_showcase_preset(self, preset: str) -> tuple[int, int]:
        """Resize the window to a named showcase preset."""
        key = str(preset or "").strip().lower()
        size = SHOWCASE_PRESETS.get(key)
        if size is None:
            raise ValueError(f"unknown showcase preset: {preset!r}")
        self.resize(int(size[0]), int(size[1]))
        if not self.showcase_mode:
            self.toggle_showcase(True)
        return size

    def toggle_photo_mode(self, enabled: bool | None = None) -> bool:
        """Pause and free the camera (photo mode); requires showcase mode."""
        target = not self.photo_mode if enabled is None else bool(enabled)
        if target and not self.showcase_mode:
            self.toggle_showcase(True)
        self.photo_mode = target
        if target:
            self.world_view.follow_miner = False
            self.world_view.follow_selected = False
            self.game_loop.set_speed(0)
        else:
            self.world_view.follow_miner = True
            self.world_view.follow_selected = True
            if int(getattr(self.game_loop, "speed", 0) or 0) == 0:
                self.game_loop.set_speed(1)
        self._sync_showcase_action()
        return self.photo_mode

    def screenshot_path(self) -> Path:
        """Return the next screenshot path in the Pictures folder."""
        folder = self.screenshot_dir or default_pictures_dir()
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        self._screenshot_index += 1
        return folder / f"minesim_{stamp}_{self._screenshot_index:03d}.png"

    def save_screenshot(self, hide_ui: bool = False, path: str | Path | None = None) -> Path | None:
        """Grab the window and save a PNG; optionally hide the UI first."""
        target = Path(path) if path is not None else self.screenshot_path()
        restore_showcase = self.showcase_mode
        try:
            if hide_ui and not self.showcase_mode:
                self._enter_showcase()
            QApplication.processEvents()
            pixmap = self.grab()
            target.parent.mkdir(parents=True, exist_ok=True)
            if not pixmap.save(str(target), "PNG"):
                raise OSError(f"could not save screenshot to {target}")
        except Exception as exc:
            self._notify(f"Screenshot failed: {exc}")
            return None
        finally:
            if hide_ui and not restore_showcase and self.showcase_mode:
                self._leave_showcase()
                self._sync_showcase_action()
        self._notify(f"Screenshot saved to {target}")
        manager = getattr(self, "toast_manager", None)
        if manager is not None:
            try:
                manager.show_message("Screenshot saved", str(target))
            except Exception:
                pass
        return target

    capture_screenshot = save_screenshot

    # -- replay playback --------------------------------------------------------

    def start_replay(self, player: Any, ticks: int | None = None) -> None:
        """Show ``player``'s game and play it in lockstep with a Replay banner."""
        self.replay_player = player
        self.game_loop.stop()
        self._switch_game(player.game)
        self.game_loop.stop()
        if self.manager is not None:
            try:
                self.manager.set_game(player.game)
            except Exception:
                pass
        self.manager = player.manager
        self.script_manager = player.manager
        self.game_loop.set_manager(player.manager)
        try:
            self.editor_panel.set_manager(player.manager)
        except Exception:
            pass
        self._set_replay_read_only(True)
        self.replay_banner.setText("Replay")
        self.replay_banner.adjustSize()
        self.replay_banner.move(12, 12)
        self.replay_banner.show()
        self.replay_banner.raise_()
        self._replay_tick_hz = int(getattr(player.replay, "tick_hz", 10) or 10)
        self._replay_ticks_left = int(
            player.remaining if ticks is None else min(int(ticks), player.remaining)
        )
        self._replay_accumulator = 0.0
        self._replay_timer = QTimer(self)
        self._replay_timer.setInterval(16)
        self._replay_timer.timeout.connect(self._replay_frame)
        self._replay_timer.start()

    def _replay_frame(self) -> None:
        player = self.replay_player
        if player is None:
            return
        self._replay_accumulator += (1.0 / 60.0) * self._replay_tick_hz
        ticks = int(self._replay_accumulator)
        self._replay_accumulator -= ticks
        if ticks > 0:
            played = player.advance(ticks)
            self._replay_ticks_left -= played
        self.hud.refresh()
        self.world_view.update()
        if player.done or self._replay_ticks_left <= 0:
            self._replay_timer.stop()
            self.replay_banner.hide()

    def _set_replay_read_only(self, read_only: bool) -> None:
        editor = getattr(self.editor_panel, "code_editor", None)
        if editor is None:
            editor = getattr(self.editor_panel, "editor", None)
        if editor is not None:
            try:
                editor.setReadOnly(bool(read_only))
            except Exception:
                pass
        for name in ("run_button", "stop_button"):
            button = getattr(self.editor_panel, name, None)
            if button is not None:
                try:
                    button.setEnabled(not read_only)
                except Exception:
                    pass
        self._replay_read_only = bool(read_only)

    # -- switching games -------------------------------------------------------

    def _switch_game(self, game: Game) -> None:
        """Replace the active game and re-bind panels/toasts."""
        self.game_loop.stop()
        self.game = game
        self.game_loop.game = game
        self.game_loop.engine = game.engine
        self.hud.set_game(game)
        self.world_view.set_game(game)
        self.miners_panel.set_game(game)
        self.achievements_panel.set_game(game)
        self.upgrades_panel.set_game(game)
        self.wardrobe_panel.set_game(game)
        self.base_panel.set_game(game)
        self.market_panel.set_game(game)
        self.journal_panel.set_game(game)
        self.goals_widget.set_game(game)
        self.tutorial_overlay.set_game(game)
        self.options_panel.game = game
        self.toast_manager.set_game(game)
        self._subscribe_script_summaries()
        self.api_panel.set_game(game)
        if self.audio_bridge is not None:
            try:
                self.audio_bridge.set_game(game)
                self.audio_bridge.reset_combo()
            except Exception:
                pass
        if self.manager is not None:
            self.manager.set_game(game)
            try:
                self.host = self.manager.host(0) or self.manager.ensure_host(0)
            except Exception:
                self.host = None
            self.script_host = self.host
            self.editor_panel.set_manager(self.manager)
            self.miners_panel.set_manager(self.manager)
            if self.console_panel is not None:
                self.console_panel.set_manager(self.manager)
            self.game_loop.set_manager(self.manager)
            self._wire_miner_selection()
        else:
            self.editor_panel.set_game(game)
        self.world_view.update()
        self.hud.refresh()
        self._refresh_goals()
        QTimer.singleShot(0, self._layout_overlays)
        self.tutorial_overlay.start_if_new(game.is_new_game)
        self.game_loop.start()

    def _notify(self, message: str) -> None:
        self.statusBar().showMessage(message, 3000)

    # -- hotkeys ----------------------------------------------------------------------

    def _focus_allows_hotkeys(self) -> bool:
        """Return True only when the world view or HUD (or window) has focus."""
        from PySide6.QtWidgets import QApplication

        focused = QApplication.focusWidget()
        if focused is None:
            return True
        if isinstance(focused, (QPlainTextEdit, QTextEdit, QLineEdit)):
            return False
        # Any text widget (duck-typed) also blocks single keys.
        if hasattr(focused, "toPlainText") and hasattr(focused, "textCursor"):
            return False
        if focused is self:
            return True
        for panel in (
            getattr(self, "editor_panel", None),
            getattr(self, "api_panel", None),
            getattr(self, "achievements_panel", None),
            getattr(self, "upgrades_panel", None),
            getattr(self, "wardrobe_panel", None),
            getattr(self, "base_panel", None),
            getattr(self, "market_panel", None),
            getattr(self, "journal_panel", None),
            getattr(self, "miners_panel", None),
        ):
            if panel is not None:
                try:
                    if panel is focused or panel.isAncestorOf(focused):
                        return False
                except Exception:
                    pass
        options = getattr(self, "options_panel", None)
        if options is not None:
            try:
                if options is focused or options.isAncestorOf(focused):
                    return True
            except Exception:
                pass
        world_view = getattr(self, "world_view", None)
        hud = getattr(self, "hud", None)
        if world_view is not None and (focused is world_view or world_view.isAncestorOf(focused)):
            return True
        if hud is not None and (focused is hud or hud.isAncestorOf(focused)):
            return True
        if focused is getattr(self, "container", None):
            return True
        return False

    def _focus_is_text_widget(self) -> bool:
        from PySide6.QtWidgets import QApplication

        focused = QApplication.focusWidget()
        if focused is None:
            return False
        if isinstance(focused, (QPlainTextEdit, QTextEdit, QLineEdit)):
            return True
        return bool(hasattr(focused, "toPlainText") and hasattr(focused, "textCursor"))

    def _move_focus_to_world(self) -> None:
        world_view = getattr(self, "world_view", None)
        if world_view is not None:
            world_view.setFocus()

    def refresh(self) -> None:
        """Refresh the HUD, world view and fleet panel."""
        self.hud.refresh()
        self.world_view.update()
        self._refresh_goals()
        try:
            self.miners_panel.refresh()
        except Exception:
            pass
        try:
            self.editor_panel._sync_state()
        except Exception:
            pass
        try:
            self.api_panel.refresh()
        except Exception:
            pass

    def closeEvent(self, event: Any) -> None:  # noqa: N802 - Qt override name
        """Stop the script and game loop when the window closes; save the game."""
        for panel in (
            getattr(self, "editor_panel", None),
            getattr(self, "api_panel", None),
            getattr(self, "achievements_panel", None),
            getattr(self, "upgrades_panel", None),
            getattr(self, "wardrobe_panel", None),
            getattr(self, "base_panel", None),
            getattr(self, "market_panel", None),
            getattr(self, "journal_panel", None),
            getattr(self, "miners_panel", None),
        ):
            if panel is not None:
                try:
                    panel.save_geometry()
                except Exception:
                    pass
        try:
            self.game.save()
        except Exception:
            pass
        manager = getattr(self, "manager", None) or getattr(self, "script_manager", None)
        if manager is not None:
            try:
                manager.stop_all()
            except Exception:
                pass
        else:
            host = getattr(self, "host", None) or getattr(self, "script_host", None)
            if host is not None:
                try:
                    host.stop()
                except Exception:
                    pass
        bridge = getattr(self, "audio_bridge", None)
        if bridge is not None:
            try:
                bridge.close()
            except Exception:
                pass
        try:
            self.world_view.effects.close()
        except Exception:
            pass
        self.game_loop.stop()
        super().closeEvent(event)

    def keyPressEvent(self, event: Any) -> None:  # noqa: N802 - Qt override name
        """Hotkeys: E editor, F functions, B base, M market, Space/1-5 speed, C/G world."""
        key = event.key()
        modifiers = event.modifiers()
        try:
            from PySide6.QtCore import Qt as _Qt

            ctrl = _Qt.KeyboardModifier.ControlModifier
        except Exception:
            ctrl = event.modifiers()
        if modifiers & ctrl and key == Qt.Key.Key_R:
            try:
                self.editor_panel.run()
            except Exception:
                pass
            event.accept()
            return
        if modifiers & ctrl and key == Qt.Key.Key_Period:
            try:
                self.editor_panel.stop()
            except Exception:
                pass
            event.accept()
            return
        if (
            modifiers & ctrl
            and modifiers & Qt.KeyboardModifier.ShiftModifier
            and key == Qt.Key.Key_M
        ):
            self._toggle_mute()
            event.accept()
            return
        if key == Qt.Key.Key_Escape and self._focus_is_text_widget():
            self._move_focus_to_world()
            event.accept()
            return
        if key in _SINGLE_KEYS and not self._focus_allows_hotkeys():
            super().keyPressEvent(event)
            return
        if key == Qt.Key.Key_E:
            self.toggle_editor()
            event.accept()
            return
        if key == Qt.Key.Key_F:
            self.toggle_api_panel()
            event.accept()
            return
        if key == Qt.Key.Key_L:
            self.toggle_achievements()
            event.accept()
            return
        if key == Qt.Key.Key_U:
            self.toggle_upgrades()
            event.accept()
            return
        if key == Qt.Key.Key_K:
            self.toggle_wardrobe()
            event.accept()
            return
        if key == Qt.Key.Key_B:
            self.toggle_base()
            event.accept()
            return
        if key == Qt.Key.Key_M:
            self.toggle_market()
            event.accept()
            return
        if key == Qt.Key.Key_J:
            self.toggle_journal()
            event.accept()
            return
        if key == Qt.Key.Key_T:
            self.toggle_miners()
            event.accept()
            return
        if key == Qt.Key.Key_O:
            self.toggle_options()
            event.accept()
            return
        if key == Qt.Key.Key_F10:
            self._open_file_menu()
            event.accept()
            return
        if key == Qt.Key.Key_F9:
            self.toggle_showcase()
            event.accept()
            return
        if key == Qt.Key.Key_F12:
            self.save_screenshot(hide_ui=bool(modifiers & ctrl))
            event.accept()
            return
        if key == Qt.Key.Key_P and self.showcase_mode:
            self.toggle_photo_mode()
            event.accept()
            return
        if self.game_loop.handle_key(key):
            event.accept()
            return
        if key in (Qt.Key.Key_C, Qt.Key.Key_G, Qt.Key.Key_H):
            self.world_view.keyPressEvent(event)
            return
        super().keyPressEvent(event)
