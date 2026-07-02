"""Krivine abstract-machine reducer.

A call-by-need environment machine on de Bruijn terms. It computes weak-head
normal forms lazily and uses readback to produce full normal forms as named
AST terms.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

from canonical.debruijn import DBApp, DBFree, DBLam, DBTerm, DBVar, to_debruijn
from tools.stepbound import StepBound
from tools.terms import App, Lam, Term, Var, free_vars


# ---------------------------------------------------------------------------
# Machine values
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Closure:
    """A closure pairs a de Bruijn term with its environment."""

    term: DBTerm
    env: list[Cell]


@dataclass
class Cell:
    """An environment entry: an unevaluated thunk plus an optional cached WHNF."""

    thunk: Closure
    cached: WHNF | None = None


@dataclass(frozen=True)
class LambdaWHNF:
    """Weak-head normal form: a lambda abstraction."""

    body: DBTerm
    env: list[Cell]


@dataclass(frozen=True)
class NeutralWHNF:
    """Weak-head normal form: a free variable applied to a stack of arguments."""

    name: str
    stack: list[Closure]


WHNF = LambdaWHNF | NeutralWHNF


# ---------------------------------------------------------------------------
# Evaluation to weak-head normal form
# ---------------------------------------------------------------------------


def _eval(term: DBTerm, env: list[Cell], stack: list[Closure], bound: StepBound) -> WHNF:
    """Evaluate a closure to weak-head normal form using call-by-need sharing."""
    while True:
        match term:
            case DBVar(index):
                cell = env[index]
                if cell.cached is None:
                    # Force the thunk, sharing the result via the cell.
                    cell.cached = _eval(cell.thunk.term, cell.thunk.env, [], bound)
                match cell.cached:
                    case LambdaWHNF(body, env2):
                        if not stack:
                            return cell.cached
                        arg = stack[0]
                        bound.tick()
                        term, env, stack = body, [Cell(arg)] + env2, stack[1:]
                    case NeutralWHNF(name, stack2):
                        return NeutralWHNF(name, stack2 + stack)
            case DBLam(body):
                if not stack:
                    return LambdaWHNF(body, env)
                arg = stack[0]
                bound.tick()
                term, env, stack = body, [Cell(arg)] + env, stack[1:]
            case DBApp(func, arg):
                stack = [Closure(arg, env)] + stack
                term = func
            case DBFree(name):
                return NeutralWHNF(name, stack)
            case _:
                raise TypeError(term)


# ---------------------------------------------------------------------------
# Readback to named lambda AST
# ---------------------------------------------------------------------------


def _name_supply(avoid: set[str]) -> Iterator[str]:
    """Yield fresh variable names that do not clash with the avoided set."""
    i = 0
    while True:
        candidate = f"_v{i}"
        if candidate not in avoid:
            yield candidate
        i += 1


def _readback(whnf: WHNF, bound: StepBound, names: Iterator[str]) -> Term:
    """Read a WHNF back to a named normal-form AST."""
    match whnf:
        case LambdaWHNF(body, env):
            name = next(names)
            body_whnf = _eval(body, [Cell(Closure(DBFree(name), []))] + env, [], bound)
            return Lam(name, _readback(body_whnf, bound, names))
        case NeutralWHNF(name, stack):
            result: Term = Var(name)
            for clo in stack:
                arg_whnf = _eval(clo.term, clo.env, [], bound)
                arg_nf = _readback(arg_whnf, bound, names)
                result = App(result, arg_nf)
            return result
    raise TypeError(whnf)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def normalize(term: Term, bound: StepBound) -> Term:
    """Reduce term to normal form using the Krivine machine."""
    db = to_debruijn(term)
    names = _name_supply(free_vars(term))
    whnf = _eval(db, [], [], bound)
    return _readback(whnf, bound, names)
