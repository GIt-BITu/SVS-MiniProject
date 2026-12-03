"""Six Petri Net reduction techniques from the SVS Mini-Project specification.

Techniques implemented (each in a single-responsibility reducer class):
    1. SubstitutablePlaceReducer  - Place Substituable (Fusion de transitions en serie)
    2. IdenticalPlacesReducer     - Places Identiques (Fusion de places en parallele)
    3. IdentityTransitionReducer  - Transition Identite (Suppression de transition neutre)
    4. IdenticalTransitionsReducer- Transitions Identiques (Suppression de doublon)
    5. SeriesPlacesReducer        - Fusion de Places en Serie
    6. IdentityPlaceReducer       - Place Identite (Suppression de place auto-bouclee)
"""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .model import PetriNet


def _make_merged_name(prefix: str, name_a: str, name_b: str, existing: set[str]) -> str:
    """Create a readable merged node name (e.g. p1 + p2 -> p12, t1 + t2 -> t12)."""
    m_a = re.fullmatch(rf"{re.escape(prefix)}(\d+)", name_a)
    m_b = re.fullmatch(rf"{re.escape(prefix)}(\d+)", name_b)
    if m_a and m_b:
        candidate = f"{prefix}{m_a.group(1)}{m_b.group(1)}"
    else:
        candidate = f"{name_a}_{name_b}"
    if candidate not in existing:
        return candidate
    idx = 2
    while f"{candidate}_{idx}" in existing:
        idx += 1
    return f"{candidate}_{idx}"


@dataclass
class ReductionMatch:
    """Describes one applicable reduction instance on a PetriNet."""

    rule_key: str
    rule_title: str
    description: str
    involved_places: List[str] = field(default_factory=list)
    involved_transitions: List[str] = field(default_factory=list)


@dataclass
class ReductionStepResult:
    """Outcome of applying a single reduction match."""

    rule_key: str
    rule_title: str
    summary: str
    net: PetriNet


class BaseReducer(ABC):
    """Abstract single-responsibility Petri Net reduction strategy."""

    key: str = ""
    title: str = ""
    subtitle: str = ""
    principle: str = ""

    @abstractmethod
    def find_candidates(self, net: PetriNet) -> List[ReductionMatch]:
        """Find all valid matches for this reduction rule in `net`."""

    @abstractmethod
    def apply_match(self, net: PetriNet, match: ReductionMatch) -> ReductionStepResult:
        """Return a new PetriNet with `match` applied (does not mutate input)."""


class SubstitutablePlaceReducer(BaseReducer):
    """1. Place Substituable (Fusion de transitions en serie)."""

    key = "substitutable_place"
    title = "1. Place Substituable"
    subtitle = "Fusion de transitions en série"
    principle = (
        "Une place p1 intermédiaire entre deux transitions t1 -> p1 -> t2 "
        "(poids 1, M0(p1)=0, •p1={t1}, p1•={t2}, •t2={p1}) permet de fusionner t1 et t2 en t12."
    )

    def find_candidates(self, net: PetriNet) -> List[ReductionMatch]:
        matches: List[ReductionMatch] = []
        for p in net.ordered_places():
            if p.tokens != 0:
                continue
            in_arcs = net.incoming_arcs(p.id)
            out_arcs = net.outgoing_arcs(p.id)
            if len(in_arcs) != 1 or len(out_arcs) != 1:
                continue
            a_in, a_out = in_arcs[0], out_arcs[0]
            if a_in.weight != 1 or a_out.weight != 1:
                continue
            t1_id, t2_id = a_in.source_id, a_out.target_id
            if t1_id == t2_id:
                continue
            # t1 must output strictly to p1, and t2 must input strictly from p1
            t1_out = net.outgoing_arcs(t1_id)
            t2_in = net.incoming_arcs(t2_id)
            if len(t1_out) != 1 or t1_out[0].target_id != p.id:
                continue
            if len(t2_in) != 1 or t2_in[0].source_id != p.id:
                continue
            t1 = net.transitions[t1_id]
            t2 = net.transitions[t2_id]
            matches.append(
                ReductionMatch(
                    rule_key=self.key,
                    rule_title=self.title,
                    description=f"Supprimer place '{p.name}' et fusionner '{t1.name}' + '{t2.name}'",
                    involved_places=[p.id],
                    involved_transitions=[t1_id, t2_id],
                )
            )
        return matches

    def apply_match(self, net: PetriNet, match: ReductionMatch) -> ReductionStepResult:
        out = net.clone()
        p_id = match.involved_places[0]
        t1_id, t2_id = match.involved_transitions
        p = out.places[p_id]
        t1 = out.transitions[t1_id]
        t2 = out.transitions[t2_id]

        existing_names = {t.name for tid, t in out.transitions.items() if tid not in (t1_id, t2_id)}
        merged_name = _make_merged_name("t", t1.name, t2.name, existing_names)
        mx = (t1.x + t2.x) / 2.0
        my = (t1.y + t2.y) / 2.0

        # Collect arcs for t12 before deleting p, t1, t2
        t1_inputs = [(a.source_id, a.weight) for a in out.incoming_arcs(t1_id)]
        t1_other_outputs = [
            (a.target_id, a.weight)
            for a in out.outgoing_arcs(t1_id)
            if a.target_id != p_id
        ]
        t2_outputs = [(a.target_id, a.weight) for a in out.outgoing_arcs(t2_id)]

        out.remove_place(p_id)
        out.remove_transition(t1_id)
        out.remove_transition(t2_id)

        t12 = out.add_transition(name=merged_name, x=mx, y=my)
        for src_p, w in t1_inputs:
            existing_arc = out.find_arc(src_p, t12.id)
            new_w = (existing_arc.weight if existing_arc else 0) + w
            out.add_arc(src_p, t12.id, weight=new_w)
        for dst_p, w in t1_other_outputs + t2_outputs:
            existing_arc = out.find_arc(t12.id, dst_p)
            new_w = (existing_arc.weight if existing_arc else 0) + w
            out.add_arc(t12.id, dst_p, weight=new_w)

        return ReductionStepResult(
            rule_key=self.key,
            rule_title=self.title,
            summary=f"Place '{p.name}' supprimée ; transitions '{t1.name}' et '{t2.name}' fusionnées en '{t12.name}'.",
            net=out,
        )


class IdenticalPlacesReducer(BaseReducer):
    """2. Places Identiques (Fusion de places en parallele)."""

    key = "identical_places"
    title = "2. Places Identiques"
    subtitle = "Fusion de places en parallèle"
    principle = (
        "Deux places p1 et p2 ayant les mêmes transitions d'entrée et de sortie "
        "avec les mêmes poids d'arcs et le même marquage initial M0 sont fusionnées."
    )

    def find_candidates(self, net: PetriNet) -> List[ReductionMatch]:
        places, transitions, pre, post, _, m0 = net.to_matrices()
        matches: List[ReductionMatch] = []
        n = len(places)
        for i in range(n):
            for j in range(i + 1, n):
                if m0[i] != m0[j]:
                    continue
                if pre[i] == pre[j] and post[i] == post[j]:
                    p1, p2 = places[i], places[j]
                    matches.append(
                        ReductionMatch(
                            rule_key=self.key,
                            rule_title=self.title,
                            description=f"Fusionner places identiques '{p1.name}' et '{p2.name}'",
                            involved_places=[p1.id, p2.id],
                        )
                    )
        return matches

    def apply_match(self, net: PetriNet, match: ReductionMatch) -> ReductionStepResult:
        out = net.clone()
        p1_id, p2_id = match.involved_places
        p1 = out.places[p1_id]
        p2 = out.places[p2_id]

        existing_names = {p.name for pid, p in out.places.items() if pid not in (p1_id, p2_id)}
        merged_name = _make_merged_name("p", p1.name, p2.name, existing_names)
        old_p1_name, old_p2_name = p1.name, p2.name

        p1.x = (p1.x + p2.x) / 2.0
        p1.y = (p1.y + p2.y) / 2.0
        p1.name = merged_name
        out.remove_place(p2_id)

        return ReductionStepResult(
            rule_key=self.key,
            rule_title=self.title,
            summary=f"Places identiques '{old_p1_name}' et '{old_p2_name}' fusionnées en '{merged_name}'.",
            net=out,
        )


class IdentityTransitionReducer(BaseReducer):
    """3. Transition Identite (Suppression de transition neutre)."""

    key = "identity_transition"
    title = "3. Transition Identité"
    subtitle = "Suppression de transition neutre"
    principle = (
        "Une transition reliée uniquement par des boucles élémentaires (Pre = Post) "
        "ne modifie pas le marquage lors de son franchissement et est supprimée."
    )

    def find_candidates(self, net: PetriNet) -> List[ReductionMatch]:
        places, transitions, pre, post, _, _ = net.to_matrices()
        matches: List[ReductionMatch] = []
        for j, t in enumerate(transitions):
            col_pre = [pre[i][j] for i in range(len(places))]
            col_post = [post[i][j] for i in range(len(places))]
            if any(w > 0 for w in col_pre) and col_pre == col_post:
                matches.append(
                    ReductionMatch(
                        rule_key=self.key,
                        rule_title=self.title,
                        description=f"Supprimer transition neutre '{t.name}'",
                        involved_transitions=[t.id],
                    )
                )
        return matches

    def apply_match(self, net: PetriNet, match: ReductionMatch) -> ReductionStepResult:
        out = net.clone()
        t_id = match.involved_transitions[0]
        t_name = out.transitions[t_id].name
        out.remove_transition(t_id)
        return ReductionStepResult(
            rule_key=self.key,
            rule_title=self.title,
            summary=f"Transition identité '{t_name}' et ses boucles supprimées.",
            net=out,
        )


class IdenticalTransitionsReducer(BaseReducer):
    """4. Transitions Identiques (Suppression de doublon)."""

    key = "identical_transitions"
    title = "4. Transitions Identiques"
    subtitle = "Suppression de doublon"
    principle = (
        "Deux transitions partageant exactement les mêmes places en entrée et en sortie "
        "avec les mêmes poids d'arcs sont fusionnées en supprimant le doublon."
    )

    def find_candidates(self, net: PetriNet) -> List[ReductionMatch]:
        places, transitions, pre, post, _, _ = net.to_matrices()
        matches: List[ReductionMatch] = []
        m = len(transitions)
        num_p = len(places)
        for j1 in range(m):
            pre1 = [pre[i][j1] for i in range(num_p)]
            post1 = [post[i][j1] for i in range(num_p)]
            for j2 in range(j1 + 1, m):
                pre2 = [pre[i][j2] for i in range(num_p)]
                post2 = [post[i][j2] for i in range(num_p)]
                if pre1 == pre2 and post1 == post2:
                    t1, t2 = transitions[j1], transitions[j2]
                    matches.append(
                        ReductionMatch(
                            rule_key=self.key,
                            rule_title=self.title,
                            description=f"Supprimer doublon entre '{t1.name}' et '{t2.name}'",
                            involved_transitions=[t1.id, t2.id],
                        )
                    )
        return matches

    def apply_match(self, net: PetriNet, match: ReductionMatch) -> ReductionStepResult:
        out = net.clone()
        t1_id, t2_id = match.involved_transitions
        t1 = out.transitions[t1_id]
        t2 = out.transitions[t2_id]

        existing_names = {t.name for tid, t in out.transitions.items() if tid not in (t1_id, t2_id)}
        merged_name = _make_merged_name("t", t1.name, t2.name, existing_names)
        old_t1, old_t2 = t1.name, t2.name

        t1.x = (t1.x + t2.x) / 2.0
        t1.y = (t1.y + t2.y) / 2.0
        t1.name = merged_name
        out.remove_transition(t2_id)

        return ReductionStepResult(
            rule_key=self.key,
            rule_title=self.title,
            summary=f"Transitions identiques '{old_t1}' et '{old_t2}' réduites en '{merged_name}'.",
            net=out,
        )


class SeriesPlacesReducer(BaseReducer):
    """5. Fusion de Places en Serie."""

    key = "series_places"
    title = "5. Fusion de Places en Série"
    subtitle = "Fusion via transition stricte"
    principle = (
        "Deux places p1 et p2 connectées en série par une transition intermédiaire stricte t1 "
        "(•t1={p1}, t1•={p2}, poids 1, p1•={t1}) sont fusionnées en p12 (M0 = M0(p1)+M0(p2))."
    )

    def find_candidates(self, net: PetriNet) -> List[ReductionMatch]:
        matches: List[ReductionMatch] = []
        for t in net.ordered_transitions():
            in_arcs = net.incoming_arcs(t.id)
            out_arcs = net.outgoing_arcs(t.id)
            if len(in_arcs) != 1 or len(out_arcs) != 1:
                continue
            a_in, a_out = in_arcs[0], out_arcs[0]
            if a_in.weight != 1 or a_out.weight != 1:
                continue
            p1_id, p2_id = a_in.source_id, a_out.target_id
            if p1_id == p2_id:
                continue
            # p1 must only exit via t, and the pair must not be an isolated 2-place chain
            p1_out = net.outgoing_arcs(p1_id)
            if len(p1_out) != 1 or p1_out[0].target_id != t.id:
                continue
            if not net.incoming_arcs(p1_id) and not net.outgoing_arcs(p2_id):
                continue
            p1, p2 = net.places[p1_id], net.places[p2_id]
            matches.append(
                ReductionMatch(
                    rule_key=self.key,
                    rule_title=self.title,
                    description=f"Fusionner places en série '{p1.name}' -> '{t.name}' -> '{p2.name}'",
                    involved_places=[p1_id, p2_id],
                    involved_transitions=[t.id],
                )
            )
        return matches

    def apply_match(self, net: PetriNet, match: ReductionMatch) -> ReductionStepResult:
        out = net.clone()
        p1_id, p2_id = match.involved_places
        t_id = match.involved_transitions[0]

        p1 = out.places[p1_id]
        p2 = out.places[p2_id]
        t = out.transitions[t_id]

        existing_names = {p.name for pid, p in out.places.items() if pid not in (p1_id, p2_id)}
        merged_name = _make_merged_name("p", p1.name, p2.name, existing_names)
        mx = (p1.x + p2.x) / 2.0
        my = (p1.y + p2.y) / 2.0
        merged_tokens = p1.tokens + p2.tokens

        p1_inputs = [(a.source_id, a.weight) for a in out.incoming_arcs(p1_id)]
        p2_other_inputs = [
            (a.source_id, a.weight)
            for a in out.incoming_arcs(p2_id)
            if a.source_id != t_id
        ]
        p2_outputs = [(a.target_id, a.weight) for a in out.outgoing_arcs(p2_id)]

        old_p1, old_p2, old_t = p1.name, p2.name, t.name
        out.remove_transition(t_id)
        out.remove_place(p1_id)
        out.remove_place(p2_id)

        p12 = out.add_place(name=merged_name, tokens=merged_tokens, x=mx, y=my)
        for src_t, w in p1_inputs + p2_other_inputs:
            existing_arc = out.find_arc(src_t, p12.id)
            new_w = (existing_arc.weight if existing_arc else 0) + w
            out.add_arc(src_t, p12.id, weight=new_w)
        for dst_t, w in p2_outputs:
            existing_arc = out.find_arc(p12.id, dst_t)
            new_w = (existing_arc.weight if existing_arc else 0) + w
            out.add_arc(p12.id, dst_t, weight=new_w)

        return ReductionStepResult(
            rule_key=self.key,
            rule_title=self.title,
            summary=(
                f"Places en série '{old_p1}' et '{old_p2}' fusionnées en '{p12.name}' "
                f"(M0={merged_tokens}) via suppression de '{old_t}'."
            ),
            net=out,
        )


class IdentityPlaceReducer(BaseReducer):
    """6. Place Identite (Suppression de place auto-bouclee)."""

    key = "identity_place"
    title = "6. Place Identité"
    subtitle = "Suppression de place auto-bouclée"
    principle = (
        "Une place p1 formant uniquement une boucle élémentaire avec une transition t1 "
        "(p1 -> t1 et t1 -> p1 de même poids w, avec M0(p1) >= w) est supprimable."
    )

    def find_candidates(self, net: PetriNet) -> List[ReductionMatch]:
        matches: List[ReductionMatch] = []
        for p in net.ordered_places():
            in_arcs = net.incoming_arcs(p.id)
            out_arcs = net.outgoing_arcs(p.id)
            if len(in_arcs) != 1 or len(out_arcs) != 1:
                continue
            a_in, a_out = in_arcs[0], out_arcs[0]
            if a_in.source_id != a_out.target_id:
                continue
            if a_in.weight != a_out.weight:
                continue
            if p.tokens < a_out.weight:
                continue
            t = net.transitions[a_in.source_id]
            matches.append(
                ReductionMatch(
                    rule_key=self.key,
                    rule_title=self.title,
                    description=f"Supprimer place auto-bouclée '{p.name}' autour de '{t.name}'",
                    involved_places=[p.id],
                    involved_transitions=[t.id],
                )
            )
        return matches

    def apply_match(self, net: PetriNet, match: ReductionMatch) -> ReductionStepResult:
        out = net.clone()
        p_id = match.involved_places[0]
        p_name = out.places[p_id].name
        t_name = out.transitions[match.involved_transitions[0]].name
        out.remove_place(p_id)
        return ReductionStepResult(
            rule_key=self.key,
            rule_title=self.title,
            summary=f"Place identité auto-bouclée '{p_name}' (liée à '{t_name}') supprimée.",
            net=out,
        )


ALL_REDUCERS: List[BaseReducer] = [
    SubstitutablePlaceReducer(),
    IdenticalPlacesReducer(),
    IdentityTransitionReducer(),
    IdenticalTransitionsReducer(),
    SeriesPlacesReducer(),
    IdentityPlaceReducer(),
]


class ReductionPipeline:
    """Applies Petri Net reductions iteratively until no further reductions apply."""

    def __init__(self, reducers: Optional[List[BaseReducer]] = None) -> None:
        self.reducers = reducers if reducers is not None else list(ALL_REDUCERS)

    def reduce_all(
        self, net: PetriNet, max_iterations: int = 200
    ) -> Tuple[PetriNet, List[ReductionStepResult]]:
        current = net.clone()
        history: List[ReductionStepResult] = []
        for _ in range(max_iterations):
            applied = False
            for reducer in self.reducers:
                candidates = reducer.find_candidates(current)
                if candidates:
                    step_res = reducer.apply_match(current, candidates[0])
                    current = step_res.net
                    history.append(step_res)
                    applied = True
                    break
            if not applied:
                break
        return current, history
