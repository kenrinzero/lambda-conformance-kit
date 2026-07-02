"""Shared step-bound enforcement.

Divergence is a deterministic failure. The primary bound is a step counter;
reducers tick it once per beta-reduction. A wall-clock timeout may be added
later as a safety net, but the authoritative limit is the step count.
"""
from __future__ import annotations

import re


DEFAULT_STEP_BOUND = 10_000
_STEP_BOUND_RE = re.compile(r"^\s*;;\s*step-bound:\s*([1-9][0-9]*)\s*$")
_STEP_BOUND_PREFIX_RE = re.compile(r"^\s*;;\s*step-bound\s*:")


class StepBoundExceeded(Exception):
    """Raised when a reducer exceeds its step budget."""


class StepBound:
    def __init__(self, max_steps: int = DEFAULT_STEP_BOUND):
        self.max_steps = max_steps
        self.steps = 0

    def tick(self, n: int = 1) -> None:
        """Increment the step counter and fail fast if over budget."""
        self.steps += n
        if self.steps > self.max_steps:
            raise StepBoundExceeded(
                f"step bound exceeded: {self.steps} > {self.max_steps}"
            )

    def __repr__(self) -> str:
        return f"StepBound({self.steps}/{self.max_steps})"


def max_steps_from_source(source: str, default: int = DEFAULT_STEP_BOUND) -> int:
    """Return a per-term step bound from leading comments, or default.

    Supported header:
        ;; step-bound: 50000

    Only leading blank lines and comments are scanned. Once the term body starts,
    later comments are ignored.
    """
    for line in source.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if not stripped.startswith(";;"):
            break
        match = _STEP_BOUND_RE.match(line)
        if match:
            return int(match.group(1))
        if _STEP_BOUND_PREFIX_RE.match(line):
            raise ValueError(f"invalid step-bound header: {line.strip()}")
    return default
