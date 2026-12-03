"""Main GTK4 Application & Window router coordinating Mode Selector, Graph, and Matrix views."""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Set, Tuple

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gio, Gtk

from core.documents import DocumentStore
from core.model import PetriNet
from core.presets import build_all_reductions_demo, get_preset_by_key
from io_utils.serializer import load_petri_net_json, save_petri_net_json

from .matrix_workspace import MatrixWorkspace
from .mode_selector import ModeSelectorView
from .theme import apply_app_theme
from .utilities.docs_dialog import DocsWindow
from .utilities.reachability_dialog import ReachabilityWindow
from .utilities.reduction_dialog import ReductionsWindow
from .utilities.simulation_dialog import SimulationWindow
from .utilities.utilities_menu import UtilitiesButton, UtilitiesSidebar
from .workspace import GraphicalWorkspace


class MainWindow(Gtk.ApplicationWindow):
    """Top-level window routing cleanly between Mode Selector, Graphical, and Matrix views."""

    def __init__(self, app: Adw.Application) -> None:
        super().__init__(application=app, title="SVS Petri Net — Réduction & Analyse")
        self.set_default_size(1240, 800)
        self.add_css_class("app-window")

        self._store = DocumentStore()
        self._active_view = "graphical"

        self._stack = Gtk.Stack()
        self._stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self._stack.set_transition_duration(180)

        self._selector = ModeSelectorView(
            on_choose_graphical=self._enter_graphical,
            on_choose_matrix=self._enter_matrix,
            on_load_demo=self._load_demo_and_enter,
            on_open_file=self._open_json_and_enter,
            on_open_docs=self._open_docs,
        )

        self._graphical_ws = GraphicalWorkspace(
            parent_window=self,
            store=self._store,
            on_renamed=self._rename_active_document,
            on_undo=self._undo,
            on_redo=self._redo,
            utilities_factory=self._make_graphical_utilities,
        )
        self._matrix_ws = MatrixWorkspace(
            store=self._store,
            on_net_updated=self._on_matrix_net_updated,
            on_renamed=self._rename_active_document,
            on_undo=self._undo,
            on_redo=self._redo,
            on_switch_to_graphical=lambda: self._switch_view("graphical"),
            utilities_factory=self._make_matrix_utilities,
        )

        self._stack.add_named(self._selector, "selector")
        self._stack.add_named(self._graphical_ws, "graphical")
        self._stack.add_named(self._matrix_ws, "matrix")
        self._stack.set_visible_child_name("selector")

        self.set_child(self._stack)

    # --- Utilities Builders ---

    def _make_graphical_utilities(
        self,
        on_auto_layout: Callable[[], None],
        on_export_png: Callable[[], None],
    ) -> Tuple[UtilitiesButton, UtilitiesSidebar]:
        sidebar_holder: list[UtilitiesSidebar] = []

        btn = UtilitiesButton(
            on_toggled=lambda open_state: sidebar_holder[0].set_open(open_state)
        )
        sidebar = UtilitiesSidebar(
            store=self._store,
            current_view="graphical",
            toggle_button=btn,
            on_switch_view=self._switch_view,
            on_select_document=self._select_document,
            on_close_document=self._close_document,
            on_new_graph=self._new_graph,
            on_open_json=self._open_json_dialog,
            on_save_json=self._save_json_dialog,
            on_open_reachability=self._open_reachability,
            on_open_reductions=self._open_reductions,
            on_open_simulation=self._open_simulation,
            on_load_preset=self._load_preset,
            on_auto_layout=on_auto_layout,
            on_export_png=on_export_png,
            on_open_docs=self._open_docs,
            on_back_to_selector=lambda: self._stack.set_visible_child_name("selector"),
        )
        sidebar_holder.append(sidebar)
        return btn, sidebar

    def _make_matrix_utilities(self) -> Tuple[UtilitiesButton, UtilitiesSidebar]:
        sidebar_holder: list[UtilitiesSidebar] = []

        btn = UtilitiesButton(
            on_toggled=lambda open_state: sidebar_holder[0].set_open(open_state)
        )
        sidebar = UtilitiesSidebar(
            store=self._store,
            current_view="matrix",
            toggle_button=btn,
            on_switch_view=self._switch_view,
            on_select_document=self._select_document,
            on_close_document=self._close_document,
            on_new_graph=self._new_graph,
            on_open_json=self._open_json_dialog,
            on_save_json=self._save_json_dialog,
            on_open_reachability=self._open_reachability,
            on_open_reductions=self._open_reductions,
            on_open_simulation=self._open_simulation,
            on_load_preset=self._load_preset,
            on_auto_layout=None,
            on_export_png=None,
            on_open_docs=self._open_docs,
            on_back_to_selector=lambda: self._stack.set_visible_child_name("selector"),
        )
        sidebar_holder.append(sidebar)
        return btn, sidebar

    # --- Navigation & Document Actions ---

    def _enter_graphical(self) -> None:
        self._switch_view("graphical")

    def _enter_matrix(self) -> None:
        self._switch_view("matrix")

    def _switch_view(self, view_name: str) -> None:
        self._active_view = view_name
        self._store.active.preferred_mode = view_name
        if view_name == "graphical":
            self._graphical_ws.sync_from_active_document(fit=True)
        else:
            self._matrix_ws.load_from_active_document()
        self._stack.set_visible_child_name(view_name)

    def _sync_both_workspaces(self, fit: bool = True) -> None:
        self._graphical_ws.sync_from_active_document(fit=fit)
        if self._active_view == "matrix":
            self._matrix_ws.load_from_active_document()
        else:
            self._matrix_ws.refresh_chrome()

    def _notify_status(self, message: str) -> None:
        if self._active_view == "matrix":
            self._matrix_ws.show_status(message)
        else:
            self._graphical_ws.show_status(message)

    def _rename_active_document(self, new_title: str) -> None:
        doc = self._store.active
        doc.title = new_title
        doc.net.name = new_title
        self._graphical_ws.utilities_sidebar.rebuild_menu()
        self._matrix_ws.utilities_sidebar.rebuild_menu()

    def _undo(self) -> None:
        doc = self._store.active
        if not doc.history.can_undo:
            return
        doc.undo()
        self._sync_both_workspaces(fit=False)
        self._notify_status("Action annulée.")

    def _redo(self) -> None:
        doc = self._store.active
        if not doc.history.can_redo:
            return
        doc.redo()
        self._sync_both_workspaces(fit=False)
        self._notify_status("Action rétablie.")

    def _on_matrix_net_updated(self, _net: PetriNet) -> None:
        self._graphical_ws.canvas.set_net(self._store.active.net, fit=False)
        self._graphical_ws.undo_redo_pill.set_state(
            self._store.active.history.can_undo,
            self._store.active.history.can_redo,
        )

    def _new_graph(self) -> None:
        doc = self._store.create_new(preferred_mode=self._active_view)
        self._sync_both_workspaces(fit=False)
        self._notify_status(f"Nouveau graphe créé : {doc.display_title}")

    def _select_document(self, doc_id: str) -> None:
        doc = self._store.set_active(doc_id)
        self._sync_both_workspaces(fit=True)
        self._notify_status(f"Graphe actif : {doc.display_title}")

    def _close_document(self, doc_id: str) -> None:
        self._store.close_document(doc_id)
        self._sync_both_workspaces(fit=True)

    def _load_demo_and_enter(self) -> None:
        demo = build_all_reductions_demo()
        self._store.add_document(demo, preferred_mode="graphical")
        self._switch_view("graphical")
        self._graphical_ws.show_status(
            "Démo chargée — ouvrez Utilities → Techniques de Réduction."
        )

    def _load_preset(self, key: str) -> None:
        preset_net = get_preset_by_key(key)
        self._store.add_document(preset_net, preferred_mode=self._active_view)
        self._sync_both_workspaces(fit=True)
        self._notify_status(f"Préréglage ouvert : {preset_net.name}")

    # --- File I/O ---

    def _open_json_and_enter(self) -> None:
        self._open_json_dialog(switch_to_graphical=True)

    def _open_json_dialog(self, switch_to_graphical: bool = False) -> None:
        dialog = Gtk.FileDialog(title="Ouvrir un Réseau de Petri (JSON)")
        json_filter = Gtk.FileFilter()
        json_filter.set_name("Fichiers JSON (*.json)")
        json_filter.add_pattern("*.json")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(json_filter)
        dialog.set_filters(filters)
        dialog.open(
            self,
            None,
            lambda d, r: self._on_open_json_done(d, r, switch_to_graphical),
        )

    def _on_open_json_done(
        self, dialog: Gtk.FileDialog, res: Gio.AsyncResult, switch_to_graphical: bool
    ) -> None:
        try:
            gfile = dialog.open_finish(res)
            if gfile and gfile.get_path():
                path = Path(gfile.get_path())
                loaded = load_petri_net_json(path)
                self._store.add_document(
                    loaded, file_path=path, preferred_mode=self._active_view
                )
                if switch_to_graphical:
                    self._switch_view("graphical")
                else:
                    self._sync_both_workspaces(fit=True)
                self._notify_status(f"Ouvert : {path.name}")
        except Exception as err:
            self._notify_status(f"Erreur d'ouverture : {err}")

    def _save_json_dialog(self) -> None:
        doc = self._store.active
        dialog = Gtk.FileDialog(title="Enregistrer le Réseau de Petri (JSON)")
        default_name = doc.file_path.name if doc.file_path else f"{doc.title}.json"
        dialog.set_initial_name(default_name)
        dialog.save(self, None, self._on_save_json_done)

    def _on_save_json_done(self, dialog: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
        try:
            gfile = dialog.save_finish(res)
            if gfile and gfile.get_path():
                path = Path(gfile.get_path())
                doc = self._store.active
                save_petri_net_json(doc.net, path)
                doc.file_path = path
                doc.title = path.stem
                doc.net.name = path.stem
                self._graphical_ws.refresh_chrome()
                self._matrix_ws.refresh_chrome()
                self._notify_status(f"Enregistré : {path.name}")
        except Exception as err:
            self._notify_status(f"Erreur d'enregistrement : {err}")

    # --- Analysis, Reduction & Simulation Utilities ---

    def _open_reachability(self) -> None:
        win = ReachabilityWindow(parent=self, net=self._store.active.net)
        win.present()

    def _open_reductions(self) -> None:
        def _apply_reduced(reduced: PetriNet) -> None:
            self._store.active.record_change(reduced)
            self._sync_both_workspaces(fit=True)
            self._notify_status("Réseau réduit appliqué.")

        def _hl(places: Set[str], trans: Set[str]) -> None:
            self._graphical_ws.set_highlights(places, trans)

        win = ReductionsWindow(
            parent=self,
            net=self._store.active.net,
            on_apply_net=_apply_reduced,
            on_highlight=_hl if self._active_view == "graphical" else None,
        )
        win.present()

    def _open_simulation(self) -> None:
        win = SimulationWindow(parent=self, net=self._store.active.net)
        win.present()

    def _open_docs(self) -> None:
        DocsWindow(parent=self).present()


class PetriNetApp(Adw.Application):
    """GTK4 / Libadwaita application wrapper."""

    def __init__(self) -> None:
        super().__init__(
            application_id="dz.constantine2.svs.petrinet",
            flags=Gio.ApplicationFlags.FLAGS_NONE,
        )

    def do_activate(self) -> None:
        apply_app_theme()
        style_mgr = Adw.StyleManager.get_default()
        style_mgr.set_color_scheme(Adw.ColorScheme.FORCE_LIGHT)

        win = self.props.active_window
        if not win:
            win = MainWindow(self)
        win.present()
