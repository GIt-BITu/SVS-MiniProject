"""Graphical Editor Workspace with white canvas, center black dock, left Utilities sidebar, and right Undo/Redo."""

from __future__ import annotations

from typing import Callable, Optional, Set, Tuple

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gtk

from core.documents import DocumentStore
from core.model import PetriNet

from .canvas.editor_canvas import CanvasTool, PetriCanvas
from .doc_name_pill import EditableDocNamePill
from .dock import BlackBottomDock
from .undo_redo_pill import UndoRedoPill
from .utilities.utilities_menu import UtilitiesButton, UtilitiesSidebar


class GraphicalWorkspace(Gtk.Overlay):
    """Pure white canvas overlay with bottom-center dock, bottom-left Utilities sidebar, and bottom-right Undo/Redo."""

    def __init__(
        self,
        parent_window: Gtk.Window,
        store: DocumentStore,
        on_renamed: Callable[[str], None],
        on_undo: Callable[[], None],
        on_redo: Callable[[], None],
        utilities_factory: Callable[
            [Callable[[], None], Callable[[], None]],
            Tuple[UtilitiesButton, UtilitiesSidebar],
        ],
    ) -> None:
        super().__init__()
        self._window = parent_window
        self._store = store
        self._on_undo = on_undo
        self._on_redo = on_redo
        self._status_timeout_id: Optional[int] = None

        # 1. Pure white interactive canvas
        self.canvas = PetriCanvas(
            net=self._store.active.net,
            on_net_changed=self._on_net_changed,
            on_zoom_changed=self._on_zoom_changed,
            on_status_message=self.show_status,
            on_undo=self._on_undo,
            on_redo=self._on_redo,
            on_canvas_pressed=self._dismiss_sidebar_if_open,
        )
        self.set_child(self.canvas)

        # 2. Top-left editable graph name pill
        self._doc_pill = EditableDocNamePill(
            "Graphique",
            on_renamed=on_renamed,
            on_commit=self.canvas.grab_focus,
        )
        self.add_overlay(self._doc_pill)

        # 3. Pure black floating dock centered in the lower bottom
        self.dock = BlackBottomDock(
            on_tool_selected=self._on_tool_selected,
            on_zoom_reset=self.canvas.zoom_reset,
            on_zoom_fit=self.canvas.zoom_fit,
        )
        self.add_overlay(self.dock)

        # 4. Bottom-left Utilities button + full-height sliding left sidebar (top-most on left edge)
        self.utilities_btn, self.utilities_sidebar = utilities_factory(
            self.auto_layout,
            self.export_png_dialog,
        )
        self.add_overlay(self.utilities_btn)
        self.add_overlay(self.utilities_sidebar)

        # 5. Bottom-right Undo/Redo pill at the exact same vertical level as the dock
        self.undo_redo_pill = UndoRedoPill(
            on_undo=self._on_undo,
            on_redo=self._on_redo,
        )
        self.add_overlay(self.undo_redo_pill)

        # 6. Subtle transient status pill (top-center, unobtrusive)
        self._status_pill = Gtk.Label()
        self._status_pill.add_css_class("status-pill")
        self._status_pill.set_halign(Gtk.Align.CENTER)
        self._status_pill.set_valign(Gtk.Align.START)
        self._status_pill.set_margin_top(20)
        self._status_pill.set_visible(False)
        self.add_overlay(self._status_pill)

        self.sync_from_active_document(fit=False)

    @property
    def net(self) -> PetriNet:
        return self._store.active.net

    def sync_from_active_document(self, fit: bool = True) -> None:
        doc = self._store.active
        has_nodes = bool(doc.net.places or doc.net.transitions)
        self.canvas.set_net(doc.net, fit=(fit and has_nodes))
        if not has_nodes:
            self.canvas.zoom_reset()
        self._on_zoom_changed(self.canvas.viewport.zoom)
        self.refresh_chrome()
        self.canvas.grab_focus()

    def refresh_chrome(self) -> None:
        doc = self._store.active
        self._doc_pill.set_name(doc.title)
        self.undo_redo_pill.set_state(doc.history.can_undo, doc.history.can_redo)
        self.utilities_sidebar.rebuild_menu()

    def set_highlights(self, places: Set[str], transitions: Set[str]) -> None:
        self.canvas.set_highlights(places, transitions)

    def show_status(self, message: str, duration_ms: int = 3200) -> None:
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

    def _dismiss_sidebar_if_open(self) -> bool:
        if self.utilities_sidebar.get_reveal_child():
            self.utilities_sidebar.close_sidebar()
            return True
        return False

    def _on_tool_selected(self, tool: CanvasTool) -> None:
        self.canvas.set_tool(tool)

    def _on_zoom_changed(self, zoom: float) -> None:
        self.dock.set_zoom_percent(zoom)

    def _on_net_changed(self) -> None:
        doc = self._store.active
        doc.record_change()
        self.undo_redo_pill.set_state(doc.history.can_undo, doc.history.can_redo)

    def auto_layout(self) -> None:
        self._store.active.net.auto_layout()
        self._store.active.record_change()
        self.canvas.zoom_fit()
        self.refresh_chrome()
        self.show_status("Disposition automatique appliquée.")

    def export_png_dialog(self) -> None:
        dialog = Gtk.FileDialog(title="Exporter le graphe en PNG")
        dialog.set_initial_name(f"{self._store.active.title}.png")
        dialog.save(self._window, None, self._on_export_png_done)

    def _on_export_png_done(self, dialog: Gtk.FileDialog, res: Gio.AsyncResult) -> None:
        try:
            gfile = dialog.save_finish(res)
            if gfile and gfile.get_path():
                self.canvas.export_png(gfile.get_path())
                self.show_status("Image PNG exportée.")
        except Exception as err:
            self.show_status(f"Erreur d'export PNG : {err}")
