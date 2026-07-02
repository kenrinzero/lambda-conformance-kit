"""Differential corpus test: every reducer must agree on every term."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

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
from tools.stepbound import StepBound, StepBoundExceeded, max_steps_from_source

CORPUS = Path(__file__).parent.parent / "corpus"
REDUCERS = {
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

# Reducers that return a de Bruijn string directly (not a Term AST).
RAW_REDUCERS: dict[str, Callable[[Term, StepBound], str]] = {
    "go_normal_order": go_normalize,
    "js_normal_order": js_normalize,
}


def _is_staging_path(path: Path) -> bool:
    return "staging" in path.relative_to(CORPUS).parts


def _corpus_terms() -> list[Path]:
    return sorted(p for p in CORPUS.rglob("*.lam") if not _is_staging_path(p))


def test_staging_terms_are_not_corpus_terms() -> None:
    staged = CORPUS / "stress" / "staging" / "candidate.lam"
    accepted = CORPUS / "stress" / "accepted.lam"
    assert _is_staging_path(staged)
    assert not _is_staging_path(accepted)


@pytest.mark.parametrize("lam_file", _corpus_terms(), ids=lambda p: str(p.relative_to(CORPUS)))
def test_corpus_term(lam_file: Path) -> None:
    source = lam_file.read_text()
    try:
        max_steps = max_steps_from_source(source)
    except ValueError as exc:
        pytest.fail(f"invalid step-bound header in {lam_file}: {exc}")

    try:
        term = parse(source)
    except ParseError as exc:
        pytest.fail(f"parse error in {lam_file}: {exc}")

    results = {}
    for name, reducer in REDUCERS.items():
        bound = StepBound(max_steps=max_steps)
        try:
            nf = reducer(term, bound)
        except StepBoundExceeded as exc:
            pytest.fail(f"{name} exceeded step bound on {lam_file}: {exc}")
        results[name] = to_debruijn_str(nf)

    for name, reducer in RAW_REDUCERS.items():
        bound = StepBound(max_steps=max_steps)
        try:
            results[name] = reducer(term, bound)
        except StepBoundExceeded as exc:
            pytest.fail(f"{name} exceeded step bound on {lam_file}: {exc}")

    assert len(set(results.values())) == 1, (
        f"reducers disagree on {lam_file}: {results}"
    )
    canonical = next(iter(results.values()))

    nf_file = lam_file.with_suffix(".nf")
    if nf_file.exists():
        expected = nf_file.read_text().strip()
        assert canonical == expected, (
            f"canonical NF for {lam_file} does not match {nf_file}\n"
            f"expected: {expected}\ncomputed: {canonical}"
        )
    else:
        pytest.fail(
            f"missing .nf file for {lam_file}; computed canonical NF:\n{canonical}"
        )
