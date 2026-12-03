"""Initial Mode Selector screen: choose Graphical Editor or Matrix Representation."""

from __future__ import annotations

import math
from typing import Callable

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk


def _make_mode_illustration(kind: str) -> Gtk.DrawingArea:
    area = Gtk.DrawingArea()
    area.set_content_width(220)
    area.set_content_height(100)
    area.set_halign(Gtk.Align.CENTER)
    area.set_valign(Gtk.Align.CENTER)

    def draw(_da: Gtk.DrawingArea, cr: cairo.Context, w: int, h: int) -> None:
        cr.set_source_rgb(0.08, 0.08, 0.08)
        cr.set_line_width(2.0)
        cy = h * 0.5
        if kind == "graphical":
            # Place -> Transition -> Place mini diagram
            cr.new_sub_path()
            cr.arc(48, cy, 18, 0, math.tau)
            cr.stroke()
            cr.new_sub_path()
            cr.arc(48, cy, 4, 0, math.tau)
            cr.fill()

            cr.move_to(68, cy)
            cr.line_to(98, cy)
            cr.stroke()
            cr.move_to(98, cy)
            cr.line_to(91, cy - 4)
            cr.line_to(91, cy + 4)
            cr.close_path()
            cr.fill()

            cr.rectangle(103, cy - 22, 12, 44)
            cr.fill()

            cr.move_to(117, cy)
            cr.line_to(148, cy)
            cr.stroke()
            cr.move_to(148, cy)
            cr.line_to(141, cy - 4)
            cr.line_to(141, cy + 4)
            cr.close_path()
            cr.fill()

            cr.new_sub_path()
            cr.arc(170, cy, 18, 0, math.tau)
            cr.stroke()
        else:
            # Clean 3x3 matrix bracket preview
            x0, y0, mw, mh = 55, 18, 110, 64
            cr.move_to(x0 + 10, y0)
            cr.line_to(x0, y0)
            cr.line_to(x0, y0 + mh)
            cr.line_to(x0 + 10, y0 + mh)
            cr.move_to(x0 + mw - 10, y0)
            cr.line_to(x0 + mw, y0)
            cr.line_to(x0 + mw, y0 + mh)
            cr.line_to(x0 + mw - 10, y0 + mh)
            cr.stroke()

            cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(13.0)
            rows = [["-1", " 0", " 1"], [" 1", "-1", " 0"], [" 0", " 1", "-1"]]
            for r_i, row in enumerate(rows):
                for c_i, val in enumerate(row):
                    cr.move_to(x0 + 18 + c_i * 30, y0 + 21 + r_i * 19)
                    cr.show_text(val)

    area.set_draw_func(draw)
    return area


class ModeSelectorView(Gtk.Box):
    """Single-responsibility entry screen asking how to create the Petri Net."""

    def __init__(
        self,
        on_choose_graphical: Callable[[], None],
        on_choose_matrix: Callable[[], None],
        on_load_demo: Callable[[], None],
        on_open_file: Callable[[], None],
        on_open_docs: Callable[[], None],
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.add_css_class("mode-selector-page")
        self.set_vexpand(True)
        self.set_hexpand(True)
        self.set_valign(Gtk.Align.CENTER)
        self.set_halign(Gtk.Align.CENTER)

        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=28)
        inner.set_margin_top(36)
        inner.set_margin_bottom(36)
        inner.set_margin_start(36)
        inner.set_margin_end(36)
        inner.set_halign(Gtk.Align.CENTER)

        # Header
        hdr = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        hdr.set_halign(Gtk.Align.CENTER)
        title = Gtk.Label(label="Réduction & Analyse des Réseaux de Petri")
        title.add_css_class("mode-title")
        subtitle = Gtk.Label(
            label="Choisissez votre méthode de création pour commencer"
        )
        subtitle.add_css_class("mode-subtitle")
        hdr.append(title)
        hdr.append(subtitle)
        inner.append(hdr)

        # Two main choice cards
        cards = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=22, homogeneous=True)
        cards.set_halign(Gtk.Align.CENTER)

        cards.append(
            self._build_card(
                kind="graphical",
                title="Éditeur Graphique",
                desc="Toile blanche interactive avec zoom type Figma, dessin des places, transitions et arcs.",
                on_click=on_choose_graphical,
            )
        )
        cards.append(
            self._build_card(
                kind="matrix",
                title="Représentation Matricielle",
                desc="Saisie structurée des matrices Pre, Post, d'incidence C et du marquage initial M0.",
                on_click=on_choose_matrix,
            )
        )
        inner.append(cards)

        # Secondary subtle shortcuts
        quick = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        quick.set_halign(Gtk.Align.CENTER)

        demo_btn = Gtk.Button(label="Charger Démo (6 Réductions)")
        demo_btn.add_css_class("secondary-pill-btn")
        demo_btn.connect("clicked", lambda _b: on_load_demo())

        open_btn = Gtk.Button(label="Ouvrir JSON…")
        open_btn.add_css_class("secondary-pill-btn")
        open_btn.connect("clicked", lambda _b: on_open_file())

        docs_btn = Gtk.Button(label="Référence & Whitepaper PNet")
        docs_btn.add_css_class("secondary-pill-btn")
        docs_btn.connect("clicked", lambda _b: on_open_docs())

        quick.append(demo_btn)
        quick.append(open_btn)
        quick.append(docs_btn)
        inner.append(quick)

        self.append(inner)

    def _build_card(
        self,
        kind: str,
        title: str,
        desc: str,
        on_click: Callable[[], None],
    ) -> Gtk.Button:
        btn = Gtk.Button()
        btn.add_css_class("mode-card")
        btn.set_size_request(300, 230)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_valign(Gtk.Align.CENTER)
        box.append(_make_mode_illustration(kind))

        t_lbl = Gtk.Label(label=title)
        t_lbl.add_css_class("mode-card-title")
        box.append(t_lbl)

        d_lbl = Gtk.Label(label=desc)
        d_lbl.add_css_class("mode-card-desc")
        d_lbl.set_wrap(True)
        d_lbl.set_justify(Gtk.Justification.CENTER)
        d_lbl.set_max_width_chars(32)
        box.append(d_lbl)

        btn.set_child(box)
        btn.connect("clicked", lambda _b: on_click())
        return btn
