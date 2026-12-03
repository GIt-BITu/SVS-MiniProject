"""Top-left editable graph name pill shared by Graphical and Matrix workspaces."""

from __future__ import annotations

from typing import Callable, Optional

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk


class EditableDocNamePill(Gtk.Box):
    """Inline editable pill displaying and renaming the active GraphDocument."""

    def __init__(
        self,
        mode_tag: str,
        on_renamed: Callable[[str], None],
        on_commit: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.add_css_class("doc-badge-pill")
        self.set_halign(Gtk.Align.START)
        self.set_valign(Gtk.Align.START)
        self.set_margin_start(28)
        self.set_margin_top(20)

        self._updating = False
        self._on_renamed = on_renamed
        self._on_commit = on_commit

        dot = Gtk.Label(label="●")
        dot.set_valign(Gtk.Align.CENTER)
        self.append(dot)

        self._entry = Gtk.Entry()
        self._entry.add_css_class("doc-name-entry")
        self._entry.set_width_chars(12)
        self._entry.set_max_width_chars(28)
        self._entry.set_has_frame(False)
        self._entry.set_valign(Gtk.Align.CENTER)
        self._entry.set_tooltip_text("Cliquer pour renommer le graphe (Entrée pour valider)")
        self._entry.connect("changed", self._on_entry_changed)
        self._entry.connect("activate", self._on_entry_activate)

        focus_ctrl = Gtk.EventControllerFocus()
        focus_ctrl.connect("leave", lambda *_a: self.clear_selection())
        self._entry.add_controller(focus_ctrl)
        self.append(self._entry)

        tag = Gtk.Label(label=f"· {mode_tag}")
        tag.add_css_class("doc-mode-tag")
        tag.set_valign(Gtk.Align.CENTER)
        self.append(tag)

    def clear_selection(self) -> None:
        pos = len(self._entry.get_text())
        self._entry.select_region(pos, pos)

    def set_name(self, name: str) -> None:
        self._updating = True
        self._entry.set_text(name)
        self._entry.set_width_chars(max(10, min(26, len(name) + 1)))
        self.clear_selection()
        # Prevent GTK from re-selecting text when Gtk.Stack maps/focuses the view
        GLib.idle_add(lambda: (self.clear_selection(), False)[1])
        self._updating = False

    def _on_entry_changed(self, entry: Gtk.Entry) -> None:
        if self._updating:
            return
        text = entry.get_text()
        entry.set_width_chars(max(10, min(26, len(text) + 1)))
        cleaned = text.strip()
        if cleaned:
            self._on_renamed(cleaned)

    def _on_entry_activate(self, entry: Gtk.Entry) -> None:
        cleaned = entry.get_text().strip()
        if cleaned:
            self._on_renamed(cleaned)
        self.clear_selection()
        if self._on_commit is not None:
            self._on_commit()
