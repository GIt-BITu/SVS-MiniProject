"""Single-responsibility interactive inspector for the 6 Petri Net reduction techniques."""

from __future__ import annotations

from typing import Callable, List, Optional, Set

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from core.model import PetriNet
from core.reachability import ReachabilityGraphBuilder
from core.reductions import ALL_REDUCERS, ReductionMatch, ReductionPipeline, ReductionStepResult


class ReductionsWindow(Gtk.Window):
    """Interactive window for applying and inspecting all 6 reduction techniques."""

    def __init__(
        self,
        parent: Optional[Gtk.Window],
        net: PetriNet,
        on_apply_net: Callable[[PetriNet], None],
        on_highlight: Optional[Callable[[Set[str], Set[str]], None]] = None,
    ) -> None:
        super().__init__(
            title="Techniques de Réduction — Réseau de Petri (Module SVS)",
            transient_for=parent,
            modal=False,
        )
        self.set_default_size(980, 680)
        self._original_net = net.clone()
        self._working_net = net.clone()
        self._history: List[ReductionStepResult] = []
        self._on_apply_net = on_apply_net
        self._on_highlight = on_highlight
        self._rg_builder = ReachabilityGraphBuilder()
        self._orig_rg = self._rg_builder.build(self._original_net, max_states=300)

        self.connect("close-request", self._on_close_request)
        self._build_ui()

    def _on_close_request(self, _win: Gtk.Window) -> bool:
        if self._on_highlight:
            self._on_highlight(set(), set())
        return False

    def _build_ui(self) -> None:
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(16)
        root.set_margin_bottom(16)
        root.set_margin_start(18)
        root.set_margin_end(18)

        # Header
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        tbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        tbox.set_hexpand(True)
        title = Gtk.Label(label="Réductions du Réseau de Petri (6 Techniques)", xalign=0.0)
        title.add_css_class("title-3")
        self._stats_lbl = Gtk.Label(xalign=0.0)
        self._stats_lbl.add_css_class("dim-label")
        tbox.append(title)
        tbox.append(self._stats_lbl)
        header.append(tbox)

        reset_btn = Gtk.Button(label="Réinitialiser")
        reset_btn.connect("clicked", lambda _b: self._reset())
        reduce_all_btn = Gtk.Button(label="Tout Réduire (Point Fixe)")
        reduce_all_btn.add_css_class("suggested-action")
        reduce_all_btn.connect("clicked", lambda _b: self._reduce_all())
        header.append(reset_btn)
        header.append(reduce_all_btn)
        root.append(header)

        # Split view: 6 reduction rules on left, step log on right
        paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        paned.set_vexpand(True)
        paned.set_position(610)

        left_scroll = Gtk.ScrolledWindow()
        self._rules_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self._rules_box.set_margin_end(8)
        left_scroll.set_child(self._rules_box)
        paned.set_start_child(left_scroll)

        right_scroll = Gtk.ScrolledWindow()
        self._log_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self._log_box.set_margin_start(10)
        right_scroll.set_child(self._log_box)
        paned.set_end_child(right_scroll)

        root.append(paned)

        # Footer
        footer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        footer.set_halign(Gtk.Align.END)
        apply_btn = Gtk.Button(label="Appliquer le réseau réduit au Graphe")
        apply_btn.add_css_class("suggested-action")
        apply_btn.connect("clicked", self._handle_apply_to_canvas)
        footer.append(apply_btn)
        root.append(footer)

        self.set_child(root)
        self._refresh()

    def _refresh(self) -> None:
        cur_rg = self._rg_builder.build(self._working_net, max_states=300)
        self._stats_lbl.set_text(
            f"Original : {len(self._original_net.places)}P, {len(self._original_net.transitions)}T, "
            f"{len(self._original_net.arcs)}A ({self._orig_rg.state_count} états)  →  "
            f"Actuel : {len(self._working_net.places)}P, {len(self._working_net.transitions)}T, "
            f"{len(self._working_net.arcs)}A ({cur_rg.state_count} états)"
        )

        # Clear rules box
        self._clear_box(self._rules_box)
        for reducer in ALL_REDUCERS:
            candidates = reducer.find_candidates(self._working_net)
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            card.add_css_class("dialog-card")

            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            ttl = Gtk.Label(label=f"{reducer.title} — {reducer.subtitle}", xalign=0.0)
            ttl.add_css_class("heading")
            ttl.set_hexpand(True)
            top.append(ttl)

            badge = Gtk.Label(
                label=f"{len(candidates)} cas" if candidates else "0 cas"
            )
            badge.add_css_class("badge-pill" if candidates else "badge-muted")
            top.append(badge)
            card.append(top)

            prin = Gtk.Label(label=reducer.principle, xalign=0.0)
            prin.set_wrap(True)
            prin.add_css_class("dim-label")
            card.append(prin)

            for match in candidates:
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                desc = Gtk.Label(label=f"• {match.description}", xalign=0.0)
                desc.set_hexpand(True)
                desc.set_wrap(True)
                row.append(desc)

                if self._on_highlight:
                    hl_btn = Gtk.Button(label="Repérer")
                    hl_btn.connect(
                        "clicked",
                        lambda _b, m=match: self._on_highlight(
                            set(m.involved_places), set(m.involved_transitions)
                        ),
                    )
                    row.append(hl_btn)

                apply_one = Gtk.Button(label="Réduire")
                apply_one.connect(
                    "clicked",
                    lambda _b, r=reducer, m=match: self._apply_single(r, m),
                )
                row.append(apply_one)
                card.append(row)

            self._rules_box.append(card)

        # Clear log box
        self._clear_box(self._log_box)
        lhdr = Gtk.Label(label=f"Journal des réductions ({len(self._history)} étapes)", xalign=0.0)
        lhdr.add_css_class("heading")
        self._log_box.append(lhdr)

        if not self._history:
            empty = Gtk.Label(
                label="Aucune réduction appliquée pour l'instant.\n"
                "Cliquez sur « Réduire » pour appliquer une règle étape par étape, "
                "ou sur « Tout Réduire » pour atteindre le point fixe.",
                xalign=0.0,
            )
            empty.set_wrap(True)
            empty.add_css_class("dim-label")
            self._log_box.append(empty)
        else:
            for idx, step in enumerate(self._history, start=1):
                item = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                item.add_css_class("dialog-card")
                r_lbl = Gtk.Label(label=f"Étape {idx} — {step.rule_title}", xalign=0.0)
                r_lbl.add_css_class("caption-heading")
                s_lbl = Gtk.Label(label=step.summary, xalign=0.0)
                s_lbl.set_wrap(True)
                item.append(r_lbl)
                item.append(s_lbl)
                self._log_box.append(item)

    @staticmethod
    def _clear_box(box: Gtk.Box) -> None:
        child = box.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            box.remove(child)
            child = nxt

    def _apply_single(self, reducer, match: ReductionMatch) -> None:
        res = reducer.apply_match(self._working_net, match)
        self._working_net = res.net
        self._history.append(res)
        if self._on_highlight:
            self._on_highlight(set(), set())
        self._refresh()

    def _reduce_all(self) -> None:
        reduced, steps = ReductionPipeline().reduce_all(self._working_net)
        self._working_net = reduced
        self._history.extend(steps)
        if self._on_highlight:
            self._on_highlight(set(), set())
        self._refresh()

    def _reset(self) -> None:
        self._working_net = self._original_net.clone()
        self._history = []
        if self._on_highlight:
            self._on_highlight(set(), set())
        self._refresh()

    def _handle_apply_to_canvas(self, _btn: Gtk.Button) -> None:
        if self._on_highlight:
            self._on_highlight(set(), set())
        self._on_apply_net(self._working_net.clone())
        self.close()
