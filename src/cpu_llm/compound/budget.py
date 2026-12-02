"""Shared execution budgets, deadlines and cancellation (Design 06, Design 01 section 8).

One ``ExecutionBudget`` is shared by every engine in a run. Charging is atomic, so
parallel branches cannot overspend. Exhaustion raises ``BudgetExceeded`` *before*
the work starts; nothing is retried implicitly.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field, replace
from typing import Callable, Mapping


class BudgetExceeded(RuntimeError):
    def __init__(self, resource: str, limit: float, requested: float, used: float) -> None:
        super().__init__(f"budget exhausted: {resource} (limit {limit}, used {used}, requested {requested})")
        self.resource = resource


class Cancelled(RuntimeError):
    """The run was cancelled or its deadline passed."""


# Operator ceilings: a caller may ask for less, never for more.
OPERATOR_CEILINGS: Mapping[str, float] = {
    "max_rounds": 6, "max_node_calls": 64, "max_seconds": 600, "max_parallel": 8,
    "max_external_calls": 40, "max_tokens_out": 200_000, "max_tokens_in": 100_000,
    "max_cost_micro_usd": 20_000_000, "max_claims": 256, "max_candidates": 200,
}

# Design 01 section 8 proposed defaults (adaptive) and an explicit research preset.
DEFAULT_LIMITS: Mapping[str, Mapping[str, float]] = {
    "adaptive": {"max_rounds": 3, "max_node_calls": 12, "max_seconds": 30, "max_parallel": 2,
                 "max_external_calls": 2, "max_tokens_out": 8000, "max_tokens_in": 2000,
                 "max_cost_micro_usd": 0, "max_claims": 32, "max_candidates": 50},
    "research": {"max_rounds": 3, "max_node_calls": 24, "max_seconds": 120, "max_parallel": 2,
                 "max_external_calls": 6, "max_tokens_out": 48_000, "max_tokens_in": 12_000,
                 "max_cost_micro_usd": 0, "max_claims": 64, "max_candidates": 60},
}

_RESOURCE_FOR = {
    "node_calls": "max_node_calls", "rounds": "max_rounds", "external_calls": "max_external_calls",
    "tokens_out": "max_tokens_out", "tokens_in": "max_tokens_in", "cost_micro_usd": "max_cost_micro_usd",
    "claims": "max_claims", "candidates": "max_candidates",
}


def resolve_limits(mode: str, requested: Mapping[str, float] | None = None,
                   ceilings: Mapping[str, float] | None = None) -> dict[str, float]:
    """Intersect defaults, caller request and operator ceilings. Unknown keys are rejected."""
    if mode not in DEFAULT_LIMITS:
        raise ValueError(f"unknown orchestration mode {mode!r}")
    limits = dict(DEFAULT_LIMITS[mode])
    ceilings = {**OPERATOR_CEILINGS, **(ceilings or {})}
    for key, value in (requested or {}).items():
        if key not in OPERATOR_CEILINGS:
            raise ValueError(f"unknown budget limit {key!r}")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0 or value != value:
            raise ValueError(f"{key} must be a non-negative number")
        limits[key] = value
    for key in limits:
        limits[key] = min(limits[key], ceilings.get(key, limits[key]))
    if limits["max_parallel"] < 1:
        limits["max_parallel"] = 1
    return limits


@dataclass
class CancellationToken:
    """Cooperative cancellation shared by every branch of one run."""

    deadline: float | None = None           # time.monotonic() value
    clock: Callable[[], float] = time.monotonic
    _event: threading.Event = field(default_factory=threading.Event, repr=False)
    reason: str | None = None
    parent: "CancellationToken | None" = field(default=None, repr=False)

    def cancel(self, reason: str = "cancelled") -> None:
        if not self._event.is_set():
            self.reason = reason
            self._event.set()

    @property
    def cancelled(self) -> bool:
        if not self._event.is_set():
            if self.parent is not None and self.parent.cancelled:
                self.cancel(self.parent.reason or "cancelled")
            elif self.deadline is not None and self.clock() >= self.deadline:
                self.cancel("deadline")
        return self._event.is_set()

    def remaining(self) -> float | None:
        return None if self.deadline is None else max(0.0, self.deadline - self.clock())

    def check(self) -> None:
        if self.cancelled:
            raise Cancelled(self.reason or "cancelled")

    def child(self, seconds: float | None) -> "CancellationToken":
        """A narrower deadline for one branch. Parent cancellation propagates down, never up."""
        deadline = self.deadline
        if seconds is not None:
            mine = self.clock() + seconds
            deadline = mine if deadline is None else min(deadline, mine)
        return CancellationToken(deadline=deadline, clock=self.clock, parent=self)


class ExecutionBudget:
    """Atomic counters against resolved limits."""

    def __init__(self, limits: Mapping[str, float], *, clock: Callable[[], float] = time.monotonic) -> None:
        self.limits = dict(limits)
        self.used: dict[str, float] = {name: 0 for name in _RESOURCE_FOR}
        self._lock = threading.Lock()
        self.clock = clock
        self.started = clock()
        self.token = CancellationToken(deadline=self.started + float(self.limits.get("max_seconds", 30)),
                                       clock=clock)

    def charge(self, resource: str, amount: float = 1) -> None:
        key = _RESOURCE_FOR[resource]
        with self._lock:
            limit = self.limits.get(key)
            if limit is not None and self.used[resource] + amount > limit:
                raise BudgetExceeded(resource, limit, amount, self.used[resource])
            self.used[resource] += amount

    def can_afford(self, resource: str, amount: float = 1) -> bool:
        key = _RESOURCE_FOR[resource]
        with self._lock:
            limit = self.limits.get(key)
            return limit is None or self.used[resource] + amount <= limit

    def refund(self, resource: str, amount: float) -> None:
        with self._lock:
            self.used[resource] = max(0, self.used[resource] - amount)

    def elapsed(self) -> float:
        return self.clock() - self.started

    def snapshot(self) -> dict[str, object]:
        with self._lock:
            return dict(limits=dict(self.limits), used=dict(self.used),
                        elapsed_seconds=round(self.elapsed(), 4))


@dataclass(frozen=True)
class ProviderBudget:
    """Per-provider ceilings checked before dispatch (Design 02 section 5)."""

    max_calls: int = 2
    max_tokens_out: int = 8000
    max_tokens_in: int = 2000
    max_cost_micro_usd: int = 0       # 0 means no monetary spend is authorized unless pricing is unknown-free
    timeout_seconds: float = 30.0

    def narrowed(self, **values: float) -> "ProviderBudget":
        return replace(self, **{k: min(getattr(self, k), v) for k, v in values.items()})


def estimate_tokens(text: str) -> int:
    """A conservative provider-neutral estimate (about four characters per token)."""
    return max(1, (len(text) + 3) // 4)
