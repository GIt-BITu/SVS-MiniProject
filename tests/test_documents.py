"""Unit tests for core.documents (multi-graph DocumentStore)."""

import unittest
from pathlib import Path

from core.documents import DocumentStore
from core.model import PetriNet


class TestDocumentStore(unittest.TestCase):
    def test_create_switch_and_close_documents(self):
        store = DocumentStore()
        self.assertEqual(len(store.documents), 1)
        d1 = store.active

        d2 = store.create_new("Graphe 2")
        d3 = store.create_new("Graphe 3")
        self.assertEqual(len(store.documents), 3)
        self.assertEqual(store.active_id, d3.doc_id)

        store.set_active(d1.doc_id)
        self.assertEqual(store.active.doc_id, d1.doc_id)

        store.close_document(d1.doc_id)
        self.assertEqual(len(store.documents), 2)
        self.assertEqual(store.active.doc_id, d2.doc_id)

    def test_deduplicates_same_file_path(self):
        store = DocumentStore()
        path = Path("/tmp/sample.json")
        n1 = PetriNet(name="A")
        n2 = PetriNet(name="B")
        d1 = store.add_document(n1, file_path=path)
        d2 = store.add_document(n2, file_path=path)
        self.assertEqual(d1.doc_id, d2.doc_id)
        self.assertEqual(store.active.net.name, "B")

    def test_document_undo_redo(self):
        store = DocumentStore()
        doc = store.active
        self.assertFalse(doc.history.can_undo)
        self.assertFalse(doc.history.can_redo)

        doc.net.add_place("p1", tokens=1)
        doc.record_change()
        self.assertTrue(doc.history.can_undo)
        self.assertEqual(len(doc.net.places), 1)

        doc.net.add_transition("t1")
        doc.record_change()
        self.assertEqual(len(doc.net.transitions), 1)

        doc.undo()
        self.assertEqual(len(doc.net.places), 1)
        self.assertEqual(len(doc.net.transitions), 0)
        self.assertTrue(doc.history.can_redo)

        doc.redo()
        self.assertEqual(len(doc.net.transitions), 1)


if __name__ == "__main__":
    unittest.main()
