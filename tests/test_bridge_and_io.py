"""Unit tests for PNet bridge and JSON/CSV I/O serialization."""

import tempfile
import unittest
from pathlib import Path

from core.pnet_bridge import PetriNetToPNetBridge
from core.presets import build_producer_consumer_demo
from core.reachability import ReachabilityGraphBuilder
from io_utils.serializer import (
    export_pnet_csv,
    export_reachability_csv,
    load_petri_net_json,
    save_petri_net_json,
)


class TestBridgeAndIO(unittest.TestCase):
    def test_pnet_bridge_simulation(self):
        net = build_producer_consumer_demo()
        translation = PetriNetToPNetBridge().build(net)
        translation.pnet_model.simulate(10, 1, 1)
        report = translation.pnet_model.report_tokens()
        self.assertEqual(len(report), 10)
        # Consumed tokens must increase during simulation
        cons_key = translation.place_key_map[
            next(p.id for p in net.places.values() if p.name == "consumed")
        ]
        self.assertGreater(translation.pnet_model.places[cons_key].attributes["tokens"], 0)

    def test_json_and_csv_roundtrip(self):
        net = build_producer_consumer_demo()
        rg = ReachabilityGraphBuilder().build(net)
        translation = PetriNetToPNetBridge().build(net)
        translation.pnet_model.simulate(5, 1, 1)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            json_path = tmp_path / "net.json"
            rg_csv = tmp_path / "rg.csv"
            pnet_csv = tmp_path / "sim.csv"

            save_petri_net_json(net, json_path)
            loaded = load_petri_net_json(json_path)
            self.assertEqual(len(loaded.places), len(net.places))
            self.assertEqual(len(loaded.transitions), len(net.transitions))
            self.assertEqual(len(loaded.arcs), len(net.arcs))

            export_reachability_csv(rg, rg_csv)
            self.assertTrue(rg_csv.exists())
            self.assertIn("M0", rg_csv.read_text(encoding="utf-8"))

            export_pnet_csv(translation.pnet_model, pnet_csv)
            self.assertTrue(pnet_csv.exists())
            self.assertIn("timestep", pnet_csv.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
