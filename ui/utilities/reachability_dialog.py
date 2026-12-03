"""Single-responsibility Reachability Graph (Graphe des Marquages Accessibles) viewer."""

from __future__ import annotations

import math
from typing import Dict, Optional, Tuple

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gio, Gtk

from core.model import PetriNet
from core.reachability import MarkingEdge, MarkingNode, ReachabilityGraph, ReachabilityGraphBuilder
from core.reductions import ReductionPipeline
from io_utils.serializer import export_reachability_csv
from ui.canvas.viewport import ViewportTransform


class ReachabilityGraphCanvas(Gtk.DrawingArea):
    """Zoomable, pannable Cairo renderer for a ReachabilityGraph."""

    def __init__(self, graph: ReachabilityGraph) -> None:
        super().__init__()
        self._graph = graph
        self._vp = ViewportTransform()
        self._drag_start = (0.0, 0.0)
        self._cursor = (0.0, 0.0)
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.set_draw_func(self._on_draw)

        drag = Gtk.GestureDrag()
        drag.connect("drag-begin", lambda _g, _x, _y: self._begin_pan())
        drag.connect("drag-update", lambda _g, dx, dy: self._update_pan(dx, dy))
        self.add_controller(drag)

        motion = Gtk.EventControllerMotion()
        motion.connect("motion", lambda _c, x, y: setattr(self, "_cursor", (x, y)))
        self.add_controller(motion)

        scroll = Gtk.EventControllerScroll()
        scroll.set_flags(Gtk.EventControllerScrollFlags.BOTH_AXES)
        scroll.connect("scroll", self._on_scroll)
        self.add_controller(scroll)

        self.fit_graph()

    def set_graph(self, graph: ReachabilityGraph) -> None:
        self._graph = graph
        self.fit_graph()
        self.queue_draw()

    def fit_graph(self) -> None:
        if not self._graph.nodes:
            self._vp.reset()
            return
        xs = [n.x for n in self._graph.nodes]
        ys = [n.y for n in self._graph.nodes]
        self._vp.fit_bounds(
            min(xs) - 90,
            min(ys) - 50,
            max(xs) + 90,
            max(ys) + 50,
            max(self.get_width(), 640),
            max(self.get_height(), 460),
            padding=60,
        )

    def _begin_pan(self) -> None:
        self._drag_start = (self._vp.pan_x, self._vp.pan_y)

    def _update_pan(self, dx: float, dy: float) -> None:
        self._vp.pan_x = self._drag_start[0] + dx
        self._vp.pan_y = self._drag_start[1] + dy
        self.queue_draw()

    def _on_scroll(self, _ctrl: Gtk.EventControllerScroll, _dx: float, dy: float) -> bool:
        if abs(dy) < 1e-6:
            return False
        factor = 1.12 if dy < 0 else (1.0 / 1.12)
        self._vp.zoom_at(
            factor,
            self._cursor[0],
            self._cursor[1],
            max(1.0, float(self.get_width())),
            max(1.0, float(self.get_height())),
        )
        self.queue_draw()
        return True

    def _on_draw(self, _da: Gtk.DrawingArea, cr: cairo.Context, w: int, h: int) -> None:
        cr.set_source_rgb(1.0, 1.0, 1.0)
        cr.paint()

        if not self._graph.nodes:
            cr.set_source_rgb(0.45, 0.45, 0.45)
            cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
            cr.set_font_size(14.0)
            cr.move_to(24, 36)
            cr.show_text("Aucune place dans le réseau.")
            return

        cr.save()
        cr.translate(w * 0.5 + self._vp.pan_x, h * 0.5 + self._vp.pan_y)
        cr.scale(self._vp.zoom, self._vp.zoom)

        node_map: Dict[str, MarkingNode] = {n.id: n for n in self._graph.nodes}
        edge_pairs = {(e.source_id, e.target_id) for e in self._graph.edges}

        # Group multi-edges between same pair
        grouped: Dict[Tuple[str, str], list[str]] = {}
        for edge in self._graph.edges:
            grouped.setdefault((edge.source_id, edge.target_id), []).append(edge.transition_name)

        for (src_id, dst_id), labels in grouped.items():
            src = node_map[src_id]
            dst = node_map[dst_id]
            label = ", ".join(labels)
            if src_id == dst_id:
                self._draw_self_loop(cr, src, label)
            else:
                curved = (dst_id, src_id) in edge_pairs
                self._draw_edge(cr, src, dst, label, curved)

        for node in self._graph.nodes:
            self._draw_node(cr, node)

        cr.restore()

    def _draw_self_loop(self, cr: cairo.Context, node: MarkingNode, label: str) -> None:
        cr.save()
        cr.set_source_rgb(0.25, 0.25, 0.25)
        cr.set_line_width(1.5)
        r = 24.0
        cx, cy = node.x + 56.0, node.y - 26.0
        cr.new_sub_path()
        cr.arc(cx, cy, r, 0.2, math.tau - 0.5)
        cr.stroke()
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(11.0)
        cr.move_to(cx + r + 4.0, cy)
        cr.show_text(label)
        cr.new_path()
        cr.restore()

    def _draw_edge(
        self,
        cr: cairo.Context,
        src: MarkingNode,
        dst: MarkingNode,
        label: str,
        curved: bool,
    ) -> None:
        rx, ry = 56.0, 22.0
        dx = dst.x - src.x
        dy = dst.y - src.y
        dist = max(1e-6, math.hypot(dx, dy))
        ux, uy = dx / dist, dy / dist

        sx = src.x + ux * rx * 0.85
        sy = src.y + uy * ry * 1.05
        ex = dst.x - ux * rx * 0.85
        ey = dst.y - uy * ry * 1.05

        cr.save()
        cr.set_source_rgb(0.20, 0.20, 0.20)
        cr.set_line_width(1.5)

        if not curved:
            cr.move_to(sx, sy)
            cr.line_to(ex, ey)
            cr.stroke()
            angle = math.atan2(ey - sy, ex - sx)
            lx, ly = (sx + ex) * 0.5, (sy + ey) * 0.5
        else:
            nx, ny = -uy, ux
            off = min(44.0, max(24.0, dist * 0.2))
            ctrl_x = (sx + ex) * 0.5 + nx * off
            ctrl_y = (sy + ey) * 0.5 + ny * off
            cx1 = sx + (2.0 / 3.0) * (ctrl_x - sx)
            cy1 = sy + (2.0 / 3.0) * (ctrl_y - sy)
            cx2 = ex + (2.0 / 3.0) * (ctrl_x - ex)
            cy2 = ey + (2.0 / 3.0) * (ctrl_y - ey)
            cr.move_to(sx, sy)
            cr.curve_to(cx1, cy1, cx2, cy2, ex, ey)
            cr.stroke()
            angle = math.atan2(ey - ctrl_y, ex - ctrl_x)
            lx = 0.25 * sx + 0.5 * ctrl_x + 0.25 * ex
            ly = 0.25 * sy + 0.5 * ctrl_y + 0.25 * ey

        # Arrowhead
        sz = 8.0
        cr.move_to(ex, ey)
        cr.line_to(ex - sz * math.cos(angle - 0.42), ey - sz * math.sin(angle - 0.42))
        cr.line_to(ex - sz * math.cos(angle + 0.42), ey - sz * math.sin(angle + 0.42))
        cr.close_path()
        cr.fill()

        # Edge label pill
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(11.0)
        ext = cr.text_extents(label)
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.92)
        cr.rectangle(lx - ext.width / 2 - 4, ly - ext.height - 2, ext.width + 8, ext.height + 6)
        cr.fill()
        cr.set_source_rgb(0.10, 0.10, 0.10)
        cr.move_to(lx - ext.width / 2 - ext.x_bearing, ly)
        cr.show_text(label)
        cr.new_path()
        cr.restore()

    def _draw_node(self, cr: cairo.Context, node: MarkingNode) -> None:
        m_text = f"{node.id}: ({', '.join(str(v) for v in node.marking)})"
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(11.5)
        ext = cr.text_extents(m_text)
        w = max(92.0, ext.width + 24.0)
        h = 38.0
        x = node.x - w * 0.5
        y = node.y - h * 0.5

        cr.save()
        # Rounded box
        r = 12.0
        cr.new_sub_path()
        cr.arc(x + w - r, y + r, r, -math.pi / 2, 0)
        cr.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
        cr.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
        cr.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
        cr.close_path()

        if node.index == 0:
            cr.set_source_rgb(0.05, 0.05, 0.05)
            cr.fill_preserve()
            cr.set_source_rgb(0.05, 0.05, 0.05)
            cr.set_line_width(2.0)
            cr.stroke()
            cr.set_source_rgb(1.0, 1.0, 1.0)
        else:
            if node.is_unbounded_witness:
                cr.set_source_rgb(1.0, 0.96, 0.90)
            elif node.is_deadlock:
                cr.set_source_rgb(0.99, 0.93, 0.93)
            else:
                cr.set_source_rgb(1.0, 1.0, 1.0)
            cr.fill_preserve()

            if node.is_unbounded_witness:
                cr.set_source_rgb(0.85, 0.45, 0.05)
            elif node.is_deadlock:
                cr.set_source_rgb(0.82, 0.16, 0.16)
            else:
                cr.set_source_rgb(0.15, 0.15, 0.15)
            cr.set_line_width(1.8)
            cr.stroke()
            cr.set_source_rgb(0.08, 0.08, 0.08)

        cr.move_to(
            node.x - ext.width / 2 - ext.x_bearing,
            node.y - (ext.y_bearing + ext.height / 2),
        )
        cr.show_text(m_text)
        cr.new_path()
        cr.restore()


class ReachabilityWindow(Gtk.Window):
    """Displays the Reachability Graph, metrics, and before/after reduction comparison."""

    def __init__(self, parent: Optional[Gtk.Window], net: PetriNet) -> None:
        super().__init__(
            title="Graphe des Marquages Accessibles",
            transient_for=parent,
            modal=False,
        )
        self.set_default_size(1040, 680)
        self._net = net
        self._builder = ReachabilityGraphBuilder()
        self._showing_reduced = False
        self._current_graph = self._builder.build(net)
        self._reduced_net, self._reduction_steps = ReductionPipeline().reduce_all(net)
        self._reduced_graph = self._builder.build(self._reduced_net)

        self._build_ui()

    def _build_ui(self) -> None:
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(14)
        root.set_margin_bottom(14)
        root.set_margin_start(16)
        root.set_margin_end(16)

        # Header & metrics
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        title_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        title_box.set_hexpand(True)
        title = Gtk.Label(label="Graphe des Marquages Accessibles (depuis M0)", xalign=0.0)
        title.add_css_class("title-3")
        self._places_lbl = Gtk.Label(xalign=0.0)
        self._places_lbl.add_css_class("dim-label")
        title_box.append(title)
        title_box.append(self._places_lbl)
        top.append(title_box)

        self._compare_btn = Gtk.ToggleButton(label="Voir modèle réduit")
        self._compare_btn.connect("toggled", self._on_toggle_reduced)
        top.append(self._compare_btn)

        fit_btn = Gtk.Button(label="Ajuster")
        fit_btn.connect("clicked", lambda _b: (self._canvas.fit_graph(), self._canvas.queue_draw()))
        top.append(fit_btn)

        export_btn = Gtk.Button(label="Exporter CSV")
        export_btn.connect("clicked", self._on_export_csv)
        top.append(export_btn)
        root.append(top)

        self._badges_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        root.append(self._badges_box)

        # Split pane: Graph canvas + State/Edge list
        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        paned.set_vexpand(True)
        paned.set_position(680)

        frame = Gtk.Frame()
        self._canvas = ReachabilityGraphCanvas(self._current_graph)
        frame.set_child(self._canvas)
        paned.set_start_child(frame)

        right_scroll = Gtk.ScrolledWindow()
        self._list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self._list_box.set_margin_top(10)
        self._list_box.set_margin_bottom(10)
        self._list_box.set_margin_start(10)
        self._list_box.set_margin_end(10)
        right_scroll.set_child(self._list_box)
        paned.set_end_child(right_scroll)

        root.append(paned)
        self.set_child(root)
        self._refresh_view()

    def _active_graph(self) -> ReachabilityGraph:
        return self._reduced_graph if self._showing_reduced else self._current_graph

    def _on_toggle_reduced(self, btn: Gtk.ToggleButton) -> None:
        self._showing_reduced = btn.get_active()
        self._canvas.set_graph(self._active_graph())
        self._refresh_view()

    def _refresh_view(self) -> None:
        g = self._active_graph()
        orig = self._current_graph
        red = self._reduced_graph

        order_txt = ", ".join(g.place_names) if g.place_names else "(aucune place)"
        mode_tag = "Modèle Réduit" if self._showing_reduced else "Modèle Original"
        self._places_lbl.set_text(
            f"{mode_tag} • Ordre des places : ({order_txt}) • "
            f"Comparaison : {orig.state_count} états avant réduction → {red.state_count} états après"
        )

        # Refresh badges
        child = self._badges_box.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self._badges_box.remove(child)
            child = nxt

        self._add_badge(f"États accessibles : {g.state_count}", "badge-pill")
        self._add_badge(f"Franchissements : {g.edge_count}", "badge-muted")
        self._add_badge(f"Blocages (Deadlocks) : {len(g.deadlock_nodes)}", "badge-muted")

        if g.unbounded_detected:
            self._add_badge("Réseau NON BORNÉ détecté (explosion)", "badge-warn")
        elif g.truncated:
            self._add_badge(f"Tronqué à {g.max_states_limit} états", "badge-warn")
        else:
            self._add_badge("Réseau Borné (Graphe complet)", "badge-muted")

        # Refresh list
        child = self._list_box.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self._list_box.remove(child)
            child = nxt

        s_hdr = Gtk.Label(label="Marquages Accessibles", xalign=0.0)
        s_hdr.add_css_class("heading")
        self._list_box.append(s_hdr)

        for node in g.nodes:
            flags = []
            if node.index == 0:
                flags.append("M0")
            if node.is_deadlock:
                flags.append("Blocage")
            if node.is_unbounded_witness:
                flags.append("Non borné")
            suffix = f" [{' · '.join(flags)}]" if flags else ""
            lbl = Gtk.Label(
                label=f"{node.id} = {node.format_named(g.place_names)}{suffix}",
                xalign=0.0,
            )
            lbl.set_wrap(True)
            self._list_box.append(lbl)

        e_hdr = Gtk.Label(label="Arcs de Franchissement", xalign=0.0)
        e_hdr.add_css_class("heading")
        e_hdr.set_margin_top(10)
        self._list_box.append(e_hdr)

        for edge in g.edges:
            lbl = Gtk.Label(
                label=f"{edge.source_id} —[{edge.transition_name}]→ {edge.target_id}",
                xalign=0.0,
            )
            self._list_box.append(lbl)

    def _add_badge(self, text: str, css_class: str) -> None:
        lbl = Gtk.Label(label=text)
        lbl.add_css_class(css_class)
        self._badges_box.append(lbl)

    def _on_export_csv(self, _btn: Gtk.Button) -> None:
        dialog = Gtk.FileDialog(title="Exporter le graphe des marquages (CSV)")
        dialog.set_initial_name("reachability_graph.csv")
        dialog.save(self, None, self._on_export_done)

    def _on_export_done(self, dialog: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
        try:
            gfile = dialog.save_finish(res)
            if gfile and gfile.get_path():
                export_reachability_csv(self._active_graph(), gfile.get_path())
        except Exception:
            pass
