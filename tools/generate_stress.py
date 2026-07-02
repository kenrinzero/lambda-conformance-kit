"""Stress term generator for the lambda conformance corpus.

Generates closed lambda terms using seed-guided strategies. All output is
deterministic for the same seed and parameters.

Usage:
    .venv/bin/python -m tools.generate_stress \
        --strategy seed-application \
        --count 100 \
        --max-depth 4 \
        --seed 1 \
        --output-dir .stress-staging/seed-app-d4-s1/
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.terms import App, Lam, Term, Var, free_vars
from tools.parse import parse
from tools.pretty import pretty


def _load_seed_terms(corpus_root: Path) -> list[Term]:
    """Load all accepted corpus terms as seeds for generation."""
    terms = []
    for lam_file in corpus_root.rglob("*.lam"):
        # Exclude stress/staging paths
        parts = lam_file.relative_to(corpus_root).parts
        if "stress" in parts or "staging" in parts:
            continue
        source = lam_file.read_text()
        term = parse(source)
        terms.append(term)
    return terms


def _is_closed(term: Term) -> bool:
    """Check if a term has no free variables."""
    return len(free_vars(term)) == 0


def _size(term: Term) -> int:
    """Return a rough size metric for the term (number of nodes)."""
    match term:
        case Var():
            return 1
        case Lam(_, body):
            return 1 + _size(body)
        case App(func, arg):
            return 1 + _size(func) + _size(arg)
    raise TypeError(term)


def _seed_application_generate(
    seeds: list[Term],
    count: int,
    max_depth: int,
    rng: random.Random,
) -> list[Term]:
    """Generate terms by applying seeds to each other.

    Strategy:
    - Pick two seed terms uniformly at random.
    - Apply them left to right (seed1 seed2 ... seedN).
    - Stop when depth would exceed max_depth or no more seeds to apply.
    """
    candidates = []

    for _ in range(count):
        if len(seeds) < 2:
            # Can't do applications with fewer than 2 seeds
            seeds_to_apply = [rng.choice(seeds)] if seeds else [Var("x")]
        else:
            # Pick a random starting point and build an application chain
            seeds_to_apply = [rng.choice(seeds)]

            while len(seeds_to_apply) < max_depth and rng.random() < 0.7:
                seeds_to_apply.append(rng.choice(seeds))

        # Build left-associated application: (((s0 s1) s2) s3) ...
        if len(seeds_to_apply) == 1:
            term = seeds_to_apply[0]
        else:
            term = seeds_to_apply[0]
            for seed in seeds_to_apply[1:]:
                term = App(term, seed)

        # Only keep closed terms
        if _is_closed(term) and _size(term) <= max_depth * 10:
            candidates.append(term)

    return candidates


def _all_vars(term: Term) -> set[str]:
    """Collect all variable names (bound and free) in term."""
    match term:
        case Var(name):
            return {name}
        case Lam(param, body):
            return {param} | _all_vars(body)
        case App(func, arg):
            return _all_vars(func) | _all_vars(arg)
    raise TypeError(term)


def _fresh_name(used: set[str], prefix: str = "w") -> str:
    """Return a fresh variable name not in used, and add it to used."""
    i = 0
    while True:
        candidate = f"_{prefix}{i}"
        if candidate not in used:
            used.add(candidate)
            return candidate
        i += 1


def _apply_one_wrap(
    term: Term,
    rng: random.Random,
    budget: int,
    used_vars: set[str],
) -> tuple[Term, int]:
    if budget <= 0:
        return term, budget

    # Choose one of the wrapping styles:
    # 0: Identity wrap: (\x. x) term
    # 1: Constant wrap: (\x. \y. x) term dummy
    # 2: Application wrap: (\x. x term) (\y. y)
    # 3: K-combinator wrap: (\x. term) dummy
    choice = rng.randint(0, 3)

    if choice == 0:
        x = _fresh_name(used_vars)
        wrapped = App(Lam(x, Var(x)), term)
        return wrapped, budget - 1
    elif choice == 1:
        x = _fresh_name(used_vars)
        y = _fresh_name(used_vars)
        z = _fresh_name(used_vars)
        dummy = Lam(z, Var(z))
        wrapped = App(App(Lam(x, Lam(y, Var(x))), term), dummy)
        return wrapped, budget - 1
    elif choice == 2:
        x = _fresh_name(used_vars)
        y = _fresh_name(used_vars)
        wrapped = App(Lam(x, App(Var(x), term)), Lam(y, Var(y)))
        return wrapped, budget - 1
    else:
        x = _fresh_name(used_vars)
        z = _fresh_name(used_vars)
        dummy = Lam(z, Var(z))
        wrapped = App(Lam(x, term), dummy)
        return wrapped, budget - 1


def _wrap_term(
    term: Term,
    rng: random.Random,
    budget: int,
    used_vars: set[str],
) -> tuple[Term, int]:
    if budget <= 0:
        return term, budget

    match term:
        case Var():
            if rng.random() < 0.5:
                term, budget = _apply_one_wrap(term, rng, budget, used_vars)
            return term, budget
        case Lam(param, body):
            wrapped_body, budget = _wrap_term(body, rng, budget, used_vars)
            term = Lam(param, wrapped_body)
            if budget > 0 and rng.random() < 0.4:
                term, budget = _apply_one_wrap(term, rng, budget, used_vars)
            return term, budget
        case App(func, arg):
            wrapped_func, budget = _wrap_term(func, rng, budget, used_vars)
            wrapped_arg, budget = _wrap_term(arg, rng, budget, used_vars)
            term = App(wrapped_func, wrapped_arg)
            if budget > 0 and rng.random() < 0.4:
                term, budget = _apply_one_wrap(term, rng, budget, used_vars)
            return term, budget

    raise TypeError(term)


def _wrapped_nf_generate(
    seeds: list[Term],
    count: int,
    max_depth: int,
    rng: random.Random,
) -> list[Term]:
    candidates = []
    for _ in range(count):
        seed_term = rng.choice(seeds)
        used_vars = _all_vars(seed_term)
        budget = rng.randint(1, max(1, max_depth))
        wrapped, _ = _wrap_term(seed_term, rng, budget, used_vars)
        if _is_closed(wrapped) and _size(wrapped) <= max_depth * 15:
            candidates.append(wrapped)
    return candidates


def _boltzmann_generate(
    count: int,
    max_size: int,
    rng: random.Random,
) -> list[Term]:
    """Generate closed lambda terms via Boltzmann-style sampling.

    Strategy:
    - Recursively build terms by choosing between abstraction and application
    - A size budget controls term growth; each node consumes 1 unit
    - Variables are only emitted when bound by an enclosing lambda
    - The result is always a closed term by construction
    - Biased toward applications and self-application to produce
      nontrivial reduction sequences
    """
    candidates = []
    used_names: set[str] = set()

    def _gen(budget: int, bound_vars: list[str]) -> Term | None:
        """Generate a term with the given size budget and bound variable stack."""
        if budget <= 0:
            if bound_vars:
                return Var(bound_vars[rng.randint(0, len(bound_vars) - 1)])
            return None

        choice = rng.random()

        if bound_vars and choice < 0.15:
            var = bound_vars[rng.randint(0, len(bound_vars) - 1)]
            if rng.random() < 0.3 and budget >= 2:
                return App(Var(var), Var(var))
            return Var(var)

        if choice < 0.55 or not bound_vars:
            x = _fresh_name(used_names)
            body = _gen(budget - 1, bound_vars + [x])
            if body is None:
                return None
            return Lam(x, body)

        split = rng.randint(1, max(1, budget - 1))
        func = _gen(split, bound_vars)
        arg = _gen(budget - 1 - split, bound_vars)
        if func is None or arg is None:
            return None
        return App(func, arg)

    for _ in range(count):
        used_names.clear()
        budget = rng.randint(max(5, max_size // 2), max_size)
        term = _gen(budget, [])
        if term is not None and _is_closed(term) and _size(term) >= 5:
            candidates.append(term)

    return candidates


def generate(
    corpus_root: Path,
    strategy: str,
    count: int,
    max_depth: int,
    seed: int,
    output_dir: Path,
) -> int:
    """Generate stress terms and write them to output_dir.

    Returns the number of candidates written.
    """
    rng = random.Random(seed)

    seeds = _load_seed_terms(corpus_root)
    if not seeds:
        raise ValueError(f"No seed terms found in {corpus_root}")

    if strategy == "seed-application":
        candidates = _seed_application_generate(seeds, count, max_depth, rng)
    elif strategy == "wrapped-normal-form":
        candidates = _wrapped_nf_generate(seeds, count, max_depth, rng)
    elif strategy == "boltzmann":
        candidates = _boltzmann_generate(count, max_depth * 5, rng)
    else:
        raise ValueError(f"Unknown strategy: {strategy}")

    # Write candidates
    output_dir.mkdir(parents=True, exist_ok=True)
    for i, term in enumerate(candidates):
        path = output_dir / f"candidate_{i:04d}.lam"
        comment = f"stress term generated by {strategy} (seed={seed}, depth<={max_depth})"
        path.write_text(f";; {comment}\n{pretty(term)}\n")

    return len(candidates)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate stress terms for lambda conformance corpus")
    parser.add_argument(
        "--strategy",
        choices=["seed-application", "wrapped-normal-form", "boltzmann"],
        required=True,
        help="Generation strategy",
    )
    parser.add_argument(
        "--count",
        type=int,
        required=True,
        help="Number of candidates to generate",
    )
    parser.add_argument(
        "--max-depth",
        type=int,
        required=True,
        help="Maximum application depth",
    )
    parser.add_argument(
        "--seed",
        type=int,
        required=True,
        help="Random seed for reproducibility",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Output directory for candidate .lam files",
    )

    args = parser.parse_args()

    corpus_root = Path(__file__).parent.parent / "corpus"
    count = generate(
        corpus_root=corpus_root,
        strategy=args.strategy,
        count=args.count,
        max_depth=args.max_depth,
        seed=args.seed,
        output_dir=args.output_dir,
    )

    print(f"Generated {count} candidates to {args.output_dir}")


if __name__ == "__main__":
    main()
