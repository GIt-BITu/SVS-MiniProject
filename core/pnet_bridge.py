"""Bridge translating a core.PetriNet into a runnable pnet.PNet simulation."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Tuple

from pnet import OUROBOROS_NAME, PNet

from .model import PetriNet


def _sanitize_ident(raw: str, fallback: str, used: set[str]) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_]", "_", raw.strip())
    if not cleaned or cleaned[0].isdigit():
        cleaned = f"{fallback}_{cleaned}" if cleaned else fallback
    if cleaned == OUROBOROS_NAME:
        cleaned = f"{cleaned}_place"
    candidate = cleaned
    idx = 2
    while candidate in used:
        candidate = f"{cleaned}_{idx}"
        idx += 1
    used.add(candidate)
    return candidate


@dataclass
class PNetTranslation:
    """Result of translating a PetriNet into a PNet model."""

    pnet_model: PNet
    place_key_map: Dict[str, str]  # original place_id -> pnet place name
    display_names: Dict[str, str]  # pnet "place.tokens" -> original place name


class PetriNetToPNetBridge:
    """Converts a structural PetriNet into a time-step PNet simulation model."""

    def build(self, net: PetriNet) -> PNetTranslation:
        pnet_model = PNet()
        places, transitions, pre, post, _, m0 = net.to_matrices()

        used_names: set[str] = set()
        place_key_map: Dict[str, str] = {}
        display_names: Dict[str, str] = {}

        for i, p in enumerate(places):
            pname = _sanitize_ident(p.name, f"p{i+1}", used_names)
            place_key_map[p.id] = pname
            display_names[f"{pname}.tokens"] = p.name
            pnet_model.add_places(pname, {"tokens": m0[i]})

        for j, t in enumerate(transitions):
            inputs = [(place_key_map[places[i].id], pre[i][j]) for i in range(len(places)) if pre[i][j] > 0]
            outputs = [(place_key_map[places[i].id], post[i][j]) for i in range(len(places)) if post[i][j] > 0]
            if not inputs and not outputs:
                continue

            # Simple 1-to-1 equal-weight transition: direct token transfer via function rule
            if len(inputs) == 1 and len(outputs) == 1 and inputs[0][1] == outputs[0][1]:
                src_name, w = inputs[0]
                dst_name, _ = outputs[0]

                def make_direct_fn(sn: str, weight: int):
                    def _fire(pdict):
                        if pdict[sn].get_token("tokens") >= weight:
                            return float(weight)
                        return 0.0
                    return _fire

                pnet_model.add_rules(
                    f"t_{t.name}",
                    "function",
                    [f"{src_name}.tokens -> {dst_name}.tokens", make_direct_fn(src_name, w), f"{src_name}.tokens >= {w}"],
                )
                continue

            # General transition (multiple inputs/outputs or unequal weights):
            # Evaluate readiness atomically at rule start using ouroboros sink/source.
            def make_atomic_transition_rule(
                ins: List[Tuple[str, int]], outs: List[Tuple[str, int]]
            ):
                # Store per-step firing decision so inputs & outputs stay synchronized
                state = {"fired": False}

                def consume_fn(pdict, src_n: str, weight: int, is_first: bool) -> float:
                    if is_first:
                        state["fired"] = all(
                            pdict[pn].get_token("tokens") >= req for pn, req in ins
                        )
                    return float(weight) if state["fired"] else 0.0

                def produce_fn(pdict, weight: int, check_first: bool) -> float:
                    if check_first and not ins:
                        state["fired"] = True
                    return float(weight) if state["fired"] else 0.0

                return consume_fn, produce_fn

            consume_fn, produce_fn = make_atomic_transition_rule(inputs, outputs)

            for idx, (src_name, w) in enumerate(inputs):
                is_first = idx == 0
                pnet_model.add_rules(
                    f"t_{t.name}_in_{idx}",
                    "function",
                    [
                        f"{src_name}.tokens -> {OUROBOROS_NAME}.U",
                        lambda pd, sn=src_name, wt=w, f=is_first, fn=consume_fn: fn(pd, sn, wt, f),
                        "",
                    ],
                )

            for idx, (dst_name, w) in enumerate(outputs):
                check_first = (idx == 0) and (len(inputs) == 0)
                pnet_model.add_rules(
                    f"t_{t.name}_out_{idx}",
                    "function",
                    [
                        f"{OUROBOROS_NAME}.U -> {dst_name}.tokens",
                        lambda pd, wt=w, cf=check_first, fn=produce_fn: fn(pd, wt, cf),
                        "",
                    ],
                )

        return PNetTranslation(
            pnet_model=pnet_model,
            place_key_map=place_key_map,
            display_names=display_names,
        )
