r"""Parser for the portable lambda-term format.

Grammar supported:
    term    ::= lambda | app
    lambda  ::= '\\' var '.' term
    app     ::= primary (primary)*          ;; left-associative application
    primary ::= var | '(' term ')'
    var     ::= identifier

Abstraction extends as far right as possible, so \x. x y parses as
\x. (x y). A lambda used as an application argument must be parenthesized.
Multi-argument applications (f x y z) are left-associated into (((f x) y) z).
"""
from __future__ import annotations

from tools.terms import App, Lam, Term, Var


class ParseError(Exception):
    pass


def _is_ident_start(c: str) -> bool:
    return ("A" <= c <= "Z") or ("a" <= c <= "z") or c == "_"


def _is_ident_part(c: str) -> bool:
    return _is_ident_start(c) or ("0" <= c <= "9") or c in "-'?"


def _is_identifier(token: str) -> bool:
    return bool(token) and _is_ident_start(token[0]) and all(
        _is_ident_part(c) for c in token[1:]
    )


def _tokenize(source: str) -> list[str]:
    tokens = []
    i = 0
    while i < len(source):
        c = source[i]
        if c.isspace():
            i += 1
            continue
        if c == ";":
            while i < len(source) and source[i] != "\n":
                i += 1
            continue
        if c in "()\\.":
            tokens.append(c)
            i += 1
            continue
        if _is_ident_start(c):
            j = i
            while j < len(source) and _is_ident_part(source[j]):
                j += 1
            tokens.append(source[i:j])
            i = j
            continue
        raise ParseError(f"Unexpected character {c!r} at position {i}")
    return tokens


def _peek(tokens: list[str], i: int) -> str | None:
    return tokens[i] if i < len(tokens) else None


def _parse_primary(tokens: list[str], i: int) -> tuple[Term, int]:
    tok = _peek(tokens, i)
    if tok is None:
        raise ParseError("Unexpected end of input")
    if tok == "(":
        i += 1
        term, i = _parse_term(tokens, i)
        if _peek(tokens, i) != ")":
            raise ParseError("Expected ')'")
        return term, i + 1
    if _is_identifier(tok):
        return Var(tok), i + 1
    raise ParseError(f"Unexpected token {tok!r}")


def _parse_app(tokens: list[str], i: int) -> tuple[Term, int]:
    func, i = _parse_primary(tokens, i)
    while True:
        tok = _peek(tokens, i)
        if tok is None or tok == ")" or tok == "\\":
            break
        arg, i = _parse_primary(tokens, i)
        func = App(func, arg)
    return func, i


def _parse_term(tokens: list[str], i: int) -> tuple[Term, int]:
    tok = _peek(tokens, i)
    if tok == "\\":
        i += 1
        param = _peek(tokens, i)
        if param is None or not _is_identifier(param):
            raise ParseError("Expected parameter name after '\\'")
        i += 1
        if _peek(tokens, i) != ".":
            raise ParseError("Expected '.' after lambda parameter")
        i += 1
        body, i = _parse_term(tokens, i)
        return Lam(param, body), i
    return _parse_app(tokens, i)


def parse(source: str) -> Term:
    """Parse a portable-format lambda term."""
    tokens = _tokenize(source)
    if not tokens:
        raise ParseError("Empty term")
    term, i = _parse_term(tokens, 0)
    if i != len(tokens):
        raise ParseError(f"Unexpected token {_peek(tokens, i)!r} at position {i}")
    return term
