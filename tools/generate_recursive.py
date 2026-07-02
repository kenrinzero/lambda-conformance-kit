"""Generator for accepted bounded recursive-function corpus terms.

Builds factorial, fibonacci, and ackermann terms from standard lambda-calculus
encodings. Run directly to regenerate the accepted recursive corpus files.
"""
from __future__ import annotations

from pathlib import Path

from tools.terms import App, Lam, Term, Var
from tools.pretty import pretty


def v(name: str) -> Term:
    return Var(name)


def lam(name: str, body: Term) -> Term:
    return Lam(name, body)


def app(*terms: Term) -> Term:
    result = terms[0]
    for t in terms[1:]:
        result = App(result, t)
    return result


def church(n: int) -> Term:
    """Church numeral for n."""
    body: Term = v("x")
    for _ in range(n):
        body = app(v("f"), body)
    return lam("f", lam("x", body))


# Standard combinators / encodings (named for readability in generated source)
true_ = lam("t", lam("f", v("t")))
false_ = lam("t", lam("f", v("f")))
pair = lam("a", lam("b", lam("s", app(v("s"), v("a"), v("b")))))
fst = lam("p", app(v("p"), true_))
snd = lam("p", app(v("p"), false_))
succ = lam("n", lam("f", lam("x", app(v("f"), app(v("n"), v("f"), v("x"))))))
pred = lam(
    "n",
    lam(
        "f",
        lam(
            "x",
            app(
                v("n"),
                lam("g", lam("h", app(v("h"), app(v("g"), v("f"))))),
                lam("u", v("x")),
                lam("u", v("u")),
            ),
        ),
    ),
)
add = lam(
    "m",
    lam(
        "n",
        lam("f", lam("x", app(v("m"), v("f"), app(v("n"), v("f"), v("x"))))),
    ),
)
mult = lam(
    "m",
    lam(
        "n",
        lam("f", lam("x", app(v("m"), app(v("n"), v("f")), v("x")))),
    ),
)
is_zero = lam("n", app(v("n"), lam("x", false_), true_))
one = app(succ, church(0))

# Z combinator (call-by-value fixed point)
z = lam(
    "f",
    app(
        lam("x", app(v("f"), lam("v", app(v("x"), v("x"), v("v"))))),
        lam("x", app(v("f"), lam("v", app(v("x"), v("x"), v("v"))))),
    ),
)


def factorial_term(n: int) -> Term:
    """factorial(n) using iteration on pairs."""
    step = lam(
        "p",
        app(
            pair,
            app(succ, app(fst, v("p"))),
            app(mult, app(snd, v("p")), app(succ, app(fst, v("p")))),
        ),
    )
    factorial = lam("n", app(snd, app(v("n"), step, app(pair, church(0), one))))
    return app(factorial, church(n))


def fibonacci_term(n: int) -> Term:
    """fibonacci(n) using iteration on pairs."""
    step = lam(
        "p",
        app(
            pair,
            app(snd, v("p")),
            app(add, app(fst, v("p")), app(snd, v("p"))),
        ),
    )
    fib = lam("n", app(fst, app(v("n"), step, app(pair, church(0), one))))
    return app(fib, church(n))


def ackermann_term(m: int, n: int) -> Term:
    """ackermann(m, n) using the Z combinator."""
    ack_core = lam(
        "ack",
        lam(
            "m",
            lam(
                "n",
                app(
                    is_zero,
                    v("m"),
                    app(succ, v("n")),
                    app(
                        is_zero,
                        v("n"),
                        app(v("ack"), app(pred, v("m")), one),
                        app(
                            v("ack"),
                            app(pred, v("m")),
                            app(v("ack"), v("m"), app(pred, v("n"))),
                        ),
                    ),
                ),
            ),
        ),
    )
    ack = app(z, ack_core)
    return app(ack, church(m), church(n))


def write_term(path: Path, term: Term, comment: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f";; {comment}\n{pretty(term)}\n")


def main() -> None:
    root = Path(__file__).parent.parent / "corpus"
    write_term(root / "recursive" / "factorial_three.lam", factorial_term(3), "factorial 3 = 6")
    write_term(root / "recursive" / "fibonacci_five.lam", fibonacci_term(5), "fibonacci 5 = 5")


if __name__ == "__main__":
    main()
