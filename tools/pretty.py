"""Pretty-printer: AST back to the portable lambda-term format."""
from __future__ import annotations

from tools.terms import App, Lam, Term, Var


def _needs_parens(term: Term) -> bool:
    """True if term must be parenthesized when used as an application argument."""
    return isinstance(term, (App, Lam))


def _to_str(term: Term) -> str:
    match term:
        case Var(name):
            return name
        case Lam(param, body):
            return f"(\\{param}. {_to_str(body)})"
        case App(func, arg):
            func_s = f"({_to_str(func)})" if _needs_parens(func) else _to_str(func)
            arg_s = f"({_to_str(arg)})" if _needs_parens(arg) else _to_str(arg)
            return f"{func_s} {arg_s}"
    raise TypeError(term)


def pretty(term: Term) -> str:
    """Return a portable-format string for term."""
    return _to_str(term)
