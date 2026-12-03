"""Viewport coordinate math supporting Figma-like cursor-centered zoom and pan."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple


@dataclass
class ViewportTransform:
    """Maps between world coordinates (centered around 0,0) and screen pixels."""

    pan_x: float = 0.0
    pan_y: float = 0.0
    zoom: float = 1.0
    min_zoom: float = 0.15
    max_zoom: float = 5.0

    def world_to_screen(
        self, wx: float, wy: float, width: float, height: float
    ) -> Tuple[float, float]:
        sx = width * 0.5 + (wx * self.zoom) + self.pan_x
        sy = height * 0.5 + (wy * self.zoom) + self.pan_y
        return sx, sy

    def screen_to_world(
        self, sx: float, sy: float, width: float, height: float
    ) -> Tuple[float, float]:
        wx = (sx - width * 0.5 - self.pan_x) / self.zoom
        wy = (sy - height * 0.5 - self.pan_y) / self.zoom
        return wx, wy

    def zoom_at(
        self,
        factor: float,
        screen_x: float,
        screen_y: float,
        width: float,
        height: float,
    ) -> None:
        """Zoom while keeping the world point under (screen_x, screen_y) stationary."""
        wx, wy = self.screen_to_world(screen_x, screen_y, width, height)
        new_zoom = max(self.min_zoom, min(self.max_zoom, self.zoom * factor))
        self.zoom = new_zoom
        self.pan_x = screen_x - width * 0.5 - (wx * self.zoom)
        self.pan_y = screen_y - height * 0.5 - (wy * self.zoom)

    def reset(self) -> None:
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.zoom = 1.0

    def fit_bounds(
        self,
        min_x: float,
        min_y: float,
        max_x: float,
        max_y: float,
        width: float,
        height: float,
        padding: float = 120.0,
    ) -> None:
        if width <= 1 or height <= 1:
            return
        span_x = max(120.0, max_x - min_x)
        span_y = max(120.0, max_y - min_y)
        avail_w = max(80.0, width - padding * 2.0)
        avail_h = max(80.0, height - padding * 2.0 - 80.0)  # leave bottom dock room
        target_zoom = max(
            self.min_zoom, min(1.5, min(avail_w / span_x, avail_h / span_y))
        )
        cx = (min_x + max_x) * 0.5
        cy = (min_y + max_y) * 0.5
        self.zoom = target_zoom
        self.pan_x = -cx * self.zoom
        self.pan_y = -cy * self.zoom - 24.0
