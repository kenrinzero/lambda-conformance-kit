"""Ingest and validate stress term candidates.

Reads candidates from a staging directory, normalizes them with all reducers,
checks for unique normal forms, and writes accepted terms to corpus/stress/.

Usage:
    .venv/bin/python -m tools.ingest_stress .stress-staging/seed-app-d4-s1/

This will write accepted terms to corpus/stress/seed-app-d4-s1-NNNN.lam
and their .nf files.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from canonical.debruijn import to_debruijn_str
from reducers.applicative_order.reduce import normalize as ao_normalize
from reducers.cbpv.reduce import normalize as cbpv_normalize
from reducers.debruijn_machine.reduce import normalize as db_normalize
from reducers.explicit_substitution.reduce import normalize as es_normalize
from reducers.go_normal_order import normalize as go_normalize
from reducers.interaction_nets.reduce import normalize as in_normalize
from reducers.js_normal_order import normalize as js_normalize
from reducers.krivine.reduce import normalize as krivine_normalize
from reducers.normal_order.reduce import normalize as no_normalize
from reducers.secd.reduce import normalize as secd_normalize
from reducers.ski.reduce import normalize as ski_normalize
from tools.parse import parse, ParseError
from tools.stepbound import StepBound, StepBoundExceeded, max_steps_from_source
from tools.terms import Term, free_vars


TERM_REDUCERS = {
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

RAW_REDUCERS = {
    "js_normal_order": js_normalize,
    "go_normal_order": go_normalize,
}

TEMP_BOUND = 50_000
FINAL_BOUND = 10_000


def _load_existing_nfs(corpus_root: Path) -> set[str]:
    """Load all existing normal forms from the corpus."""
    nfs = set()
    for nf_file in corpus_root.rglob("*.nf"):
        nfs.add(nf_file.read_text().strip())
    return nfs


def _parse_source(source: str) -> tuple[Term, list[str], str] | None:
    """Parse source, returning (term, leading comments, body) or None."""
    lines = source.strip().split("\n")
    leading_comments = []
    body_lines = []
    seen_body = False

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith(";;"):
            if not seen_body:
                leading_comments.append(stripped)
        elif stripped:
            seen_body = True
            body_lines.append(stripped)

    if not body_lines:
        return None

    try:
        term = parse("\n".join(body_lines))
        return term, leading_comments, "\n".join(body_lines)
    except ParseError:
        return None


def _check_closed(term: Term) -> bool:
    """Return True if term is closed (no free variables)."""
    return len(free_vars(term)) == 0


def _is_trivial_nf(nf_str: str, steps: int) -> bool:
    """Return True if NF should be rejected as filler/trivial.

    Filler detection heuristics:
    - Fewer than 10 steps (likely trivial)
    - Bare de Bruijn variable (for example ``0``)
    - Trivial identity lambda (for example ``(λ 0)``)
    """
    if steps < 10:
        return True
    if nf_str.isdigit() or nf_str == "(λ 0)":
        return True
    return False


def ingest(
    staging_dir: Path,
    corpus_root: Path,
    temp_bound: int = TEMP_BOUND,
    final_bound: int = FINAL_BOUND,
) -> dict:
    """Ingest candidates and return statistics."""
    existing_nfs = _load_existing_nfs(corpus_root)

    stats = {
        "candidates": 0,
        "parse_failures": 0,
        "invalid_step_bound_headers": 0,
        "open_terms": 0,
        "duplicate_nfs": 0,
        "trivial_filler": 0,
        "step_bound_exceeded": 0,
        "reducer_disagreements": 0,
        "accepted": 0,
    }

    accepted_terms = []

    for lam_file in sorted(staging_dir.glob("*.lam")):
        stats["candidates"] += 1

        source = lam_file.read_text()
        try:
            candidate_bound = max_steps_from_source(source, default=final_bound)
        except ValueError:
            stats["invalid_step_bound_headers"] += 1
            continue

        parsed = _parse_source(source)

        if parsed is None:
            stats["parse_failures"] += 1
            continue

        term, comments, body = parsed

        if not _check_closed(term):
            stats["open_terms"] += 1
            continue

        # Normalize with de Bruijn machine first (fastest)
        bound = StepBound(max_steps=max(temp_bound, candidate_bound))
        try:
            nf = db_normalize(term, bound)
        except StepBoundExceeded:
            stats["step_bound_exceeded"] += 1
            continue

        nf_str = to_debruijn_str(nf)

        if nf_str in existing_nfs or nf_str in {t[2] for t in accepted_terms}:
            stats["duplicate_nfs"] += 1
            continue

        # Check for trivial filler
        if _is_trivial_nf(nf_str, bound.steps):
            stats["trivial_filler"] += 1
            continue

        # Validate with all reducers using the corpus step-bound convention.
        all_results = []
        for name, reducer in TERM_REDUCERS.items():
            bound = StepBound(max_steps=candidate_bound)
            try:
                nf = reducer(term, bound)
                all_results.append((name, to_debruijn_str(nf), bound.steps))
            except StepBoundExceeded:
                stats["step_bound_exceeded"] += 1
                break

        if len(all_results) != len(TERM_REDUCERS):
            continue

        for name, reducer in RAW_REDUCERS.items():
            bound = StepBound(max_steps=candidate_bound)
            try:
                nf_str_raw = reducer(term, bound)
                all_results.append((name, nf_str_raw, bound.steps))
            except StepBoundExceeded:
                stats["step_bound_exceeded"] += 1
                break

        if len(all_results) != len(TERM_REDUCERS) + len(RAW_REDUCERS):
            continue

        # Check all reducers agree
        nfs = {r[1] for r in all_results}
        if len(nfs) != 1:
            stats["reducer_disagreements"] += 1
            continue

        accepted_terms.append((comments, body, nf_str, all_results))
        stats["accepted"] += 1

    # Write accepted terms to corpus
    if accepted_terms:
        # Extract batch name from staging_dir
        batch_name = staging_dir.name

        # Determine subdirectory by generator family prefix
        if batch_name.startswith("seed-app-"):
            subfolder = "seed-app"
        elif batch_name.startswith("wrapped-nf-"):
            subfolder = "wrapped-nf"
        else:
            subfolder = ""

        for i, (comments, body, nf_str, _results) in enumerate(accepted_terms):
            lam_path = corpus_root / "stress" / subfolder / f"{batch_name}-{i+1:04d}.lam"
            nf_path = corpus_root / "stress" / subfolder / f"{batch_name}-{i+1:04d}.nf"

            if not comments:
                comments = [";; stress term accepted by ingest_stress"]
            comment_block = "\n".join(comments)

            lam_path.parent.mkdir(parents=True, exist_ok=True)
            lam_path.write_text(f"{comment_block}\n{body}\n")
            nf_path.write_text(f"{nf_str}\n")

    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest stress term candidates")
    parser.add_argument(
        "staging_dir",
        type=Path,
        help="Directory containing candidate .lam files",
    )
    args = parser.parse_args()

    corpus_root = Path(__file__).parent.parent / "corpus"
    stats = ingest(args.staging_dir, corpus_root)

    print("Ingestion statistics:")
    for key, value in stats.items():
        print(f"  {key}: {value}")


if __name__ == "__main__":
    main()
