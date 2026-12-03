"""PNet simulation engine following the COPADS PNet whitepaper.

Reference:
    Chay, Z. E., Goh, B. F., & Ling, M. H. T.
    "PNet: A Python Library for Petri Net Modeling and Simulation."
    Colossus Technologies LLP / COPADS (https://github.com/mauriceling/copads).
"""

from __future__ import annotations

import math
import operator
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Generator, Iterable, List, Optional, Tuple

OUROBOROS_NAME = "ouroboros"
OUROBOROS_TOKEN = "U"

_OPERATORS: Dict[str, Callable[[float, float], bool]] = {
    "==": operator.eq,
    "!=": operator.ne,
    ">=": operator.ge,
    "<=": operator.le,
    ">": operator.gt,
    "<": operator.lt,
}

_COND_PATTERN = re.compile(
    r"^\s*([A-Za-z_][A-Za-z0-9_]*\.[A-Za-z_][A-Za-z0-9_]*)\s*(==|!=|>=|<=|>|<)\s*([-+]?\d*\.?\d+)\s*$"
)
_FLOW_PATTERN = re.compile(
    r"^\s*([A-Za-z_][A-Za-z0-9_]*)\.([A-Za-z_][A-Za-z0-9_]*)\s*->\s*([A-Za-z_][A-Za-z0-9_]*)\.([A-Za-z_][A-Za-z0-9_]*)\s*$"
)


class Place:
    """Represents a place/state in PNet holding typed token counts."""

    def __init__(self, name: str, attributes: Optional[Dict[str, float]] = None) -> None:
        self.name = name
        self.attributes: Dict[str, float] = dict(attributes or {})

    def get_token(self, token_name: str) -> float:
        """Return token count (infinite for ouroboros.U)."""
        if self.name == OUROBOROS_NAME and token_name == OUROBOROS_TOKEN:
            return math.inf
        return float(self.attributes.get(token_name, 0.0))

    def add_token(self, token_name: str, amount: float) -> None:
        """Add tokens to this place (no-op on ouroboros)."""
        if self.name == OUROBOROS_NAME:
            return
        current = float(self.attributes.get(token_name, 0.0))
        self.attributes[token_name] = current + float(amount)

    def remove_token(self, token_name: str, amount: float) -> float:
        """Remove up to `amount` tokens and return the actual amount removed."""
        if self.name == OUROBOROS_NAME and token_name == OUROBOROS_TOKEN:
            return max(0.0, float(amount))
        current = float(self.attributes.get(token_name, 0.0))
        taken = max(0.0, min(current, float(amount)))
        remaining = current - taken
        # Guard against tiny floating-point dust near zero
        if abs(remaining) < 1e-12:
            remaining = 0.0
        self.attributes[token_name] = remaining
        return taken


@dataclass(frozen=True)
class TokenFlow:
    """Directed token transfer specification between two place.token endpoints."""

    src_place: str
    src_token: str
    dst_place: str
    dst_token: str


def _parse_flow(expr: str) -> TokenFlow:
    match = _FLOW_PATTERN.match(expr)
    if not match:
        raise ValueError(f"Invalid PNet flow specification: {expr!r}")
    return TokenFlow(
        src_place=match.group(1),
        src_token=match.group(2),
        dst_place=match.group(3),
        dst_token=match.group(4),
    )


def _evaluate_condition(cond_expr: str, places: Dict[str, Place]) -> bool:
    """Safely evaluate a condition like 'mixer.flour == 0' or 'bowl.water > 0'."""
    cond_expr = cond_expr.strip()
    if not cond_expr:
        return True
    match = _COND_PATTERN.match(cond_expr)
    if not match:
        raise ValueError(f"Invalid PNet condition expression: {cond_expr!r}")
    place_token, op_str, rhs_str = match.group(1), match.group(2), match.group(3)
    place_name, token_name = place_token.split(".", 1)
    if place_name not in places:
        raise KeyError(f"Unknown place in condition: {place_name!r}")
    lhs = places[place_name].get_token(token_name)
    rhs = float(rhs_str)
    return _OPERATORS[op_str](lhs, rhs)


def _evaluate_all_conditions(conditions: Iterable[str], places: Dict[str, Place]) -> bool:
    return all(_evaluate_condition(c, places) for c in conditions if c.strip())


def _transfer(places: Dict[str, Place], flow: TokenFlow, requested: float) -> float:
    """Transfer up to `requested` tokens from source to destination."""
    if requested <= 0.0:
        return 0.0
    src = places[flow.src_place]
    dst = places[flow.dst_place]
    moved = src.remove_token(flow.src_token, requested)
    if moved > 0.0:
        dst.add_token(flow.dst_token, moved)
    return moved


@dataclass
class StepSubRule:
    """Executes a fixed token transfer at every time-step."""

    flow: TokenFlow
    amount: float

    def step(self, places: Dict[str, Place], step_index: int) -> None:
        _transfer(places, self.flow, self.amount)


@dataclass
class RatioSubRule:
    """Executes a proportional transfer checked against a guard condition."""

    flow: TokenFlow
    ratio: float
    condition: str
    fallback: float

    def step(self, places: Dict[str, Place], step_index: int) -> None:
        available = places[self.flow.src_place].get_token(self.flow.src_token)
        if available <= 0.0:
            return
        if _evaluate_condition(self.condition, places):
            amount = self.fallback
        else:
            amount = self.ratio * available
        _transfer(places, self.flow, amount)


@dataclass
class DelaySubRule:
    """Executes a fixed transfer every `interval` time-steps."""

    flow: TokenFlow
    amount: float
    interval: int

    def step(self, places: Dict[str, Place], step_index: int) -> None:
        if self.interval <= 0:
            return
        if step_index > 0 and step_index % self.interval == 0:
            _transfer(places, self.flow, self.amount)


@dataclass
class IncubateSubRule:
    """Waits `timer` steps while conditions hold before transferring all source tokens."""

    timer: int
    flow: TokenFlow
    conditions: List[str]
    elapsed: int = 0

    def step(self, places: Dict[str, Place], step_index: int) -> None:
        if _evaluate_all_conditions(self.conditions, places):
            self.elapsed += 1
            if self.elapsed >= self.timer:
                available = places[self.flow.src_place].get_token(self.flow.src_token)
                _transfer(places, self.flow, available)
                self.elapsed = 0
        else:
            self.elapsed = 0


@dataclass
class FunctionSubRule:
    """Executes a user-defined Python function(places) -> amount when conditions hold."""

    flow: TokenFlow
    func: Callable[[Dict[str, Place]], float]
    conditions: List[str]

    def step(self, places: Dict[str, Place], step_index: int) -> None:
        if not _evaluate_all_conditions(self.conditions, places):
            return
        amount = float(self.func(places))
        _transfer(places, self.flow, amount)


@dataclass
class TransitionRule:
    """Named collection of sub-rules as supported by PNet's add_rules API."""

    name: str
    rule_type: str
    sub_rules: List[Any] = field(default_factory=list)

    def execute(self, places: Dict[str, Place], step_index: int) -> None:
        for sub in self.sub_rules:
            sub.step(places, step_index)


class PNet:
    """Pure Python Petri Net modeling and time-step simulation class (PNet)."""

    def __init__(self) -> None:
        self.places: Dict[str, Place] = {
            OUROBOROS_NAME: Place(OUROBOROS_NAME, {OUROBOROS_TOKEN: math.inf})
        }
        self._place_order: List[str] = []
        self.rules: List[TransitionRule] = []
        self._history: List[Tuple[int, Dict[str, Dict[str, float]]]] = []

    def add_places(self, name: str, attributes: Dict[str, float]) -> None:
        """Add or update a place with its initial token dictionary."""
        if name == OUROBOROS_NAME:
            return
        if name not in self.places:
            self._place_order.append(name)
        self.places[name] = Place(name, dict(attributes))

    def add_rules(self, rule_name: str, rule_type: str, rules: List[Any]) -> None:
        """Add a named transition rule of type step, ratio, delay, incubate, or function."""
        rule_type = rule_type.strip().lower()
        sub_rules: List[Any] = []

        if rule_type == "step":
            for spec in rules:
                parts = [p.strip() for p in str(spec).split(";")]
                if len(parts) != 2:
                    raise ValueError(f"Step rule must have 'flow; amount': {spec!r}")
                sub_rules.append(StepSubRule(_parse_flow(parts[0]), float(parts[1])))

        elif rule_type == "ratio":
            for spec in rules:
                parts = [p.strip() for p in str(spec).split(";")]
                if len(parts) != 4:
                    raise ValueError(
                        f"Ratio rule must have 'flow; ratio; condition; fallback': {spec!r}"
                    )
                sub_rules.append(
                    RatioSubRule(
                        flow=_parse_flow(parts[0]),
                        ratio=float(parts[1]),
                        condition=parts[2],
                        fallback=float(parts[3]),
                    )
                )

        elif rule_type == "delay":
            for spec in rules:
                parts = [p.strip() for p in str(spec).split(";")]
                if len(parts) != 3:
                    raise ValueError(f"Delay rule must have 'flow; amount; interval': {spec!r}")
                sub_rules.append(
                    DelaySubRule(
                        flow=_parse_flow(parts[0]),
                        amount=float(parts[1]),
                        interval=int(float(parts[2])),
                    )
                )

        elif rule_type == "incubate":
            for spec in rules:
                parts = [p.strip() for p in str(spec).split(";")]
                if len(parts) < 3:
                    raise ValueError(
                        f"Incubate rule must have 'timer; flow; cond...': {spec!r}"
                    )
                sub_rules.append(
                    IncubateSubRule(
                        timer=int(float(parts[0])),
                        flow=_parse_flow(parts[1]),
                        conditions=parts[2:],
                    )
                )

        elif rule_type == "function":
            if len(rules) < 2:
                raise ValueError(
                    "Function rule must be ['flow', callable, 'cond1; cond2...']"
                )
            flow = _parse_flow(str(rules[0]))
            func = rules[1]
            if not callable(func):
                raise TypeError("Second item of a function rule must be callable.")
            raw_conds = str(rules[2]) if len(rules) >= 3 else ""
            conditions = [c.strip() for c in raw_conds.split(";") if c.strip()]
            sub_rules.append(FunctionSubRule(flow=flow, func=func, conditions=conditions))

        else:
            raise ValueError(
                f"Unsupported PNet rule type {rule_type!r}. "
                "Expected one of: step, ratio, delay, incubate, function."
            )

        self.rules.append(TransitionRule(name=rule_name, rule_type=rule_type, sub_rules=sub_rules))

    def _snapshot(self) -> Dict[str, Dict[str, float]]:
        return {
            name: dict(self.places[name].attributes)
            for name in self._place_order
        }

    def _step_once(self, step_index: int) -> None:
        for rule in self.rules:
            rule.execute(self.places, step_index)

    def simulate(
        self,
        length_of_simulation: int,
        timestep: int = 1,
        report_frequency: int = 1,
    ) -> None:
        """Run simulation in memory and store token reports every `report_frequency` steps."""
        self._history = []
        freq = max(1, int(report_frequency))
        step_size = max(1, int(timestep))
        for step_idx in range(1, int(length_of_simulation) + 1, step_size):
            self._step_once(step_idx)
            if step_idx == 1 or step_idx % freq == 0:
                self._history.append((step_idx, self._snapshot()))

    def simulate_yield(
        self,
        length_of_simulation: int,
        timestep: int = 1,
    ) -> Generator[Tuple[int, Dict[str, Dict[str, float]]], None, None]:
        """Generator yielding (timestep, state_snapshot) without storing all history."""
        step_size = max(1, int(timestep))
        for step_idx in range(1, int(length_of_simulation) + 1, step_size):
            self._step_once(step_idx)
            yield step_idx, self._snapshot()

    def _format_snapshot(
        self, step_idx: int, snapshot: Dict[str, Dict[str, float]]
    ) -> List[Any]:
        headers: List[str] = []
        values: List[float] = []
        for place_name in self._place_order:
            attrs = snapshot.get(place_name, {})
            for tok_name, val in attrs.items():
                headers.append(f"{place_name}.{tok_name}")
                values.append(val)
        return [str(step_idx), headers, values]

    def report_tokens(
        self, state: Optional[Dict[str, Dict[str, float]]] = None
    ) -> Any:
        """Format recorded simulation results or a single snapshot for CSV output."""
        if state is not None:
            return self._format_snapshot(0, state)
        return [self._format_snapshot(step_idx, snap) for step_idx, snap in self._history]
