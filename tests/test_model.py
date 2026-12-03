"""Unit tests for core.model (PetriNet & Matrix conversion)."""

import unittest

from core.model import PetriNet


class TestPetriNetModel(unittest.TestCase):
    def test_bipartite_enforcement(self):
        net = PetriNet()
        p1 = net.add_place("p1", tokens=1)
        p2 = net.add_place("p2", tokens=0)
        t1 = net.add_transition("t1")

        with self.assertRaises(ValueError):
            net.add_arc(p1.id, p2.id)

        arc = net.add_arc(p1.id, t1.id, weight=2)
        self.assertEqual(arc.weight, 2)

    def test_matrix_roundtrip(self):
        pre = [[2, 0], [0, 1]]
        post = [[0, 1], [1, 0]]
        m0 = [3, 0]
        net = PetriNet.from_matrices(["p1", "p2"], ["t1", "t2"], pre, post, m0)
        places, transitions, r_pre, r_post, r_c, r_m0 = net.to_matrices()

        self.assertEqual([p.name for p in places], ["p1", "p2"])
        self.assertEqual([t.name for t in transitions], ["t1", "t2"])
        self.assertEqual(r_pre, pre)
        self.assertEqual(r_post, post)
        self.assertEqual(r_c, [[-2, 1], [1, -1]])
        self.assertEqual(r_m0, m0)


if __name__ == "__main__":
    unittest.main()
