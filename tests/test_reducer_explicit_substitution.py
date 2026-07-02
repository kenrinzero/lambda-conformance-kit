"""Unit tests for the explicit substitution reducer."""
from __future__ import annotations

from canonical.debruijn import to_debruijn_str
from reducers.explicit_substitution.reduce import normalize
from tools.parse import parse
from tools.stepbound import StepBound


def _nf(source: str, max_steps: int = 10_000) -> str:
    term = parse(source)
    return to_debruijn_str(normalize(term, StepBound(max_steps=max_steps)))


def test_identity() -> None:
    assert _nf(r"\x. x") == "(λ 0)"


def test_k_combinator() -> None:
    assert _nf(r"\x. \y. x") == "(λ (λ 1))"


def test_s_combinator() -> None:
    assert _nf(r"\x. \y. \z. (x z) (y z)") == "(λ (λ (λ ((2 0) (1 0)))))"


def test_church_zero() -> None:
    assert _nf(r"\f. \x. x") == "(λ (λ 0))"


def test_beta_reduction() -> None:
    assert _nf(r"(\x. x) y") == "y"


def test_nested_beta() -> None:
    assert _nf(r"(\x. \y. x) z") == "(λ z)"
