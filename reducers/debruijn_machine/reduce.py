"""De Bruijn abstract-machine reducer.

A closure-based environment machine that operates directly on de Bruijn terms.
It computes weak-head normal forms lazily and uses readback to produce full
normal forms as named AST terms.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

from canonical.debruijn import DBApp, DBFree, DBLam, DBTerm, DBVar, to_debruijn
from tools.terms import App, Lam, Term, Var, free_vars
from tools.stepbound import StepBound


@dataclass(frozen=True)
class Closure:
    """A closure pairs a de Bruijn term with its environment."""

    term: DBTerm
    env: list[Closure]


@dataclass(frozen=True)
class LambdaWHNF:
    body: DBTerm
    env: list[Closure]


@dataclass(frozen=True)
class NeutralWHNF:
    name: str
    stack: list[Closure]


def _name_supply(avoid: set[str]) -> Iterator[str]:
    """Yield fresh variable names that do not clash with the avoided set."""
    i = 0
    while True:
        candidate = f"_v{i}"
        if candidate not in avoid:
            yield candidate
        i += 1


def _evaluate(
    term: DBTerm,
    env: list[Closure],
    stack: list[Closure],
    bound: StepBound,
) -> LambdaWHNF | NeutralWHNF:
    """Reduce a closure to weak-head normal form."""
    while True:
        match term:
            case DBVar(index):
                clo = env[index]
                term, env = clo.term, clo.env
            case DBLam(body):
                if not stack:
                    return LambdaWHNF(body, env)
                clo = stack[0]
                bound.tick()
                term, env, stack = body, [clo] + env, stack[1:]
            case DBApp(func, arg):
                stack = [Closure(arg, env)] + stack
                term = func
            case DBFree(name):
                return NeutralWHNF(name, stack)
            case _:
                raise TypeError(term)


def _readback(
    term: DBTerm,
    env: list[Closure],
    bound: StepBound,
    names: Iterator[str],
) -> Term:
    """Read a de Bruijn closure back to a named normal-form AST."""
    whnf = _evaluate(term, env, [], bound)
    match whnf:
        case LambdaWHNF(body, env):
            name = next(names)
            body_nf = _readback(
                body,
                [Closure(DBFree(name), [])] + env,
                bound,
                names,
            )
            return Lam(name, body_nf)
        case NeutralWHNF(name, stack):
            result: Term = Var(name)
            for clo in stack:
                arg_nf = _readback(clo.term, clo.env, bound, names)
                result = App(result, arg_nf)
            return result
    raise TypeError(whnf)


def normalize(term: Term, bound: StepBound) -> Term:
    """Reduce term to normal form using the de Bruijn machine."""
    db = to_debruijn(term)
    names = _name_supply(free_vars(term))
    return _readback(db, [], bound, names)
