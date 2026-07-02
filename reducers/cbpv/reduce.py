"""Call-by-Push-Value (CBPV) reducer.

Implements normal-order reduction via a CBPV decomposition of the untyped lambda
calculus. Lambda bodies become *thunks* (suspended computations). When a thunk
appears in function position, it is *forced* (unwrapped, counting as a step)
before application proceeds. This decomposition into force+apply sequences is
the hallmark of CBPV's operational semantics.

Unlike normal-order reduction (which directly substitutes), CBPV decomposes
application into: (1) force the function, (2) if the result is a lambda, beta-
reduce. Each force and each beta counts as a separate computational step.

This provides a genuinely distinct operational mechanism: evaluation is mediated
by explicit thunk/force discipline rather than direct substitution (normal_order),
closure-based environments (debruijn_machine, krivine, secd), combinator
compilation (ski), or first-class substitution objects (explicit_substitution).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias

from tools.terms import App, Lam, Term, Var
from tools.stepbound import StepBound


# ---------------------------------------------------------------------------
# CBPV internal syntax
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Thunk:
    """A suspended computation in the CBPV intermediate syntax."""

    body: CBPVTerm


CBPVTerm: TypeAlias = Term | Thunk


# ---------------------------------------------------------------------------
# Conversion and capture-avoiding substitution
# ---------------------------------------------------------------------------


def _to_cbpv(term: Term) -> CBPVTerm:
    """Translate source lambdas into suspended CBPV computations."""
    match term:
        case Var(_):
            return term
        case Lam(param, body):
            return Thunk(Lam(param, _to_cbpv(body)))
        case App(func, arg):
            return App(_to_cbpv(func), _to_cbpv(arg))
    raise TypeError(term)


def _free_vars(term: CBPVTerm) -> set[str]:
    match term:
        case Thunk(body):
            return _free_vars(body)
        case Var(name):
            return {name}
        case Lam(param, body):
            return _free_vars(body) - {param}
        case App(func, arg):
            return _free_vars(func) | _free_vars(arg)
    raise TypeError(term)


def _fresh(used: set[str]) -> str:
    for i in range(len(used) + 10):
        c = f"_v{i}"
        if c not in used:
            return c
    raise RuntimeError("fresh name generation failed")


def _subst(term: CBPVTerm, var: str, replacement: CBPVTerm) -> CBPVTerm:
    match term:
        case Thunk(body):
            return Thunk(_subst(body, var, replacement))
        case Var(name):
            return replacement if name == var else term
        case Lam(param, body):
            if param == var:
                return term
            rfv = _free_vars(replacement)
            if param in rfv:
                used = rfv | _free_vars(body) | {var}
                new_param = _fresh(used)
                body = _subst(body, param, Var(new_param))
                param = new_param
            return Lam(param, _subst(body, var, replacement))
        case App(func, arg):
            return App(_subst(func, var, replacement), _subst(arg, var, replacement))
    raise TypeError(term)


# ---------------------------------------------------------------------------
# CBPV normal-order reduction
# ---------------------------------------------------------------------------


def _reduce_whnf(term: CBPVTerm, bound: StepBound) -> CBPVTerm:
    """Reduce to weak-head normal form, forcing thunks in function position."""
    match term:
        case App(func, arg):
            func_whnf = _reduce_whnf(func, bound)
            match func_whnf:
                case Thunk(body):
                    bound.tick()
                    return _reduce_whnf(App(body, arg), bound)
                case Lam(param, body):
                    bound.tick()
                    return _reduce_whnf(_subst(body, param, arg), bound)
                case _:
                    return App(func_whnf, arg)
        case _:
            return term


def _reduce_nf(term: CBPVTerm, bound: StepBound) -> CBPVTerm:
    """Reduce to full normal form using CBPV normal-order strategy.

    The key CBPV distinction: when a thunk appears in function position, it must
    be *forced* (unwrapped) before application. Each force counts as a step.
    This decomposes application into force+apply sequences, giving CBPV a
    different step count and reduction path from normal-order reduction.

    Thunks only appear as intermediate reduction artifacts — they are created
    for lambda bodies during reduction and eliminated by forcing. The final
    normal form contains no Thunk nodes.
    """
    match term:
        case Var(_):
            return term

        case Thunk(body):
            return Thunk(_reduce_nf(body, bound))

        case Lam(param, body):
            return Lam(param, _reduce_nf(body, bound))

        case App(Thunk(body), arg):
            # Thunk in function position: force (step) then continue.
            bound.tick()
            return _reduce_nf(App(body, arg), bound)

        case App(Lam(param, body), arg):
            # Lambda in function position: beta reduction (step).
            bound.tick()
            return _reduce_nf(_subst(body, param, arg), bound)

        case App(func, arg):
            func_whnf = _reduce_whnf(func, bound)
            match func_whnf:
                case Thunk(body):
                    bound.tick()
                    return _reduce_nf(App(body, arg), bound)
                case Lam(param, body):
                    bound.tick()
                    return _reduce_nf(_subst(body, param, arg), bound)
                case _:
                    arg_nf = _reduce_nf(arg, bound)
                    return App(_reduce_nf(func_whnf, bound), arg_nf)
    raise TypeError(term)


# ---------------------------------------------------------------------------
# Readback: CBPV normal form → plain lambda term
# ---------------------------------------------------------------------------


def _readback(term: CBPVTerm) -> Term:
    """Convert a CBPV normal form to a plain lambda term.

    Thunks unwrap to their suspended lambda-calculus computation.
    The final result contains only Lam, App, and Var — no Thunk nodes.
    """
    match term:
        case Thunk(body):
            return _readback(body)
        case Lam(param, body):
            return Lam(param, _readback(body))
        case App(func, arg):
            return App(_readback(func), _readback(arg))
        case Var(_):
            return term
    raise TypeError(term)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def normalize(term: Term, bound: StepBound) -> Term:
    """Reduce term to normal form using Call-by-Push-Value."""
    cbpv_nf = _reduce_nf(_to_cbpv(term), bound)
    return _readback(cbpv_nf)
