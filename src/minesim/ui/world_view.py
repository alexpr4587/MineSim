"""World view: QPainter rendering of the infinite tile world.

Tiles are rendered from a per-chunk :class:`QPixmap` cache (LRU,
about 200 chunks). The key includes the viewed layer, because every
layer has its own palettes, light level and mined delta. With terrain
lighting enabled it also includes the chunk versions of the chunk and
its eight neighbours, because normals depend on neighbouring heights.
With lighting disabled the flat renderer only keys on the chunk's own
version. The miner, the base and the underground shaft stations are
drawn as cached pixel-art sprites from the selected skin.
"""

from __future__ import annotations

import math
from collections import OrderedDict
from typing import Any

from PySide6.QtCore import QPointF, QRect, Qt, QTimer, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QMouseEvent,
    QPainter,
    QPen,
    QPixmap,
    QPolygonF,
    QWheelEvent,
)
from PySide6.QtWidgets import QPushButton, QWidget

from minesim.core.save import DEFAULT_SKIN
from minesim.ui.cozy.overlay import CozyOverlay
from minesim.ui.fx.system import EffectSystem
from minesim.ui.sprites import SpriteBook
from minesim.ui.terrain_shader import render_chunk
from minesim.ui.theme import (
    BACKGROUND,
    BASE_BORDER,
    BASE_LABEL,
    ERROR,
    EVENT_LABEL,
    FONT_FAMILY,
    GRID,
    LOCKED_MARK,
    MINER_BODY,
    MINER_DETAIL,
    RICH_VEIN,
    RICH_VEIN_BORDER,
    SLOW_ZONE,
    SLOW_ZONE_BORDER,
    miner_badge_color,
)

__all__ = ["CACHE_SIZE", "DEFAULT_TILE_PX", "MAX_TILE_PX", "MIN_TILE_PX", "WorldView"]

MIN_TILE_PX = 12
MAX_TILE_PX = 64
DEFAULT_TILE_PX = 24
CACHE_SIZE = 200
TERRAIN_LIGHTING_SETTING = "world/terrain_lighting"
LAYER_FADE_FRAMES = 19


def _get(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _resolve(*args: Any, **kwargs: Any) -> dict[str, Any]:
    """Resolve game/world/miner/content from flexible arguments."""
    game = kwargs.pop("game", None)
    world = kwargs.pop("world", None)
    miner = kwargs.pop("miner", None)
    content = kwargs.pop("content", None)
    engine = kwargs.pop("engine", None)
    progression_view = kwargs.pop("progression_view", None) or kwargs.pop("progression", None)
    parent = kwargs.pop("parent", None)
    for arg in args:
        if arg is None:
            continue
        if hasattr(arg, "tile_at") and hasattr(arg, "generator"):
            if world is None:
                world = arg
        elif hasattr(arg, "capacity") and hasattr(arg, "inventory") and hasattr(arg, "x"):
            if miner is None:
                miner = arg
        elif hasattr(arg, "config") and hasattr(arg, "ores"):
            if content is None:
                content = arg
        elif hasattr(arg, "is_ore_unlocked"):
            if progression_view is None:
                progression_view = arg
        elif hasattr(arg, "miner") and hasattr(arg, "world"):
            if engine is None:
                engine = arg
            if game is None:
                game = arg
        elif hasattr(arg, "world") and hasattr(arg, "miner"):
            if game is None:
                game = arg
        elif hasattr(arg, "world") and hasattr(arg, "engine"):
            if game is None:
                game = arg
    if game is not None:
        if engine is None:
            engine = _get(game, "engine")
        if world is None:
            world = _get(game, "world")
        if miner is None:
            miner = _get(game, "miner")
        if content is None:
            content = _get(game, "content")
        if progression_view is None:
            progression_view = _get(game, "progression") or _get(game, "progression_view")
    if engine is not None:
        if world is None:
            world = _get(engine, "world")
        if miner is None:
            miner = _get(engine, "miner")
        if content is None:
            content = _get(engine, "content")
        if progression_view is None:
            progression_view = (
                _get(engine, "progression_view")
                or _get(engine, "progression")
                or _get(engine, "view")
            )
    if world is not None and content is None:
        content = _get(world, "content")
    if kwargs:
        raise TypeError(f"unexpected arguments: {sorted(kwargs)}")
    return {
        "game": game,
        "world": world,
        "miner": miner,
        "content": content,
        "engine": engine,
        "progression_view": progression_view,
        "parent": parent,
    }


class WorldView(QWidget):
    """Draws the tiles around a camera center with QPainter only."""

    terrain_lighting_changed = Signal(bool)
    selected_miner_changed = Signal(int)
    follow_selected_changed = Signal(bool)
    viewed_layer_changed = Signal(int)
    weather_changed = Signal(str)

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        tile_px_arg = kwargs.pop("tile_px", None)
        sprite_book_arg = kwargs.pop("sprite_book", None)
        asset_dir = kwargs.pop("asset_dir", None)
        resolved = _resolve(*args, **kwargs)
        super().__init__(resolved["parent"])
        self.game = resolved["game"]
        self.world = resolved["world"]
        self.miner = resolved["miner"]
        self.content = resolved["content"]
        self.engine = resolved["engine"]
        self.progression_view = resolved["progression_view"]
        self.sprite_book = sprite_book_arg
        if self.sprite_book is None and self.content is not None:
            self.sprite_book = SpriteBook(self.content, asset_dir=asset_dir)
        self.tile_px: int = int(tile_px_arg) if tile_px_arg is not None else DEFAULT_TILE_PX
        self.tile_px = max(MIN_TILE_PX, min(MAX_TILE_PX, int(self.tile_px)))
        self.follow_miner: bool = True
        self.follow_selected: bool = True
        self.selected_miner_id: int = 0
        self.cinematic: bool = False
        self._cinematic_base_tile_px: int | None = None
        self._cinematic_frames: int = 0
        self.viewed_layer: int = self._miner_layer(self.miner)
        self._fade_alpha: float = 0.0
        self.show_grid: bool = False
        self.terrain_lighting: bool = self._load_terrain_lighting()
        self._pixmap_cache: OrderedDict[tuple[Any, ...], QPixmap] = OrderedDict()
        self.pixmap_cache = self._pixmap_cache
        self.cache_size: int = CACHE_SIZE
        self.chunks_built: int = 0
        self.rebuild_count: int = 0
        self._panning: bool = False
        self._last_mouse_pos: Any = None
        miner_pos = self._miner_tile_center()
        self.camera_x: float = miner_pos[0]
        self.camera_y: float = miner_pos[1]
        self._visual_x: float = miner_pos[0]
        self._visual_y: float = miner_pos[1]
        self.effects = EffectSystem(self.game, world_view=self)
        self.cozy = CozyOverlay(self)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.recenter_button = QPushButton("Recenter (C)", self)
        self.recenter_button.setVisible(False)
        self.recenter_button.clicked.connect(self.recenter)
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(16)
        self._anim_timer.timeout.connect(self._advance_visual)
        self._anim_timer.start()
        self._position_recenter_button()

    # -- aliases / properties ------------------------------------------------

    @property
    def tile_size(self) -> int:
        """Alias for :attr:`tile_px`."""
        return self.tile_px

    @tile_size.setter
    def tile_size(self, value: int) -> None:
        self.set_tile_px(value)

    @property
    def following(self) -> bool:
        """Alias for :attr:`follow_miner`."""
        return self.follow_miner

    @following.setter
    def following(self, value: bool) -> None:
        self.follow_miner = bool(value)

    @property
    def selected_miner(self) -> int:
        """The id of the selected miner."""
        return self.selected_miner_id

    @selected_miner.setter
    def selected_miner(self, miner_id: int) -> None:
        self.select_miner(miner_id)

    @property
    def grid_visible(self) -> bool:
        """Alias for :attr:`show_grid`."""
        return self.show_grid

    @grid_visible.setter
    def grid_visible(self, value: bool) -> None:
        self.show_grid = bool(value)
        self.update()

    @property
    def lighting_enabled(self) -> bool:
        """Whether the lit 2.5D terrain renderer is active."""
        return self.terrain_lighting

    @lighting_enabled.setter
    def lighting_enabled(self, value: bool) -> None:
        self.set_terrain_lighting(value)

    @property
    def camera(self) -> tuple[float, float]:
        """The camera center in tile coordinates."""
        return (self.camera_x, self.camera_y)

    @camera.setter
    def camera(self, value: tuple[float, float]) -> None:
        self.set_camera(value[0], value[1])

    @property
    def events(self) -> Any:
        """The game event bus, if any."""
        if self.game is not None:
            return _get(self.game, "events") or _get(self.game, "event_bus")
        if self.engine is not None:
            return _get(self.engine, "events")
        return None

    # -- helpers ---------------------------------------------------------------

    def _tick(self) -> int:
        if self.game is not None:
            tick = _get(self.game, "tick")
            if tick is not None:
                return int(tick)
        if self.engine is not None:
            return int(_get(self.engine, "tick", 0) or 0)
        return 0

    def _chunk_size(self) -> int:
        size = _get(self.world, "chunk_size")
        if size:
            return int(size)
        config = _get(self.content, "config")
        size = _get(config, "chunk_size")
        return int(size) if size else 16

    def _miner_tile_center(self) -> tuple[float, float]:
        if self.miner is None:
            return (0.5, 0.5)
        return (float(self.miner.x) + 0.5, float(self.miner.y) + 0.5)

    def _miners(self) -> list[Any]:
        """Every miner in the fleet, in increasing id order."""
        engine = self.engine
        miners = _get(engine, "miners")
        if isinstance(miners, dict) and miners:
            return [miners[miner_id] for miner_id in sorted(miners)]
        return [self.miner] if self.miner is not None else []

    @property
    def miners(self) -> list[Any]:
        """The miners this view draws."""
        return self._miners()

    def _miner_by_id(self, miner_id: int) -> Any:
        for miner in self._miners():
            if int(_get(miner, "id", 0) or 0) == int(miner_id):
                return miner
        return None

    def _miner_center(self, miner: Any) -> tuple[float, float]:
        miner_id = int(_get(miner, "id", 0) or 0)
        if miner_id == 0:
            return (self._visual_x, self._visual_y)
        return (float(_get(miner, "x", 0) or 0) + 0.5, float(_get(miner, "y", 0) or 0) + 0.5)

    # -- layers -----------------------------------------------------------------

    def _miner_layer(self, miner: Any = None) -> int:
        """Return the layer of ``miner`` (the selected miner by default)."""
        target = miner if miner is not None else self.miner
        return int(_get(target, "layer", 0) or 0)

    def _max_layer(self) -> int:
        """Return the deepest layer defined by the content."""
        layers = _get(self.content, "layers", None)
        if isinstance(layers, dict) and layers:
            return max(int(index) for index in layers)
        return 3

    def _clamp_layer(self, layer: int) -> int:
        return max(0, min(self._max_layer(), int(layer)))

    def layer_name(self, layer: int | None = None) -> str:
        """Return the display name of ``layer`` (the viewed layer by default)."""
        index = self.viewed_layer if layer is None else int(layer)
        layer_def = None
        getter = _get(self.content, "get_layer")
        if callable(getter):
            try:
                layer_def = getter(index)
            except Exception:
                layer_def = None
        if layer_def is None:
            layers = _get(self.content, "layers", None)
            if isinstance(layers, dict):
                layer_def = layers.get(index)
        name = _get(layer_def, "name")
        return str(name) if name else f"Layer {index}"

    def _begin_layer_transition(self) -> None:
        """Start the 300 ms fade used when the followed miner changes layer."""
        self._fade_alpha = 1.0

    def finish_layer_transition(self) -> None:
        """Clear a running layer fade (used by snapshot tools and tests)."""
        self._fade_alpha = 0.0
        self.update()

    def _apply_viewed_layer(self, layer: int, *, transition: bool = True) -> None:
        target = self._clamp_layer(layer)
        if target == self.viewed_layer:
            return
        self.viewed_layer = target
        self.clear_cache()
        if transition:
            self._begin_layer_transition()
        self.viewed_layer_changed.emit(target)
        self.update()

    def set_viewed_layer(self, layer: int) -> None:
        """Show ``layer`` without following the selected miner's layer."""
        self._apply_viewed_layer(layer, transition=False)

    def change_viewed_layer(self, step: int) -> int:
        """Change the viewed layer by ``step`` and return the new layer."""
        self._apply_viewed_layer(self.viewed_layer + int(step), transition=False)
        return self.viewed_layer

    def _sync_viewed_layer_from_miner(self) -> None:
        """Follow the selected miner's layer while ``Follow selected`` is on."""
        if not self.follow_selected:
            return
        miner = self._miner_by_id(self.selected_miner_id)
        if miner is None:
            miner = self.miner
        layer = self._miner_layer(miner)
        if layer != self.viewed_layer:
            self._apply_viewed_layer(layer, transition=True)

    def select_miner(self, miner_id: int) -> None:
        """Select ``miner_id`` and optionally move the camera onto it."""
        miner_id = int(miner_id)
        miner = self._miner_by_id(miner_id)
        if miner is None:
            return
        changed = miner_id != self.selected_miner_id
        self.selected_miner_id = miner_id
        self._sync_viewed_layer_from_miner()
        if self.follow_selected:
            center_x, center_y = self._miner_center(miner)
            if miner_id == 0:
                self._visual_x, self._visual_y = center_x, center_y
            if self.follow_miner:
                self.camera_x, self.camera_y = center_x, center_y
                self._update_recenter_visibility()
        if changed:
            self.selected_miner_changed.emit(miner_id)
        self.update()

    def set_follow_selected(self, enabled: bool) -> None:
        """Enable or disable the camera following the selected miner."""
        enabled = bool(enabled)
        changed = enabled != self.follow_selected
        self.follow_selected = enabled
        if enabled:
            miner = self._miner_by_id(self.selected_miner_id)
            if miner is not None:
                self.select_miner(self.selected_miner_id)
        if changed:
            self.follow_selected_changed.emit(enabled)
        self.update()

    def miner_at_screen(self, sx: float, sy: float) -> int | None:
        """Return the id of the miner under a widget pixel, if any."""
        if not self._miners():
            return None
        threshold = max(8.0, self.tile_px * 0.6)
        best_id: int | None = None
        best_distance = threshold
        for miner in reversed(self._miners()):
            center_x, center_y = self._miner_center(miner)
            px, py = self.world_to_screen(center_x, center_y)
            distance = math.hypot(float(sx) - px, float(sy) - py)
            if distance <= best_distance:
                best_distance = distance
                best_id = int(_get(miner, "id", 0) or 0)
        return best_id

    def set_game(self, game: Any) -> None:
        """Re-bind this view to ``game`` (world, miner, content and sprites)."""
        self.game = game
        self.world = _get(game, "world")
        self.miner = _get(game, "miner")
        self.content = _get(game, "content")
        self.engine = _get(game, "engine")
        self.progression_view = _get(game, "progression") or _get(game, "progression_view")
        self.sprite_book = SpriteBook(self.content) if self.content is not None else None
        self.clear_cache()
        self.finish_layer_transition()
        self.snap_visual_to_miner()
        if self._miner_by_id(self.selected_miner_id) is None:
            self.selected_miner_id = 0
        self.viewed_layer = self._clamp_layer(self._miner_layer(self.miner))
        self.effects.set_game(game)
        self.cozy.set_game(game)
        self.update()

    def _selected_skin(self) -> str:
        skin = _get(self.game, "selected_skin")
        if skin:
            return str(skin)
        return DEFAULT_SKIN

    def _sprite_direction(self, miner: Any = None) -> str:
        facing = _get(miner if miner is not None else self.miner, "facing")
        name = getattr(facing, "name", None)
        key = str(name or facing or "north").lower()
        return {
            "south": "down",
            "north": "up",
            "west": "left",
            "east": "right",
        }.get(key, "down")

    def _active_command(self, miner: Any = None) -> Any:
        target = miner if miner is not None else self.miner
        entry = _get(target, "active")
        command = _get(entry, "command")
        if command is not None:
            return command
        engine = self.engine
        command = _get(engine, "active_command")
        if command is not None:
            return command
        entry = _get(engine, "_active")
        return _get(entry, "command")

    def _animation_state(self, miner: Any = None) -> tuple[str, int, bool]:
        """Return ``(animation, frame, is_active)`` for the current situtation."""
        command = self._active_command(miner)
        name = type(command).__name__ if command is not None else ""
        tick = self._tick()
        if name == "Move":
            return ("walk", (tick // 2) % 2, True)
        if name == "Mine":
            return ("mine", (tick // 2) % 2, True)
        return ("walk", 0, False)

    def miner_pixmap(self, miner: Any = None) -> QPixmap | None:
        """Return the pixmap for ``miner`` (miner 0 by default)."""
        if self.sprite_book is None:
            return None
        animation, frame, _ = self._animation_state(miner)
        return self.sprite_book.miner_pixmap(
            self._selected_skin(),
            self._sprite_direction(miner),
            animation,
            frame,
            self.tile_px,
        )

    def _is_locked(self, ore_id: str) -> bool:
        view = self.progression_view
        if view is None and self.game is not None:
            view = _get(self.game, "progression")
        if view is None and self.engine is not None:
            view = _get(self.engine, "progression_view")
        checker = _get(view, "is_ore_unlocked")
        if callable(checker):
            return not bool(checker(ore_id))
        return False

    def _ore_color(self, ore_id: str) -> QColor:
        ore = None
        if self.content is not None:
            try:
                ore = self.content.get_ore(ore_id)
            except Exception:
                ore = None
        if ore is not None:
            return QColor(str(ore.color))
        return QColor(BACKGROUND)

    def _floor_color(self, biome_id: str) -> QColor:
        biome = None
        if self.content is not None:
            try:
                biome = self.content.get_biome(biome_id)
            except Exception:
                biome = None
        if biome is not None:
            return QColor(str(biome.floor_color))
        return QColor(BACKGROUND)

    def _load_terrain_lighting(self) -> bool:
        """Read the persisted terrain-lighting setting (default on)."""
        try:
            from minesim.ui.floating_panel import ensure_settings_names

            value = ensure_settings_names().value(TERRAIN_LIGHTING_SETTING, True)
        except Exception:
            return True
        if isinstance(value, str):
            return value.strip().lower() not in ("false", "0", "no", "off")
        return bool(value)

    def set_terrain_lighting(self, enabled: bool, *, persist: bool = True) -> None:
        """Enable or disable the lit terrain renderer."""
        enabled = bool(enabled)
        changed = enabled != self.terrain_lighting
        self.terrain_lighting = enabled
        if persist:
            try:
                from minesim.ui.floating_panel import ensure_settings_names

                settings = ensure_settings_names()
                settings.setValue(TERRAIN_LIGHTING_SETTING, enabled)
                settings.sync()
            except Exception:
                pass
        if changed:
            self.clear_cache()
            try:
                self.terrain_lighting_changed.emit(enabled)
            except Exception:
                pass
            self.update()

    def toggle_terrain_lighting(self) -> None:
        """Toggle lit terrain (H when the world view has focus)."""
        self.set_terrain_lighting(not self.terrain_lighting)

    def set_time_override(self, phase: str | None) -> None:
        """Force a named time of day (used by screenshots)."""
        self.cozy.set_time_override(phase)
        self.update()

    def set_weather_override(self, kind: str | None) -> None:
        """Force the surface weather (used by screenshots)."""
        self.cozy.set_weather_override(kind)
        self.update()

    def set_cozy_settings(self, settings: Any) -> None:
        """Apply cozy-look options to the overlay."""
        self.cozy.apply_settings(settings)
        self.update()

    # -- camera / zoom / grid ----------------------------------------------------

    def set_tile_px(self, value: int) -> None:
        """Set the tile size in pixels, clamped to [12, 64]."""
        self.tile_px = max(MIN_TILE_PX, min(MAX_TILE_PX, int(value)))
        self.update()

    def set_zoom(self, value: int) -> None:
        """Alias for :meth:`set_tile_px`."""
        self.set_tile_px(value)

    def zoom_by(self, steps: int) -> None:
        """Zoom by ``steps`` tile-pixel increments, clamped."""
        self.set_tile_px(self.tile_px + int(steps))

    def set_camera(self, x: float, y: float) -> None:
        """Move the camera center to tile coordinates ``(x, y)``."""
        self.camera_x = float(x)
        self.camera_y = float(y)
        self.update()

    def set_camera_center(self, x: float, y: float) -> None:
        """Alias for :meth:`set_camera`."""
        self.set_camera(x, y)

    def pan_by(self, dx_tiles: float, dy_tiles: float) -> None:
        """Pan the camera by tile offsets and stop following the selection."""
        self.follow_miner = False
        if self.follow_selected:
            self.follow_selected = False
            self.follow_selected_changed.emit(False)
        self.camera_x += float(dx_tiles)
        self.camera_y += float(dy_tiles)
        self._update_recenter_visibility()
        self.update()

    def pan(self, dx_tiles: float, dy_tiles: float) -> None:
        """Alias for :meth:`pan_by`."""
        self.pan_by(dx_tiles, dy_tiles)

    def center_on_miner(self) -> None:
        """Center the camera on miner 0 and resume following the selection."""
        self.follow_miner = True
        if self.selected_miner_id != 0:
            self.selected_miner_id = 0
            self.selected_miner_changed.emit(0)
        if not self.follow_selected:
            self.follow_selected = True
            self.follow_selected_changed.emit(True)
        self.snap_visual_to_miner()
        self.camera_x, self.camera_y = self._visual_x, self._visual_y
        self._update_recenter_visibility()
        self.update()

    def recenter(self) -> None:
        """Alias for :meth:`center_on_miner`."""
        self.center_on_miner()

    def set_show_grid(self, visible: bool) -> None:
        """Show or hide the tile grid."""
        self.show_grid = bool(visible)
        self.update()

    def toggle_grid(self) -> None:
        """Toggle the tile grid."""
        self.set_show_grid(not self.show_grid)

    def snap_visual_to_miner(self) -> None:
        """Snap the interpolated miner position to the miner tile."""
        self._visual_x, self._visual_y = self._miner_tile_center()

    def miner_visual_position(self) -> tuple[float, float]:
        """Return the interpolated miner center in tile coordinates."""
        return (self._visual_x, self._visual_y)

    def visual_position(self) -> tuple[float, float]:
        """Alias for :meth:`miner_visual_position`."""
        return self.miner_visual_position()

    def world_to_screen(self, wx: float, wy: float) -> tuple[float, float]:
        """Convert tile coordinates to widget pixel coordinates."""
        return (
            self.width() / 2.0 + (float(wx) - self.camera_x) * self.tile_px,
            self.height() / 2.0 + (float(wy) - self.camera_y) * self.tile_px,
        )

    def screen_to_world(self, sx: float, sy: float) -> tuple[float, float]:
        """Convert widget pixel coordinates to tile coordinates."""
        return (
            self.camera_x + (float(sx) - self.width() / 2.0) / self.tile_px,
            self.camera_y + (float(sy) - self.height() / 2.0) / self.tile_px,
        )

    def visible_tiles(self) -> tuple[int, int, int, int]:
        """Return ``(x0, y0, x1, y1)`` visible tile range (x1/y1 exclusive)."""
        half_w = self.width() / (2.0 * self.tile_px)
        half_h = self.height() / (2.0 * self.tile_px)
        x0 = int(self.camera_x - half_w) - 1
        y0 = int(self.camera_y - half_h) - 1
        x1 = int(self.camera_x + half_w) + 2
        y1 = int(self.camera_y + half_h) + 2
        return (x0, y0, x1, y1)

    def visible_chunk_range(self) -> tuple[int, int, int, int]:
        """Return ``(cx0, cy0, cx1, cy1)`` visible chunk range (exclusive end)."""
        x0, y0, x1, y1 = self.visible_tiles()
        size = self._chunk_size()
        return (x0 // size, y0 // size, (x1 - 1) // size + 1, (y1 - 1) // size + 1)

    # -- chunk pixmap cache -------------------------------------------------------

    def _chunk_version(self, cx: int, cy: int) -> int:
        getter = _get(self.world, "chunk_version")
        if callable(getter):
            try:
                return int(getter(cx, cy, self.viewed_layer))
            except TypeError:
                return int(getter(cx, cy))
        return 0

    def _version_signature(self, cx: int, cy: int) -> tuple[int, ...]:
        """Return the cache version signature for chunk ``(cx, cy)``.

        Lit terrain derives normals from the neighbouring heights, so
        the signature includes the versions of all eight neighbours.
        """
        if not self.terrain_lighting:
            return (self._chunk_version(cx, cy),)
        return tuple(
            self._chunk_version(cx + dx, cy + dy) for dy in (-1, 0, 1) for dx in (-1, 0, 1)
        )

    def clear_cache(self) -> None:
        """Drop all cached chunk pixmaps."""
        self._pixmap_cache.clear()

    def get_chunk_pixmap(self, cx: int, cy: int) -> QPixmap:
        """Return the cached pixmap for chunk ``(cx, cy)``, building if needed."""
        version = self._version_signature(cx, cy)
        key = (cx, cy, self.viewed_layer, version, self.tile_px, self.terrain_lighting)
        cached = self._pixmap_cache.get(key)
        if cached is not None:
            self._pixmap_cache.move_to_end(key)
            return cached
        pixmap = self._build_chunk_pixmap(cx, cy)
        self._pixmap_cache[key] = pixmap
        self._pixmap_cache.move_to_end(key)
        while len(self._pixmap_cache) > self.cache_size:
            self._pixmap_cache.popitem(last=False)
        return pixmap

    def _chunk_rows(self, cx: int, cy: int, tick: int) -> Any:
        chunk_tiles = _get(self.world, "chunk_tiles")
        if callable(chunk_tiles):
            try:
                return chunk_tiles(cx, cy, tick, self.viewed_layer)
            except TypeError:
                try:
                    return chunk_tiles(cx, cy, tick)
                except TypeError:
                    return chunk_tiles(cx, cy)
        return None

    def _tile_at(self, rows: Any, cx: int, cy: int, dx: int, dy: int, tick: int) -> Any:
        if rows is not None:
            return rows[dy][dx]
        size = self._chunk_size()
        return self.world.tile_at(cx * size + dx, cy * size + dy, tick, layer=self.viewed_layer)

    def _draw_locked_marks(self, painter: QPainter, rows: Any, cx: int, cy: int, tick: int) -> None:
        size = self._chunk_size()
        tile_px = self.tile_px
        if tile_px < 14:
            return
        painter.setPen(QColor(LOCKED_MARK))
        font = QFont(FONT_FAMILY)
        font.setBold(True)
        font.setPointSize(max(8, tile_px // 2))
        painter.setFont(font)
        for dy in range(size):
            for dx in range(size):
                tile = self._tile_at(rows, cx, cy, dx, dy, tick)
                if tile.ore_id is None or not self._is_locked(tile.ore_id):
                    continue
                painter.drawText(
                    dx * tile_px,
                    dy * tile_px,
                    tile_px,
                    tile_px,
                    Qt.AlignmentFlag.AlignCenter,
                    "?",
                )

    def _build_lit_chunk_pixmap(self, cx: int, cy: int) -> QPixmap:
        """Render one chunk with the lit terrain shader."""
        size = self._chunk_size()
        tile_px = self.tile_px
        tick = self._tick()
        image = render_chunk(
            self.world,
            cx,
            cy,
            tick,
            content=self.content,
            layer=self.viewed_layer,
            is_locked=self._is_locked,
        )
        pixmap = QPixmap.fromImage(image).scaled(
            size * tile_px,
            size * tile_px,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.FastTransformation,
        )
        rows = self._chunk_rows(cx, cy, tick)
        painter = QPainter(pixmap)
        try:
            self._draw_locked_marks(painter, rows, cx, cy, tick)
        finally:
            painter.end()
        return pixmap

    def _build_chunk_pixmap(self, cx: int, cy: int) -> QPixmap:
        """Render one chunk into a new pixmap and count the rebuild."""
        if self.terrain_lighting and self.world is not None:
            pixmap = self._build_lit_chunk_pixmap(cx, cy)
            self.chunks_built += 1
            self.rebuild_count += 1
            return pixmap
        pixmap = self._build_flat_chunk_pixmap(cx, cy)
        self.chunks_built += 1
        self.rebuild_count += 1
        return pixmap

    def _build_flat_chunk_pixmap(self, cx: int, cy: int) -> QPixmap:
        """Render one chunk with the original flat tile renderer."""
        size = self._chunk_size()
        tile_px = self.tile_px
        pixmap = QPixmap(size * tile_px, size * tile_px)
        pixmap.fill(QColor(BACKGROUND))
        painter = QPainter(pixmap)
        try:
            tick = self._tick()
            rows: Any = None
            chunk_tiles = _get(self.world, "chunk_tiles")
            if callable(chunk_tiles):
                try:
                    rows = chunk_tiles(cx, cy, tick, self.viewed_layer)
                except TypeError:
                    try:
                        rows = chunk_tiles(cx, cy, tick)
                    except TypeError:
                        rows = chunk_tiles(cx, cy)
            for dy in range(size):
                for dx in range(size):
                    if rows is not None:
                        tile = rows[dy][dx]
                    else:
                        tile = self.world.tile_at(
                            cx * size + dx, cy * size + dy, tick, layer=self.viewed_layer
                        )
                    rect_x, rect_y = dx * tile_px, dy * tile_px
                    floor = self._floor_color(tile.biome_id)
                    if tile.depleted:
                        floor = floor.darker(160)
                    if tile.ore_id is None:
                        painter.fillRect(rect_x, rect_y, tile_px, tile_px, floor)
                    elif self._is_locked(tile.ore_id):
                        painter.fillRect(rect_x, rect_y, tile_px, tile_px, floor)
                        if tile_px >= 14:
                            painter.setPen(QColor(LOCKED_MARK))
                            font = QFont(FONT_FAMILY)
                            font.setBold(True)
                            font.setPointSize(max(8, tile_px // 2))
                            painter.setFont(font)
                            painter.drawText(
                                rect_x, rect_y, tile_px, tile_px, Qt.AlignmentFlag.AlignCenter, "?"
                            )
                    else:
                        painter.fillRect(rect_x, rect_y, tile_px, tile_px, floor)
                        margin = max(1, tile_px // 8)
                        painter.fillRect(
                            rect_x + margin,
                            rect_y + margin,
                            tile_px - 2 * margin,
                            tile_px - 2 * margin,
                            self._ore_color(tile.ore_id),
                        )
        finally:
            painter.end()
        return pixmap

    def build_chunk_pixmap(self, cx: int, cy: int) -> QPixmap:
        """Alias for :meth:`_build_chunk_pixmap`."""
        return self._build_chunk_pixmap(cx, cy)

    # -- drawing --------------------------------------------------------------------

    def _advance_visual(self) -> None:
        """Smoothly move the visual miner position toward the miner tile."""
        self._sync_viewed_layer_from_miner()
        if self._fade_alpha > 0.0:
            self._fade_alpha = max(0.0, self._fade_alpha - 1.0 / LAYER_FADE_FRAMES)
        target_x, target_y = self._miner_tile_center()
        self._visual_x += (target_x - self._visual_x) * 0.25
        self._visual_y += (target_y - self._visual_y) * 0.25
        if abs(target_x - self._visual_x) < 0.001:
            self._visual_x = target_x
        if abs(target_y - self._visual_y) < 0.001:
            self._visual_y = target_y
        if self.follow_miner:
            miner = self._miner_by_id(self.selected_miner_id)
            if self.follow_selected and miner is not None and self.selected_miner_id != 0:
                target_x, target_y = self._miner_center(miner)
            else:
                target_x, target_y = self._visual_x, self._visual_y
            if self.cinematic:
                self._cinematic_frames += 1
                self.camera_x += (target_x - self.camera_x) * 0.06
                self.camera_y += (target_y - self.camera_y) * 0.06
                if abs(target_x - self.camera_x) < 0.002:
                    self.camera_x = target_x
                if abs(target_y - self.camera_y) < 0.002:
                    self.camera_y = target_y
                self._breathe_zoom()
            else:
                self.camera_x = target_x
                self.camera_y = target_y
        self.effects.advance(1.0 / 60.0)
        self.update()

    def set_cinematic(self, enabled: bool) -> None:
        """Enable the slow showcase camera (with a tiny zoom breath)."""
        self.cinematic = bool(enabled)
        if self.cinematic:
            self._cinematic_base_tile_px = int(self.tile_px)
            self._cinematic_frames = 0
        elif self._cinematic_base_tile_px is not None:
            self.set_tile_px(self._cinematic_base_tile_px)
            self._cinematic_base_tile_px = None

    def _breathe_zoom(self) -> None:
        if self._cinematic_base_tile_px is None:
            return
        settings = getattr(self.effects, "settings", None)
        reduce_motion = bool(getattr(settings, "reduce_motion", False))
        if reduce_motion:
            if self.tile_px != self._cinematic_base_tile_px:
                self.set_tile_px(self._cinematic_base_tile_px)
            return
        # A very small, slow breath: one extra pixel for half of an
        # eight-second cycle. Quantising keeps the chunk cache warm.
        phase = math.sin((self._cinematic_frames / 240.0) * 2.0 * math.pi)
        wanted = self._cinematic_base_tile_px + (1 if phase > 0.0 else 0)
        if wanted != self.tile_px:
            self.set_tile_px(wanted)

    def _update_recenter_visibility(self) -> None:
        self.recenter_button.setVisible(not self.follow_miner)
        self._position_recenter_button()

    def _position_recenter_button(self) -> None:
        self.recenter_button.move(max(0, self.width() - self.recenter_button.width() - 8), 8)

    def resizeEvent(self, event: Any) -> None:  # noqa: N802 - Qt override name
        """Reposition the Recenter button on resize."""
        super().resizeEvent(event)
        self._position_recenter_button()

    def _world_events(self) -> Any:
        for candidate in (self.engine, _get(self.game, "engine"), self.game):
            events = _get(candidate, "world_events")
            if events is not None:
                return events
        return None

    def _event_seconds(self, event: Any) -> int:
        tick = self._tick()
        config = _get(self.content, "config")
        tick_hz = max(1, int(_get(config, "tick_hz", 10) or 10))
        remaining = max(0, int(_get(event, "ends", tick) or tick) - tick)
        return int(round(remaining / tick_hz))

    def _draw_world_events(self, painter: QPainter) -> None:
        """Draw translucent circles for the active rich veins and slow zones."""
        events = self._world_events()
        if events is None or not hasattr(events, "active_at"):
            return
        painter.save()
        try:
            for event in events.active_at(self._tick()):
                x = _get(event, "x")
                y = _get(event, "y")
                kind = str(_get(event, "kind", ""))
                if x is None or y is None or kind not in ("rich_vein", "slow_zone"):
                    continue
                radius = int(_get(event, "radius", 0) or 0)
                if radius <= 0:
                    continue
                cx, cy = self.world_to_screen(float(x) + 0.5, float(y) + 0.5)
                pixel_radius = float(radius * self.tile_px)
                if kind == "rich_vein":
                    painter.setPen(QPen(QColor(RICH_VEIN_BORDER), 2))
                    fill = QColor(RICH_VEIN)
                    fill.setAlpha(58)
                    painter.setBrush(QBrush(fill))
                    painter.drawEllipse(QPointF(cx, cy), pixel_radius, pixel_radius)
                    glow = QColor(RICH_VEIN)
                    glow.setAlpha(28)
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.setBrush(QBrush(glow))
                    painter.drawEllipse(QPointF(cx, cy), pixel_radius * 0.62, pixel_radius * 0.62)
                else:
                    painter.setPen(QPen(QColor(SLOW_ZONE_BORDER), 2))
                    hatch = QColor(SLOW_ZONE)
                    hatch.setAlpha(150)
                    painter.setBrush(QBrush(hatch, Qt.BrushStyle.BDiagPattern))
                    painter.drawEllipse(QPointF(cx, cy), pixel_radius, pixel_radius)
                label = "Rich vein" if kind == "rich_vein" else "Slow zone"
                label = f"{label} {self._event_seconds(event)}s"
                font = QFont(FONT_FAMILY)
                font.setBold(True)
                font.setPointSize(max(7, self.tile_px // 3))
                painter.setFont(font)
                painter.setPen(QPen(QColor(EVENT_LABEL)))
                painter.drawText(
                    QPointF(cx, cy - pixel_radius - 4),
                    label,
                )
        finally:
            painter.restore()

    def dock_badge_text(self) -> str:
        """Return the dock badge text for the surface base (empty when free)."""
        engine = self.engine or _get(self.game, "engine")
        inner = _get(engine, "engine")
        if inner is not None:
            engine = inner
        getter = _get(engine, "dock_status")
        if callable(getter):
            try:
                status = getter()
            except Exception:
                status = None
        else:
            dock = _get(engine, "dock")
            try:
                status = dock.status(self._tick()) if dock is not None else None
            except Exception:
                status = None
        if not isinstance(status, dict):
            return ""
        queued = int(status.get("queue_length", status.get("queue", 0)) or 0)
        if queued > 0:
            return f"Dock {queued}"
        if not bool(status.get("free", True)):
            return "Dock"
        return ""

    def _draw_dock_badge(self, painter: QPainter, x0: float, y0: float, x1: float) -> None:
        """Draw the surface dock queue badge above the base."""
        text = self.dock_badge_text()
        if not text:
            return
        painter.save()
        try:
            font = QFont(FONT_FAMILY)
            font.setBold(True)
            font.setPointSize(max(7, self.tile_px // 3))
            painter.setFont(font)
            metrics = painter.fontMetrics()
            width = metrics.horizontalAdvance(text) + 10
            height = metrics.height() + 4
            left = int(round((x0 + x1) / 2.0 - width / 2.0))
            top = int(round(y0 - height - 2))
            painter.setPen(QPen(QColor(MINER_DETAIL), 1))
            painter.setBrush(QColor(BASE_LABEL))
            painter.drawRoundedRect(QRect(left, top, width, height), 4, 4)
            painter.setPen(QPen(QColor(MINER_DETAIL)))
            painter.drawText(
                QRect(left, top, width, height),
                int(Qt.AlignmentFlag.AlignCenter),
                text,
            )
        finally:
            painter.restore()

    def _draw_base(self, painter: QPainter) -> None:
        """Draw the surface base or the shaft station of the viewed layer."""
        config = _get(self.content, "config")
        surface = self.viewed_layer == 0
        if surface:
            half = int(_get(config, "base_half_size", 1) or 0)
            label = "BASE"
        else:
            half = int(_get(config, "station_half_size", 1) or 0)
            label = "STATION"
        span = half * 2 + 1
        x0, y0 = self.world_to_screen(-half, -half)
        x1, y1 = self.world_to_screen(half + 1, half + 1)
        if self.sprite_book is not None:
            if surface:
                pixmap = self.sprite_book.base_pixmap(self._selected_skin(), self.tile_px, span)
            else:
                pixmap = self.sprite_book.station_pixmap(self._selected_skin(), self.tile_px, span)
            self._draw_miner_shadow(
                painter,
                (x0 + x1) / 2.0,
                y0 + (y1 - y0) * 0.82,
                max(4.0, self.tile_px * span * 0.42),
            )
            painter.drawPixmap(int(round(x0)), int(round(y0)), pixmap)
        else:
            painter.setPen(QPen(QColor(BASE_BORDER), 2))
            painter.drawRect(int(x0), int(y0), int(x1 - x0), int(y1 - y0))
            painter.setPen(QColor(BASE_LABEL))
            font = QFont(FONT_FAMILY)
            font.setBold(True)
            font.setPointSize(max(8, self.tile_px // 2))
            painter.setFont(font)
            painter.drawText(int(x0) + 4, int(y0) + max(12, self.tile_px), label)
        if surface:
            self._draw_dock_badge(painter, x0, y0, x1)
        else:
            self._draw_shaft_badge(painter, x0, y0, x1)

    def _draw_shaft_badge(self, painter: QPainter, x0: float, y0: float, x1: float) -> None:
        """Draw a small up and/or down arrow badge on an underground shaft."""
        show_up = self.viewed_layer > 0
        show_down = self.viewed_layer < self._max_layer()
        if not show_up and not show_down:
            return
        radius = max(7.0, self.tile_px * 0.3)
        painter.save()
        try:
            font = QFont(FONT_FAMILY)
            font.setBold(True)
            font.setPointSize(max(7, int(radius * 0.9)))
            painter.setFont(font)
            badges: list[tuple[float, str]] = []
            if show_up:
                badges.append((x1 - radius, "▲"))
            if show_down:
                badges.append((x0 + radius, "▼"))
            for cx, text in badges:
                painter.setPen(QPen(QColor(MINER_DETAIL), 1))
                painter.setBrush(QColor(BASE_LABEL))
                painter.drawEllipse(
                    int(cx - radius),
                    int(y0 - radius),
                    int(radius * 2),
                    int(radius * 2),
                )
                painter.setPen(QPen(QColor(MINER_DETAIL)))
                painter.drawText(
                    QRect(
                        int(cx - radius),
                        int(y0 - radius),
                        int(radius * 2),
                        int(radius * 2),
                    ),
                    int(Qt.AlignmentFlag.AlignCenter),
                    text,
                )
        finally:
            painter.restore()

    def _draw_miner_shadow(self, painter: QPainter, sx: float, sy: float, radius: float) -> None:
        """Draw a soft drop shadow offset away from the configured sun."""
        config = _get(self.content, "config")
        sun = _get(config, "sun_dir", (-0.6, -0.7, 0.45))
        try:
            sun_x, sun_y = float(sun[0]), float(sun[1])
        except (TypeError, ValueError, IndexError):
            sun_x, sun_y = -0.6, -0.7
        length = math.hypot(sun_x, sun_y)
        if length <= 0.0:
            sun_x, sun_y, length = -0.6, -0.7, math.hypot(-0.6, -0.7)
        offset = self.tile_px * 0.22
        offset_x = -sun_x / length * offset
        offset_y = -sun_y / length * offset
        painter.setPen(Qt.PenStyle.NoPen)
        for index, alpha in enumerate((42, 26, 14)):
            width = radius * (1.05 + 0.28 * index)
            height = width * 0.58
            painter.setBrush(QColor(0, 0, 0, alpha))
            painter.drawEllipse(
                int(sx + offset_x - width),
                int(sy + offset_y - height),
                int(width * 2),
                int(height * 2),
            )

    def _draw_miner_badge(self, painter: QPainter, sx: float, sy: float, miner_id: int) -> None:
        """Draw a small coloured id badge next to a secondary miner."""
        color = QColor(miner_badge_color(int(miner_id)))
        radius = max(6.0, self.tile_px * 0.23)
        cx = sx + self.tile_px * 0.34
        cy = sy - self.tile_px * 0.34
        painter.setPen(QPen(QColor(MINER_DETAIL), 1))
        painter.setBrush(color)
        painter.drawEllipse(
            int(cx - radius),
            int(cy - radius),
            int(radius * 2),
            int(radius * 2),
        )
        font = QFont(FONT_FAMILY)
        font.setBold(True)
        font.setPointSize(max(6, int(radius)))
        painter.setFont(font)
        painter.setPen(QPen(QColor(MINER_DETAIL)))
        text = str(int(miner_id))
        metrics = painter.fontMetrics()
        text_width = metrics.horizontalAdvance(text)
        text_height = metrics.ascent()
        painter.drawText(
            int(cx - text_width / 2),
            int(cy + text_height / 2 - 1),
            text,
        )

    def _draw_stranded_badge(self, painter: QPainter, sx: float, sy: float) -> None:
        """Draw a red exclamation mark next to a stranded miner."""
        radius = max(6.0, self.tile_px * 0.23)
        cx = sx - self.tile_px * 0.34
        cy = sy - self.tile_px * 0.34
        painter.setPen(QPen(QColor(MINER_DETAIL), 1))
        painter.setBrush(QColor(ERROR))
        painter.drawEllipse(
            int(cx - radius),
            int(cy - radius),
            int(radius * 2),
            int(radius * 2),
        )
        font = QFont(FONT_FAMILY)
        font.setBold(True)
        font.setPointSize(max(6, int(radius)))
        painter.setFont(font)
        painter.setPen(QPen(QColor(MINER_DETAIL)))
        metrics = painter.fontMetrics()
        text = "!"
        text_width = metrics.horizontalAdvance(text)
        text_height = metrics.ascent()
        painter.drawText(
            int(cx - text_width / 2),
            int(cy + text_height / 2 - 1),
            text,
        )

    def _draw_one_miner(
        self, painter: QPainter, miner: Any, sx: float, sy: float, *, badge: bool
    ) -> None:
        radius = max(4.0, self.tile_px * 0.36)
        sway = self.cozy.sway_pixels(int(_get(miner, "id", 0) or 0))
        sx += sway
        self._draw_miner_shadow(painter, sx, sy, radius)
        pixmap = self.miner_pixmap(miner)
        if pixmap is not None:
            _, _, is_active = self._animation_state(miner)
            bob = 0 if is_active else (self._tick() // 5) % 2
            painter.drawPixmap(
                int(round(sx - self.tile_px / 2.0)),
                int(round(sy - self.tile_px / 2.0 - bob)),
                pixmap,
            )
        else:
            facing = _get(miner, "facing")
            dx = float(_get(facing, "dx", 0) or 0)
            dy = float(_get(facing, "dy", -1) if _get(facing, "dy") is not None else -1)
            if dx == 0 and dy == 0:
                dx, dy = 0.0, -1.0
            painter.setPen(QPen(QColor(MINER_DETAIL), 2))
            painter.setBrush(QColor(MINER_BODY))
            painter.drawEllipse(
                int(sx - radius), int(sy - radius), int(radius * 2), int(radius * 2)
            )
            tip_x = sx + dx * radius * 1.5
            tip_y = sy + dy * radius * 1.5
            painter.setBrush(QColor(MINER_BODY))
            painter.drawPolygon(
                QPolygonF(
                    [
                        QPointF(tip_x, tip_y),
                        QPointF(sx - dy * radius * 0.5, sy + dx * radius * 0.5),
                        QPointF(sx + dy * radius * 0.5, sy - dx * radius * 0.5),
                    ]
                )
            )
            painter.setBrush(QColor(MINER_DETAIL))
            painter.drawEllipse(int(sx - 2), int(sy - 2), 4, 4)
        if badge:
            self._draw_miner_badge(painter, sx, sy, int(_get(miner, "id", 0) or 0))
        if _get(miner, "stranded_since", None) is not None:
            self._draw_stranded_badge(painter, sx, sy)

    def _draw_selection_ring(self, painter: QPainter, sx: float, sy: float, miner_id: int) -> None:
        """Draw a coloured ring around the selected miner."""
        painter.save()
        try:
            color = QColor(miner_badge_color(int(miner_id)))
            color.setAlpha(230)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(color, 2))
            radius = max(8.0, self.tile_px * 0.56)
            painter.drawEllipse(
                int(sx - radius),
                int(sy - radius),
                int(radius * 2),
                int(radius * 2),
            )
        finally:
            painter.restore()

    def _draw_miner(self, painter: QPainter) -> None:
        for miner in self._miners():
            miner_id = int(_get(miner, "id", 0) or 0)
            if miner_id == 0:
                sx, sy = self.world_to_screen(self._visual_x, self._visual_y)
                self._draw_one_miner(painter, miner, sx, sy, badge=False)
            else:
                center_x = float(_get(miner, "x", 0) or 0) + 0.5
                center_y = float(_get(miner, "y", 0) or 0) + 0.5
                sx, sy = self.world_to_screen(center_x, center_y)
                self._draw_one_miner(painter, miner, sx, sy, badge=True)
            if miner_id == self.selected_miner_id:
                self._draw_selection_ring(painter, sx, sy, miner_id)

    def paintEvent(self, event: Any) -> None:  # noqa: N802 - Qt override name
        """Draw visible chunk pixmaps, grid, base, miner and effects."""
        painter = QPainter(self)
        try:
            self.cozy.update(self._tick())
            painter.fillRect(self.rect(), QColor(BACKGROUND))
            shake_x, shake_y = self.effects.shake_offset()
            zoom = self.effects.zoom_factor()
            painter.save()
            try:
                if zoom != 1.0:
                    painter.translate(self.width() / 2.0, self.height() / 2.0)
                    painter.scale(zoom, zoom)
                    painter.translate(-self.width() / 2.0, -self.height() / 2.0)
                if shake_x or shake_y:
                    painter.translate(shake_x, shake_y)
                if self.world is not None:
                    size = self._chunk_size()
                    cx0, cy0, cx1, cy1 = self.visible_chunk_range()
                    for cy in range(cy0, cy1):
                        for cx in range(cx0, cx1):
                            pixmap = self.get_chunk_pixmap(cx, cy)
                            sx, sy = self.world_to_screen(cx * size, cy * size)
                            painter.drawPixmap(int(sx), int(sy), pixmap)
                    self._draw_world_events(painter)
                    if self.show_grid:
                        x0, y0, x1, y1 = self.visible_tiles()
                        painter.setPen(QPen(QColor(GRID), 1))
                        for tx in range(x0, x1 + 1):
                            sx, _ = self.world_to_screen(tx, y0)
                            _, top = self.world_to_screen(tx, y0)
                            _, bottom = self.world_to_screen(tx, y1)
                            painter.drawLine(int(sx), int(top), int(sx), int(bottom))
                        for ty in range(y0, y1 + 1):
                            _, sy = self.world_to_screen(x0, ty)
                            left, _ = self.world_to_screen(x0, ty)
                            right, _ = self.world_to_screen(x1, ty)
                            painter.drawLine(int(left), int(sy), int(right), int(sy))
                    self.cozy.paint_tint(painter, self.rect())
                    self.cozy.paint_lights(painter, self.rect())
                    self._draw_base(painter)
                self._draw_miner(painter)
                self.cozy.paint_ambient(painter, self.rect())
                self.effects.paint(painter)
            finally:
                painter.restore()
            self.cozy.paint_foreground(painter, self.rect())
            if self._fade_alpha > 0.0:
                overlay = QColor(BACKGROUND)
                overlay.setAlpha(int(round(255 * min(1.0, self._fade_alpha))))
                painter.fillRect(self.rect(), overlay)
        finally:
            painter.end()
        super().paintEvent(event)

    # -- input ------------------------------------------------------------------------

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802 - Qt override name
        """Zoom with the mouse wheel (tile size clamped to [12, 64])."""
        steps = event.angleDelta().y() // 120
        if steps == 0:
            steps = 1 if event.angleDelta().y() > 0 else -1
        self.set_tile_px(self.tile_px + int(steps) * 2)
        event.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt override name
        """Select a miner with the left button; middle/right starts panning."""
        self.setFocus()
        if event.button() in (Qt.MouseButton.MiddleButton, Qt.MouseButton.RightButton):
            self._panning = True
            self._last_mouse_pos = event.position()
            event.accept()
        elif event.button() == Qt.MouseButton.LeftButton:
            position = event.position()
            miner_id = self.miner_at_screen(position.x(), position.y())
            if miner_id is not None:
                self.select_miner(miner_id)
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt override name
        """Pan while dragging with the middle or right button."""
        if self._panning and self._last_mouse_pos is not None:
            delta = event.position() - self._last_mouse_pos
            self._last_mouse_pos = event.position()
            self.pan_by(-delta.x() / self.tile_px, -delta.y() / self.tile_px)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt override name
        """Stop panning on mouse release."""
        if event.button() in (Qt.MouseButton.MiddleButton, Qt.MouseButton.RightButton):
            self._panning = False
            self._last_mouse_pos = None
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: Any) -> None:  # noqa: N802 - Qt override name
        """C recenters, G toggles the grid, H lighting, PageUp/PageDown layers."""
        key = event.key()
        if key == Qt.Key.Key_C:
            self.recenter()
            event.accept()
        elif key == Qt.Key.Key_G:
            self.toggle_grid()
            event.accept()
        elif key == Qt.Key.Key_H:
            self.toggle_terrain_lighting()
            event.accept()
        elif key in (Qt.Key.Key_PageUp, Qt.Key.Key_PageDown):
            if not self.follow_selected:
                step = -1 if key == Qt.Key.Key_PageUp else 1
                self.change_viewed_layer(step)
                event.accept()
                return
            super().keyPressEvent(event)
        else:
            window = self.window()
            handler = getattr(window, "keyPressEvent", None)
            if window is not None and window is not self and callable(handler):
                handler(event)
            else:
                super().keyPressEvent(event)
