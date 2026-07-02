"""AST for the portable lambda-term format."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Union


@dataclass(frozen=True)
class Var:
    name: str


@dataclass(frozen=True)
class Lam:
    param: str
    body: Term


@dataclass(frozen=True)
class App:
    func: Term
    arg: Term


Term = Union[Var, Lam, App]


def free_vars(term: Term) -> set[str]:
    """Return the set of free variable names in term."""
    match term:
        case Var(name):
            return {name}
        case Lam(param, body):
            return free_vars(body) - {param}
        case App(func, arg):
            return free_vars(func) | free_vars(arg)
    raise TypeError(term)
