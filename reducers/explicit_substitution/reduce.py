"""Explicit substitution reducer.

Implements normal-order reduction using *explicit substitutions* as first-class
constructs in the term (Subst nodes). Beta reduction creates a Subst node
instead of immediately performing capture-avoiding substitution. The Subst
nodes are then pushed/distributed using explicit rules (a fragment of
λσ-style propagation) before further reduction. Substitutions are evaluated
lazily (only pushed when the head constructor or variable is inspected).

This provides a distinct mechanism axis: substitution is part of the object
syntax during reduction rather than a meta-operation.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

from tools.terms import App, Lam, Term, Var, free_vars
from tools.stepbound import StepBound


@dataclass(frozen=True)
class Subst:
    """Explicit substitution: term[var := replacement].

    This is a first-class construct in the term during reduction.
    """
    term: Term
    var: str
    replacement: Term


ESTerm = Term | Subst   # Term here is Var | Lam | App; plus our Subst


def _fresh(used: set[str]) -> str:
    """Generate a fresh name avoiding the used set."""
    for i in range(len(used) + 10):
        candidate = f"_v{i}"
        if candidate not in used:
            return candidate
    raise RuntimeError("failed to generate fresh name")


def _free_vars_es(term: ESTerm) -> set[str]:
    """Free variables after fully resolving any explicit Subst nodes in the tree."""
    cleaned = _resolve_substs(term)
    return free_vars(cleaned)


def _push_subst(term: ESTerm, var: str, replacement: Term) -> ESTerm:
    """Fully apply an explicit substitution by structural recursion.

    Subst nodes are created at beta reduction time. This function is the
    explicit "evaluate the substitution" step (syntax-directed).
    We fully push here so we avoid problematic deep nesting of Subst.
    """
    match term:
        case Var(name):
            if name == var:
                return replacement
            return term
        case Lam(param, body):
            if param == var:
                return Lam(param, body)
            repl_fv = _free_vars_es(replacement)
            if param in repl_fv:
                used = repl_fv | _free_vars_es(body) | {var, param}
                new_param = _fresh(used)
                body = _push_subst(body, param, Var(new_param))
                param = new_param
            # Push the substitution into the body (explicit propagation)
            return Lam(param, _push_subst(body, var, replacement))
        case App(func, arg):
            return App(
                _push_subst(func, var, replacement),
                _push_subst(arg, var, replacement),
            )
        case Subst(inner, v2, r2):
            # Compose: push outer into the inner substitution components, then apply
            r2p = _push_subst(r2, var, replacement)
            innerp = _push_subst(inner, var, replacement)
            return _push_subst(innerp, v2, r2p)
    raise TypeError(f"unexpected term in _push_subst: {term}")


def _resolve_substs(term: ESTerm) -> Term:
    """Fully eliminate any remaining Subst nodes by repeated pushing.

    Used at the end to produce a plain Term for the harness.
    In normal operation we try to keep pushing during reduction.
    """
    while isinstance(term, Subst):
        term = _push_subst(term.term, term.var, term.replacement)
    # After top level is not Subst, recursively clean children if any Subst sneaked in
    match term:
        case Lam(param, body):
            return Lam(param, _resolve_substs(body))
        case App(func, arg):
            return App(_resolve_substs(func), _resolve_substs(arg))
        case Var(_):
            return term
    raise TypeError(term)


def _reduce_whnf(term: ESTerm, bound: StepBound) -> ESTerm:
    """Weak-head normal form, creating and pushing explicit Subst on beta."""
    # First, push any top-level Subst
    while isinstance(term, Subst):
        term = _push_subst(term.term, term.var, term.replacement)

    match term:
        case App(func, arg):
            func_whnf = _reduce_whnf(func, bound)
            # After reducing func, push any Subst that may have appeared
            while isinstance(func_whnf, Subst):
                func_whnf = _push_subst(func_whnf.term, func_whnf.var, func_whnf.replacement)
            match func_whnf:
                case Lam(param, body):
                    bound.tick()
                    # Beta creates an *explicit* substitution instead of immediate subst
                    return _reduce_whnf(Subst(body, param, arg), bound)
                case _:
                    return App(func_whnf, arg)
        case _:
            return term


def _reduce_nf(term: ESTerm, bound: StepBound) -> ESTerm:
    """Full normal form (reduce under lambdas too)."""
    # Push top Subst
    while isinstance(term, Subst):
        term = _push_subst(term.term, term.var, term.replacement)

    match term:
        case Lam(param, body):
            # Reduce under lambda after pushing any pending sub
            return Lam(param, _reduce_nf(body, bound))
        case App(func, arg):
            func_whnf = _reduce_whnf(func, bound)
            while isinstance(func_whnf, Subst):
                func_whnf = _push_subst(func_whnf.term, func_whnf.var, func_whnf.replacement)
            match func_whnf:
                case Lam(param, body):
                    bound.tick()
                    substituted = Subst(body, param, arg)
                    return _reduce_nf(substituted, bound)
                case _:
                    return App(
                        _reduce_nf(func_whnf, bound),
                        _reduce_nf(arg, bound),
                    )
        case _:
            return term


def normalize(term: Term, bound: StepBound) -> Term:
    """Reduce term to normal form using explicit-substitution normal order.

    Returns a plain Term (no Subst nodes) in normal form.
    """
    result = _reduce_nf(term, bound)
    # Final cleanup to guarantee no Subst nodes remain
    return _resolve_substs(result)
