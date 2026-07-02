"""Regression tests for open lambda terms with free variables."""
from __future__ import annotations

from collections.abc import Callable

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
from tools.parse import parse
from tools.stepbound import StepBound, StepBoundExceeded

REDUCERS: dict[str, Callable[[object, StepBound], object]] = {
    "normal_order": no_normalize,
    "applicative_order": ao_normalize,
    "debruijn_machine": db_normalize,
    "ski": ski_normalize,
    "krivine": krivine_normalize,
    "secd": secd_normalize,
    "explicit_substitution": es_normalize,
    "cbpv": cbpv_normalize,
    "interaction_nets": in_normalize,
}

RAW_REDUCERS: dict[str, Callable[[object, StepBound], str]] = {
    "go_normal_order": go_normalize,
    "js_normal_order": js_normalize,
}


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("x", "x"),
        ("(\\y. x) z", "x"),
        ("(\\x. x) y", "y"),
        ("(\\x. x y) z", "(z y)"),
    ],
)
def test_open_terms_reduce_to_expected_debruijn(source: str, expected: str) -> None:
    term = parse(source)
    results: dict[str, str] = {}

    for name, reducer in REDUCERS.items():
        bound = StepBound(max_steps=10_000)
        try:
            results[name] = to_debruijn_str(reducer(term, bound))
        except StepBoundExceeded as exc:
            pytest.fail(f"{name} exceeded step bound on {source!r}: {exc}")

    for name, reducer in RAW_REDUCERS.items():
        bound = StepBound(max_steps=10_000)
        try:
            results[name] = reducer(term, bound)
        except StepBoundExceeded as exc:
            pytest.fail(f"{name} exceeded step bound on {source!r}: {exc}")

    for name, output in results.items():
        assert output == expected, (
            f"{name} produced {output!r} for {source!r}; expected {expected!r}"
        )

    assert len(set(results.values())) == 1
