"""Regression tests for the JavaScript normal-order reducer."""
from __future__ import annotations

import pytest

import reducers.js_normal_order as js_wrapper
from canonical.debruijn import to_debruijn_str
from reducers.applicative_order.reduce import normalize as ao_normalize
from reducers.debruijn_machine.reduce import normalize as db_normalize
from reducers.js_normal_order import normalize as js_normalize
from reducers.krivine.reduce import normalize as krivine_normalize
from reducers.normal_order.reduce import normalize as no_normalize
from reducers.ski.reduce import normalize as ski_normalize
from tools.parse import parse
from tools.stepbound import StepBound


def test_js_substitution_alpha_converts_capture_sensitive_term() -> None:
    """JS substitution must not capture a free variable from the replacement."""
    term = parse(r"\y. ((\x. \y. x) (y (\y. y)))")

    term_reducers = {
        "normal_order": no_normalize,
        "applicative_order": ao_normalize,
        "debruijn_machine": db_normalize,
        "ski": ski_normalize,
        "krivine": krivine_normalize,
    }
    expected = {
        name: to_debruijn_str(reducer(term, StepBound(max_steps=1000)))
        for name, reducer in term_reducers.items()
    }

    assert len(set(expected.values())) == 1, expected
    assert js_normalize(term, StepBound(max_steps=1000)) == next(
        iter(expected.values())
    )


def test_js_missing_node_reports_clear_runtime_error(monkeypatch) -> None:
    def missing_node(*args, **kwargs):
        raise FileNotFoundError("node")

    monkeypatch.setattr(js_wrapper.subprocess, "run", missing_node)

    with pytest.raises(
        RuntimeError, match=r"Node\.js executable \('node'\) not found"
    ):
        js_normalize(parse(r"\x. x"), StepBound(max_steps=100))
