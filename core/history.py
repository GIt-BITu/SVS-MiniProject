"""Single-responsibility Undo/Redo snapshot history for PetriNet editing."""

from __future__ import annotations

from typing import List

from .model import PetriNet


class UndoRedoStack:
    """Manages bounded undo and redo snapshots for a single GraphDocument."""

    def __init__(self, initial_net: PetriNet, max_depth: int = 80) -> None:
        self._undo_stack: List[PetriNet] = []
        self._redo_stack: List[PetriNet] = []
        self._current: PetriNet = initial_net.clone()
        self._max_depth = max_depth

    @property
    def can_undo(self) -> bool:
        return len(self._undo_stack) > 0

    @property
    def can_redo(self) -> bool:
        return len(self._redo_stack) > 0

    def reset(self, net: PetriNet) -> None:
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._current = net.clone()

    def record(self, new_net: PetriNet) -> None:
        """Push the previous state onto undo stack and update current snapshot."""
        self._undo_stack.append(self._current.clone())
        if len(self._undo_stack) > self._max_depth:
            self._undo_stack.pop(0)
        self._redo_stack.clear()
        self._current = new_net.clone()

    def undo(self) -> PetriNet:
        if not self._undo_stack:
            return self._current.clone()
        self._redo_stack.append(self._current.clone())
        self._current = self._undo_stack.pop()
        return self._current.clone()

    def redo(self) -> PetriNet:
        if not self._redo_stack:
            return self._current.clone()
        self._undo_stack.append(self._current.clone())
        self._current = self._redo_stack.pop()
        return self._current.clone()
