"""Tests for the de Bruijn canonicalizer."""
from __future__ import annotations

from canonical.debruijn import to_debruijn_str
from tools.parse import parse


def test_canonical_identity() -> None:
    assert to_debruijn_str(parse(r"(\x. x)")) == "(λ 0)"


def test_canonical_k() -> None:
    assert to_debruijn_str(parse(r"(\x. \y. x)")) == "(λ (λ 1))"


def test_canonical_alpha_equivalence() -> None:
    t1 = parse(r"(\x. \y. x)")
    t2 = parse(r"(\a. \b. a)")
    assert to_debruijn_str(t1) == to_debruijn_str(t2)


def test_canonical_s() -> None:
    assert to_debruijn_str(parse(r"(\x. \y. \z. x z (y z))")) == "(λ (λ (λ ((2 0) (1 0)))))"


def test_canonical_free_variable() -> None:
    assert to_debruijn_str(parse(r"(\x. y x)")) == "(λ (y 0))"
