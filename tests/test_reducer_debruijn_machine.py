"""Unit tests for the de Bruijn machine reducer."""
from __future__ import annotations

from canonical.debruijn import to_debruijn_str
from reducers.debruijn_machine.reduce import normalize as db_normalize
from tools.parse import parse
from tools.stepbound import StepBound


def reduce(source: str) -> str:
    return to_debruijn_str(db_normalize(parse(source), StepBound()))


def test_identity() -> None:
    assert reduce(r"(\x. x) y") == "y"


def test_k() -> None:
    assert reduce(r"(\x. \y. x) a b") == "a"


def test_s() -> None:
    assert reduce(r"(\x. \y. \z. x z (y z)) a b c") == "((a c) (b c))"


def test_church_zero() -> None:
    assert reduce(r"(\f. \x. x)") == "(λ (λ 0))"
