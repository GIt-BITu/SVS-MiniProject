"""Reachability Graph (Graphe des Marquages Accessibles) computation."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .model import PetriNet


@dataclass
class MarkingNode:
    """A reachable marking state M_k in the reachability graph."""

    id: str
    index: int
    marking: Tuple[int, ...]
    depth: int = 0
    is_deadlock: bool = False
    is_unbounded_witness: bool = False
    x: float = 0.0
    y: float = 0.0

    def format_marking(self, place_names: List[str]) -> str:
        vals = ", ".join(str(v) for v in self.marking)
        return f"({vals})"

    def format_named(self, place_names: List[str]) -> str:
        pairs = [f"{name}={val}" for name, val in zip(place_names, self.marking)]
        return "(" + ", ".join(pairs) + ")"


@dataclass
class MarkingEdge:
    """Directed transition firing edge M_a --[t]--> M_b."""

    source_id: str
    target_id: str
    transition_id: str
    transition_name: str


@dataclass
class ReachabilityGraph:
    """Complete reachability graph and diagnostic metrics."""

    place_names: List[str]
    nodes: List[MarkingNode] = field(default_factory=list)
    edges: List[MarkingEdge] = field(default_factory=list)
    truncated: bool = False
    unbounded_detected: bool = False
    max_states_limit: int = 300

    @property
    def state_count(self) -> int:
        return len(self.nodes)

    @property
    def edge_count(self) -> int:
        return len(self.edges)

    @property
    def deadlock_nodes(self) -> List[MarkingNode]:
        return [n for n in self.nodes if n.is_deadlock]

    @property
    def is_bounded_known(self) -> Optional[bool]:
        if self.unbounded_detected:
            return False
        if not self.truncated:
            return True
        return None


class ReachabilityGraphBuilder:
    """Single-responsibility builder for Petri Net reachability graphs."""

    def build(self, net: PetriNet, max_states: int = 300) -> ReachabilityGraph:
        places, transitions, pre, post, _, m0_list = net.to_matrices()
        place_names = [p.name for p in places]
        graph = ReachabilityGraph(place_names=place_names, max_states_limit=max_states)

        if not places:
            return graph

        m0 = tuple(m0_list)
        num_p = len(places)
        num_t = len(transitions)

        visited: Dict[Tuple[int, ...], MarkingNode] = {}
        parent_map: Dict[str, Optional[str]] = {}

        root = MarkingNode(id="M0", index=0, marking=m0, depth=0)
        visited[m0] = root
        parent_map["M0"] = None
        graph.nodes.append(root)

        queue: deque[MarkingNode] = deque([root])

        while queue:
            current = queue.popleft()
            m_curr = current.marking
            fired_any = False

            for j in range(num_t):
                # Check if transition t_j is enabled at m_curr
                if all(m_curr[i] >= pre[i][j] for i in range(num_p)):
                    fired_any = True
                    m_next = tuple(
                        m_curr[i] - pre[i][j] + post[i][j] for i in range(num_p)
                    )

                    if m_next not in visited:
                        if len(graph.nodes) >= max_states:
                            graph.truncated = True
                            continue

                        idx = len(graph.nodes)
                        next_node = MarkingNode(
                            id=f"M{idx}",
                            index=idx,
                            marking=m_next,
                            depth=current.depth + 1,
                        )

                        # Ancestor coverability check for unboundedness witness
                        if self._strictly_covers_ancestor(
                            m_next, current, visited, parent_map
                        ):
                            next_node.is_unbounded_witness = True
                            graph.unbounded_detected = True

                        visited[m_next] = next_node
                        parent_map[next_node.id] = current.id
                        graph.nodes.append(next_node)
                        queue.append(next_node)
                    else:
                        next_node = visited[m_next]

                    graph.edges.append(
                        MarkingEdge(
                            source_id=current.id,
                            target_id=next_node.id,
                            transition_id=transitions[j].id,
                            transition_name=transitions[j].name,
                        )
                    )

            if not fired_any:
                current.is_deadlock = True

        self._assign_layered_layout(graph)
        return graph

    @staticmethod
    def _strictly_covers_ancestor(
        candidate: Tuple[int, ...],
        current: MarkingNode,
        visited: Dict[Tuple[int, ...], MarkingNode],
        parent_map: Dict[str, Optional[str]],
    ) -> bool:
        by_id = {node.id: node for node in visited.values()}
        anc_id: Optional[str] = current.id
        while anc_id is not None:
            anc_node = by_id[anc_id]
            anc_m = anc_node.marking
            if all(c >= a for c, a in zip(candidate, anc_m)) and any(
                c > a for c, a in zip(candidate, anc_m)
            ):
                return True
            anc_id = parent_map.get(anc_id)
        return False

    @staticmethod
    def _assign_layered_layout(graph: ReachabilityGraph) -> None:
        by_depth: Dict[int, List[MarkingNode]] = {}
        for node in graph.nodes:
            by_depth.setdefault(node.depth, []).append(node)

        y_gap = 120.0
        x_gap = 175.0
        for depth, nodes in sorted(by_depth.items()):
            total_w = (len(nodes) - 1) * x_gap
            for i, node in enumerate(nodes):
                node.x = i * x_gap - total_w / 2.0
                node.y = depth * y_gap
