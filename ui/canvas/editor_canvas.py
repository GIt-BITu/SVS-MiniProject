"""Interactive Figma-like GTK4 DrawingArea canvas for Petri Net construction."""

from __future__ import annotations

from enum import Enum
from typing import Callable, Optional, Set, Tuple

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gtk

from core.model import PetriNet

from .property_popover import ElementPropertyPopover
from .renderer import PetriNetRenderer, RenderState
from .viewport import ViewportTransform


class CanvasTool(str, Enum):
    SELECT = "select"
    PAN = "pan"
    PLACE = "place"
    TRANSITION = "transition"
    ARC = "arc"
    DELETE = "delete"


class PetriCanvas(Gtk.DrawingArea):
    """Pure white interactive Petri Net canvas with Figma-style zoom and pan."""

    def __init__(
        self,
        net: PetriNet,
        on_net_changed: Optional[Callable[[], None]] = None,
        on_zoom_changed: Optional[Callable[[float], None]] = None,
        on_status_message: Optional[Callable[[str], None]] = None,
        on_undo: Optional[Callable[[], None]] = None,
        on_redo: Optional[Callable[[], None]] = None,
        on_canvas_pressed: Optional[Callable[[], bool]] = None,
    ) -> None:
        super().__init__()
        self.net = net
        self.viewport = ViewportTransform()
        self.renderer = PetriNetRenderer()
        self.render_state = RenderState()
        self.active_tool = CanvasTool.SELECT

        self._on_net_changed = on_net_changed
        self._on_zoom_changed = on_zoom_changed
        self._on_status_message = on_status_message
        self._on_undo = on_undo
        self._on_redo = on_redo
        self._on_canvas_pressed = on_canvas_pressed

        self._cursor_screen: Tuple[float, float] = (0.0, 0.0)
        self._space_held = False

        # Drag state
        self._drag_mode: Optional[str] = None  # "pan" or "node"
        self._drag_node_id: Optional[str] = None
        self._drag_start_pan: Tuple[float, float] = (0.0, 0.0)
        self._drag_node_origin: Tuple[float, float] = (0.0, 0.0)
        self._pinch_base_zoom: float = 1.0

        self._popover = ElementPropertyPopover(self, self._handle_model_mutation)

        self.set_hexpand(True)
        self.set_vexpand(True)
        self.set_focusable(True)
        self.set_can_focus(True)
        self.set_draw_func(self._on_draw)

        self._setup_controllers()

    def _setup_controllers(self) -> None:
        # Left click / double-click / drag
        left_click = Gtk.GestureClick()
        left_click.set_button(1)
        left_click.connect("pressed", self._on_left_pressed)
        self.add_controller(left_click)

        # Right click -> contextual properties
        right_click = Gtk.GestureClick()
        right_click.set_button(3)
        right_click.connect("pressed", self._on_right_pressed)
        self.add_controller(right_click)

        # Drag (left button) for moving nodes or panning
        drag = Gtk.GestureDrag()
        drag.set_button(1)
        drag.connect("drag-begin", self._on_drag_begin)
        drag.connect("drag-update", self._on_drag_update)
        drag.connect("drag-end", self._on_drag_end)
        self.add_controller(drag)

        # Middle mouse drag -> always pan
        mid_drag = Gtk.GestureDrag()
        mid_drag.set_button(2)
        mid_drag.connect("drag-begin", self._on_mid_drag_begin)
        mid_drag.connect("drag-update", self._on_mid_drag_update)
        mid_drag.connect("drag-end", self._on_drag_end)
        self.add_controller(mid_drag)

        # Motion tracking for hover & arc rubber-band preview
        motion = Gtk.EventControllerMotion()
        motion.connect("motion", self._on_motion)
        self.add_controller(motion)

        # Scroll wheel / trackpad scroll -> Figma-like zoom & pan
        scroll = Gtk.EventControllerScroll()
        scroll.set_flags(Gtk.EventControllerScrollFlags.BOTH_AXES)
        scroll.connect("scroll", self._on_scroll)
        self.add_controller(scroll)

        # Trackpad pinch gesture -> Figma-like zoom
        pinch = Gtk.GestureZoom()
        pinch.connect("begin", self._on_pinch_begin)
        pinch.connect("scale-changed", self._on_pinch_scale)
        self.add_controller(pinch)

        # Keyboard shortcuts
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._on_key_pressed)
        keys.connect("key-released", self._on_key_released)
        self.add_controller(keys)

    # --- Public API ---

    def set_net(self, net: PetriNet, fit: bool = False) -> None:
        self.net = net
        self.render_state = RenderState()
        if fit:
            self.zoom_fit()
        else:
            self.queue_draw()

    def set_tool(self, tool: CanvasTool) -> None:
        self.active_tool = tool
        if tool != CanvasTool.ARC:
            self.render_state.arc_source_id = None
            self.render_state.arc_preview_world = None
        self._update_cursor()
        self.queue_draw()

    def set_highlights(self, places: Set[str], transitions: Set[str]) -> None:
        self.render_state.highlight_places = set(places)
        self.render_state.highlight_transitions = set(transitions)
        self.queue_draw()

    def zoom_in(self) -> None:
        self._zoom_center(1.18)

    def zoom_out(self) -> None:
        self._zoom_center(1.0 / 1.18)

    def zoom_reset(self) -> None:
        self.viewport.reset()
        self._notify_zoom()
        self.queue_draw()

    def zoom_fit(self) -> None:
        xs = [p.x for p in self.net.places.values()] + [t.x for t in self.net.transitions.values()]
        ys = [p.y for p in self.net.places.values()] + [t.y for t in self.net.transitions.values()]
        if not xs or not ys:
            self.zoom_reset()
            return
        self.viewport.fit_bounds(
            min(xs) - 50,
            min(ys) - 50,
            max(xs) + 50,
            max(ys) + 50,
            max(self.get_width(), 800),
            max(self.get_height(), 600),
        )
        self._notify_zoom()
        self.queue_draw()

    def export_png(self, path: str, width: int = 1600, height: int = 1000) -> None:
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
        cr = cairo.Context(surface)
        vp = ViewportTransform()
        xs = [p.x for p in self.net.places.values()] + [t.x for t in self.net.transitions.values()]
        ys = [p.y for p in self.net.places.values()] + [t.y for t in self.net.transitions.values()]
        if xs and ys:
            vp.fit_bounds(min(xs) - 60, min(ys) - 60, max(xs) + 60, max(ys) + 60, width, height, padding=80)
        self.renderer.render(cr, self.net, RenderState(), width, height, vp.pan_x, vp.pan_y, vp.zoom)
        surface.write_to_png(path)

    # --- Internal event handlers ---

    def _on_draw(self, _area: Gtk.DrawingArea, cr: cairo.Context, w: int, h: int) -> None:
        self.renderer.render(
            cr,
            self.net,
            self.render_state,
            float(w),
            float(h),
            self.viewport.pan_x,
            self.viewport.pan_y,
            self.viewport.zoom,
        )

    def _screen_to_world(self, sx: float, sy: float) -> Tuple[float, float]:
        return self.viewport.screen_to_world(
            sx, sy, float(self.get_width()), float(self.get_height())
        )

    def _zoom_center(self, factor: float) -> None:
        w = max(1.0, float(self.get_width()))
        h = max(1.0, float(self.get_height()))
        self.viewport.zoom_at(factor, w * 0.5, h * 0.5, w, h)
        self._notify_zoom()
        self.queue_draw()

    def _notify_zoom(self) -> None:
        if self._on_zoom_changed:
            self._on_zoom_changed(self.viewport.zoom)

    def _handle_model_mutation(self) -> None:
        self.queue_draw()
        if self._on_net_changed:
            self._on_net_changed()

    def _emit_status(self, msg: str) -> None:
        if self._on_status_message:
            self._on_status_message(msg)

    def _update_cursor(self) -> None:
        if self._space_held or self.active_tool == CanvasTool.PAN:
            self.set_cursor_from_name("grab")
        elif self.active_tool in (CanvasTool.PLACE, CanvasTool.TRANSITION, CanvasTool.ARC):
            self.set_cursor_from_name("crosshair")
        else:
            self.set_cursor_from_name("default")

    def _on_left_pressed(
        self, gesture: Gtk.GestureClick, n_press: int, sx: float, sy: float
    ) -> None:
        self.grab_focus()
        if self._on_canvas_pressed and self._on_canvas_pressed():
            return
        if self._space_held or self.active_tool == CanvasTool.PAN:
            return

        wx, wy = self._screen_to_world(sx, sy)
        hit_node = self.renderer.hit_test_node(self.net, wx, wy)
        hit_arc = None if hit_node else self.renderer.hit_test_arc(self.net, wx, wy)

        if self.active_tool == CanvasTool.PLACE:
            if hit_node is None:
                p = self.net.add_place(x=wx, y=wy)
                self.render_state.selected_node_id = p.id
                self.render_state.selected_arc_id = None
                self._emit_status(f"Place '{p.name}' ajoutée (double-clic pour modifier M0).")
                self._handle_model_mutation()
            return

        if self.active_tool == CanvasTool.TRANSITION:
            if hit_node is None:
                t = self.net.add_transition(x=wx, y=wy)
                self.render_state.selected_node_id = t.id
                self.render_state.selected_arc_id = None
                self._emit_status(f"Transition '{t.name}' ajoutée.")
                self._handle_model_mutation()
            return

        if self.active_tool == CanvasTool.ARC:
            if hit_node is None:
                self.render_state.arc_source_id = None
                self.render_state.arc_preview_world = None
                self.queue_draw()
                return
            if self.render_state.arc_source_id is None:
                self.render_state.arc_source_id = hit_node
                self.render_state.arc_preview_world = (wx, wy)
                self._emit_status("Sélectionnez la cible de l'arc (Place <-> Transition).")
                self.queue_draw()
            else:
                src_id = self.render_state.arc_source_id
                if src_id == hit_node:
                    self.render_state.arc_source_id = None
                    self.render_state.arc_preview_world = None
                    self.queue_draw()
                    return
                try:
                    arc = self.net.add_arc(src_id, hit_node, weight=1)
                    self.render_state.selected_arc_id = arc.id
                    self.render_state.selected_node_id = None
                    self._emit_status("Arc orienté créé (double-clic sur l'arc pour changer le poids).")
                    self._handle_model_mutation()
                except ValueError as err:
                    self._emit_status(str(err))
                finally:
                    self.render_state.arc_source_id = None
                    self.render_state.arc_preview_world = None
                    self.queue_draw()
            return

        if self.active_tool == CanvasTool.DELETE:
            if hit_node:
                if self.net.is_place(hit_node):
                    self.net.remove_place(hit_node)
                else:
                    self.net.remove_transition(hit_node)
                self.render_state.selected_node_id = None
                self._handle_model_mutation()
            elif hit_arc:
                self.net.remove_arc(hit_arc)
                self.render_state.selected_arc_id = None
                self._handle_model_mutation()
            return

        # SELECT tool
        self.render_state.selected_node_id = hit_node
        self.render_state.selected_arc_id = hit_arc
        self.queue_draw()

        if n_press == 2:
            if hit_node:
                self._popover.show_for_node(self.net, hit_node, sx, sy)
            elif hit_arc:
                self._popover.show_for_arc(self.net, hit_arc, sx, sy)

    def _on_right_pressed(
        self, _gesture: Gtk.GestureClick, _n_press: int, sx: float, sy: float
    ) -> None:
        if self._on_canvas_pressed and self._on_canvas_pressed():
            return
        wx, wy = self._screen_to_world(sx, sy)
        hit_node = self.renderer.hit_test_node(self.net, wx, wy)
        if hit_node:
            self.render_state.selected_node_id = hit_node
            self.render_state.selected_arc_id = None
            self.queue_draw()
            self._popover.show_for_node(self.net, hit_node, sx, sy)
            return
        hit_arc = self.renderer.hit_test_arc(self.net, wx, wy)
        if hit_arc:
            self.render_state.selected_arc_id = hit_arc
            self.render_state.selected_node_id = None
            self.queue_draw()
            self._popover.show_for_arc(self.net, hit_arc, sx, sy)

    def _on_drag_begin(self, _gesture: Gtk.GestureDrag, sx: float, sy: float) -> None:
        if self._space_held or self.active_tool == CanvasTool.PAN:
            self._drag_mode = "pan"
            self._drag_start_pan = (self.viewport.pan_x, self.viewport.pan_y)
            self.set_cursor_from_name("grabbing")
            return

        if self.active_tool != CanvasTool.SELECT:
            self._drag_mode = None
            return

        wx, wy = self._screen_to_world(sx, sy)
        hit_node = self.renderer.hit_test_node(self.net, wx, wy)
        if hit_node:
            self._drag_mode = "node"
            self._drag_node_id = hit_node
            if hit_node in self.net.places:
                p = self.net.places[hit_node]
                self._drag_node_origin = (p.x, p.y)
            else:
                t = self.net.transitions[hit_node]
                self._drag_node_origin = (t.x, t.y)
        else:
            # Dragging empty background with Select also pans smoothly like many modern whiteboards
            self._drag_mode = "pan"
            self._drag_start_pan = (self.viewport.pan_x, self.viewport.pan_y)

    def _on_mid_drag_begin(self, _gesture: Gtk.GestureDrag, _sx: float, _sy: float) -> None:
        self._drag_mode = "pan"
        self._drag_start_pan = (self.viewport.pan_x, self.viewport.pan_y)
        self.set_cursor_from_name("grabbing")

    def _on_drag_update(
        self, _gesture: Gtk.GestureDrag, dx: float, dy: float
    ) -> None:
        if self._drag_mode == "pan":
            self.viewport.pan_x = self._drag_start_pan[0] + dx
            self.viewport.pan_y = self._drag_start_pan[1] + dy
            self.queue_draw()
        elif self._drag_mode == "node" and self._drag_node_id:
            nx = self._drag_node_origin[0] + dx / self.viewport.zoom
            ny = self._drag_node_origin[1] + dy / self.viewport.zoom
            if self._drag_node_id in self.net.places:
                self.net.places[self._drag_node_id].x = nx
                self.net.places[self._drag_node_id].y = ny
            elif self._drag_node_id in self.net.transitions:
                self.net.transitions[self._drag_node_id].x = nx
                self.net.transitions[self._drag_node_id].y = ny
            self.queue_draw()

    def _on_mid_drag_update(
        self, _gesture: Gtk.GestureDrag, dx: float, dy: float
    ) -> None:
        self.viewport.pan_x = self._drag_start_pan[0] + dx
        self.viewport.pan_y = self._drag_start_pan[1] + dy
        self.queue_draw()

    def _on_drag_end(self, _gesture: Gtk.GestureDrag, dx: float, dy: float) -> None:
        moved_node = self._drag_mode == "node" and (abs(dx) > 2.0 or abs(dy) > 2.0)
        self._drag_mode = None
        self._drag_node_id = None
        self._update_cursor()
        if moved_node:
            self._handle_model_mutation()

    def _on_motion(self, _ctrl: Gtk.EventControllerMotion, sx: float, sy: float) -> None:
        self._cursor_screen = (sx, sy)
        wx, wy = self._screen_to_world(sx, sy)
        if self.active_tool == CanvasTool.ARC and self.render_state.arc_source_id:
            self.render_state.arc_preview_world = (wx, wy)
        hit_node = self.renderer.hit_test_node(self.net, wx, wy)
        hit_arc = None if hit_node else self.renderer.hit_test_arc(self.net, wx, wy)
        if (
            hit_node != self.render_state.hovered_node_id
            or hit_arc != self.render_state.hovered_arc_id
            or self.render_state.arc_source_id is not None
        ):
            self.render_state.hovered_node_id = hit_node
            self.render_state.hovered_arc_id = hit_arc
            self.queue_draw()

    def _on_scroll(
        self,
        ctrl: Gtk.EventControllerScroll,
        dx: float,
        dy: float,
    ) -> bool:
        state = ctrl.get_current_event_state()
        ctrl_held = bool(state & Gdk.ModifierType.CONTROL_MASK)
        unit = ctrl.get_unit()

        # Figma behavior: Ctrl+Scroll or discrete mouse wheel zooms around cursor;
        # smooth two-finger trackpad scroll pans smoothly.
        if ctrl_held or unit == Gdk.ScrollUnit.WHEEL:
            if abs(dy) < 1e-6:
                return False
            factor = 1.12 if dy < 0 else (1.0 / 1.12)
            sx, sy = self._cursor_screen
            w = max(1.0, float(self.get_width()))
            h = max(1.0, float(self.get_height()))
            self.viewport.zoom_at(factor, sx, sy, w, h)
            self._notify_zoom()
            self.queue_draw()
            return True

        # Smooth trackpad two-finger pan
        self.viewport.pan_x -= dx * 24.0
        self.viewport.pan_y -= dy * 24.0
        self.queue_draw()
        return True

    def _on_pinch_begin(self, _gesture: Gtk.GestureZoom, _seq) -> None:
        self._pinch_base_zoom = self.viewport.zoom

    def _on_pinch_scale(self, gesture: Gtk.GestureZoom, scale: float) -> None:
        ok, cx, cy = gesture.get_bounding_box_center()
        if not ok:
            cx = float(self.get_width()) * 0.5
            cy = float(self.get_height()) * 0.5
        target_zoom = self._pinch_base_zoom * scale
        factor = target_zoom / max(1e-6, self.viewport.zoom)
        self.viewport.zoom_at(
            factor, cx, cy, max(1.0, float(self.get_width())), max(1.0, float(self.get_height()))
        )
        self._notify_zoom()
        self.queue_draw()

    def _on_key_pressed(
        self,
        _ctrl: Gtk.EventControllerKey,
        keyval: int,
        _keycode: int,
        state: Gdk.ModifierType,
    ) -> bool:
        ctrl_held = bool(state & Gdk.ModifierType.CONTROL_MASK)
        shift_held = bool(state & Gdk.ModifierType.SHIFT_MASK)
        if ctrl_held and keyval in (Gdk.KEY_z, Gdk.KEY_Z):
            if shift_held:
                if self._on_redo:
                    self._on_redo()
            else:
                if self._on_undo:
                    self._on_undo()
            return True
        if ctrl_held and keyval in (Gdk.KEY_y, Gdk.KEY_Y):
            if self._on_redo:
                self._on_redo()
            return True
        if keyval == Gdk.KEY_space:
            self._space_held = True
            self._update_cursor()
            return True
        if keyval in (Gdk.KEY_plus, Gdk.KEY_equal, Gdk.KEY_KP_Add):
            self.zoom_in()
            return True
        if keyval in (Gdk.KEY_minus, Gdk.KEY_KP_Subtract):
            self.zoom_out()
            return True
        if keyval == Gdk.KEY_0:
            self.zoom_reset()
            return True
        if keyval in (Gdk.KEY_1, Gdk.KEY_exclam) and (state & Gdk.ModifierType.SHIFT_MASK):
            self.zoom_fit()
            return True
        if keyval in (Gdk.KEY_Delete, Gdk.KEY_BackSpace):
            if self.render_state.selected_node_id:
                nid = self.render_state.selected_node_id
                if self.net.is_place(nid):
                    self.net.remove_place(nid)
                else:
                    self.net.remove_transition(nid)
                self.render_state.selected_node_id = None
                self._handle_model_mutation()
                return True
            if self.render_state.selected_arc_id:
                self.net.remove_arc(self.render_state.selected_arc_id)
                self.render_state.selected_arc_id = None
                self._handle_model_mutation()
                return True
        if keyval == Gdk.KEY_Escape:
            self.render_state.arc_source_id = None
            self.render_state.arc_preview_world = None
            self.render_state.selected_node_id = None
            self.render_state.selected_arc_id = None
            self.queue_draw()
            return True
        return False

    def _on_key_released(
        self,
        _ctrl: Gtk.EventControllerKey,
        keyval: int,
        _keycode: int,
        _state: Gdk.ModifierType,
    ) -> None:
        if keyval == Gdk.KEY_space:
            self._space_held = False
            self._update_cursor()
