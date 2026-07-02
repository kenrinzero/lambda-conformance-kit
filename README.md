# Lambda Conformance Kit

Lambda Conformance Kit is a language-agnostic conformance corpus for the untyped lambda calculus. Its goal is simple and rigorous: make independent reducers agree on the same canonical normal form for every corpus term.

The project is built around differential testing. Instead of asking a human to judge whether an implementation is correct, it treats multiple reducer implementations as independent oracles. A term is accepted only when all of them normalize it to the same de Bruijn canonical form.

## What this project is

This repository contains three connected pieces:

- A portable corpus of lambda terms in `corpus/`, each paired with an expected normal form in `*.nf`.
- A set of independent reducers in `reducers/`, each implementing a different evaluation strategy or abstract machine.
- A small shared harness in `canonical/`, `tools/`, and `tests/` that parses terms, canonicalizes results, enforces step bounds, and checks that all reducers agree.

The result is a practical artifact for checking semantics across languages and reduction strategies without relying on a single implementation as the authority.

## Current status

The project is feature-complete and in maintenance mode. The current snapshot includes:

- 71 closed corpus terms
- 71 generated/recorded canonical normal forms
- 11 reducers spanning Python, JavaScript, and Go
- A full differential test gate via `make test`

## Repository layout

```text
lambda-conformance-kit/
├── AGENTS.md                 # Project-specific agent guidance
├── Makefile                  # `make setup` / `make test`
├── pyproject.toml            # Packaging metadata and pytest configuration
├── canonical/                # de Bruijn canonicalization
├── corpus/                   # Portable lambda terms and expected NFs
│   ├── booleans/
│   ├── church-numerals/
│   ├── combinators/
│   ├── lists/
│   ├── pairs/
│   ├── recursive/
│   └── stress/
├── reducers/                 # Independent evaluators and abstract machines
├── tests/                    # Differential corpus tests and reducer-specific tests
└── tools/                    # Parser, pretty-printer, step-bound logic, stress helpers
```

## Quick start

The full gate depends on Python 3.10+, Node.js, and Go because the repository includes both JavaScript and Go reducers.

```bash
make setup
make test
```

- `make setup` creates `.venv/` and installs `pytest`.
- `make test` runs the entire suite, including corpus replay across all registered reducers.

## Portable term format

Terms use a simple lambda-calculus syntax based on s-expressions:

```lisp
;; identity
(\x. x)

;; K combinator
(\x. \y. x)

;; S combinator
(\x. \y. \z. x z (y z))
```

A few syntax rules are important:

- Lambdas use `\` followed by an identifier and `.`.
- Application is written by juxtaposition: `f x y`.
- Abstractions extend as far right as possible, so `\x. x y` parses as `\x. (x y)`.
- A lambda used as an application argument must be parenthesized.
- Identifiers use the documented ASCII grammar and may contain letters, digits, underscores, hyphens, apostrophes, or question marks.

## Canonical normal form

Reducer outputs are translated to de Bruijn form before comparison. In de Bruijn notation, bound variables are replaced by natural-number indices where `0` is the innermost binder.

Example:

```text
K = \x. \y. x
=> (λ (λ 1))
```

The canonicalizer lives in `canonical/debruijn.py`. Two reducers that produce the same de Bruijn string are considered to agree on the same alpha-equivalence class of the normal form.

## How the test gate works

For every corpus term, the harness:

1. Parses the term from its `.lam` file.
2. Runs the term through each registered reducer.
3. Canonicalizes each reducer's result to de Bruijn form.
4. Verifies that all reducer outputs are identical.
5. Compares the shared result against the recorded `.nf` file.
6. Runs reducer-specific and parser-specific unit tests.

This process gives the project a strong, repeatable notion of correctness: semantic agreement across independent implementations.

## Step bounds and divergence

The default step bound is 10,000 reduction steps per `(term, reducer)` pair. Divergence is treated as a deterministic test failure rather than an unbounded computation.

Some stress terms can override the default with a leading header:

```lisp
;; step-bound: 50000
(\x. x)
```

Only leading comments are scanned for this header.

## Adding a corpus term

To add a new corpus term:

1. Copy an existing `.lam` file under `corpus/`.
2. Write the new term in the portable format.
3. Run `make test`.
4. If all reducers agree, record the canonical normal form in `<term>.nf`.

Do not hand-derive normal forms. The reducers produce them; agreement is the proof.

## Adding a reducer

To add a new reducer:

1. Create a new directory under `reducers/`.
2. Implement parsing, reduction, and de Bruijn output for that strategy or machine.
3. Register it in the harness (currently through the corpus test configuration).
4. Run `make test` and confirm that it reproduces the canonical normal form of the full existing corpus.

The project is intentionally flexible here. Reducers may be written in Python, JavaScript, Go, or another language as long as the harness can invoke them and compare their output.

## Current reducers

The current reducer set includes:

- `normal_order` — leftmost-outermost reduction to normal form
- `applicative_order` — call-by-value reduction
- `debruijn_machine` — environment-based machine over de Bruijn terms
- `ski` — combinator compilation with readback
- `krivine` — call-by-need Krivine machine
- `secd` — SECD abstract machine with explicit stack/environment/control/dump
- `explicit_substitution` — reduction with explicit substitution machinery
- `cbpv` — call-by-push-value reduction with thunk/force semantics
- `interaction_nets` — graph-rewriting reducer
- `js_normal_order` — standalone JavaScript implementation invoked through a subprocess wrapper
- `go_normal_order` — standalone Go implementation invoked through a subprocess wrapper

## Stress-term generation and ingestion

The repository also includes tooling for generated stress terms. The helpers in `tools/generate_stress.py` and `tools/ingest_stress.py` create and validate candidates that are closed, nontrivial, and unique in their canonical normal form. This reduces the chance of adding filler terms that do not meaningfully increase coverage.

## Contributing

A few conventions keep the corpus healthy:

- Keep corpus terms closed (no free variables) unless a test explicitly exercises open terms.
- Treat `.nf` files as generated artifacts, not hand-authored source.
- Prefer differential agreement over ad hoc reasoning when validating new reducers or terms.
- Keep the test gate green before considering a change complete.

## Built with assistance from

This project was developed with help from multiple AI coding agents and models, including:

- Kimi Code (Kimi-K2.7-Code)
- Codex (GPT-5.5)
- Poolside (Laguna-M.1)
- Reasonix (DeepSeek-V4-Pro)
- Copilot (MAI-Code-1-Flash)
- Antigravity (Gemini 3.5 Flash)
- Antigravity (Gemini 3.1 Pro)
- Cline (GLM-5.2)
- Crush (Qwen3.7-Max)
- Grok Build (Grok Build 0.1)
- MimoCode (MiMo-V2.5-Pro)
- OpenCode (KAT-Coder-Pro V2)

## License

This project is licensed under the MIT License.
