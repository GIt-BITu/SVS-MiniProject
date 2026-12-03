"""Built-in Petri Net presets demonstrating all 6 reduction rules and state explosion."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List

from .model import PetriNet


@dataclass(frozen=True)
class PresetSpec:
    """Metadata and builder for a built-in Petri Net preset."""

    key: str
    title: str
    description: str
    builder: Callable[[], PetriNet]


def build_all_reductions_demo() -> PetriNet:
    """Net containing clear instances of all 6 reduction rules from the SVS PDF."""
    net = PetriNet(name="Démo — 6 Techniques de Réduction")

    # 1. Place substituable: t1 -> p_sub -> t2
    p_start = net.add_place("p1", tokens=2, x=-340, y=-120)
    t1 = net.add_transition("t1", x=-220, y=-120)
    p_sub = net.add_place("p2", tokens=0, x=-100, y=-120)
    t2 = net.add_transition("t2", x=20, y=-120)

    # 2. Places identiques: p3 and p4 both between t2 and t3 with M0=1
    p3 = net.add_place("p3", tokens=1, x=140, y=-190)
    p4 = net.add_place("p4", tokens=1, x=140, y=-50)
    t3 = net.add_transition("t3", x=270, y=-120)

    # 5. Fusion de places en serie: p5 -> t4 -> p6
    p5 = net.add_place("p5", tokens=0, x=-340, y=100)
    t4 = net.add_transition("t4", x=-220, y=100)
    p6 = net.add_place("p6", tokens=1, x=-100, y=100)

    # 4. Transitions identiques: t5 and t6 both p6 -> p7
    t5 = net.add_transition("t5", x=30, y=50)
    t6 = net.add_transition("t6", x=30, y=150)
    p7 = net.add_place("p7", tokens=0, x=170, y=100)

    # 3. Transition identite (boucle neutre): p7 <-> t_id
    t_id = net.add_transition("t7", x=310, y=100)

    # Return transition closing the cycle so the reduced net stays live & cyclic
    t_ret = net.add_transition("t8", x=-340, y=-10)

    # 6. Place identite (place auto-bouclee): p_loop <-> t3
    p_loop = net.add_place("p8", tokens=1, x=270, y=-240)

    # Connect everything cleanly
    net.add_arc(p_start.id, t1.id, 2)
    net.add_arc(t1.id, p_sub.id, 1)
    net.add_arc(p_sub.id, t2.id, 1)

    net.add_arc(t2.id, p3.id, 1)
    net.add_arc(t2.id, p4.id, 1)
    net.add_arc(p3.id, t3.id, 1)
    net.add_arc(p4.id, t3.id, 1)
    net.add_arc(t3.id, p5.id, 1)

    net.add_arc(p5.id, t4.id, 1)
    net.add_arc(t4.id, p6.id, 1)

    net.add_arc(p6.id, t5.id, 1)
    net.add_arc(t5.id, p7.id, 1)
    net.add_arc(p6.id, t6.id, 1)
    net.add_arc(t6.id, p7.id, 1)

    net.add_arc(p7.id, t_id.id, 1)
    net.add_arc(t_id.id, p7.id, 1)

    net.add_arc(p7.id, t_ret.id, 1)
    net.add_arc(t_ret.id, p_start.id, 2)

    net.add_arc(p_loop.id, t3.id, 1)
    net.add_arc(t3.id, p_loop.id, 1)

    return net


def build_state_explosion_demo() -> PetriNet:
    """Pipeline net illustrating combinatorial state explosion before reduction."""
    net = PetriNet(name="Explosion Combinatoire vs Réduction")

    p_in = net.add_place("p1", tokens=3, x=-360, y=0)
    t_split = net.add_transition("t1", x=-240, y=0)

    # Branch A: 3 series places
    pa1 = net.add_place("p2", tokens=0, x=-110, y=-120)
    ta1 = net.add_transition("t2", x=10, y=-120)
    pa2 = net.add_place("p3", tokens=0, x=130, y=-120)
    ta2 = net.add_transition("t3", x=250, y=-120)
    pa3 = net.add_place("p4", tokens=0, x=370, y=-120)

    # Branch B: 3 series places
    pb1 = net.add_place("p5", tokens=0, x=-110, y=120)
    tb1 = net.add_transition("t4", x=10, y=120)
    pb2 = net.add_place("p6", tokens=0, x=130, y=120)
    tb2 = net.add_transition("t5", x=250, y=120)
    pb3 = net.add_place("p7", tokens=0, x=370, y=120)

    t_join = net.add_transition("t6", x=490, y=0)
    p_done = net.add_place("p8", tokens=0, x=600, y=0)

    net.add_arc(p_in.id, t_split.id, 1)
    net.add_arc(t_split.id, pa1.id, 1)
    net.add_arc(t_split.id, pb1.id, 1)

    net.add_arc(pa1.id, ta1.id, 1)
    net.add_arc(ta1.id, pa2.id, 1)
    net.add_arc(pa2.id, ta2.id, 1)
    net.add_arc(ta2.id, pa3.id, 1)

    net.add_arc(pb1.id, tb1.id, 1)
    net.add_arc(tb1.id, pb2.id, 1)
    net.add_arc(pb2.id, tb2.id, 1)
    net.add_arc(tb2.id, pb3.id, 1)

    net.add_arc(pa3.id, t_join.id, 1)
    net.add_arc(pb3.id, t_join.id, 1)
    net.add_arc(t_join.id, p_done.id, 1)
    return net


def build_producer_consumer_demo() -> PetriNet:
    """Classic bounded Producer-Consumer Petri Net."""
    net = PetriNet(name="Producteur–Consommateur")

    p_prod = net.add_place("prod_ready", tokens=2, x=-240, y=-110)
    t_produce = net.add_transition("produce", x=-80, y=-110)
    p_buf = net.add_place("buffer", tokens=0, x=80, y=0)
    p_free = net.add_place("free_slots", tokens=2, x=-80, y=110)
    t_consume = net.add_transition("consume", x=240, y=0)
    p_cons = net.add_place("consumed", tokens=0, x=390, y=0)

    net.add_arc(p_prod.id, t_produce.id, 1)
    net.add_arc(p_free.id, t_produce.id, 1)
    net.add_arc(t_produce.id, p_prod.id, 1)
    net.add_arc(t_produce.id, p_buf.id, 1)

    net.add_arc(p_buf.id, t_consume.id, 1)
    net.add_arc(t_consume.id, p_free.id, 1)
    net.add_arc(t_consume.id, p_cons.id, 1)
    return net


PRESETS: List[PresetSpec] = [
    PresetSpec(
        key="all_reductions",
        title="Démo — 6 Techniques de Réduction",
        description="Réseau complet illustrant les 6 règles de réduction du mini-projet SVS.",
        builder=build_all_reductions_demo,
    ),
    PresetSpec(
        key="state_explosion",
        title="Explosion Combinatoire vs Réduction",
        description="Deux chaînes parallèles montrant la réduction massive du graphe de marquage.",
        builder=build_state_explosion_demo,
    ),
    PresetSpec(
        key="producer_consumer",
        title="Producteur–Consommateur Borné",
        description="Modèle classique avec tampon borné et synchronisation.",
        builder=build_producer_consumer_demo,
    ),
]


def get_preset_by_key(key: str) -> PetriNet:
    for p in PRESETS:
        if p.key == key:
            return p.builder()
    raise KeyError(f"Unknown preset: {key}")
