"""Capture-avoiding substitution for the named lambda AST."""
from __future__ import annotations

from tools.terms import App, Lam, Term, Var, free_vars


def _fresh(used: set[str]) -> str:
    """Return a variable name not in used."""
    for i in range(len(used) + 1):
        candidate = f"_v{i}"
        if candidate not in used:
            return candidate
    raise RuntimeError("fresh name generation failed")


def subst(term: Term, var: str, replacement: Term) -> Term:
    """Capture-avoiding substitution [replacement / var] term."""
    match term:
        case Var(name):
            return replacement if name == var else term
        case Lam(param, body):
            if param == var:
                return term
            free_in_replacement = free_vars(replacement)
            if param in free_in_replacement:
                used = free_in_replacement | free_vars(body) | {var}
                new_param = _fresh(used)
                body = subst(body, param, Var(new_param))
                param = new_param
            return Lam(param, subst(body, var, replacement))
        case App(func, arg):
            return App(subst(func, var, replacement), subst(arg, var, replacement))
    raise TypeError(term)
