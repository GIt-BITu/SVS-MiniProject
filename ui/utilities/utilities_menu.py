"""Bottom-left Utilities toggle button and full-height left Utilities sidebar."""

from __future__ import annotations

from typing import Callable, List, Optional

import cairo
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, GLib, Gtk

from core.documents import DocumentStore
from core.presets import PRESETS

_SVG_CLOSE = (
    b'<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">'
    b'<path d="M3.5 3.5L12.5 12.5M12.5 3.5L3.5 12.5" '
    b'stroke="#111111" stroke-width="1.8" stroke-linecap="round"/>'
    b"</svg>"
)

_SVG_CHEVRON_DOWN = (
    b'<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 14 14">'
    b'<path d="M3.2 5.2L7 9.0L10.8 5.2" fill="none" '
    b'stroke="#444444" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>'
    b"</svg>"
)

_SVG_CHEVRON_UP = (
    b'<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 14 14">'
    b'<path d="M3.2 8.8L7 5.0L10.8 8.8" fill="none" '
    b'stroke="#444444" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>'
    b"</svg>"
)


def _svg_image(svg_bytes: bytes, size: int = 16) -> Gtk.Image:
    tex = Gdk.Texture.new_from_bytes(GLib.Bytes.new(svg_bytes))
    img = Gtk.Image.new_from_paintable(tex)
    img.set_pixel_size(size)
    img.set_halign(Gtk.Align.CENTER)
    img.set_valign(Gtk.Align.CENTER)
    return img


def _make_grid_icon() -> Gtk.DrawingArea:
    area = Gtk.DrawingArea()
    area.set_content_width(16)
    area.set_content_height(16)
    area.set_halign(Gtk.Align.CENTER)
    area.set_valign(Gtk.Align.CENTER)

    def draw(_da: Gtk.DrawingArea, cr: cairo.Context, _w: int, _h: int) -> None:
        cr.set_source_rgb(1.0, 1.0, 1.0)
        for row in range(2):
            for col in range(2):
                x = 2.0 + col * 7.0
                y = 2.0 + row * 7.0
                cr.rectangle(x, y, 5.0, 5.0)
        cr.fill()

    area.set_draw_func(draw)
    return area


class UtilitiesButton(Gtk.ToggleButton):
    """Floating bottom-left Utilities button aligned vertically with the center dock."""

    def __init__(self, on_toggled: Callable[[bool], None]) -> None:
        super().__init__()
        self.add_css_class("utilities-btn")
        self.set_halign(Gtk.Align.START)
        self.set_valign(Gtk.Align.END)
        self.set_margin_start(28)
        self.set_margin_bottom(28)

        content = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        content.set_valign(Gtk.Align.CENTER)
        content.append(_make_grid_icon())
        content.append(Gtk.Label(label="Utilities"))
        self.set_child(content)

        self.connect("toggled", lambda btn: on_toggled(btn.get_active()))


class UtilitiesSidebar(Gtk.Revealer):
    """Full-height sliding left sidebar panel opened by the bottom-left Utilities button."""

    def __init__(
        self,
        store: DocumentStore,
        current_view: str,
        toggle_button: UtilitiesButton,
        on_switch_view: Callable[[str], None],
        on_select_document: Callable[[str], None],
        on_close_document: Callable[[str], None],
        on_new_graph: Callable[[], None],
        on_open_json: Callable[[], None],
        on_save_json: Callable[[], None],
        on_open_reachability: Callable[[], None],
        on_open_reductions: Callable[[], None],
        on_open_simulation: Callable[[], None],
        on_load_preset: Callable[[str], None],
        on_auto_layout: Optional[Callable[[], None]],
        on_export_png: Optional[Callable[[], None]],
        on_open_docs: Callable[[], None],
        on_back_to_selector: Callable[[], None],
    ) -> None:
        super().__init__()
        self.set_transition_type(Gtk.RevealerTransitionType.SLIDE_RIGHT)
        self.set_transition_duration(200)
        self.set_reveal_child(False)
        self.set_halign(Gtk.Align.START)
        self.set_valign(Gtk.Align.FILL)
        self.set_vexpand(True)
        self.set_margin_start(0)
        self.set_margin_top(0)
        self.set_margin_bottom(0)

        self._store = store
        self._current_view = current_view
        self._toggle_btn = toggle_button
        self._on_switch_view = on_switch_view
        self._on_select_document = on_select_document
        self._on_close_document = on_close_document
        self._on_new_graph = on_new_graph
        self._on_open_json = on_open_json
        self._on_save_json = on_save_json
        self._on_open_reachability = on_open_reachability
        self._on_open_reductions = on_open_reductions
        self._on_open_simulation = on_open_simulation
        self._on_load_preset = on_load_preset
        self._on_auto_layout = on_auto_layout
        self._on_export_png = on_export_png
        self._on_open_docs = on_open_docs
        self._on_back_to_selector = on_back_to_selector

        self._panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._panel.add_css_class("utilities-sidebar")
        self._panel.set_size_request(300, -1)
        self._panel.set_vexpand(True)

        # Full-bar Sidebar Header with SVG X close button
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        hdr.set_margin_top(18)
        hdr.set_margin_bottom(12)
        hdr.set_margin_start(18)
        hdr.set_margin_end(14)

        ttl = Gtk.Label(label="Utilities", xalign=0.0)
        ttl.add_css_class("title-3")
        ttl.set_hexpand(True)
        hdr.append(ttl)

        close_btn = Gtk.Button()
        close_btn.add_css_class("sidebar-close-btn")
        close_btn.set_valign(Gtk.Align.CENTER)
        close_btn.set_tooltip_text("Fermer le panneau Utilities")
        close_btn.set_child(_svg_image(_SVG_CLOSE, 15))
        close_btn.connect("clicked", lambda _b: self.close_sidebar())
        hdr.append(close_btn)
        self._panel.append(hdr)

        sep = Gtk.Separator(orientation=Gtk.Orientation.HORIZONTAL)
        self._panel.append(sep)

        self._scroll = Gtk.ScrolledWindow()
        self._scroll.set_vexpand(True)
        self._scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self._panel.append(self._scroll)

        self.set_child(self._panel)
        self.rebuild_menu()

    def set_open(self, is_open: bool) -> None:
        if is_open:
            self.rebuild_menu()
        self.set_reveal_child(is_open)

    def close_sidebar(self) -> None:
        if self._toggle_btn.get_active():
            self._toggle_btn.set_active(False)
        self.set_reveal_child(False)

    def rebuild_menu(self) -> None:
        menu_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        menu_box.set_margin_top(12)
        menu_box.set_margin_bottom(24)
        menu_box.set_margin_start(14)
        menu_box.set_margin_end(14)

        def add_section_title(text: str) -> None:
            lbl = Gtk.Label(label=text, xalign=0.0)
            lbl.add_css_class("caption-heading")
            lbl.add_css_class("dim-label")
            lbl.set_margin_top(10)
            lbl.set_margin_bottom(2)
            lbl.set_margin_start(10)
            menu_box.append(lbl)

        def add_item(label: str, cb: Callable[[], None], close_after: bool = True) -> None:
            btn = Gtk.Button()
            btn.add_css_class("popover-menu-btn")
            lbl = Gtk.Label(label=label, xalign=0.0)
            lbl.set_wrap(True)
            btn.set_child(lbl)

            def _clicked(_b: Gtk.Button) -> None:
                if close_after:
                    self.close_sidebar()
                cb()

            btn.connect("clicked", _clicked)
            menu_box.append(btn)

        def add_folder(label: str, rows: List[Gtk.Widget], expanded: bool = False) -> None:
            container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)

            header_btn = Gtk.Button()
            header_btn.add_css_class("popover-menu-btn")
            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            lbl = Gtk.Label(label=label, xalign=0.0)
            lbl.set_hexpand(True)
            row_box.append(lbl)

            arrow_holder = Gtk.Box()
            arrow_holder.set_valign(Gtk.Align.CENTER)
            arrow_holder.append(
                _svg_image(_SVG_CHEVRON_UP if expanded else _SVG_CHEVRON_DOWN, 14)
            )
            row_box.append(arrow_holder)
            header_btn.set_child(row_box)

            revealer = Gtk.Revealer()
            revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_DOWN)
            revealer.set_transition_duration(150)
            revealer.set_reveal_child(expanded)

            inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            inner.set_margin_start(12)
            inner.set_margin_top(2)
            for w in rows:
                inner.append(w)
            revealer.set_child(inner)

            def on_toggle(_b: Gtk.Button) -> None:
                new_state = not revealer.get_reveal_child()
                revealer.set_reveal_child(new_state)
                old = arrow_holder.get_first_child()
                if old is not None:
                    arrow_holder.remove(old)
                arrow_holder.append(
                    _svg_image(_SVG_CHEVRON_UP if new_state else _SVG_CHEVRON_DOWN, 14)
                )

            header_btn.connect("clicked", on_toggle)
            container.append(header_btn)
            container.append(revealer)
            menu_box.append(container)

        # 1. Fichiers & Graphes
        add_section_title("Fichiers & Graphes")
        add_item("Nouveau Graphe", self._on_new_graph, close_after=False)
        add_item("Ouvrir un Graphe (JSON)…", self._on_open_json, close_after=True)
        add_item("Enregistrer le Graphe (JSON)…", self._on_save_json, close_after=True)

        docs = self._store.documents
        if len(docs) > 2:
            doc_rows = [self._build_doc_row(doc) for doc in docs]
            add_folder(f"Graphes Ouverts ({len(docs)})", doc_rows, expanded=True)
        elif len(docs) == 2:
            add_section_title("Graphes Ouverts")
            for doc in docs:
                menu_box.append(self._build_doc_row(doc))

        # 2. Vue, Analyse & Réduction
        add_section_title("Vue, Analyse & Réduction")
        if self._current_view == "graphical":
            add_item(
                "Voir la Matrice du Graphe (Pre, Post, C, M0)",
                lambda: self._on_switch_view("matrix"),
            )
        else:
            add_item(
                "Voir le Graphe (Éditeur Graphique)",
                lambda: self._on_switch_view("graphical"),
            )

        add_item("Techniques de Réduction (6 règles SVS)", self._on_open_reductions)
        add_item("Graphe des Marquages Accessibles", self._on_open_reachability)
        add_item("Simulation du Graphe", self._on_open_simulation)

        # 3. Exemples & Outils
        add_section_title("Exemples & Outils")
        preset_rows: List[Gtk.Widget] = []
        for preset in PRESETS:
            b = Gtk.Button()
            b.add_css_class("popover-menu-btn")
            b.set_child(Gtk.Label(label=preset.title, xalign=0.0))
            b.connect(
                "clicked",
                lambda _b, k=preset.key: (self.close_sidebar(), self._on_load_preset(k)),
            )
            preset_rows.append(b)
        add_folder("Exemples Prédéfinis", preset_rows, expanded=False)

        if self._on_auto_layout is not None:
            add_item("Réorganiser automatiquement (Auto-Layout)", self._on_auto_layout)
        if self._on_export_png is not None:
            add_item("Exporter Image PNG…", self._on_export_png)

        add_item("Documentation & Référence", self._on_open_docs)
        add_item("Écran d'accueil (Choix du mode)", self._on_back_to_selector)

        self._scroll.set_child(menu_box)

    def _build_doc_row(self, doc) -> Gtk.Box:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        is_active = doc.doc_id == self._store.active_id
        prefix = "● " if is_active else "○ "

        btn = Gtk.Button()
        btn.set_hexpand(True)
        btn.add_css_class("popover-doc-active" if is_active else "popover-menu-btn")
        btn.set_child(Gtk.Label(label=f"{prefix}{doc.display_title}", xalign=0.0))
        btn.connect(
            "clicked",
            lambda _b, did=doc.doc_id: self._on_select_document(did),
        )
        row.append(btn)

        if len(self._store.documents) > 1:
            close_btn = Gtk.Button()
            close_btn.add_css_class("popover-menu-btn")
            close_btn.set_tooltip_text("Fermer ce graphe")
            close_btn.set_child(_svg_image(_SVG_CLOSE, 12))
            close_btn.connect(
                "clicked",
                lambda _b, did=doc.doc_id: (
                    self._on_close_document(did),
                    self.rebuild_menu(),
                ),
            )
            row.append(close_btn)
        return row
