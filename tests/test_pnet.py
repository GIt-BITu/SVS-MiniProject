"""Unit tests for the pure Python PNet engine and whitepaper examples."""

import unittest

from pnet import OUROBOROS_NAME, PNet
from pnet.examples import build_bread_baking_model, build_sirs_model


class TestPNetEngine(unittest.TestCase):
    def test_step_rule_and_ouroboros(self):
        net = PNet()
        net.add_places("B1", {"red_bean": 3})
        net.add_places("B2", {"red_bean": 0})
        net.add_rules("swap", "step", ["B1.red_bean -> B2.red_bean; 1"])
        net.simulate(5, 1, 1)
        self.assertEqual(net.places["B1"].attributes["red_bean"], 0)
        self.assertEqual(net.places["B2"].attributes["red_bean"], 3)

        # Ouroboros infinite source & sink
        inf_net = PNet()
        inf_net.add_places("pop", {"count": 10})
        inf_net.add_rules("birth", "step", [f"{OUROBOROS_NAME}.U -> pop.count; 2"])
        inf_net.simulate(3, 1, 1)
        self.assertEqual(inf_net.places["pop"].attributes["count"], 16)

    def test_ratio_and_delay_and_incubate_rules(self):
        net = PNet()
        net.add_places("B1", {"red_beans": 100.0})
        net.add_places("B2", {"red_beans": 0.0})
        net.add_rules("swap_ratio", "ratio", ["B1.red_beans -> B2.red_beans; 0.1; B1.red_beans < 1; 0"])
        net.simulate(1, 1, 1)
        self.assertAlmostEqual(net.places["B1"].attributes["red_beans"], 90.0)
        self.assertAlmostEqual(net.places["B2"].attributes["red_beans"], 10.0)

        delay_net = PNet()
        delay_net.add_places("src", {"beans": 20})
        delay_net.add_places("dst", {"beans": 0})
        delay_net.add_rules("interval", "delay", ["src.beans -> dst.beans; 10; 5"])
        delay_net.simulate(9, 1, 1)
        self.assertEqual(delay_net.places["dst"].attributes["beans"], 10)

        inc_net = PNet()
        inc_net.add_places("bowl", {"beans": 5, "water": 1})
        inc_net.add_places("pot", {"beans": 0})
        inc_net.add_rules("soak", "incubate", ["3; bowl.beans -> pot.beans; bowl.water > 0"])
        inc_net.simulate(2, 1, 1)
        self.assertEqual(inc_net.places["pot"].attributes["beans"], 0)
        inc_net.simulate(1, 1, 1)
        self.assertEqual(inc_net.places["pot"].attributes["beans"], 5)

    def test_simulate_yield_and_report_tokens(self):
        net = build_sirs_model()
        snapshots = [d for d in net.simulate_yield(20, 1)]
        self.assertEqual(len(snapshots), 20)
        formatted = [(d[0], net.report_tokens(d[1])) for d in snapshots]
        self.assertEqual(formatted[0][0], 1)
        self.assertEqual(formatted[0][1][1], ["susceptible.susceptible", "infected.infected", "recovered.recovered"])
        total = sum(formatted[-1][1][2])
        self.assertAlmostEqual(total, 100.0, places=6)

    def test_bread_baking_whitepaper_example(self):
        net = build_bread_baking_model()
        net.simulate(90, 1, 1)
        report = net.report_tokens()
        self.assertEqual(len(report), 90)
        # All flour/water/sugar/yeast mixed and baked into bread on table
        self.assertEqual(net.places["flour"].attributes["flour"], 0)
        self.assertGreater(net.places["table"].attributes["bread"], 1500)
        self.assertLess(net.places["table"].attributes["temperature"], 35.0)


if __name__ == "__main__":
    unittest.main()
