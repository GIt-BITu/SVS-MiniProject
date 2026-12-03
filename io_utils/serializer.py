"""JSON and CSV persistence for Petri Net models and simulation outputs."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Dict, List

from core.model import Arc, PetriNet, PlaceNode, TransitionNode
from core.reachability import ReachabilityGraph
from pnet import PNet


def petri_net_to_dict(net: PetriNet) -> Dict[str, Any]:
    """Serialize a PetriNet to a plain JSON-compatible dictionary."""
    return {
        "name": net.name,
        "places": [
            {"id": p.id, "name": p.name, "tokens": p.tokens, "x": p.x, "y": p.y}
            for p in net.ordered_places()
        ],
        "transitions": [
            {"id": t.id, "name": t.name, "x": t.x, "y": t.y}
            for t in net.ordered_transitions()
        ],
        "arcs": [
            {
                "id": a.id,
                "source_id": a.source_id,
                "target_id": a.target_id,
                "weight": a.weight,
            }
            for a in net.arcs.values()
        ],
    }


def petri_net_from_dict(data: Dict[str, Any]) -> PetriNet:
    """Deserialize a PetriNet from a dictionary."""
    net = PetriNet(name=str(data.get("name", "Imported Petri Net")))
    for p in data.get("places", []):
        net.add_place(
            place_id=str(p["id"]),
            name=str(p["name"]),
            tokens=int(p.get("tokens", 0)),
            x=float(p.get("x", 0.0)),
            y=float(p.get("y", 0.0)),
        )
    for t in data.get("transitions", []):
        net.add_transition(
            transition_id=str(t["id"]),
            name=str(t["name"]),
            x=float(t.get("x", 0.0)),
            y=float(t.get("y", 0.0)),
        )
    for a in data.get("arcs", []):
        net.add_arc(
            arc_id=str(a["id"]),
            source_id=str(a["source_id"]),
            target_id=str(a["target_id"]),
            weight=int(a.get("weight", 1)),
        )
    return net


def save_petri_net_json(net: PetriNet, path: str | Path) -> None:
    """Write a PetriNet as formatted JSON to disk."""
    target = Path(path)
    target.write_text(
        json.dumps(petri_net_to_dict(net), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def load_petri_net_json(path: str | Path) -> PetriNet:
    """Load a PetriNet from a JSON file on disk."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return petri_net_from_dict(data)


def export_reachability_csv(graph: ReachabilityGraph, path: str | Path) -> None:
    """Export reachability states and edges to a CSV file."""
    target = Path(path)
    with target.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["Section", "Source/State", "Transition/Marking", "Target", "Deadlock"])
        for node in graph.nodes:
            writer.writerow([
                "State",
                node.id,
                node.format_named(graph.place_names),
                "",
                "Yes" if node.is_deadlock else "No",
            ])
        for edge in graph.edges:
            writer.writerow([
                "Edge",
                edge.source_id,
                edge.transition_name,
                edge.target_id,
                "",
            ])


def export_pnet_csv(pnet_model: PNet, path: str | Path) -> None:
    """Export PNet report_tokens() output to CSV following the PNet whitepaper format."""
    data = pnet_model.report_tokens()
    if not data:
        raise ValueError("No simulation data available to export.")
    headers: List[str] = ["timestep"] + list(data[0][1])
    target = Path(path)
    with target.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(headers)
        for row in data:
            writer.writerow([row[0]] + [str(val) for val in row[2]])
