"""Warm light composition for the cozy world look.

The light layer is built with numpy at a fraction of the widget
resolution (a quarter at high quality), then upscaled smoothly. It is
split into a darkening pass and an additive warm glow so the world view
can draw both with QPainter composition modes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from PySide6.QtCore import QRectF
from PySide6.QtGui import QColor, QImage, QPainter

from minesim.ui.theme import COZY_LAMP_RGB

__all__ = [
    "LIGHTING_QUALITIES",
    "Light",
    "LightLayer",
    "compose_light_layer",
]

LIGHTING_QUALITIES: tuple[str, ...] = ("off", "low", "high")
_SCALE: dict[str, int] = {"low": 8, "high": 4}


@dataclass(frozen=True, slots=True)
class Light:
    """One warm radial light in widget pixels."""

    x: float
    y: float
    radius: float
    intensity: float = 1.0
    color: tuple[int, int, int] = COZY_LAMP_RGB


@dataclass(slots=True)
class LightLayer:
    """A composed darkening pass plus an additive warm glow."""

    width: int
    height: int
    quality: str = "high"
    shadow: QImage | None = None
    glow: QImage | None = None

    @property
    def enabled(self) -> bool:
        """Whether the layer has any images to draw."""
        return self.quality != "off" and self.shadow is not None and self.glow is not None

    def has_content(self) -> bool:
        """Return True when the layer would visibly change the frame."""
        if not self.enabled:
            return False
        return _image_has_content(self.shadow) or _image_has_content(self.glow)

    def draw(self, painter: QPainter) -> None:
        """Darken the scene, then add the warm glow on top."""
        if not self.enabled or painter is None or not painter.isActive():
            return
        painter.drawImage(0, 0, self.shadow)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
        painter.drawImage(0, 0, self.glow)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)


def _image_has_content(image: QImage) -> bool:
    if image is None or image.isNull():
        return False
    width = image.width()
    height = image.height()
    step_x = max(1, width // 48)
    step_y = max(1, height // 48)
    for y in range(0, height, step_y):
        for x in range(0, width, step_x):
            color = image.pixelColor(x, y)
            if color.alpha() > 2 and (color.red() + color.green() + color.blue()) > 2:
                return True
            if color.alpha() > 2 and color.red() + color.green() + color.blue() == 0:
                return True
    return False


def _to_image(array: np.ndarray) -> QImage:
    data = np.ascontiguousarray(array.astype(np.uint8))
    height, width = data.shape[:2]
    image = QImage(data.data, width, height, 4 * width, QImage.Format.Format_RGBA8888)
    return image.copy()


def _upscale(image: QImage, width: int, height: int) -> QImage:
    target = QImage(width, height, QImage.Format.Format_RGBA8888)
    painter = QPainter(target)
    try:
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.drawImage(
            QRectF(0.0, 0.0, float(width), float(height)),
            image,
            QRectF(0.0, 0.0, float(image.width()), float(image.height())),
        )
    finally:
        painter.end()
    return target


def compose_light_layer(
    width: int,
    height: int,
    *,
    ambient: float = 1.0,
    lights: Any = (),
    quality: str = "high",
    tick: int = 0,
) -> LightLayer:
    """Compose a light layer for a ``width`` x ``height`` widget.

    ``ambient`` is the layer's base light level. It is darkened first,
    then every :class:`Light` adds a soft warm radial glow. ``quality``
    may be ``off``, ``low`` or ``high``; ``off`` returns an empty layer.
    """
    width = max(0, int(width))
    height = max(0, int(height))
    quality = str(quality or "high").strip().lower()
    if quality != "off" and quality not in _SCALE:
        quality = "high"
    if width <= 0 or height <= 0 or quality == "off":
        return LightLayer(width, height, "off")

    scale = _SCALE[quality]
    small_w = max(1, width // scale)
    small_h = max(1, height // scale)
    ys = np.arange(small_h, dtype=np.float64)[:, None] + 0.5
    xs = np.arange(small_w, dtype=np.float64)[None, :] + 0.5

    glow = np.zeros((small_h, small_w, 3), dtype=np.float64)
    for light in lights or ():
        radius = float(getattr(light, "radius", 0.0) or 0.0)
        if radius <= 0.0:
            continue
        intensity = max(0.0, float(getattr(light, "intensity", 0.0) or 0.0))
        if intensity <= 0.0:
            continue
        center_x = float(getattr(light, "x", 0.0)) / scale
        center_y = float(getattr(light, "y", 0.0)) / scale
        small_radius = max(0.6, radius / scale)
        x0 = max(0, int(center_x - small_radius) - 1)
        x1 = min(small_w, int(center_x + small_radius) + 2)
        y0 = max(0, int(center_y - small_radius) - 1)
        y1 = min(small_h, int(center_y + small_radius) + 2)
        if x0 >= x1 or y0 >= y1:
            continue
        dx = xs[:, x0:x1] - center_x
        dy = ys[y0:y1, :] - center_y
        distance = np.sqrt(dx * dx + dy * dy)
        falloff = np.maximum(0.0, 1.0 - distance / small_radius)
        falloff = falloff * falloff * (3.0 - 2.0 * falloff)
        color = getattr(light, "color", COZY_LAMP_RGB)
        try:
            red, green, blue = (float(color[0]), float(color[1]), float(color[2]))
        except (TypeError, ValueError, IndexError):
            red, green, blue = (float(value) for value in COZY_LAMP_RGB)
        glow[y0:y1, x0:x1, 0] += falloff * red * intensity
        glow[y0:y1, x0:x1, 1] += falloff * green * intensity
        glow[y0:y1, x0:x1, 2] += falloff * blue * intensity

    glow = np.clip(glow, 0.0, 255.0)
    glow_rgba = np.empty((small_h, small_w, 4), dtype=np.uint8)
    glow_rgba[:, :, :3] = glow.astype(np.uint8)
    glow_rgba[:, :, 3] = 255

    darkness = max(0.0, min(1.0, 1.0 - float(ambient)))
    shadow = QImage(width, height, QImage.Format.Format_RGBA8888)
    shadow.fill(QColor(0, 0, 0, int(round(255.0 * darkness))))
    glow_image = _upscale(_to_image(glow_rgba), width, height)
    return LightLayer(width, height, quality, shadow, glow_image)
