"""Negative harness fixtures — error paths the corpus gate does not cover.

These tests verify that:
1. The parser rejects malformed input.
2. The step-bound parser rejects invalid headers.
3. Genuinely divergent terms hit StepBoundExceeded on every reducer.
"""
from __future__ import annotations

import pytest

from canonical.debruijn import to_debruijn_str
from reducers.applicative_order.reduce import normalize as ao_normalize
from reducers.debruijn_machine.reduce import normalize as db_normalize
from reducers.explicit_substitution.reduce import normalize as es_normalize
from reducers.go_normal_order import normalize as go_normalize
from reducers.js_normal_order import normalize as js_normalize
from reducers.krivine.reduce import normalize as krivine_normalize
from reducers.normal_order.reduce import normalize as no_normalize
from reducers.secd.reduce import normalize as secd_normalize
from reducers.cbpv.reduce import normalize as cbpv_normalize
from reducers.ski.reduce import normalize as ski_normalize
from reducers.interaction_nets.reduce import normalize as in_normalize
from tools.parse import parse, ParseError
from tools.stepbound import (
    StepBound,
    StepBoundExceeded,
    max_steps_from_source,
)


# ---------------------------------------------------------------------------
# 1. Parse rejection — malformed input must raise ParseError
# ---------------------------------------------------------------------------

PARSE_REJECT_CASES = [
    ("empty input", ""),
    ("whitespace only", "   \n  "),
    ("comment only", ";; just a comment\n"),
    ("unclosed paren", r"(\x. x"),
    ("unopened paren", r"\x. x)"),
    ("missing dot", r"\x x"),
    ("missing param", r"\. x"),
    ("trailing junk", r"\x. x )"),
    ("stray dot", r"\x. . x"),
    ("bad char", r"\x @"),
    ("bad ident start (digit)", r"\1. x"),
    ("unclosed nested paren", r"((\x. x)"),
    ("lambda without body", r"\x."),
]


@pytest.mark.parametrize("description,source", PARSE_REJECT_CASES)
def test_parse_rejects_malformed_input(description: str, source: str) -> None:
    with pytest.raises(ParseError):
        parse(source)


# ---------------------------------------------------------------------------
# 2. Step-bound header rejection
# ---------------------------------------------------------------------------

STEP_BOUND_REJECT_CASES = [
    ("zero", ";; step-bound: 0\n(\\x. x)", "0 is not a positive integer"),
    ("negative", ";; step-bound: -1\n(\\x. x)", "negative is invalid"),
    ("non-numeric", ";; step-bound: abc\n(\\x. x)", "non-numeric value"),
    ("empty value", ";; step-bound:\n(\\x. x)", "missing value"),
    ("trailing space only", ";; step-bound:  \n(\\x. x)", "whitespace-only value"),
]


@pytest.mark.parametrize("description,source,reason", STEP_BOUND_REJECT_CASES)
def test_step_bound_header_rejects_invalid(
    description: str, source: str, reason: str
) -> None:
    with pytest.raises(ValueError, match="invalid step-bound header"):
        max_steps_from_source(source)


VALID_STEP_BOUND_CASES = [
    ("minimal", ";; step-bound: 1\n(\\x. x)", 1),
    ("typical", ";; step-bound: 50000\n(\\x. x)", 50000),
    ("no header", "(\\x. x)", 10000),
    ("plain comment", ";; just a comment\n(\\x. x)", 10000),
    ("blank lines before term", "\n\n(\\x. x)", 10000),
]


@pytest.mark.parametrize("description,source,expected", VALID_STEP_BOUND_CASES)
def test_step_bound_header_accepts_valid(
    description: str, source: str, expected: int
) -> None:
    assert max_steps_from_source(source) == expected


# ---------------------------------------------------------------------------
# 3. Divergence detection — Ω must hit StepBoundExceeded on every reducer
# ---------------------------------------------------------------------------

# Ω = (λx. x x)(λx. x x) — the classic diverging term.
OMEGA_SOURCE = r"(\x. x x) (\x. x x)"

ALL_REDUCERS = {
    "normal_order": no_normalize,
    "applicative_order": ao_normalize,
    "debruijn_machine": db_normalize,
    "ski": ski_normalize,
    "krivine": krivine_normalize,
    "secd": secd_normalize,
    "explicit_substitution": es_normalize,
    "cbpv": cbpv_normalize,
    "interaction_nets": in_normalize,
    "js_normal_order": js_normalize,
    "go_normal_order": go_normalize,
}


@pytest.mark.parametrize("reducer_name", list(ALL_REDUCERS))
def test_omega_diverges(reducer_name: str) -> None:
    reducer = ALL_REDUCERS[reducer_name]
    omega = parse(OMEGA_SOURCE)
    bound = StepBound(max_steps=20)
    with pytest.raises(StepBoundExceeded):
        reducer(omega, bound)


# Smoke test: a terminating term must NOT hit the bound.
def test_identity_does_not_diverge() -> None:
    identity = parse(r"\x. x")
    for name, reducer in ALL_REDUCERS.items():
        bound = StepBound(max_steps=100)
        nf = reducer(identity, bound)
        # Raw reducers return a de Bruijn string directly.
        if name in ("js_normal_order", "go_normal_order"):
            assert nf == "(λ 0)", f"{name} failed identity"
        else:
            assert to_debruijn_str(nf) == "(λ 0)", f"{name} failed identity"
