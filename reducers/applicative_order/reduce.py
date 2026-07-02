"""Applicative-order (call-by-value) reducer.

Arguments are reduced to normal form before substitution. This diverges on
terms that diverge under call-by-value even if they have a normal form under
normal order; the step bound catches those divergences.
"""
from __future__ import annotations

from tools.terms import App, Lam, Term
from tools.stepbound import StepBound
from tools.subst import subst


def normalize(term: Term, bound: StepBound) -> Term:
    """Reduce term to normal form using applicative-order (call-by-value)."""
    return _reduce(term, bound)


def _reduce(term: Term, bound: StepBound) -> Term:
    match term:
        case Lam(param, body):
            return Lam(param, _reduce(body, bound))
        case App(func, arg):
            func_val = _reduce(func, bound)
            arg_val = _reduce(arg, bound)
            match func_val:
                case Lam(param, body):
                    bound.tick()
                    return _reduce(subst(body, param, arg_val), bound)
                case _:
                    return App(func_val, arg_val)
        case _:
            return term
