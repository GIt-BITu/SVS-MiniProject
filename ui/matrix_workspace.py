"""Full-screen zoomable Matrix Workspace matching the Graphical Workspace aesthetic."""

from __future__ import annotations

from typing import Callable, List, Optional, Tuple

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, GLib, Gsk, Gtk

from core.documents import DocumentStore
from core.model import PetriNet

from .doc_name_pill import EditableDocNamePill
from .undo_redo_pill import UndoRedoPill
from .utilities.utilities_menu import UtilitiesButton, UtilitiesSidebar


class ZoomableBox(Gtk.Widget):
    """Single-responsibility GTK4 container scaling its child smoothly with GSK."""

    def __init__(self, child: Gtk.Widget) -> None:
        super().__init__()
        self._zoom = 1.0
        self._child: Optional[Gtk.Widget] = child
        self._child.set_parent(self)
        self.set_halign(Gtk.Align.CENTER)
        self.set_valign(Gtk.Align.START)

    @property
    def zoom(self) -> float:
        return self._zoom

    def set_zoom(self, zoom: float) -> None:
        self._zoom = max(0.40, min(1.80, float(zoom)))
        self.queue_resize()

    def do_measure(self, orientation: Gtk.Orientation, for_size: int) -> Tuple[int, int, int, int]:
        if self._child is None:
            return 1, 1, -1, -1
        m, n, _, _ = self._child.measure(orientation, -1)
        return (
            max(1, int(round(m * self._zoom))),
            max(1, int(round(n * self._zoom))),
            -1,
            -1,
        )

    def do_size_allocate(self, width: int, height: int, baseline: int) -> None:
        if self._child is None:
            return
        uw = max(1, int(round(width / self._zoom)))
        uh = max(1, int(round(height / self._zoom)))
        transform = Gsk.Transform().scale(self._zoom, self._zoom)
        self._child.allocate(uw, uh, -1, transform)

    def do_dispose(self) -> None:
        if self._child is not None:
            self._child.unparent()
            self._child = None
        Gtk.Widget.do_dispose(self)


class MatrixWorkspace(Gtk.Overlay):
    """Pure white zoomable matrix workspace with black dock, left Utilities sidebar, and Undo/Redo."""

    def __init__(
        self,
        store: DocumentStore,
        on_net_updated: Callable[[PetriNet], None],
        on_renamed: Callable[[str], None],
        on_undo: Callable[[], None],
        on_redo: Callable[[], None],
        on_switch_to_graphical: Callable[[], None],
        utilities_factory: Callable[[], Tuple[UtilitiesButton, UtilitiesSidebar]],
    ) -> None:
        super().__init__()
        self._store = store
        self._on_net_updated = on_net_updated
        self._on_undo = on_undo
        self._on_redo = on_redo
        self._on_switch_to_graphical = on_switch_to_graphical
        self._syncing = False
        self._status_timeout_id: Optional[int] = None
        self._pinch_base_zoom = 1.0

        self._place_names: List[str] = []
        self._trans_names: List[str] = []
        self._m0: List[int] = []
        self._pre: List[List[int]] = []
        self._post: List[List[int]] = []
        self._c_labels: List[List[Gtk.Label]] = []

        # 1. Pure white scrollable & zoomable matrix content
        bg = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        bg.add_css_class("mode-selector-page")
        bg.set_hexpand(True)
        bg.set_vexpand(True)

        self._scroll = Gtk.ScrolledWindow()
        self._scroll.set_vexpand(True)
        self._scroll.set_hexpand(True)
        self._scroll.set_focusable(True)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        outer.set_halign(Gtk.Align.CENTER)
        outer.set_valign(Gtk.Align.START)
        outer.set_margin_top(74)
        outer.set_margin_bottom(120)
        outer.set_margin_start(36)
        outer.set_margin_end(36)

        hdr = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        hdr.set_halign(Gtk.Align.CENTER)
        title = Gtk.Label(label="Représentation Matricielle du Réseau de Petri")
        title.add_css_class("title-2")
        sub = Gtk.Label(
            label="Éditez les matrices Pre / Post et M0 • Ctrl+Molette ou Pinch pour zoomer."
        )
        sub.add_css_class("dim-label")
        hdr.append(title)
        hdr.append(sub)
        outer.append(hdr)

        self._grid_container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        self._grid_container.set_halign(Gtk.Align.CENTER)
        outer.append(self._grid_container)

        self._zoom_box = ZoomableBox(outer)
        self._scroll.set_child(self._zoom_box)
        bg.append(self._scroll)
        self.set_child(bg)

        # Ctrl+Scroll & Pinch zoom gestures on matrix scroll area
        scroll_ctrl = Gtk.EventControllerScroll()
        scroll_ctrl.set_flags(Gtk.EventControllerScrollFlags.VERTICAL)
        scroll_ctrl.connect("scroll", self._on_matrix_scroll)
        self._scroll.add_controller(scroll_ctrl)

        pinch = Gtk.GestureZoom()
        pinch.connect("begin", lambda *_a: setattr(self, "_pinch_base_zoom", self._zoom_box.zoom))
        pinch.connect("scale-changed", lambda _g, s: self._set_zoom(self._pinch_base_zoom * s))
        self._scroll.add_controller(pinch)

        # 2. Top-left editable graph name pill (no shadow, Enter returns focus to scroll)
        self._doc_pill = EditableDocNamePill(
            "Matriciel",
            on_renamed=on_renamed,
            on_commit=self._scroll.grab_focus,
        )
        self.add_overlay(self._doc_pill)

        # 3. Pure black centered bottom dock (with zoom controls + matrix actions)
        dock_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        dock_wrap.set_halign(Gtk.Align.CENTER)
        dock_wrap.set_valign(Gtk.Align.END)
        dock_wrap.set_margin_bottom(28)

        self._dock_tip = Gtk.Label(label="Édition Matricielle (Pre · Post · C · M0)")
        self._dock_tip.add_css_class("dock-tooltip-pill")
        self._dock_tip.set_halign(Gtk.Align.CENTER)
        dock_wrap.append(self._dock_tip)

        pill = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        pill.add_css_class("black-dock")
        pill.set_valign(Gtk.Align.CENTER)

        zoom_out_btn = Gtk.Button(label="−")
        zoom_out_btn.add_css_class("dock-tool-btn")
        zoom_out_btn.set_valign(Gtk.Align.CENTER)
        zoom_out_btn.connect("clicked", lambda _b: self._set_zoom(self._zoom_box.zoom / 1.12))
        self._attach_hover(zoom_out_btn, "Dézoomer la matrice")
        pill.append(zoom_out_btn)

        self._zoom_lbl_btn = Gtk.Button(label="100%")
        self._zoom_lbl_btn.add_css_class("dock-zoom-pill")
        self._zoom_lbl_btn.set_valign(Gtk.Align.CENTER)
        self._zoom_lbl_btn.connect("clicked", lambda _b: self._set_zoom(1.0))
        self._attach_hover(self._zoom_lbl_btn, "Réinitialiser le zoom (100%)")
        pill.append(self._zoom_lbl_btn)

        zoom_in_btn = Gtk.Button(label="+")
        zoom_in_btn.add_css_class("dock-tool-btn")
        zoom_in_btn.set_valign(Gtk.Align.CENTER)
        zoom_in_btn.connect("clicked", lambda _b: self._set_zoom(self._zoom_box.zoom * 1.12))
        self._attach_hover(zoom_in_btn, "Zoomer sur la matrice")
        pill.append(zoom_in_btn)

        sep0 = Gtk.Box()
        sep0.add_css_class("dock-separator")
        sep0.set_valign(Gtk.Align.CENTER)
        pill.append(sep0)

        for label, cb, tip in (
            ("+ Place", self._add_place, "Ajouter une ligne (Place)"),
            ("− Place", self._remove_place, "Retirer la dernière Place"),
            ("+ Transition", self._add_transition, "Ajouter une colonne (Transition)"),
            ("− Transition", self._remove_transition, "Retirer la dernière Transition"),
        ):
            btn = Gtk.Button(label=label)
            btn.add_css_class("matrix-dock-btn")
            btn.set_valign(Gtk.Align.CENTER)
            btn.connect("clicked", lambda _b, fn=cb: fn())
            self._attach_hover(btn, tip)
            pill.append(btn)

        sep = Gtk.Box()
        sep.add_css_class("dock-separator")
        sep.set_valign(Gtk.Align.CENTER)
        pill.append(sep)

        graph_btn = Gtk.Button(label="Voir en Graphe ↗")
        graph_btn.add_css_class("matrix-dock-primary")
        graph_btn.set_valign(Gtk.Align.CENTER)
        graph_btn.connect("clicked", lambda _b: self._on_switch_to_graphical())
        self._attach_hover(graph_btn, "Basculer vers l'Éditeur Graphique")
        pill.append(graph_btn)

        dock_wrap.append(pill)
        self.add_overlay(dock_wrap)

        # 4. Bottom-left Utilities button + full-height sliding left sidebar
        self.utilities_btn, self.utilities_sidebar = utilities_factory()
        self.add_overlay(self.utilities_btn)
        self.add_overlay(self.utilities_sidebar)

        bg_click = Gtk.GestureClick()
        bg_click.connect("pressed", lambda *_a: self._dismiss_sidebar_if_open())
        bg.add_controller(bg_click)

        # 5. Bottom-right Undo/Redo pill
        self.undo_redo_pill = UndoRedoPill(
            on_undo=self._on_undo,
            on_redo=self._on_redo,
        )
        self.add_overlay(self.undo_redo_pill)

        # 6. Subtle transient status pill (top-center)
        self._status_pill = Gtk.Label()
        self._status_pill.add_css_class("status-pill")
        self._status_pill.set_halign(Gtk.Align.CENTER)
        self._status_pill.set_valign(Gtk.Align.START)
        self._status_pill.set_margin_top(20)
        self._status_pill.set_visible(False)
        self.add_overlay(self._status_pill)

    def _set_zoom(self, zoom: float) -> None:
        self._zoom_box.set_zoom(zoom)
        self._zoom_lbl_btn.set_label(f"{int(round(self._zoom_box.zoom * 100))}%")

    def _on_matrix_scroll(
        self, ctrl: Gtk.EventControllerScroll, _dx: float, dy: float
    ) -> bool:
        state = ctrl.get_current_event_state()
        if state & Gdk.ModifierType.CONTROL_MASK:
            if abs(dy) < 1e-6:
                return False
            factor = 1.12 if dy < 0 else (1.0 / 1.12)
            self._set_zoom(self._zoom_box.zoom * factor)
            return True
        return False

    def _dismiss_sidebar_if_open(self) -> None:
        if self.utilities_sidebar.get_reveal_child():
            self.utilities_sidebar.close_sidebar()

    def _attach_hover(self, widget: Gtk.Widget, tip: str) -> None:
        motion = Gtk.EventControllerMotion()
        motion.connect("enter", lambda *_a: self._dock_tip.set_text(tip))
        motion.connect(
            "leave",
            lambda *_a: self._dock_tip.set_text("Édition Matricielle (Pre · Post · C · M0)"),
        )
        widget.add_controller(motion)

    def show_status(self, message: str, duration_ms: int = 3000) -> None:
        self._status_pill.set_text(message)
        self._status_pill.set_visible(True)
        if self._status_timeout_id is not None:
            GLib.source_remove(self._status_timeout_id)
            self._status_timeout_id = None

        def _hide() -> bool:
            self._status_pill.set_visible(False)
            self._status_timeout_id = None
            return False

        self._status_timeout_id = GLib.timeout_add(duration_ms, _hide)

    def refresh_chrome(self) -> None:
        doc = self._store.active
        self._doc_pill.set_name(doc.title)
        self.undo_redo_pill.set_state(doc.history.can_undo, doc.history.can_redo)
        self.utilities_sidebar.rebuild_menu()

    def load_from_active_document(self) -> None:
        self._syncing = True
        doc = self._store.active
        net = doc.net
        places, transitions, pre, post, _, m0 = net.to_matrices()

        self._place_names = [p.name for p in places] or ["p1", "p2"]
        self._trans_names = [t.name for t in transitions] or ["t1"]
        num_p = len(self._place_names)
        num_t = len(self._trans_names)

        if not places and not transitions:
            self._m0 = [1, 0]
            self._pre = [[1], [0]]
            self._post = [[0], [1]]
            self._syncing = False
            self._push_to_model(record_history=False)
        else:
            self._m0 = [m0[i] if i < len(m0) else 0 for i in range(num_p)]
            self._pre = [
                [pre[i][j] if i < len(pre) and j < len(pre[i]) else 0 for j in range(num_t)]
                for i in range(num_p)
            ]
            self._post = [
                [post[i][j] if i < len(post) and j < len(post[i]) else 0 for j in range(num_t)]
                for i in range(num_p)
            ]
            self._syncing = False

        self._rebuild_grids()
        self.refresh_chrome()
        self._scroll.grab_focus()

    def _push_to_model(self, record_history: bool = True) -> None:
        if self._syncing:
            return
        doc = self._store.active
        new_net = PetriNet.from_matrices(
            place_names=list(self._place_names),
            transition_names=list(self._trans_names),
            pre=self._pre,
            post=self._post,
            m0=self._m0,
            name=doc.title,
            existing_net=doc.net,
        )
        if record_history:
            doc.record_change(new_net)
            self.undo_redo_pill.set_state(doc.history.can_undo, doc.history.can_redo)
        else:
            doc.net = new_net
            doc.history.reset(new_net)
        self._on_net_updated(new_net)

    def _rebuild_grids(self) -> None:
        child = self._grid_container.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            self._grid_container.remove(child)
            child = nxt

        self._c_labels = []
        num_p = len(self._place_names)
        num_t = len(self._trans_names)

        # Row 1: M0 + Transition names
        top_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
        top_row.set_halign(Gtk.Align.CENTER)

        m0_card = self._make_card("Places & Marquage Initial (M0)")
        m0_grid = Gtk.Grid(column_spacing=10, row_spacing=8)
        m0_grid.attach(Gtk.Label(label="Place", xalign=0.0), 0, 0, 1, 1)
        m0_grid.attach(Gtk.Label(label="M0", xalign=0.5), 1, 0, 1, 1)
        for i in range(num_p):
            pe = Gtk.Entry()
            pe.set_width_chars(9)
            pe.set_text(self._place_names[i])
            pe.connect("changed", self._on_place_name_changed, i)
            m0_grid.attach(pe, 0, i + 1, 1, 1)

            spin = Gtk.SpinButton.new_with_range(0, 9999, 1)
            spin.set_value(self._m0[i])
            spin.set_width_chars(4)
            spin.connect("value-changed", self._on_m0_changed, i)
            m0_grid.attach(spin, 1, i + 1, 1, 1)
        m0_card.append(m0_grid)
        top_row.append(m0_card)

        t_card = self._make_card("Transitions")
        t_grid = Gtk.Grid(column_spacing=8, row_spacing=8)
        t_grid.attach(Gtk.Label(label="Nom", xalign=0.0), 0, 0, 1, 1)
        for j in range(num_t):
            te = Gtk.Entry()
            te.set_width_chars(10)
            te.set_text(self._trans_names[j])
            te.connect("changed", self._on_trans_name_changed, j)
            t_grid.attach(te, 0, j + 1, 1, 1)
        t_card.append(t_grid)
        top_row.append(t_card)

        self._grid_container.append(top_row)

        # Row 2: Pre, Post, Incidence C
        mat_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
        mat_row.set_halign(Gtk.Align.CENTER)

        pre_card = self._make_card("Matrice Pre (P → T)")
        pre_card.append(self._build_matrix_editor(self._pre))
        mat_row.append(pre_card)

        post_card = self._make_card("Matrice Post (T → P)")
        post_card.append(self._build_matrix_editor(self._post))
        mat_row.append(post_card)

        c_card = self._make_card("Incidence C = Post − Pre")
        c_card.append(self._build_incidence_grid())
        mat_row.append(c_card)

        self._grid_container.append(mat_row)

    @staticmethod
    def _make_card(title: str) -> Gtk.Box:
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.add_css_class("dialog-card")
        lbl = Gtk.Label(label=title, xalign=0.0)
        lbl.add_css_class("heading")
        card.append(lbl)
        return card

    def _build_matrix_editor(self, matrix: List[List[int]]) -> Gtk.Grid:
        grid = Gtk.Grid(column_spacing=8, row_spacing=8)
        for j, tname in enumerate(self._trans_names):
            hdr = Gtk.Label(label=tname, xalign=0.5)
            hdr.add_css_class("caption-heading")
            grid.attach(hdr, j + 1, 0, 1, 1)

        for i, pname in enumerate(self._place_names):
            rhdr = Gtk.Label(label=pname, xalign=0.0)
            rhdr.add_css_class("caption-heading")
            grid.attach(rhdr, 0, i + 1, 1, 1)
            for j in range(len(self._trans_names)):
                spin = Gtk.SpinButton.new_with_range(0, 999, 1)
                spin.set_width_chars(3)
                spin.set_value(matrix[i][j])
                spin.connect("value-changed", self._on_cell_changed, matrix, i, j)
                grid.attach(spin, j + 1, i + 1, 1, 1)
        return grid

    def _build_incidence_grid(self) -> Gtk.Grid:
        grid = Gtk.Grid(column_spacing=14, row_spacing=12)
        for j, tname in enumerate(self._trans_names):
            hdr = Gtk.Label(label=tname, xalign=0.5)
            hdr.add_css_class("caption-heading")
            grid.attach(hdr, j + 1, 0, 1, 1)

        for i, pname in enumerate(self._place_names):
            rhdr = Gtk.Label(label=pname, xalign=0.0)
            rhdr.add_css_class("caption-heading")
            grid.attach(rhdr, 0, i + 1, 1, 1)
            row_lbls: List[Gtk.Label] = []
            for j in range(len(self._trans_names)):
                val = self._post[i][j] - self._pre[i][j]
                lbl = Gtk.Label(label=f"{val:+d}" if val != 0 else "0", xalign=0.5)
                lbl.set_width_chars(4)
                grid.attach(lbl, j + 1, i + 1, 1, 1)
                row_lbls.append(lbl)
            self._c_labels.append(row_lbls)
        return grid

    def _refresh_incidence_labels(self) -> None:
        for i in range(len(self._place_names)):
            for j in range(len(self._trans_names)):
                val = self._post[i][j] - self._pre[i][j]
                self._c_labels[i][j].set_text(f"{val:+d}" if val != 0 else "0")

    def _on_place_name_changed(self, entry: Gtk.Entry, idx: int) -> None:
        text = entry.get_text().strip()
        if text:
            self._place_names[idx] = text
            self._push_to_model()

    def _on_trans_name_changed(self, entry: Gtk.Entry, idx: int) -> None:
        text = entry.get_text().strip()
        if text:
            self._trans_names[idx] = text
            self._push_to_model()

    def _on_m0_changed(self, spin: Gtk.SpinButton, idx: int) -> None:
        self._m0[idx] = int(spin.get_value())
        self._push_to_model()

    def _on_cell_changed(
        self, spin: Gtk.SpinButton, matrix: List[List[int]], i: int, j: int
    ) -> None:
        matrix[i][j] = int(spin.get_value())
        self._refresh_incidence_labels()
        self._push_to_model()

    def _add_place(self) -> None:
        idx = len(self._place_names) + 1
        while f"p{idx}" in self._place_names:
            idx += 1
        self._place_names.append(f"p{idx}")
        self._m0.append(0)
        cols = len(self._trans_names)
        self._pre.append([0] * cols)
        self._post.append([0] * cols)
        self._rebuild_grids()
        self._push_to_model()

    def _remove_place(self) -> None:
        if len(self._place_names) <= 1:
            self.show_status("Au moins une place est requise.")
            return
        self._place_names.pop()
        self._m0.pop()
        self._pre.pop()
        self._post.pop()
        self._rebuild_grids()
        self._push_to_model()

    def _add_transition(self) -> None:
        idx = len(self._trans_names) + 1
        while f"t{idx}" in self._trans_names:
            idx += 1
        self._trans_names.append(f"t{idx}")
        for i in range(len(self._place_names)):
            self._pre[i].append(0)
            self._post[i].append(0)
        self._rebuild_grids()
        self._push_to_model()

    def _remove_transition(self) -> None:
        if len(self._trans_names) <= 1:
            self.show_status("Au moins une transition est requise.")
            return
        self._trans_names.pop()
        for i in range(len(self._place_names)):
            self._pre[i].pop()
            self._post[i].pop()
        self._rebuild_grids()
        self._push_to_model()
