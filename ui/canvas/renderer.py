"""Cairo vector renderer and geometric hit-tester for Petri Nets."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional, Set, Tuple

import cairo

from core.model import Arc, PetriNet, PlaceNode, TransitionNode

PLACE_RADIUS = 28.0
TRANS_HALF_W = 8.0
TRANS_HALF_H = 26.0


@dataclass
class RenderState:
    """Transient visual state rendered on top of the PetriNet model."""

    selected_node_id: Optional[str] = None
    selected_arc_id: Optional[str] = None
    hovered_node_id: Optional[str] = None
    hovered_arc_id: Optional[str] = None
    arc_source_id: Optional[str] = None
    arc_preview_world: Optional[Tuple[float, float]] = None
    highlight_places: Set[str] = field(default_factory=set)
    highlight_transitions: Set[str] = field(default_factory=set)


class PetriNetRenderer:
    """Single-responsibility Cairo renderer and hit-tester for PetriNet objects."""

    def render(
        self,
        cr: cairo.Context,
        net: PetriNet,
        state: RenderState,
        width: float,
        height: float,
        pan_x: float,
        pan_y: float,
        zoom: float,
    ) -> None:
        # Pure white canvas background
        cr.set_source_rgb(1.0, 1.0, 1.0)
        cr.paint()

        cr.save()
        cr.translate(width * 0.5 + pan_x, height * 0.5 + pan_y)
        cr.scale(zoom, zoom)

        # Draw subtle origin crosshairs when zoomed cleanly (optional ultra-faint cue)
        self._draw_subtle_origin(cr)

        # Draw arcs first so nodes render cleanly on top
        for arc in net.arcs.values():
            self._draw_arc(cr, net, arc, state)

        # Draw rubber-band preview arc if actively connecting
        if state.arc_source_id and state.arc_preview_world:
            self._draw_preview_arc(cr, net, state.arc_source_id, state.arc_preview_world)

        # Draw places
        for place in net.places.values():
            self._draw_place(cr, place, state)

        # Draw transitions
        for trans in net.transitions.values():
            self._draw_transition(cr, trans, state)

        cr.restore()

    def _draw_subtle_origin(self, cr: cairo.Context) -> None:
        cr.save()
        cr.set_source_rgba(0.0, 0.0, 0.0, 0.045)
        cr.set_line_width(1.0)
        cr.move_to(-12, 0)
        cr.line_to(12, 0)
        cr.move_to(0, -12)
        cr.line_to(0, 12)
        cr.stroke()
        cr.restore()

    def _node_pos(self, net: PetriNet, node_id: str) -> Optional[Tuple[float, float]]:
        if node_id in net.places:
            p = net.places[node_id]
            return p.x, p.y
        if node_id in net.transitions:
            t = net.transitions[node_id]
            return t.x, t.y
        return None

    def _boundary_point(
        self,
        net: PetriNet,
        node_id: str,
        toward_x: float,
        toward_y: float,
    ) -> Tuple[float, float]:
        pos = self._node_pos(net, node_id)
        if pos is None:
            return toward_x, toward_y
        nx, ny = pos
        dx = toward_x - nx
        dy = toward_y - ny
        dist = math.hypot(dx, dy)
        if dist < 1e-6:
            return nx, ny
        ux, uy = dx / dist, dy / dist

        if net.is_place(node_id):
            return nx + ux * (PLACE_RADIUS + 2.0), ny + uy * (PLACE_RADIUS + 2.0)

        # Transition rectangle boundary intersection
        pad_w = TRANS_HALF_W + 2.0
        pad_h = TRANS_HALF_H + 2.0
        tx = abs(pad_w / ux) if abs(ux) > 1e-6 else math.inf
        ty = abs(pad_h / uy) if abs(uy) > 1e-6 else math.inf
        t_hit = min(tx, ty)
        return nx + ux * t_hit, ny + uy * t_hit

    def _arc_control_point(
        self, net: PetriNet, arc: Arc
    ) -> Optional[Tuple[float, float]]:
        """Offset into a smooth quadratic curve if the opposite arc also exists."""
        if net.find_arc(arc.target_id, arc.source_id) is None:
            return None
        p0 = self._node_pos(net, arc.source_id)
        p1 = self._node_pos(net, arc.target_id)
        if not p0 or not p1:
            return None
        mx = (p0[0] + p1[0]) * 0.5
        my = (p0[1] + p1[1]) * 0.5
        dx = p1[0] - p0[0]
        dy = p1[1] - p0[1]
        length = math.hypot(dx, dy)
        if length < 1e-6:
            return mx, my - 40.0
        # Normal vector gives consistent side separation for A->B vs B->A
        nx = -dy / length
        ny = dx / length
        offset = min(46.0, max(26.0, length * 0.22))
        return mx + nx * offset, my + ny * offset

    def _draw_arc(
        self, cr: cairo.Context, net: PetriNet, arc: Arc, state: RenderState
    ) -> None:
        p_src = self._node_pos(net, arc.source_id)
        p_dst = self._node_pos(net, arc.target_id)
        if not p_src or not p_dst:
            return

        ctrl = self._arc_control_point(net, arc)
        aim_from_src = ctrl if ctrl else p_dst
        aim_to_dst = ctrl if ctrl else p_src

        start_x, start_y = self._boundary_point(net, arc.source_id, aim_from_src[0], aim_from_src[1])
        end_x, end_y = self._boundary_point(net, arc.target_id, aim_to_dst[0], aim_to_dst[1])

        is_sel = state.selected_arc_id == arc.id
        is_hov = state.hovered_arc_id == arc.id

        cr.save()
        if is_sel:
            cr.set_source_rgb(0.15, 0.39, 0.92)
            cr.set_line_width(2.6)
        elif is_hov:
            cr.set_source_rgb(0.22, 0.22, 0.22)
            cr.set_line_width(2.2)
        else:
            cr.set_source_rgb(0.10, 0.10, 0.10)
            cr.set_line_width(1.75)

        if ctrl is None:
            cr.move_to(start_x, start_y)
            cr.line_to(end_x, end_y)
            cr.stroke()
            angle = math.atan2(end_y - start_y, end_x - start_x)
            label_x = (start_x + end_x) * 0.5
            label_y = (start_y + end_y) * 0.5
        else:
            # Quadratic Bezier via cubic conversion
            cx1 = start_x + (2.0 / 3.0) * (ctrl[0] - start_x)
            cy1 = start_y + (2.0 / 3.0) * (ctrl[1] - start_y)
            cx2 = end_x + (2.0 / 3.0) * (ctrl[0] - end_x)
            cy2 = end_y + (2.0 / 3.0) * (ctrl[1] - end_y)
            cr.move_to(start_x, start_y)
            cr.curve_to(cx1, cy1, cx2, cy2, end_x, end_y)
            cr.stroke()
            angle = math.atan2(end_y - ctrl[1], end_x - ctrl[0])
            # Midpoint of quadratic Bezier at t=0.5
            label_x = 0.25 * start_x + 0.5 * ctrl[0] + 0.25 * end_x
            label_y = 0.25 * start_y + 0.5 * ctrl[1] + 0.25 * end_y

        self._draw_arrowhead(cr, end_x, end_y, angle)

        if arc.weight > 1:
            self._draw_weight_badge(cr, label_x, label_y, str(arc.weight), is_sel)

        cr.restore()

    def _draw_arrowhead(
        self, cr: cairo.Context, tip_x: float, tip_y: float, angle: float
    ) -> None:
        size = 9.5
        spread = 0.42
        x1 = tip_x - size * math.cos(angle - spread)
        y1 = tip_y - size * math.sin(angle - spread)
        x2 = tip_x - size * math.cos(angle + spread)
        y2 = tip_y - size * math.sin(angle + spread)
        cr.move_to(tip_x, tip_y)
        cr.line_to(x1, y1)
        cr.line_to(x2, y2)
        cr.close_path()
        cr.fill()

    def _draw_weight_badge(
        self, cr: cairo.Context, x: float, y: float, text: str, selected: bool
    ) -> None:
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(11.0)
        ext = cr.text_extents(text)
        pw = max(18.0, ext.width + 10.0)
        ph = 18.0
        r = ph / 2.0

        # Pill background
        cr.save()
        self._rounded_rect(cr, x - pw / 2.0, y - ph / 2.0, pw, ph, r)
        cr.set_source_rgb(1.0, 1.0, 1.0)
        cr.fill_preserve()
        if selected:
            cr.set_source_rgb(0.15, 0.39, 0.92)
        else:
            cr.set_source_rgb(0.15, 0.15, 0.15)
        cr.set_line_width(1.2)
        cr.stroke()

        cr.move_to(
            x - ext.width / 2.0 - ext.x_bearing,
            y - (ext.y_bearing + ext.height / 2.0),
        )
        cr.show_text(text)
        cr.new_path()
        cr.restore()

    def _draw_preview_arc(
        self,
        cr: cairo.Context,
        net: PetriNet,
        source_id: str,
        target_world: Tuple[float, float],
    ) -> None:
        sx, sy = self._boundary_point(net, source_id, target_world[0], target_world[1])
        tx, ty = target_world
        cr.save()
        cr.set_source_rgba(0.15, 0.39, 0.92, 0.78)
        cr.set_line_width(2.0)
        cr.set_dash([6.0, 4.0])
        cr.move_to(sx, sy)
        cr.line_to(tx, ty)
        cr.stroke()
        cr.set_dash([])
        angle = math.atan2(ty - sy, tx - sx)
        self._draw_arrowhead(cr, tx, ty, angle)
        cr.restore()

    def _draw_place(
        self, cr: cairo.Context, place: PlaceNode, state: RenderState
    ) -> None:
        is_sel = state.selected_node_id == place.id or state.arc_source_id == place.id
        is_hov = state.hovered_node_id == place.id
        is_hl = place.id in state.highlight_places

        cr.save()
        # Soft highlight halo if selected or marked for reduction
        if is_sel or is_hl:
            cr.new_sub_path()
            cr.arc(place.x, place.y, PLACE_RADIUS + 5.5, 0, math.tau)
            if is_hl:
                cr.set_source_rgba(0.92, 0.35, 0.05, 0.22)
            else:
                cr.set_source_rgba(0.15, 0.39, 0.92, 0.18)
            cr.fill()

        # Circle body
        cr.new_sub_path()
        cr.arc(place.x, place.y, PLACE_RADIUS, 0, math.tau)
        cr.set_source_rgb(1.0, 1.0, 1.0)
        cr.fill_preserve()

        if is_hl:
            cr.set_source_rgb(0.85, 0.32, 0.04)
            cr.set_line_width(2.5)
        elif is_sel:
            cr.set_source_rgb(0.15, 0.39, 0.92)
            cr.set_line_width(2.5)
        elif is_hov:
            cr.set_source_rgb(0.0, 0.0, 0.0)
            cr.set_line_width(2.3)
        else:
            cr.set_source_rgb(0.08, 0.08, 0.08)
            cr.set_line_width(1.9)
        cr.stroke()

        # Tokens inside place
        self._draw_tokens(cr, place.x, place.y, place.tokens)

        # Label below place
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(12.5)
        ext = cr.text_extents(place.name)
        cr.set_source_rgb(0.12, 0.12, 0.12)
        cr.move_to(
            place.x - ext.width / 2.0 - ext.x_bearing,
            place.y + PLACE_RADIUS + 18.0,
        )
        cr.show_text(place.name)
        cr.new_path()
        cr.restore()

    def _draw_tokens(
        self, cr: cairo.Context, cx: float, cy: float, count: int
    ) -> None:
        if count <= 0:
            return
        cr.set_source_rgb(0.05, 0.05, 0.05)
        if count <= 5:
            offsets = {
                1: [(0, 0)],
                2: [(-7, 0), (7, 0)],
                3: [(0, -7), (-7, 6), (7, 6)],
                4: [(-7, -7), (7, -7), (-7, 7), (7, 7)],
                5: [(0, 0), (-9, -9), (9, -9), (-9, 9), (9, 9)],
            }[count]
            for ox, oy in offsets:
                cr.new_sub_path()
                cr.arc(cx + ox, cy + oy, 4.2, 0, math.tau)
                cr.fill()
        else:
            label = str(count)
            cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(14.0)
            ext = cr.text_extents(label)
            cr.move_to(
                cx - ext.width / 2.0 - ext.x_bearing,
                cy - (ext.y_bearing + ext.height / 2.0),
            )
            cr.show_text(label)
            cr.new_path()

    def _draw_transition(
        self, cr: cairo.Context, trans: TransitionNode, state: RenderState
    ) -> None:
        is_sel = state.selected_node_id == trans.id or state.arc_source_id == trans.id
        is_hov = state.hovered_node_id == trans.id
        is_hl = trans.id in state.highlight_transitions

        cr.save()
        x = trans.x - TRANS_HALF_W
        y = trans.y - TRANS_HALF_H
        w = TRANS_HALF_W * 2.0
        h = TRANS_HALF_H * 2.0

        if is_sel or is_hl:
            self._rounded_rect(cr, x - 5, y - 5, w + 10, h + 10, 6.0)
            if is_hl:
                cr.set_source_rgba(0.92, 0.35, 0.05, 0.24)
            else:
                cr.set_source_rgba(0.15, 0.39, 0.92, 0.20)
            cr.fill()

        self._rounded_rect(cr, x, y, w, h, 3.0)
        if is_hl:
            cr.set_source_rgb(0.85, 0.32, 0.04)
        elif is_sel:
            cr.set_source_rgb(0.15, 0.39, 0.92)
        elif is_hov:
            cr.set_source_rgb(0.18, 0.18, 0.18)
        else:
            cr.set_source_rgb(0.05, 0.05, 0.05)
        cr.fill()

        # Label below transition
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(12.5)
        ext = cr.text_extents(trans.name)
        cr.set_source_rgb(0.12, 0.12, 0.12)
        cr.move_to(
            trans.x - ext.width / 2.0 - ext.x_bearing,
            trans.y + TRANS_HALF_H + 18.0,
        )
        cr.show_text(trans.name)
        cr.new_path()
        cr.restore()

    @staticmethod
    def _rounded_rect(
        cr: cairo.Context, x: float, y: float, w: float, h: float, r: float
    ) -> None:
        r = min(r, w / 2.0, h / 2.0)
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2.0, 0.0)
        cr.arc(x + w - r, y + h - r, r, 0.0, math.pi / 2.0)
        cr.arc(x + r, y + h - r, r, math.pi / 2.0, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 3.0 * math.pi / 2.0)
        cr.close_path()

    # --- Hit testing ---

    def hit_test_node(
        self, net: PetriNet, wx: float, wy: float
    ) -> Optional[str]:
        for place in reversed(list(net.places.values())):
            if math.hypot(wx - place.x, wy - place.y) <= PLACE_RADIUS + 4.0:
                return place.id
        for trans in reversed(list(net.transitions.values())):
            if (
                abs(wx - trans.x) <= TRANS_HALF_W + 6.0
                and abs(wy - trans.y) <= TRANS_HALF_H + 4.0
            ):
                return trans.id
        return None

    def hit_test_arc(
        self, net: PetriNet, wx: float, wy: float, tolerance: float = 10.0
    ) -> Optional[str]:
        best_id: Optional[str] = None
        best_dist = tolerance
        for arc in net.arcs.values():
            p0 = self._node_pos(net, arc.source_id)
            p1 = self._node_pos(net, arc.target_id)
            if not p0 or not p1:
                continue
            ctrl = self._arc_control_point(net, arc)
            if ctrl is None:
                d = self._point_to_segment_dist(wx, wy, p0[0], p0[1], p1[0], p1[1])
            else:
                d = self._point_to_quad_dist(wx, wy, p0, ctrl, p1)
            if d < best_dist:
                best_dist = d
                best_id = arc.id
        return best_id

    @staticmethod
    def _point_to_segment_dist(
        px: float, py: float, ax: float, ay: float, bx: float, by: float
    ) -> float:
        vx, vy = bx - ax, by - ay
        len_sq = vx * vx + vy * vy
        if len_sq < 1e-9:
            return math.hypot(px - ax, py - ay)
        t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / len_sq))
        proj_x = ax + t * vx
        proj_y = ay + t * vy
        return math.hypot(px - proj_x, py - proj_y)

    @staticmethod
    def _point_to_quad_dist(
        px: float,
        py: float,
        p0: Tuple[float, float],
        ctrl: Tuple[float, float],
        p1: Tuple[float, float],
    ) -> float:
        best = math.inf
        steps = 16
        for i in range(steps + 1):
            t = i / steps
            mt = 1.0 - t
            qx = mt * mt * p0[0] + 2 * mt * t * ctrl[0] + t * t * p1[0]
            qy = mt * mt * p0[1] + 2 * mt * t * ctrl[1] + t * t * p1[1]
            best = min(best, math.hypot(px - qx, py - qy))
        return best
