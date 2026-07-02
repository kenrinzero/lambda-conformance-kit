"""Unit tests for the Call-by-Push-Value (CBPV) reducer."""
from __future__ import annotations

from canonical.debruijn import to_debruijn_str
from reducers.cbpv.reduce import normalize
from tools.parse import parse
from tools.stepbound import StepBound


def _nf(source: str, max_steps: int = 10_000) -> str:
    term = parse(source)
    return to_debruijn_str(normalize(term, StepBound(max_steps=max_steps)))


def _nf_and_steps(source: str, max_steps: int = 10_000) -> tuple[str, int]:
    term = parse(source)
    bound = StepBound(max_steps=max_steps)
    nf = normalize(term, bound)
    return to_debruijn_str(nf), bound.steps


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


def test_church_numeral_two() -> None:
    assert _nf(r"\f. \x. f (f x)") == "(λ (λ (1 (1 0))))"


def test_free_variable_application() -> None:
    assert _nf(r"x y") == "(x y)"


def test_thunk_preserves_nf() -> None:
    """CBPV's thunking must not change the normal form of the identity."""
    assert _nf(r"(\x. x) (\y. y)") == "(λ 0)"


def test_force_and_beta_count_as_separate_steps() -> None:
    """Applying a source lambda first forces its thunk, then beta-reduces it."""
    nf, steps = _nf_and_steps(r"(\x. x) (\y. y)")
    assert nf == "(λ 0)"
    assert steps == 2
