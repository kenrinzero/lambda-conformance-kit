"""SKI-compilation reducer.

1. Compile the named lambda AST to SKI combinators via abstraction elimination.
2. Reduce the SKI term to normal form.
3. Read the SKI normal form back to a named lambda AST.

The harness canonicalizes the readback result to de Bruijn form.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

from reducers.normal_order.reduce import normalize as no_normalize
from tools.stepbound import StepBound
from tools.terms import App, Lam, Term, Var, free_vars


# ---------------------------------------------------------------------------
# SKI AST
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class S:
    pass


@dataclass(frozen=True)
class K:
    pass


@dataclass(frozen=True)
class I:
    pass


@dataclass(frozen=True)
class B:
    """B = λf.λg.λx. f (g x) — composition."""
    pass


@dataclass(frozen=True)
class C:
    """C = λf.λx.λy. f y x — swap."""
    pass


@dataclass(frozen=True)
class SkiVar:
    name: str


@dataclass(frozen=True)
class SkiApp:
    func: SkiTerm
    arg: SkiTerm


SkiTerm = S | K | I | B | C | SkiVar | SkiApp


# ---------------------------------------------------------------------------
# Abstraction elimination
# ---------------------------------------------------------------------------


def _contains_free(var: str, ski: SkiTerm) -> bool:
    """True if var occurs free in the SKI term.

    Combinators S, K, I, B, C are closed, so they never contain free variables.
    """
    match ski:
        case SkiVar(name):
            return name == var
        case SkiApp(func, arg):
            return _contains_free(var, func) or _contains_free(var, arg)
        case _:
            return False


def _elim(var: str, ski: SkiTerm) -> SkiTerm:
    """Eliminate abstraction over var from a SKI term.

    Uses the classic B/C-optimized bracket-abstraction rules:

        [x] x       = I
        [x] M       = K M          if x not free in M
        [x] M N     = S ([x]M) ([x]N)   if x free in M and N
        [x] M N     = B M ([x]N)        if x free in N only
        [x] M N     = C ([x]M) N        if x free in M only

    These keep the translation polynomial in the size of the source term,
    avoiding the exponential blow-up of naive S/K/I elimination.
    """
    if not _contains_free(var, ski):
        return SkiApp(K(), ski)

    match ski:
        case SkiVar(name):
            return I() if name == var else SkiApp(K(), ski)
        case SkiApp(func, arg):
            func_free = _contains_free(var, func)
            arg_free = _contains_free(var, arg)
            if func_free and arg_free:
                return SkiApp(SkiApp(S(), _elim(var, func)), _elim(var, arg))
            if func_free and not arg_free:
                return SkiApp(SkiApp(C(), _elim(var, func)), arg)
            if not func_free and arg_free:
                return SkiApp(SkiApp(B(), func), _elim(var, arg))
            # Both sides are closed; the top-level guard already returned K(MN).
            raise RuntimeError("unreachable abstraction elimination case")
        case _:
            # Closed combinators are handled by the top-level guard.
            raise RuntimeError("unreachable abstraction elimination case")


def _to_ski(term: Term) -> SkiTerm:
    """Compile a named lambda term to a SKI term."""
    match term:
        case Var(name):
            return SkiVar(name)
        case Lam(param, body):
            return _elim(param, _to_ski(body))
        case App(func, arg):
            return SkiApp(_to_ski(func), _to_ski(arg))
    raise TypeError(term)


# ---------------------------------------------------------------------------
# SKI reduction
# ---------------------------------------------------------------------------


def _whnf(ski: SkiTerm, bound: StepBound) -> SkiTerm:
    """Reduce a SKI term to weak-head normal form."""
    while True:
        match ski:
            case SkiApp(func, arg):
                func_whnf = _whnf(func, bound)
                match func_whnf:
                    case I():
                        bound.tick()
                        ski = arg
                    case SkiApp(K(), x):
                        bound.tick()
                        ski = x
                    case SkiApp(SkiApp(S(), x), y):
                        bound.tick()
                        ski = SkiApp(SkiApp(x, arg), SkiApp(y, arg))
                    case SkiApp(SkiApp(B(), f), g):
                        bound.tick()
                        # B f g x → f (g x)
                        ski = SkiApp(f, SkiApp(g, arg))
                    case SkiApp(SkiApp(C(), f), x):
                        bound.tick()
                        # C f x y → f y x
                        ski = SkiApp(SkiApp(f, arg), x)
                    case _:
                        return SkiApp(func_whnf, arg)
            case _:
                return ski


def _reduce_ski(ski: SkiTerm, bound: StepBound) -> SkiTerm:
    """Reduce a SKI term to full normal form."""
    match ski:
        case SkiApp(func, arg):
            func_whnf = _whnf(func, bound)
            match func_whnf:
                case I():
                    bound.tick()
                    return _reduce_ski(arg, bound)
                case SkiApp(K(), x):
                    bound.tick()
                    return _reduce_ski(x, bound)
                case SkiApp(SkiApp(S(), x), y):
                    bound.tick()
                    return _reduce_ski(
                        SkiApp(SkiApp(x, arg), SkiApp(y, arg)), bound
                    )
                case SkiApp(SkiApp(B(), f), g):
                    bound.tick()
                    return _reduce_ski(SkiApp(f, SkiApp(g, arg)), bound)
                case SkiApp(SkiApp(C(), f), x):
                    bound.tick()
                    return _reduce_ski(SkiApp(SkiApp(f, arg), x), bound)
                case _:
                    return SkiApp(
                        _reduce_ski(func_whnf, bound),
                        _reduce_ski(arg, bound),
                    )
        case _:
            return ski


# ---------------------------------------------------------------------------
# Readback to named lambda AST
# ---------------------------------------------------------------------------


def _name_supply(avoid: set[str]) -> Iterator[str]:
    """Yield fresh names that do not clash with the avoided set."""
    i = 0
    while True:
        candidate = f"_sk{i}"
        if candidate not in avoid:
            yield candidate
        i += 1


def _readback(ski: SkiTerm, names: Iterator[str]) -> Term:
    """Read an SKI normal form back to a named lambda AST."""
    match ski:
        case SkiVar(name):
            return Var(name)
        case I():
            name = next(names)
            return Lam(name, Var(name))
        case K():
            x = next(names)
            y = next(names)
            return Lam(x, Lam(y, Var(x)))
        case S():
            x = next(names)
            y = next(names)
            z = next(names)
            return Lam(
                x,
                Lam(
                    y,
                    Lam(
                        z,
                        App(App(Var(x), Var(z)), App(Var(y), Var(z))),
                    ),
                ),
            )
        case B():
            f = next(names)
            g = next(names)
            x = next(names)
            return Lam(
                f,
                Lam(
                    g,
                    Lam(
                        x,
                        App(Var(f), App(Var(g), Var(x))),
                    ),
                ),
            )
        case C():
            f = next(names)
            x = next(names)
            y = next(names)
            return Lam(
                f,
                Lam(
                    x,
                    Lam(
                        y,
                        App(App(Var(f), Var(y)), Var(x)),
                    ),
                ),
            )
        case SkiApp(func, arg):
            return App(_readback(func, names), _readback(arg, names))
    raise TypeError(ski)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def normalize(term: Term, bound: StepBound) -> Term:
    """Reduce term to normal form by compiling to SKI, reducing, and readback."""
    ski = _to_ski(term)
    ski_nf = _reduce_ski(ski, bound)
    names = _name_supply(free_vars(term))
    readback_term = _readback(ski_nf, names)
    # Readback may contain beta-redexes from combinator expansion;
    # run the normal-order reducer to finish.
    return no_normalize(readback_term, bound)
