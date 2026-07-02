"""Normal-order reducer: leftmost-outermost reduction to normal form."""
from __future__ import annotations

from tools.terms import App, Lam, Term
from tools.stepbound import StepBound
from tools.subst import subst


def normalize(term: Term, bound: StepBound) -> Term:
    """Reduce term to normal form using normal-order strategy.

    Raises StepBoundExceeded if the step bound is exceeded.
    """
    return _reduce_nf(term, bound)


def _reduce_nf(term: Term, bound: StepBound) -> Term:
    match term:
        case Lam(param, body):
            return Lam(param, _reduce_nf(body, bound))
        case App(func, arg):
            func_whnf = _reduce_whnf(func, bound)
            match func_whnf:
                case Lam(param, body):
                    bound.tick()
                    return _reduce_nf(subst(body, param, arg), bound)
                case _:
                    return App(_reduce_nf(func_whnf, bound), _reduce_nf(arg, bound))
        case _:
            return term


def _reduce_whnf(term: Term, bound: StepBound) -> Term:
    """Reduce to weak-head normal form (outermost redex only)."""
    match term:
        case App(func, arg):
            func_whnf = _reduce_whnf(func, bound)
            match func_whnf:
                case Lam(param, body):
                    bound.tick()
                    return _reduce_whnf(subst(body, param, arg), bound)
                case _:
                    return App(func_whnf, arg)
        case _:
            return term
