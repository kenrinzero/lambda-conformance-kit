"""SECD abstract-machine reducer.

A call-by-value environment machine with explicit Stack, Environment, Control,
and Dump components. Evaluates to weak-head normal form using an iterative
transition loop over de Bruijn terms, then uses readback to produce full normal
forms as named AST terms.

This is the project's only reducer based on an explicit machine with a dump
stack — a fundamentally different operational mechanism from rewriting-based
reducers and from the Krivine machine's thunk-based call-by-need.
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
class LamClosure:
    """A closure pairing a de Bruijn lambda body with its environment."""

    body: DBTerm
    env: tuple[Value, ...]


@dataclass(frozen=True)
class NeutralVal:
    """A free variable applied to a spine of argument values."""

    name: str
    args: tuple[Value, ...]


Value = LamClosure | NeutralVal


# ---------------------------------------------------------------------------
# Iterative SECD evaluation to weak-head normal form
# ---------------------------------------------------------------------------


def _eval(term: DBTerm, env: tuple[Value, ...], bound: StepBound) -> Value:
    """Evaluate a de Bruijn term to a value using the SECD machine.

    The machine cycles through two phases:
    1. Evaluate the control term, pushing values onto the stack.
    2. Process the dump to handle pending applications.
    """
    S: list[Value] = []
    E: tuple[Value, ...] = env
    C: DBTerm | None = term
    D: list[tuple] = []

    while True:
        while C is not None:
            match C:
                case DBVar(i):
                    S.append(E[i])
                    C = None
                case DBLam(body):
                    S.append(LamClosure(body, E))
                    C = None
                case DBFree(name):
                    S.append(NeutralVal(name, ()))
                    C = None
                case DBApp(func, arg):
                    D.append(("eval_arg", arg, E))
                    C = func

        if not D:
            return S.pop()

        frame = D.pop()
        if frame[0] == "eval_arg":
            _, arg_term, arg_env = frame
            func_val = S.pop()
            D.append(("apply", func_val))
            C = arg_term
            E = arg_env
        else:
            _, func_val = frame
            arg_val = S.pop()
            match func_val:
                case LamClosure(body, func_env):
                    bound.tick()
                    C = body
                    E = (arg_val,) + func_env
                case NeutralVal(name, args):
                    S.append(NeutralVal(name, args + (arg_val,)))
                    C = None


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


def _readback(val: Value, bound: StepBound, names: Iterator[str]) -> Term:
    """Read a value back to a named normal-form AST, reducing under lambdas."""
    match val:
        case LamClosure(body, env):
            name = next(names)
            body_val = _eval(body, (NeutralVal(name, ()),) + env, bound)
            body_nf = _readback(body_val, bound, names)
            return Lam(name, body_nf)
        case NeutralVal(name, args):
            result: Term = Var(name)
            for arg in args:
                arg_nf = _readback(arg, bound, names)
                result = App(result, arg_nf)
            return result
    raise TypeError(val)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def normalize(term: Term, bound: StepBound) -> Term:
    """Reduce term to normal form using the SECD abstract machine."""
    db = to_debruijn(term)
    names = _name_supply(free_vars(term))
    val = _eval(db, (), bound)
    return _readback(val, bound, names)
