"""Unit tests for all 6 Petri Net reduction techniques and ReductionPipeline."""

import unittest

from core.model import PetriNet
from core.presets import build_all_reductions_demo, build_state_explosion_demo
from core.reachability import ReachabilityGraphBuilder
from core.reductions import (
    IdenticalPlacesReducer,
    IdenticalTransitionsReducer,
    IdentityPlaceReducer,
    IdentityTransitionReducer,
    ReductionPipeline,
    SeriesPlacesReducer,
    SubstitutablePlaceReducer,
)


class TestReductions(unittest.TestCase):
    def test_1_substitutable_place(self):
        net = PetriNet()
        p0 = net.add_place("p0", tokens=1)
        t1 = net.add_transition("t1")
        p1 = net.add_place("p1", tokens=0)
        t2 = net.add_transition("t2")
        p2 = net.add_place("p2", tokens=0)
        net.add_arc(p0.id, t1.id)
        net.add_arc(t1.id, p1.id)
        net.add_arc(p1.id, t2.id)
        net.add_arc(t2.id, p2.id)

        reducer = SubstitutablePlaceReducer()
        matches = reducer.find_candidates(net)
        self.assertEqual(len(matches), 1)
        res = reducer.apply_match(net, matches[0])
        self.assertNotIn(p1.id, res.net.places)
        self.assertEqual(len(res.net.transitions), 1)

        # Negative: marked intermediate place is NOT substitutable
        p1.tokens = 1
        self.assertEqual(reducer.find_candidates(net), [])

    def test_2_identical_places(self):
        net = PetriNet()
        t1 = net.add_transition("t1")
        t2 = net.add_transition("t2")
        p1 = net.add_place("p1", tokens=1)
        p2 = net.add_place("p2", tokens=1)
        net.add_arc(t1.id, p1.id, 2)
        net.add_arc(t1.id, p2.id, 2)
        net.add_arc(p1.id, t2.id, 1)
        net.add_arc(p2.id, t2.id, 1)

        reducer = IdenticalPlacesReducer()
        matches = reducer.find_candidates(net)
        self.assertEqual(len(matches), 1)
        res = reducer.apply_match(net, matches[0])
        self.assertEqual(len(res.net.places), 1)

        # Negative: different M0 -> not identical
        p2.tokens = 0
        self.assertEqual(reducer.find_candidates(net), [])

    def test_3_identity_transition(self):
        net = PetriNet()
        p1 = net.add_place("p1", tokens=1)
        t1 = net.add_transition("t1")
        net.add_arc(p1.id, t1.id, 2)
        net.add_arc(t1.id, p1.id, 2)

        reducer = IdentityTransitionReducer()
        matches = reducer.find_candidates(net)
        self.assertEqual(len(matches), 1)
        res = reducer.apply_match(net, matches[0])
        self.assertEqual(len(res.net.transitions), 0)
        self.assertEqual(len(res.net.arcs), 0)

    def test_4_identical_transitions(self):
        net = PetriNet()
        p1 = net.add_place("p1", tokens=2)
        p2 = net.add_place("p2", tokens=0)
        t1 = net.add_transition("t1")
        t2 = net.add_transition("t2")
        net.add_arc(p1.id, t1.id, 1)
        net.add_arc(t1.id, p2.id, 1)
        net.add_arc(p1.id, t2.id, 1)
        net.add_arc(t2.id, p2.id, 1)

        reducer = IdenticalTransitionsReducer()
        matches = reducer.find_candidates(net)
        self.assertEqual(len(matches), 1)
        res = reducer.apply_match(net, matches[0])
        self.assertEqual(len(res.net.transitions), 1)

    def test_5_series_places(self):
        net = PetriNet()
        p1 = net.add_place("p1", tokens=2)
        t1 = net.add_transition("t1")
        p2 = net.add_place("p2", tokens=1)
        t2 = net.add_transition("t2")
        net.add_arc(p1.id, t1.id, 1)
        net.add_arc(t1.id, p2.id, 1)
        net.add_arc(p2.id, t2.id, 1)

        reducer = SeriesPlacesReducer()
        matches = reducer.find_candidates(net)
        self.assertEqual(len(matches), 1)
        res = reducer.apply_match(net, matches[0])
        self.assertEqual(len(res.net.places), 1)
        merged_p = next(iter(res.net.places.values()))
        self.assertEqual(merged_p.tokens, 3)

    def test_6_identity_place(self):
        net = PetriNet()
        p1 = net.add_place("p1", tokens=2)
        t1 = net.add_transition("t1")
        p2 = net.add_place("p2", tokens=0)
        net.add_arc(p1.id, t1.id, 2)
        net.add_arc(t1.id, p1.id, 2)
        net.add_arc(t1.id, p2.id, 1)

        reducer = IdentityPlaceReducer()
        matches = reducer.find_candidates(net)
        self.assertEqual(len(matches), 1)
        res = reducer.apply_match(net, matches[0])
        self.assertEqual(len(res.net.places), 1)
        self.assertIn(p2.id, res.net.places)

        # Negative: insufficient tokens M0 < weight
        p1.tokens = 1
        self.assertEqual(reducer.find_candidates(net), [])

    def test_pipeline_on_presets(self):
        demo = build_all_reductions_demo()
        reduced, steps = ReductionPipeline().reduce_all(demo)
        self.assertGreaterEqual(len(steps), 6)
        self.assertLess(len(reduced.places), len(demo.places))
        self.assertLess(len(reduced.transitions), len(demo.transitions))
        self.assertGreater(len(reduced.transitions), 0)
        self.assertGreater(len(reduced.arcs), 0)

        exp = build_state_explosion_demo()
        rg_before = ReachabilityGraphBuilder().build(exp)
        exp_red, _ = ReductionPipeline().reduce_all(exp)
        rg_after = ReachabilityGraphBuilder().build(exp_red)
        self.assertGreater(rg_before.state_count, rg_after.state_count)
        self.assertEqual(rg_before.is_bounded_known, rg_after.is_bounded_known)
        self.assertEqual(len(rg_before.deadlock_nodes), len(rg_after.deadlock_nodes))

    def test_behavioral_preservation_on_live_demo(self):
        demo = build_all_reductions_demo()
        rg_before = ReachabilityGraphBuilder().build(demo)
        reduced, steps = ReductionPipeline().reduce_all(demo)
        rg_after = ReachabilityGraphBuilder().build(reduced)
        # All 6 rule keys must be represented in the demo reduction trace
        used_keys = {s.rule_key for s in steps}
        self.assertEqual(
            used_keys,
            {
                "substitutable_place",
                "identical_places",
                "identity_transition",
                "identical_transitions",
                "series_places",
                "identity_place",
            },
        )
        self.assertTrue(rg_before.is_bounded_known)
        self.assertTrue(rg_after.is_bounded_known)
        self.assertEqual(len(rg_before.deadlock_nodes), 0)
        self.assertEqual(len(rg_after.deadlock_nodes), 0)


if __name__ == "__main__":
    unittest.main()
