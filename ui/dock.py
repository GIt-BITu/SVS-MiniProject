"""Pure black floating bottom-center dock inspired by the reference screenshot."""

from __future__ import annotations

import math
from typing import Callable, Dict, Tuple

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from .canvas.editor_canvas import CanvasTool


def _make_vector_icon(icon_kind: str, is_active_fn: Callable[[], bool]) -> Gtk.DrawingArea:
    """Create a crisp DPI-independent vector icon drawn with Cairo."""
    area = Gtk.DrawingArea()
    area.set_content_width(20)
    area.set_content_height(20)
    area.set_halign(Gtk.Align.CENTER)
    area.set_valign(Gtk.Align.CENTER)

    def draw(_da: Gtk.DrawingArea, cr: cairo.Context, w: int, h: int) -> None:
        active = is_active_fn()
        if active:
            cr.set_source_rgb(0.0, 0.0, 0.0)
        else:
            cr.set_source_rgb(1.0, 1.0, 1.0)
        cr.set_line_width(1.8)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)

        cx, cy = w * 0.5, h * 0.5
        if icon_kind == "select":
            # Crisp pointer arrow
            cr.move_to(5.5, 3.5)
            cr.line_to(5.5, 16.0)
            cr.line_to(9.2, 12.6)
            cr.line_to(12.3, 17.0)
            cr.line_to(14.1, 16.0)
            cr.line_to(11.0, 11.6)
            cr.line_to(15.5, 11.4)
            cr.close_path()
            cr.fill()
        elif icon_kind == "pan":
            # Minimal 4-way pan / move glyph
            cr.move_to(cx, 3.0)
            cr.line_to(cx, 17.0)
            cr.move_to(3.0, cy)
            cr.line_to(17.0, cy)
            cr.stroke()
            # Small arrowheads
            for dx, dy in [(0, -1), (0, 1), (-1, 0), (1, 0)]:
                tx, ty = cx + dx * 7.0, cy + dy * 7.0
                if dx == 0:
                    cr.move_to(tx - 2.3, ty - dy * 2.5)
                    cr.line_to(tx, ty)
                    cr.line_to(tx + 2.3, ty - dy * 2.5)
                else:
                    cr.move_to(tx - dx * 2.5, ty - 2.3)
                    cr.line_to(tx, ty)
                    cr.line_to(tx - dx * 2.5, ty + 2.3)
                cr.stroke()
        elif icon_kind == "place":
            cr.arc(cx, cy, 6.8, 0, math.tau)
            cr.stroke()
            cr.arc(cx, cy, 1.9, 0, math.tau)
            cr.fill()
        elif icon_kind == "transition":
            cr.rectangle(cx - 3.5, 3.2, 7.0, 13.6)
            cr.fill()
        elif icon_kind == "arc":
            cr.move_to(4.0, 16.0)
            cr.line_to(15.5, 4.5)
            cr.stroke()
            cr.move_to(9.5, 4.5)
            cr.line_to(15.5, 4.5)
            cr.line_to(15.5, 10.5)
            cr.stroke()
        elif icon_kind == "delete":
            cr.move_to(5.0, 5.0)
            cr.line_to(15.0, 15.0)
            cr.move_to(15.0, 5.0)
            cr.line_to(5.0, 15.0)
            cr.stroke()
        elif icon_kind == "fit":
            # Corner brackets for Fit View
            b = 4.0
            cr.move_to(3.5, 7.5)
            cr.line_to(3.5, 3.5)
            cr.line_to(7.5, 3.5)
            cr.move_to(12.5, 3.5)
            cr.line_to(16.5, 3.5)
            cr.line_to(16.5, 7.5)
            cr.move_to(16.5, 12.5)
            cr.line_to(16.5, 16.5)
            cr.line_to(12.5, 16.5)
            cr.move_to(7.5, 16.5)
            cr.line_to(3.5, 16.5)
            cr.line_to(3.5, 12.5)
            cr.stroke()

    area.set_draw_func(draw)
    return area


class BlackBottomDock(Gtk.Box):
    """Floating pure black pill dock centered at the lower bottom of the canvas."""

    TOOL_SPECS: Tuple[Tuple[CanvasTool, str, str], ...] = (
        (CanvasTool.SELECT, "select", "Sélectionner / Déplacer"),
        (CanvasTool.PAN, "pan", "Main (Déplacer la vue)"),
        (CanvasTool.PLACE, "place", "Ajouter une Place"),
        (CanvasTool.TRANSITION, "transition", "Ajouter une Transition"),
        (CanvasTool.ARC, "arc", "Ajouter un Arc orienté"),
        (CanvasTool.DELETE, "delete", "Supprimer"),
    )

    def __init__(
        self,
        on_tool_selected: Callable[[CanvasTool], None],
        on_zoom_reset: Callable[[], None],
        on_zoom_fit: Callable[[], None],
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.set_halign(Gtk.Align.CENTER)
        self.set_valign(Gtk.Align.END)
        self.set_margin_bottom(28)

        self._active_tool = CanvasTool.SELECT
        self._tool_buttons: Dict[CanvasTool, Gtk.Button] = {}
        self._tool_icons: Dict[CanvasTool, Gtk.DrawingArea] = {}

        # Floating mini pill label above the dock (mirrors "Italic Letters" in reference)
        self._tooltip_label = Gtk.Label(label="Sélectionner / Déplacer")
        self._tooltip_label.add_css_class("dock-tooltip-pill")
        self._tooltip_label.set_halign(Gtk.Align.CENTER)
        self.append(self._tooltip_label)

        # Pure black pill container
        pill = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        pill.add_css_class("black-dock")
        pill.set_valign(Gtk.Align.CENTER)

        # Left zoom badge pill inside dock
        self._zoom_btn = Gtk.Button(label="100%")
        self._zoom_btn.add_css_class("dock-zoom-pill")
        self._zoom_btn.set_valign(Gtk.Align.CENTER)
        self._zoom_btn.set_tooltip_text("Réinitialiser le zoom (100%)")
        self._zoom_btn.connect("clicked", lambda _b: on_zoom_reset())
        self._attach_hover_label(self._zoom_btn, "Zoom 100% (Cliquer pour réinitialiser)")
        pill.append(self._zoom_btn)

        sep1 = Gtk.Box()
        sep1.add_css_class("dock-separator")
        sep1.set_valign(Gtk.Align.CENTER)
        pill.append(sep1)

        # Tool buttons
        for tool, icon_kind, label in self.TOOL_SPECS:
            btn = Gtk.Button()
            btn.add_css_class("dock-tool-btn")
            btn.set_valign(Gtk.Align.CENTER)
            icon = _make_vector_icon(icon_kind, lambda t=tool: self._active_tool == t)
            btn.set_child(icon)
            btn.connect("clicked", lambda _b, t=tool, lbl=label: self._select(t, lbl, on_tool_selected))
            self._attach_hover_label(btn, label)
            self._tool_buttons[tool] = btn
            self._tool_icons[tool] = icon
            pill.append(btn)

        sep2 = Gtk.Box()
        sep2.add_css_class("dock-separator")
        sep2.set_valign(Gtk.Align.CENTER)
        pill.append(sep2)

        # Right fit-to-screen circular action button
        fit_btn = Gtk.Button()
        fit_btn.add_css_class("dock-action-btn")
        fit_btn.set_valign(Gtk.Align.CENTER)
        fit_icon = _make_vector_icon("fit", lambda: False)
        fit_btn.set_child(fit_icon)
        fit_btn.connect("clicked", lambda _b: on_zoom_fit())
        self._attach_hover_label(fit_btn, "Ajuster la vue (Shift+1)")
        pill.append(fit_btn)

        self.append(pill)
        self.set_active_tool(CanvasTool.SELECT)

    def _attach_hover_label(self, widget: Gtk.Widget, text: str) -> None:
        motion = Gtk.EventControllerMotion()
        motion.connect("enter", lambda *_a: self._tooltip_label.set_text(text))
        motion.connect("leave", lambda *_a: self._restore_active_label())
        widget.add_controller(motion)

    def _restore_active_label(self) -> None:
        for tool, _icon, label in self.TOOL_SPECS:
            if tool == self._active_tool:
                self._tooltip_label.set_text(label)
                return

    def _select(
        self,
        tool: CanvasTool,
        label: str,
        callback: Callable[[CanvasTool], None],
    ) -> None:
        self.set_active_tool(tool)
        self._tooltip_label.set_text(label)
        callback(tool)

    def set_active_tool(self, tool: CanvasTool) -> None:
        self._active_tool = tool
        for t, btn in self._tool_buttons.items():
            if t == tool:
                btn.add_css_class("active")
            else:
                btn.remove_css_class("active")
            self._tool_icons[t].queue_draw()
        self._restore_active_label()

    def set_zoom_percent(self, zoom: float) -> None:
        self._zoom_btn.set_label(f"{int(round(zoom * 100))}%")
