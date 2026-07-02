"""Unit tests for the SKI-compilation reducer."""
from __future__ import annotations

from canonical.debruijn import to_debruijn_str
from reducers.ski.reduce import normalize as ski_normalize
from tools.parse import parse
from tools.stepbound import StepBound


def reduce(source: str) -> str:
    return to_debruijn_str(ski_normalize(parse(source), StepBound()))


def test_identity() -> None:
    assert reduce(r"(\x. x) y") == "y"


def test_k() -> None:
    assert reduce(r"(\x. \y. x) a b") == "a"


def test_s() -> None:
    assert reduce(r"(\x. \y. \z. x z (y z)) a b c") == "((a c) (b c))"


def test_church_zero() -> None:
    assert reduce(r"(\f. \x. x)") == "(λ (λ 0))"


def test_b_combinator() -> None:
    # B = λf.λg.λx. f (g x)
    assert reduce(r"(\f. \g. \x. f (g x)) a b c") == "(a (b c))"


def test_c_combinator() -> None:
    # C = λf.λx.λy. f y x
    assert reduce(r"(\f. \x. \y. f y x) a b c") == "((a c) b)"
