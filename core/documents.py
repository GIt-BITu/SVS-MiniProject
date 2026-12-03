"""Single-responsibility multi-document store for open Petri Net graphs."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from .history import UndoRedoStack
from .model import PetriNet


@dataclass
class GraphDocument:
    """Represents one open Petri Net document in the workspace."""

    doc_id: str
    title: str
    net: PetriNet
    file_path: Optional[Path] = None
    preferred_mode: str = "graphical"  # "graphical" or "matrix"
    history: UndoRedoStack = field(init=False)

    def __post_init__(self) -> None:
        self.history = UndoRedoStack(self.net)

    @property
    def display_title(self) -> str:
        if self.file_path is not None:
            return self.file_path.name
        return self.title

    def record_change(self, updated_net: Optional[PetriNet] = None) -> None:
        if updated_net is not None:
            self.net = updated_net
        self.history.record(self.net)

    def undo(self) -> PetriNet:
        self.net = self.history.undo()
        return self.net

    def redo(self) -> PetriNet:
        self.net = self.history.redo()
        return self.net


class DocumentStore:
    """Manages multiple open Petri Net documents and active selection."""

    def __init__(self) -> None:
        self._counter = 0
        self.documents: List[GraphDocument] = []
        self.active_id: str = ""
        self.create_new("Graphe 1")

    @property
    def active(self) -> GraphDocument:
        for doc in self.documents:
            if doc.doc_id == self.active_id:
                return doc
        return self.documents[0]

    def create_new(
        self, title: Optional[str] = None, preferred_mode: str = "graphical"
    ) -> GraphDocument:
        self._counter += 1
        doc_title = title or f"Graphe {self._counter}"
        doc = GraphDocument(
            doc_id=f"doc_{self._counter}",
            title=doc_title,
            net=PetriNet(name=doc_title),
            preferred_mode=preferred_mode,
        )
        self.documents.append(doc)
        self.active_id = doc.doc_id
        return doc

    def add_document(
        self,
        net: PetriNet,
        file_path: Optional[Path] = None,
        preferred_mode: str = "graphical",
    ) -> GraphDocument:
        if file_path is not None:
            for existing in self.documents:
                if existing.file_path == file_path:
                    existing.net = net
                    existing.history.reset(net)
                    self.active_id = existing.doc_id
                    return existing
        self._counter += 1
        title = file_path.stem if file_path is not None else (net.name or f"Graphe {self._counter}")
        doc = GraphDocument(
            doc_id=f"doc_{self._counter}",
            title=title,
            net=net,
            file_path=file_path,
            preferred_mode=preferred_mode,
        )
        self.documents.append(doc)
        self.active_id = doc.doc_id
        return doc

    def set_active(self, doc_id: str) -> GraphDocument:
        for doc in self.documents:
            if doc.doc_id == doc_id:
                self.active_id = doc_id
                return doc
        raise KeyError(f"Unknown document id: {doc_id}")

    def close_document(self, doc_id: str) -> GraphDocument:
        if len(self.documents) <= 1:
            return self.active
        idx = next((i for i, d in enumerate(self.documents) if d.doc_id == doc_id), None)
        if idx is None:
            return self.active
        was_active = self.documents[idx].doc_id == self.active_id
        self.documents.pop(idx)
        if was_active:
            new_idx = min(idx, len(self.documents) - 1)
            self.active_id = self.documents[new_idx].doc_id
        return self.active
