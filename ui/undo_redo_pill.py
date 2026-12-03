"""Bottom-right Undo/Redo pill aligned vertically with the center dock."""

from __future__ import annotations

import math
from typing import Callable

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk


def _make_undo_redo_icon(is_undo: bool) -> Gtk.DrawingArea:
    area = Gtk.DrawingArea()
    area.set_content_width(17)
    area.set_content_height(17)
    area.set_halign(Gtk.Align.CENTER)
    area.set_valign(Gtk.Align.CENTER)

    def draw(_da: Gtk.DrawingArea, cr: cairo.Context, w: int, h: int) -> None:
        cr.set_source_rgb(1.0, 1.0, 1.0)
        cr.set_line_width(1.7)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)

        cx, cy = w * 0.5, h * 0.5 + 1.2
        r = 4.8
        if is_undo:
            cr.new_sub_path()
            cr.arc(cx + 0.6, cy + 0.8, r, -math.pi * 0.85, math.pi * 0.15)
            cr.stroke()
            ax = cx + 0.6 + r * math.cos(-math.pi * 0.85)
            ay = cy + 0.8 + r * math.sin(-math.pi * 0.85)
            cr.move_to(ax - 0.4, ay - 3.0)
            cr.line_to(ax - 1.0, ay + 0.4)
            cr.line_to(ax + 2.7, ay + 0.7)
            cr.stroke()
        else:
            cr.new_sub_path()
            cr.arc(cx - 0.6, cy + 0.8, r, math.pi * 0.85, -math.pi * 0.15)
            cr.stroke()
            ax = cx - 0.6 + r * math.cos(-math.pi * 0.15)
            ay = cy + 0.8 + r * math.sin(-math.pi * 0.15)
            cr.move_to(ax + 0.4, ay - 3.0)
            cr.line_to(ax + 1.0, ay + 0.4)
            cr.line_to(ax - 2.7, ay + 0.7)
            cr.stroke()

    area.set_draw_func(draw)
    return area


class UndoRedoPill(Gtk.Box):
    """Floating pure black Undo/Redo pill in the bottom right, smaller than the dock."""

    def __init__(
        self,
        on_undo: Callable[[], None],
        on_redo: Callable[[], None],
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=3)
        self.add_css_class("undo-redo-dock")
        self.set_halign(Gtk.Align.END)
        self.set_valign(Gtk.Align.END)
        self.set_margin_end(28)
        self.set_margin_bottom(32)  # 32 + 48/2 = 56px center == dock 28 + 56/2

        self._undo_btn = Gtk.Button()
        self._undo_btn.add_css_class("undo-redo-btn")
        self._undo_btn.set_valign(Gtk.Align.CENTER)
        self._undo_btn.set_tooltip_text("Annuler (Ctrl+Z)")
        self._undo_btn.set_child(_make_undo_redo_icon(is_undo=True))
        self._undo_btn.connect("clicked", lambda _b: on_undo())

        sep = Gtk.Box()
        sep.add_css_class("dock-separator")
        sep.set_valign(Gtk.Align.CENTER)

        self._redo_btn = Gtk.Button()
        self._redo_btn.add_css_class("undo-redo-btn")
        self._redo_btn.set_valign(Gtk.Align.CENTER)
        self._redo_btn.set_tooltip_text("Rétablir (Ctrl+Shift+Z / Ctrl+Y)")
        self._redo_btn.set_child(_make_undo_redo_icon(is_undo=False))
        self._redo_btn.connect("clicked", lambda _b: on_redo())

        self.append(self._undo_btn)
        self.append(sep)
        self.append(self._redo_btn)
        self.set_state(False, False)

    def set_state(self, can_undo: bool, can_redo: bool) -> None:
        self._undo_btn.set_sensitive(can_undo)
        self._redo_btn.set_sensitive(can_redo)
