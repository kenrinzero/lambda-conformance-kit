r"""Deterministic alpha-canonicalizer using de Bruijn indices.

Canonical syntax:
    index   ::= decimal natural number (0 = innermost binder)
    free    ::= identifier
    lambda  ::= '(' 'λ' <body> ')'
    app     ::= '(' <func> <arg> ')'

Example: K = \x. \y. x  ->  (λ (λ 1))
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Union

from tools.terms import App, Lam, Term, Var


@dataclass(frozen=True)
class DBVar:
    index: int


@dataclass(frozen=True)
class DBFree:
    name: str


@dataclass(frozen=True)
class DBLam:
    body: DBTerm


@dataclass(frozen=True)
class DBApp:
    func: DBTerm
    arg: DBTerm


DBTerm = Union[DBVar, DBFree, DBLam, DBApp]


def _to_db(term: Term, env: list[str]) -> DBTerm:
    """Convert a named AST to de Bruijn AST.

    env is ordered innermost-first: env[0] is the most recent binder.
    """
    match term:
        case Var(name):
            try:
                return DBVar(env.index(name))
            except ValueError:
                return DBFree(name)
        case Lam(param, body):
            return DBLam(_to_db(body, [param] + env))
        case App(func, arg):
            return DBApp(_to_db(func, env), _to_db(arg, env))
    raise TypeError(term)


def _to_str(term: DBTerm) -> str:
    match term:
        case DBVar(index):
            return str(index)
        case DBFree(name):
            return name
        case DBLam(body):
            return f"(λ {_to_str(body)})"
        case DBApp(func, arg):
            return f"({_to_str(func)} {_to_str(arg)})"
    raise TypeError(term)


def to_debruijn(term: Term) -> DBTerm:
    """Return the de Bruijn AST for term."""
    return _to_db(term, [])


def to_debruijn_str(term: Term) -> str:
    """Return the canonical de Bruijn string for term."""
    return _to_str(_to_db(term, []))
