"""Pure domain model for Petri Nets (places, transitions, weighted arcs, matrices)."""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


@dataclass
class PlaceNode:
    """Represents a Place in a Petri Net with initial token marking M0."""

    id: str
    name: str
    tokens: int = 0
    x: float = 0.0
    y: float = 0.0

    def __post_init__(self) -> None:
        if self.tokens < 0:
            raise ValueError("Place token marking must be non-negative.")


@dataclass
class TransitionNode:
    """Represents a Transition in a Petri Net."""

    id: str
    name: str
    x: float = 0.0
    y: float = 0.0


@dataclass
class Arc:
    """Represents an oriented weighted arc between a Place and a Transition."""

    id: str
    source_id: str
    target_id: str
    weight: int = 1

    def __post_init__(self) -> None:
        if self.weight < 1:
            raise ValueError("Arc weight must be at least 1.")


@dataclass
class PetriNet:
    """Bipartite Petri Net model supporting graphical and matrix representations."""

    name: str = "Untitled Petri Net"
    places: Dict[str, PlaceNode] = field(default_factory=dict)
    transitions: Dict[str, TransitionNode] = field(default_factory=dict)
    arcs: Dict[str, Arc] = field(default_factory=dict)

    def clone(self) -> "PetriNet":
        """Return a deep copy of this Petri Net."""
        return copy.deepcopy(self)

    def _next_id(self, prefix: str, existing: Dict[str, object]) -> str:
        idx = 1
        while f"{prefix}{idx}" in existing:
            idx += 1
        return f"{prefix}{idx}"

    def _next_unique_name(self, prefix: str, used_names: set[str]) -> str:
        idx = 1
        while f"{prefix}{idx}" in used_names:
            idx += 1
        return f"{prefix}{idx}"

    def is_place(self, node_id: str) -> bool:
        return node_id in self.places

    def is_transition(self, node_id: str) -> bool:
        return node_id in self.transitions

    def add_place(
        self,
        name: Optional[str] = None,
        tokens: int = 0,
        x: float = 0.0,
        y: float = 0.0,
        place_id: Optional[str] = None,
    ) -> PlaceNode:
        pid = place_id or self._next_id("p", self.places)
        used = {p.name for p in self.places.values()}
        pname = name or self._next_unique_name("p", used)
        node = PlaceNode(id=pid, name=pname, tokens=int(tokens), x=float(x), y=float(y))
        self.places[pid] = node
        return node

    def add_transition(
        self,
        name: Optional[str] = None,
        x: float = 0.0,
        y: float = 0.0,
        transition_id: Optional[str] = None,
    ) -> TransitionNode:
        tid = transition_id or self._next_id("t", self.transitions)
        used = {t.name for t in self.transitions.values()}
        tname = name or self._next_unique_name("t", used)
        node = TransitionNode(id=tid, name=tname, x=float(x), y=float(y))
        self.transitions[tid] = node
        return node

    def find_arc(self, source_id: str, target_id: str) -> Optional[Arc]:
        for arc in self.arcs.values():
            if arc.source_id == source_id and arc.target_id == target_id:
                return arc
        return None

    def add_arc(
        self,
        source_id: str,
        target_id: str,
        weight: int = 1,
        arc_id: Optional[str] = None,
    ) -> Arc:
        """Add an oriented arc enforcing Place <-> Transition bipartiteness."""
        valid_pt = self.is_place(source_id) and self.is_transition(target_id)
        valid_tp = self.is_transition(source_id) and self.is_place(target_id)
        if not (valid_pt or valid_tp):
            raise ValueError(
                "An arc must connect a Place to a Transition or a Transition to a Place."
            )
        existing = self.find_arc(source_id, target_id)
        if existing is not None:
            existing.weight = int(weight)
            return existing
        aid = arc_id or self._next_id("a", self.arcs)
        arc = Arc(id=aid, source_id=source_id, target_id=target_id, weight=int(weight))
        self.arcs[aid] = arc
        return arc

    def remove_place(self, place_id: str) -> None:
        if place_id not in self.places:
            return
        del self.places[place_id]
        to_delete = [
            aid
            for aid, arc in self.arcs.items()
            if arc.source_id == place_id or arc.target_id == place_id
        ]
        for aid in to_delete:
            del self.arcs[aid]

    def remove_transition(self, transition_id: str) -> None:
        if transition_id not in self.transitions:
            return
        del self.transitions[transition_id]
        to_delete = [
            aid
            for aid, arc in self.arcs.items()
            if arc.source_id == transition_id or arc.target_id == transition_id
        ]
        for aid in to_delete:
            del self.arcs[aid]

    def remove_arc(self, arc_id: str) -> None:
        self.arcs.pop(arc_id, None)

    def incoming_arcs(self, node_id: str) -> List[Arc]:
        return [arc for arc in self.arcs.values() if arc.target_id == node_id]

    def outgoing_arcs(self, node_id: str) -> List[Arc]:
        return [arc for arc in self.arcs.values() if arc.source_id == node_id]

    def ordered_places(self) -> List[PlaceNode]:
        return list(self.places.values())

    def ordered_transitions(self) -> List[TransitionNode]:
        return list(self.transitions.values())

    def to_matrices(
        self,
    ) -> Tuple[List[PlaceNode], List[TransitionNode], List[List[int]], List[List[int]], List[List[int]], List[int]]:
        """Return (places, transitions, Pre, Post, Incidence C = Post - Pre, M0)."""
        p_list = self.ordered_places()
        t_list = self.ordered_transitions()
        p_idx = {p.id: i for i, p in enumerate(p_list)}
        t_idx = {t.id: j for j, t in enumerate(t_list)}

        rows, cols = len(p_list), len(t_list)
        pre = [[0] * cols for _ in range(rows)]
        post = [[0] * cols for _ in range(rows)]

        for arc in self.arcs.values():
            if arc.source_id in p_idx and arc.target_id in t_idx:
                pre[p_idx[arc.source_id]][t_idx[arc.target_id]] = arc.weight
            elif arc.source_id in t_idx and arc.target_id in p_idx:
                post[p_idx[arc.target_id]][t_idx[arc.source_id]] = arc.weight

        incidence = [
            [post[i][j] - pre[i][j] for j in range(cols)]
            for i in range(rows)
        ]
        m0 = [p.tokens for p in p_list]
        return p_list, t_list, pre, post, incidence, m0

    @classmethod
    def from_matrices(
        cls,
        place_names: List[str],
        transition_names: List[str],
        pre: List[List[int]],
        post: List[List[int]],
        m0: List[int],
        name: str = "Matrix Petri Net",
        existing_net: Optional["PetriNet"] = None,
    ) -> "PetriNet":
        """Construct a PetriNet from Pre, Post, and M0 matrices with clean spatial layout."""
        net = cls(name=name)
        num_p = len(place_names)
        num_t = len(transition_names)

        # Preserve coordinates if nodes with matching names existed previously
        prev_places = (
            {p.name: (p.x, p.y) for p in existing_net.places.values()}
            if existing_net
            else {}
        )
        prev_trans = (
            {t.name: (t.x, t.y) for t in existing_net.transitions.values()}
            if existing_net
            else {}
        )

        # Clean layered bipartite layout when coordinates aren't preserved
        p_ids: List[str] = []
        t_ids: List[str] = []

        max_count = max(num_p, num_t, 1)
        spacing_x = 160.0
        center_offset = (max_count - 1) * spacing_x / 2.0

        for i, pname in enumerate(place_names):
            if pname in prev_places:
                px, py = prev_places[pname]
            else:
                px = i * spacing_x - ((num_p - 1) * spacing_x / 2.0)
                py = -110.0
            tokens = int(m0[i]) if i < len(m0) else 0
            p_node = net.add_place(name=pname, tokens=max(0, tokens), x=px, y=py)
            p_ids.append(p_node.id)

        for j, tname in enumerate(transition_names):
            if tname in prev_trans:
                tx, ty = prev_trans[tname]
            else:
                tx = j * spacing_x - ((num_t - 1) * spacing_x / 2.0)
                ty = 110.0
            t_node = net.add_transition(name=tname, x=tx, y=ty)
            t_ids.append(t_node.id)

        for i in range(num_p):
            for j in range(num_t):
                w_pre = int(pre[i][j]) if i < len(pre) and j < len(pre[i]) else 0
                if w_pre > 0:
                    net.add_arc(p_ids[i], t_ids[j], weight=w_pre)
                w_post = int(post[i][j]) if i < len(post) and j < len(post[i]) else 0
                if w_post > 0:
                    net.add_arc(t_ids[j], p_ids[i], weight=w_post)

        # If all nodes came from fresh matrix creation, arrange in a neat topological layout
        if not prev_places and not prev_trans and (num_p + num_t) > 0:
            net.auto_layout()

        return net

    def auto_layout(self) -> None:
        """Arrange nodes cleanly in a left-to-right topological / bipartite layout."""
        nodes = list(self.places.keys()) + list(self.transitions.keys())
        if not nodes:
            return

        # Compute topological layers using BFS from source nodes
        indeg: Dict[str, int] = {nid: 0 for nid in nodes}
        adj: Dict[str, List[str]] = {nid: [] for nid in nodes}
        for arc in self.arcs.values():
            if arc.source_id in adj and arc.target_id in indeg and arc.source_id != arc.target_id:
                adj[arc.source_id].append(arc.target_id)
                indeg[arc.target_id] += 1

        roots = [nid for nid, deg in indeg.items() if deg == 0]
        if not roots:
            # Cyclic net: start from places with tokens, or first node
            marked = [p.id for p in self.places.values() if p.tokens > 0]
            roots = marked if marked else [nodes[0]]

        layer: Dict[str, int] = {}
        queue: List[str] = []
        for r in roots:
            layer[r] = 0
            queue.append(r)

        idx = 0
        while idx < len(queue):
            curr = queue[idx]
            idx += 1
            for nxt in adj.get(curr, []):
                if nxt not in layer:
                    layer[nxt] = layer[curr] + 1
                    queue.append(nxt)

        # Assign disconnected nodes
        max_l = max(layer.values(), default=0)
        for nid in nodes:
            if nid not in layer:
                max_l += 1
                layer[nid] = max_l

        by_layer: Dict[int, List[str]] = {}
        for nid, l_idx in layer.items():
            by_layer.setdefault(l_idx, []).append(nid)

        num_layers = len(by_layer)
        col_gap = 150.0
        row_gap = 115.0
        total_w = (num_layers - 1) * col_gap

        for col_i, l_idx in enumerate(sorted(by_layer.keys())):
            col_nodes = by_layer[l_idx]
            x = col_i * col_gap - total_w / 2.0
            total_h = (len(col_nodes) - 1) * row_gap
            for row_i, nid in enumerate(col_nodes):
                y = row_i * row_gap - total_h / 2.0
                if nid in self.places:
                    self.places[nid].x = x
                    self.places[nid].y = y
                elif nid in self.transitions:
                    self.transitions[nid].x = x
                    self.transitions[nid].y = y
