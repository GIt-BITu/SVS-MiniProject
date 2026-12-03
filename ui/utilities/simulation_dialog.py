"""Single-responsibility Graph Simulation window powered by PNet."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, Gtk

from core.model import PetriNet
from core.pnet_bridge import PetriNetToPNetBridge
from pnet import PNet

_SERIES_COLORS: Tuple[Tuple[float, float, float], ...] = (
    (0.07, 0.07, 0.07),
    (0.15, 0.39, 0.92),
    (0.86, 0.22, 0.22),
    (0.09, 0.64, 0.29),
    (0.85, 0.47, 0.02),
    (0.49, 0.23, 0.93),
    (0.05, 0.58, 0.53),
    (0.84, 0.19, 0.55),
)


class PNetChartCanvas(Gtk.DrawingArea):
    """Cairo line-chart renderer for graph token evolution over simulation steps."""

    def __init__(self) -> None:
        super().__init__()
        self._steps: List[int] = []
        self._headers: List[str] = []
        self._series: List[List[float]] = []
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.set_content_height(320)
        self.set_draw_func(self._on_draw)

    def set_report(self, report: List[list], display_map: Optional[Dict[str, str]] = None) -> None:
        if not report:
            self._steps, self._headers, self._series = [], [], []
            self.queue_draw()
            return
        raw_headers = list(report[0][1])
        self._headers = [
            display_map.get(h, h) if display_map else h for h in raw_headers
        ]
        self._steps = [int(float(r[0])) for r in report]
        num_cols = len(self._headers)
        self._series = [[] for _ in range(num_cols)]
        for row in report:
            vals = row[2]
            for idx in range(num_cols):
                self._series[idx].append(float(vals[idx]))
        self.queue_draw()

    def _on_draw(self, _da: Gtk.DrawingArea, cr: cairo.Context, w: int, h: int) -> None:
        cr.set_source_rgb(1.0, 1.0, 1.0)
        cr.paint()

        if not self._steps or not self._series:
            cr.set_source_rgb(0.45, 0.45, 0.45)
            cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
            cr.set_font_size(13.0)
            cr.move_to(24, 34)
            cr.show_text("Ajoutez des places et des transitions puis lancez la simulation du graphe.")
            cr.new_path()
            return

        pad_l, pad_r, pad_t, pad_b = 58.0, 175.0, 26.0, 44.0
        plot_w = max(80.0, w - pad_l - pad_r)
        plot_h = max(80.0, h - pad_t - pad_b)

        max_val = max((max(s) for s in self._series if s), default=1.0)
        if max_val <= 0:
            max_val = 1.0
        min_step, max_step = min(self._steps), max(self._steps)
        step_span = max(1, max_step - min_step)

        # Grid & axes
        cr.set_source_rgb(0.92, 0.92, 0.92)
        cr.set_line_width(1.0)
        for k in range(5):
            gy = pad_t + plot_h * (k / 4.0)
            cr.move_to(pad_l, gy)
            cr.line_to(pad_l + plot_w, gy)
            cr.stroke()

            val_lbl = f"{max_val * (1.0 - k / 4.0):.1f}"
            cr.set_source_rgb(0.42, 0.42, 0.42)
            cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
            cr.set_font_size(10.5)
            cr.move_to(8, gy + 4)
            cr.show_text(val_lbl)
            cr.new_path()
            cr.set_source_rgb(0.92, 0.92, 0.92)

        cr.set_source_rgb(0.20, 0.20, 0.20)
        cr.set_line_width(1.4)
        cr.move_to(pad_l, pad_t)
        cr.line_to(pad_l, pad_t + plot_h)
        cr.line_to(pad_l + plot_w, pad_t + plot_h)
        cr.stroke()

        # X axis labels
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
        cr.set_font_size(10.5)
        cr.set_source_rgb(0.35, 0.35, 0.35)
        cr.move_to(pad_l, pad_t + plot_h + 18)
        cr.show_text(f"t = {min_step}")
        cr.move_to(pad_l + plot_w - 42, pad_t + plot_h + 18)
        cr.show_text(f"t = {max_step}")
        cr.new_path()

        # Plot each place series
        for idx, values in enumerate(self._series):
            color = _SERIES_COLORS[idx % len(_SERIES_COLORS)]
            cr.set_source_rgb(*color)
            cr.set_line_width(2.0)
            for i, (st, val) in enumerate(zip(self._steps, values)):
                px = pad_l + ((st - min_step) / step_span) * plot_w
                py = pad_t + plot_h - (val / max_val) * plot_h
                if i == 0:
                    cr.move_to(px, py)
                else:
                    cr.line_to(px, py)
            cr.stroke()

        # Legend on right
        ly = pad_t + 4
        lx = pad_l + plot_w + 16
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(11.0)
        for idx, name in enumerate(self._headers[:12]):
            color = _SERIES_COLORS[idx % len(_SERIES_COLORS)]
            cr.set_source_rgb(*color)
            cr.rectangle(lx, ly - 7, 10, 10)
            cr.fill()
            cr.set_source_rgb(0.15, 0.15, 0.15)
            cr.move_to(lx + 16, ly + 2)
            cr.show_text(name[:18])
            cr.new_path()
            ly += 20


class SimulationWindow(Gtk.Window):
    """Simulates only the active Petri Net graph over discrete time steps."""

    def __init__(self, parent: Optional[Gtk.Window], net: PetriNet) -> None:
        super().__init__(
            title=f"Simulation du Graphe — {net.name}",
            transient_for=parent,
            modal=False,
        )
        self.set_default_size(940, 640)
        self._net = net
        self._last_pnet: Optional[PNet] = None
        self._last_report: List[list] = []
        self._display_map: Optional[Dict[str, str]] = None
        self._build_ui()
        self._run_simulation()

    def _build_ui(self) -> None:
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(16)
        root.set_margin_bottom(16)
        root.set_margin_start(18)
        root.set_margin_end(18)

        # Header
        hdr = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        title = Gtk.Label(label=f"Simulation du Graphe : {self._net.name}", xalign=0.0)
        title.add_css_class("title-3")
        sub = Gtk.Label(
            label="Évolution du marquage des places du graphe courant pas à pas.",
            xalign=0.0,
        )
        sub.add_css_class("dim-label")
        hdr.append(title)
        hdr.append(sub)
        root.append(hdr)

        # Controls bar (only active graph simulation parameters)
        ctrl = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)

        ctrl.append(Gtk.Label(label="Nombre d'étapes :"))
        self._len_spin = Gtk.SpinButton.new_with_range(1, 2000, 5)
        self._len_spin.set_value(40)
        ctrl.append(self._len_spin)

        ctrl.append(Gtk.Label(label="Mode :"))
        self._method_combo = Gtk.ComboBoxText()
        self._method_combo.append("simulate", "simulate() (Mémoire)")
        self._method_combo.append("yield", "simulate_yield() (Générateur)")
        self._method_combo.set_active_id("simulate")
        ctrl.append(self._method_combo)

        run_btn = Gtk.Button(label="Simuler")
        run_btn.add_css_class("suggested-action")
        run_btn.connect("clicked", lambda _b: self._run_simulation())
        ctrl.append(run_btn)

        export_btn = Gtk.Button(label="Exporter CSV")
        export_btn.connect("clicked", self._on_export_csv)
        ctrl.append(export_btn)

        root.append(ctrl)

        # Chart frame
        chart_frame = Gtk.Frame()
        self._chart = PNetChartCanvas()
        chart_frame.set_child(self._chart)
        root.append(chart_frame)

        # Tabular output
        scroll = Gtk.ScrolledWindow()
        scroll.set_vexpand(True)
        self._text_view = Gtk.TextView()
        self._text_view.set_editable(False)
        self._text_view.set_monospace(True)
        scroll.set_child(self._text_view)
        root.append(scroll)

        self.set_child(root)

    def _run_simulation(self) -> None:
        length = int(self._len_spin.get_value())
        tr = PetriNetToPNetBridge().build(self._net)
        pnet_model = tr.pnet_model
        self._display_map = tr.display_names

        method = self._method_combo.get_active_id()
        if method == "yield":
            snaps = [d for d in pnet_model.simulate_yield(length, 1)]
            report = []
            for step_idx, snap in snaps:
                row = pnet_model.report_tokens(snap)
                row[0] = str(step_idx)
                report.append(row)
        else:
            pnet_model.simulate(length, 1, 1)
            report = pnet_model.report_tokens()

        self._last_pnet = pnet_model
        self._last_report = report
        self._chart.set_report(report, self._display_map)
        self._populate_table(report)

    def _populate_table(self, report: List[list]) -> None:
        buf = self._text_view.get_buffer()
        if not report:
            buf.set_text("Aucune place définie dans le graphe.")
            return

        headers = [
            self._display_map.get(h, h) if self._display_map else h
            for h in report[0][1]
        ]
        lines = ["étape\t" + "\t".join(headers)]
        for row in report[:120]:
            vals = "\t".join(
                f"{v:.2f}"
                if isinstance(v, float) and not v.is_integer()
                else str(int(v) if isinstance(v, float) and v.is_integer() else v)
                for v in row[2]
            )
            lines.append(f"{row[0]}\t{vals}")
        if len(report) > 120:
            lines.append(
                f"... ({len(report) - 120} lignes supplémentaires ; utilisez Exporter CSV)"
            )
        buf.set_text("\n".join(lines))

    def _on_export_csv(self, _btn: Gtk.Button) -> None:
        if not self._last_report:
            return
        dialog = Gtk.FileDialog(title="Exporter la simulation du graphe (CSV)")
        dialog.set_initial_name("graph_simulation.csv")
        dialog.save(self, None, self._on_export_done)

    def _on_export_done(self, dialog: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
        try:
            gfile = dialog.save_finish(res)
            if gfile and gfile.get_path():
                headers = ["timestep"] + [
                    self._display_map.get(h, h) if self._display_map else h
                    for h in self._last_report[0][1]
                ]
                with Path(gfile.get_path()).open("w", newline="", encoding="utf-8") as fh:
                    writer = csv.writer(fh)
                    writer.writerow(headers)
                    for row in self._last_report:
                        writer.writerow([row[0]] + [str(x) for x in row[2]])
        except Exception:
            pass
