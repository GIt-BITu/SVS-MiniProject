"""Contextual GTK4 popover for editing a selected Place, Transition, or Arc."""

from __future__ import annotations

from typing import Callable, Optional

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gtk

from core.model import PetriNet


class ElementPropertyPopover:
    """Single-responsibility contextual editor popover anchored at a canvas point."""

    def __init__(
        self,
        parent_widget: Gtk.Widget,
        on_changed: Callable[[], None],
    ) -> None:
        self._parent = parent_widget
        self._on_changed = on_changed
        self._popover: Optional[Gtk.Popover] = None

    def show_for_node(
        self, net: PetriNet, node_id: str, screen_x: float, screen_y: float
    ) -> None:
        self._dismiss()
        if node_id in net.places:
            self._build_place_popover(net, node_id, screen_x, screen_y)
        elif node_id in net.transitions:
            self._build_transition_popover(net, node_id, screen_x, screen_y)

    def show_for_arc(
        self, net: PetriNet, arc_id: str, screen_x: float, screen_y: float
    ) -> None:
        self._dismiss()
        arc = net.arcs.get(arc_id)
        if arc is None:
            return

        pop = self._create_popover(screen_x, screen_y)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_margin_top(10)
        box.set_margin_bottom(10)
        box.set_margin_start(12)
        box.set_margin_end(12)

        title = Gtk.Label(label="Poids de l'arc", xalign=0.0)
        title.add_css_class("heading")
        box.append(title)

        spin = Gtk.SpinButton.new_with_range(1, 999, 1)
        spin.set_value(arc.weight)
        box.append(spin)

        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        del_btn = Gtk.Button(label="Supprimer")
        del_btn.add_css_class("destructive-action")
        ok_btn = Gtk.Button(label="Appliquer")
        ok_btn.add_css_class("suggested-action")
        actions.append(del_btn)
        actions.append(ok_btn)
        box.append(actions)

        def on_apply(_btn):
            arc.weight = int(spin.get_value())
            self._on_changed()
            pop.popdown()

        def on_delete(_btn):
            net.remove_arc(arc_id)
            self._on_changed()
            pop.popdown()

        ok_btn.connect("clicked", on_apply)
        del_btn.connect("clicked", on_delete)
        pop.set_child(box)
        pop.popup()
        self._popover = pop

    def _build_place_popover(
        self, net: PetriNet, place_id: str, screen_x: float, screen_y: float
    ) -> None:
        place = net.places[place_id]
        pop = self._create_popover(screen_x, screen_y)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_margin_top(10)
        box.set_margin_bottom(10)
        box.set_margin_start(12)
        box.set_margin_end(12)

        title = Gtk.Label(label="Propriétés de la Place", xalign=0.0)
        title.add_css_class("heading")
        box.append(title)

        name_entry = Gtk.Entry()
        name_entry.set_text(place.name)
        name_entry.set_placeholder_text("Nom (ex: p1)")
        box.append(Gtk.Label(label="Nom", xalign=0.0))
        box.append(name_entry)

        spin = Gtk.SpinButton.new_with_range(0, 9999, 1)
        spin.set_value(place.tokens)
        box.append(Gtk.Label(label="Marquage initial M0 (jetons)", xalign=0.0))
        box.append(spin)

        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        del_btn = Gtk.Button(label="Supprimer")
        del_btn.add_css_class("destructive-action")
        ok_btn = Gtk.Button(label="Appliquer")
        ok_btn.add_css_class("suggested-action")
        actions.append(del_btn)
        actions.append(ok_btn)
        box.append(actions)

        def on_apply(_btn):
            new_name = name_entry.get_text().strip()
            if new_name:
                place.name = new_name
            place.tokens = int(spin.get_value())
            self._on_changed()
            pop.popdown()

        def on_delete(_btn):
            net.remove_place(place_id)
            self._on_changed()
            pop.popdown()

        ok_btn.connect("clicked", on_apply)
        name_entry.connect("activate", on_apply)
        del_btn.connect("clicked", on_delete)
        pop.set_child(box)
        pop.popup()
        self._popover = pop

    def _build_transition_popover(
        self, net: PetriNet, trans_id: str, screen_x: float, screen_y: float
    ) -> None:
        trans = net.transitions[trans_id]
        pop = self._create_popover(screen_x, screen_y)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        box.set_margin_top(10)
        box.set_margin_bottom(10)
        box.set_margin_start(12)
        box.set_margin_end(12)

        title = Gtk.Label(label="Propriétés de la Transition", xalign=0.0)
        title.add_css_class("heading")
        box.append(title)

        name_entry = Gtk.Entry()
        name_entry.set_text(trans.name)
        name_entry.set_placeholder_text("Nom (ex: t1)")
        box.append(Gtk.Label(label="Nom", xalign=0.0))
        box.append(name_entry)

        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        del_btn = Gtk.Button(label="Supprimer")
        del_btn.add_css_class("destructive-action")
        ok_btn = Gtk.Button(label="Appliquer")
        ok_btn.add_css_class("suggested-action")
        actions.append(del_btn)
        actions.append(ok_btn)
        box.append(actions)

        def on_apply(_btn):
            new_name = name_entry.get_text().strip()
            if new_name:
                trans.name = new_name
            self._on_changed()
            pop.popdown()

        def on_delete(_btn):
            net.remove_transition(trans_id)
            self._on_changed()
            pop.popdown()

        ok_btn.connect("clicked", on_apply)
        name_entry.connect("activate", on_apply)
        del_btn.connect("clicked", on_delete)
        pop.set_child(box)
        pop.popup()
        self._popover = pop

    def _create_popover(self, screen_x: float, screen_y: float) -> Gtk.Popover:
        pop = Gtk.Popover()
        pop.set_parent(self._parent)
        rect = Gdk.Rectangle()
        rect.x = int(screen_x)
        rect.y = int(screen_y)
        rect.width = 1
        rect.height = 1
        pop.set_pointing_to(rect)
        pop.set_autohide(True)
        return pop

    def _dismiss(self) -> None:
        if self._popover is not None:
            self._popover.popdown()
            self._popover.unparent()
            self._popover = None
