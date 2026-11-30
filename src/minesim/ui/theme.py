"""Dark UI theme: named colors, monospace font and one stylesheet.

All UI colors and fonts live in this module (per AGENTS.md); other
UI modules import from here instead of hard-coding values.
"""

from __future__ import annotations

from typing import Any

__all__ = [
    "ACCENT",
    "ACCENT_PRESSED",
    "BACKGROUND",
    "BASE_BORDER",
    "BASE_LABEL",
    "BUTTON_BACKGROUND",
    "BUTTON_BORDER",
    "BUTTON_HOVER",
    "BUTTON_PRESSED",
    "BUTTON_TEXT",
    "COLORS",
    "CONSOLE_ERR",
    "CONSOLE_INFO",
    "CONSOLE_OUT",
    "COZY_DUST",
    "COZY_EMBER",
    "COZY_FIREFLY",
    "COZY_FIREFLY_GLOW",
    "COZY_GRADING",
    "COZY_HEADLAMP",
    "COZY_HEADLAMP_RGB",
    "COZY_LAMP",
    "COZY_LAMP_BRIGHT",
    "COZY_LAMP_BRIGHT_RGB",
    "COZY_LAMP_RGB",
    "COZY_RAIN",
    "COZY_RIPPLE",
    "COZY_SLEEPY",
    "COZY_SMOKE",
    "COZY_VIGNETTE",
    "COZY_WINDOW",
    "DISABLED_TEXT",
    "MINER_ID_COLORS",
    "ERROR",
    "EVENT_LABEL",
    "FONT_FAMILY",
    "FONT_SIZE",
    "GRID",
    "HIGHLIGHT_KEYWORD",
    "HIGHLIGHT_API",
    "HIGHLIGHT_BUILTIN",
    "HIGHLIGHT_CLASS",
    "HIGHLIGHT_COMMENT",
    "HIGHLIGHT_FUNCTION",
    "HIGHLIGHT_NUMBER",
    "HIGHLIGHT_STRING",
    "HUD_BACKGROUND",
    "HUD_SELECTED_BACKGROUND",
    "HUD_SELECTED_TEXT",
    "LOCKED_MARK",
    "MINER_BODY",
    "MINER_DETAIL",
    "MONOSPACE_FONT",
    "RECENTER_BACKGROUND",
    "RECENTER_TEXT",
    "RICH_VEIN",
    "RICH_VEIN_BORDER",
    "SLOW_ZONE",
    "SLOW_ZONE_BORDER",
    "STYLESHEET",
    "SYNTAX_API",
    "SYNTAX_BUILTIN",
    "SYNTAX_CLASS",
    "SYNTAX_COMMENT",
    "SYNTAX_FUNCTION",
    "SYNTAX_KEYWORD",
    "SYNTAX_NUMBER",
    "SYNTAX_STRING",
    "TEMPERATURE_COOL",
    "TEMPERATURE_HOT",
    "TEMPERATURE_WARM",
    "TEXT",
    "TEXT_DIM",
    "apply_theme",
    "dark_palette",
    "miner_badge_color",
    "temperature_color",
    "get_stylesheet",
]

COLORS: dict[str, str] = {
    "background": "#1e1e2e",
    "surface": "#2a2a3d",
    "hud_background": "#252535",
    "hud_selected_background": "#ffd166",
    "hud_selected_text": "#101018",
    "text": "#e6e6e6",
    "text_dim": "#9a9ab0",
    "disabled_text": "#6a6a7d",
    "accent": "#f2a541",
    "accent_pressed": "#d98a2b",
    "button_background": "#3a3a50",
    "button_border": "#555570",
    "button_hover": "#4a4a64",
    "button_pressed": "#2f2f42",
    "button_text": "#e6e6e6",
    "grid": "#3d3d52",
    "miner_body": "#ffd166",
    "miner_detail": "#1e1e2e",
    "base_border": "#f2a541",
    "base_label": "#f2a541",
    "locked_mark": "#101018",
    "recenter_background": "#3a3a50",
    "recenter_text": "#e6e6e6",
    "syntax_keyword": "#c792ea",
    "syntax_builtin": "#82aaff",
    "syntax_string": "#c3e88d",
    "syntax_comment": "#697098",
    "syntax_number": "#f78c6c",
    "syntax_function": "#ffcb6b",
    "syntax_class": "#ffcb6b",
    "syntax_api": "#f2a541",
    "console_out": "#e6e6e6",
    "console_err": "#f7768e",
    "console_info": "#7dcfff",
    "error": "#f7768e",
    "rich_vein": "#ffd166",
    "rich_vein_border": "#f2a541",
    "slow_zone": "#5b6b8c",
    "slow_zone_border": "#7dcfff",
    "event_label": "#e6e6e6",
    "temperature_cool": "#c3e88d",
    "temperature_warm": "#ffd166",
    "temperature_hot": "#f7768e",
    "cozy_lamp": "#ffd28c",
    "cozy_lamp_bright": "#ffe0a0",
    "cozy_headlamp": "#ffe8b4",
    "cozy_dust": "#ffe2b2",
    "cozy_firefly": "#d6ff96",
    "cozy_firefly_glow": "#aaff6e",
    "cozy_window": "#ffd88c",
    "cozy_smoke": "#aaaabc",
    "cozy_ember": "#ff8246",
    "cozy_rain": "#b9d6ff",
    "cozy_ripple": "#bedcff",
    "cozy_vignette": "#0c0812",
    "cozy_grading": "#ffecd6",
    "cozy_sleepy": "#d2e1ff",
}

BACKGROUND = COLORS["background"]
HUD_BACKGROUND = COLORS["hud_background"]
HUD_SELECTED_BACKGROUND = COLORS["hud_selected_background"]
HUD_SELECTED_TEXT = COLORS["hud_selected_text"]
TEXT = COLORS["text"]
TEXT_DIM = COLORS["text_dim"]
DISABLED_TEXT = COLORS["disabled_text"]
ACCENT = COLORS["accent"]
ACCENT_PRESSED = COLORS["accent_pressed"]
BUTTON_BACKGROUND = COLORS["button_background"]
BUTTON_BORDER = COLORS["button_border"]
BUTTON_HOVER = COLORS["button_hover"]
BUTTON_PRESSED = COLORS["button_pressed"]
BUTTON_TEXT = COLORS["button_text"]
GRID = COLORS["grid"]
MINER_BODY = COLORS["miner_body"]
MINER_DETAIL = COLORS["miner_detail"]
BASE_BORDER = COLORS["base_border"]
BASE_LABEL = COLORS["base_label"]
LOCKED_MARK = COLORS["locked_mark"]
RECENTER_BACKGROUND = COLORS["recenter_background"]
RECENTER_TEXT = COLORS["recenter_text"]
SYNTAX_KEYWORD = COLORS["syntax_keyword"]
SYNTAX_BUILTIN = COLORS["syntax_builtin"]
SYNTAX_STRING = COLORS["syntax_string"]
SYNTAX_COMMENT = COLORS["syntax_comment"]
SYNTAX_NUMBER = COLORS["syntax_number"]
SYNTAX_FUNCTION = COLORS["syntax_function"]
SYNTAX_CLASS = COLORS["syntax_class"]
SYNTAX_API = COLORS["syntax_api"]
HIGHLIGHT_KEYWORD = SYNTAX_KEYWORD
HIGHLIGHT_BUILTIN = SYNTAX_BUILTIN
HIGHLIGHT_STRING = SYNTAX_STRING
HIGHLIGHT_COMMENT = SYNTAX_COMMENT
HIGHLIGHT_NUMBER = SYNTAX_NUMBER
HIGHLIGHT_FUNCTION = SYNTAX_FUNCTION
HIGHLIGHT_CLASS = SYNTAX_CLASS
HIGHLIGHT_API = SYNTAX_API
CONSOLE_OUT = COLORS["console_out"]
CONSOLE_ERR = COLORS["console_err"]
CONSOLE_INFO = COLORS["console_info"]
ERROR = COLORS["error"]
RICH_VEIN = COLORS["rich_vein"]
RICH_VEIN_BORDER = COLORS["rich_vein_border"]
SLOW_ZONE = COLORS["slow_zone"]
SLOW_ZONE_BORDER = COLORS["slow_zone_border"]
EVENT_LABEL = COLORS["event_label"]
TEMPERATURE_COOL = COLORS["temperature_cool"]
TEMPERATURE_WARM = COLORS["temperature_warm"]
TEMPERATURE_HOT = COLORS["temperature_hot"]
COZY_LAMP = COLORS["cozy_lamp"]
COZY_LAMP_BRIGHT = COLORS["cozy_lamp_bright"]
COZY_HEADLAMP = COLORS["cozy_headlamp"]
COZY_DUST = COLORS["cozy_dust"]
COZY_FIREFLY = COLORS["cozy_firefly"]
COZY_FIREFLY_GLOW = COLORS["cozy_firefly_glow"]
COZY_WINDOW = COLORS["cozy_window"]
COZY_SMOKE = COLORS["cozy_smoke"]
COZY_EMBER = COLORS["cozy_ember"]
COZY_RAIN = COLORS["cozy_rain"]
COZY_RIPPLE = COLORS["cozy_ripple"]
COZY_VIGNETTE = COLORS["cozy_vignette"]
COZY_GRADING = COLORS["cozy_grading"]
COZY_SLEEPY = COLORS["cozy_sleepy"]
COZY_LAMP_RGB: tuple[int, int, int] = (255, 210, 140)
COZY_LAMP_BRIGHT_RGB: tuple[int, int, int] = (255, 224, 160)
COZY_HEADLAMP_RGB: tuple[int, int, int] = (255, 232, 180)

MINER_ID_COLORS: tuple[str, ...] = (
    "#f2a541",
    "#7dcfff",
    "#c3e88d",
    "#f7768e",
    "#c792ea",
    "#ffcb6b",
    "#82aaff",
    "#89ddff",
)


def miner_badge_color(miner_id: int) -> str:
    """Return the badge colour for ``miner_id`` (miner 0 has no badge)."""
    miner_id = int(miner_id)
    if miner_id <= 0:
        return MINER_BODY
    return MINER_ID_COLORS[(miner_id - 1) % len(MINER_ID_COLORS)]


def temperature_color(temperature: float) -> str:
    """Return the green-to-red colour for a temperature from 0 to 100."""
    value = max(0.0, min(100.0, float(temperature)))
    if value < 50.0:
        return TEMPERATURE_COOL
    if value < 80.0:
        return TEMPERATURE_WARM
    return TEMPERATURE_HOT


MONOSPACE_FONT = "Consolas, 'DejaVu Sans Mono', 'Liberation Mono', monospace"
FONT_FAMILY = MONOSPACE_FONT
FONT_SIZE = 11

STYLESHEET = f"""
QWidget {{
    background-color: {BACKGROUND};
    color: {TEXT};
    font-family: {MONOSPACE_FONT};
    font-size: {FONT_SIZE}px;
}}
QLabel {{
    background-color: transparent;
    color: {TEXT};
    font-family: {MONOSPACE_FONT};
}}
QPushButton {{
    background-color: {BUTTON_BACKGROUND};
    color: {BUTTON_TEXT};
    border: 1px solid {BUTTON_BORDER};
    border-radius: 4px;
    padding: 4px 10px;
    font-family: {MONOSPACE_FONT};
}}
QPushButton:hover {{
    background-color: {BUTTON_HOVER};
}}
QPushButton:pressed {{
    background-color: {BUTTON_PRESSED};
}}
QPushButton:checked {{
    background-color: {ACCENT};
    color: {BACKGROUND};
    border: 2px solid {TEXT};
    font-weight: bold;
}}
QPushButton:disabled {{
    color: {DISABLED_TEXT};
}}
QProgressBar {{
    background-color: {BUTTON_BACKGROUND};
    border: 1px solid {BUTTON_BORDER};
    border-radius: 3px;
    color: {TEXT};
    text-align: center;
}}
QProgressBar::chunk {{
    background-color: {ACCENT};
}}
QTableWidget {{
    background-color: {HUD_BACKGROUND};
    alternate-background-color: {BACKGROUND};
    gridline-color: {BUTTON_BORDER};
}}
QHeaderView::section {{
    background-color: {BUTTON_BACKGROUND};
    color: {TEXT};
    border: 1px solid {BUTTON_BORDER};
    padding: 3px;
}}
QTabWidget::pane {{
    border: 1px solid {BUTTON_BORDER};
}}
QTabBar::tab {{
    background-color: {BUTTON_BACKGROUND};
    color: {TEXT};
    border: 1px solid {BUTTON_BORDER};
    padding: 4px 10px;
}}
QTabBar::tab:selected {{
    background-color: {ACCENT};
    color: {BACKGROUND};
    font-weight: bold;
}}
"""


def get_stylesheet() -> str:
    """Return the global stylesheet."""
    return STYLESHEET


def dark_palette() -> Any:
    """Return a dark :class:`QPalette` for the application."""
    from PySide6.QtGui import QColor, QPalette

    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(BACKGROUND))
    palette.setColor(QPalette.WindowText, QColor(TEXT))
    palette.setColor(QPalette.Base, QColor(HUD_BACKGROUND))
    palette.setColor(QPalette.AlternateBase, QColor(BUTTON_BACKGROUND))
    palette.setColor(QPalette.Text, QColor(TEXT))
    palette.setColor(QPalette.Disabled, QPalette.Text, QColor(DISABLED_TEXT))
    palette.setColor(QPalette.Button, QColor(BUTTON_BACKGROUND))
    palette.setColor(QPalette.ButtonText, QColor(BUTTON_TEXT))
    palette.setColor(QPalette.Highlight, QColor(ACCENT))
    palette.setColor(QPalette.HighlightedText, QColor(MINER_DETAIL))
    return palette


def apply_theme(app: Any) -> None:
    """Apply the dark palette, font and stylesheet to ``app``."""
    from PySide6.QtGui import QFont

    app.setPalette(dark_palette())
    app.setStyleSheet(STYLESHEET)
    font = QFont()
    font.setFamily(FONT_FAMILY)
    font.setPointSize(FONT_SIZE)
    app.setFont(font)
