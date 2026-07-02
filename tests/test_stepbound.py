"""Tests for step-bound enforcement."""
from __future__ import annotations

import pytest

from reducers.normal_order.reduce import normalize as no_normalize
from tools.parse import parse
from tools.stepbound import StepBound, StepBoundExceeded, max_steps_from_source


def test_stepbound_ticks() -> None:
    bound = StepBound(max_steps=5)
    for _ in range(5):
        bound.tick()
    with pytest.raises(StepBoundExceeded):
        bound.tick()


def test_stepbound_catches_divergence() -> None:
    """Ω = (λx. x x)(λx. x x) diverges under normal order."""
    omega = parse(r"(\x. x x) (\x. x x)")
    bound = StepBound(max_steps=100)
    with pytest.raises(StepBoundExceeded):
        no_normalize(omega, bound)


def test_step_bound_header_overrides_default() -> None:
    source = ";; generated term\n;; step-bound: 50000\n(\\x. x)\n"
    assert max_steps_from_source(source) == 50_000


def test_step_bound_header_stops_at_term_body() -> None:
    source = "(\\x. x)\n;; step-bound: 50000\n"
    assert max_steps_from_source(source, default=123) == 123


def test_invalid_step_bound_header_fails() -> None:
    with pytest.raises(ValueError):
        max_steps_from_source(";; step-bound: nope\n(\\x. x)\n")
