"""Unit tests for core.reachability."""

import unittest

from core.model import PetriNet
from core.reachability import ReachabilityGraphBuilder


class TestReachabilityGraph(unittest.TestCase):
    def test_bounded_cycle_and_deadlock(self):
        # p1(1) -> t1 -> p2(0) -> t2 -> p3(0) (deadlock at M2)
        net = PetriNet()
        p1 = net.add_place("p1", tokens=1)
        p2 = net.add_place("p2", tokens=0)
        p3 = net.add_place("p3", tokens=0)
        t1 = net.add_transition("t1")
        t2 = net.add_transition("t2")
        net.add_arc(p1.id, t1.id, 1)
        net.add_arc(t1.id, p2.id, 1)
        net.add_arc(p2.id, t2.id, 1)
        net.add_arc(t2.id, p3.id, 1)

        graph = ReachabilityGraphBuilder().build(net)
        self.assertEqual(graph.state_count, 3)
        self.assertEqual(graph.edge_count, 2)
        self.assertFalse(graph.unbounded_detected)
        self.assertEqual(len(graph.deadlock_nodes), 1)
        self.assertEqual(graph.deadlock_nodes[0].marking, (0, 0, 1))

    def test_unbounded_net_detected_and_capped(self):
        # p1(1) -> t1 -> 2*p1 (unbounded!)
        net = PetriNet()
        p1 = net.add_place("p1", tokens=1)
        t1 = net.add_transition("t1")
        net.add_arc(p1.id, t1.id, 1)
        net.add_arc(t1.id, p1.id, 2)

        graph = ReachabilityGraphBuilder().build(net, max_states=15)
        self.assertTrue(graph.unbounded_detected)
        self.assertTrue(graph.truncated)
        self.assertEqual(graph.state_count, 15)


if __name__ == "__main__":
    unittest.main()
