> **Managed under atelier.** Before starting, read:
> 1. `/mnt/c/Users/kenrin/Project/.atelier/CHARTER.md` (Windows:
>    `C:\Users\kenrin\Project\.atelier\CHARTER.md`)
> 2. The current week log in `/mnt/c/Users/kenrin/Project/.atelier/logs/`
> 3. This project's brief + log at
>    `/mnt/c/Users/kenrin/Project/.atelier/projects/coding/lambda-conformance-kit/`
>
> Clock out per the charter when done.

<!-- Project-specific instructions below this line. -->

## Lambda Conformance Kit — Agent Notes

A language-agnostic conformance corpus for the untyped lambda calculus. Correctness is by differential testing: every reducer must agree on the same de Bruijn canonical normal form for every corpus term.

### Quick start

```bash
make test
```

Requires Python 3, Node.js, Go, and `pytest`; run `make setup` to create `.venv`
and install the Python test dependency. Node and `go` must already be on `PATH`.

### How to add a corpus term

1. Pick a category under `corpus/` (e.g. `corpus/church-numerals/`).
2. Copy an existing `.lam` file.
3. Write the term in the portable s-expression format (see `README.md`).
4. Run `make test`. If all reducers agree, the harness will report the canonical NF.
5. Write that NF to `<term>.nf`.

Do not hand-derive the normal form. The reducers produce it; agreement is the proof.

### How to add a stress term

Stress terms live in `corpus/stress/`. They are generated, not hand-written, and must pass the same differential gate as curated terms.

1. The project is in maintained mode. Do not add more stress terms unless there is a specific coverage goal.
2. Run the generator with module invocation, e.g. `.venv/bin/python -m tools.generate_stress --strategy seed-application ...`. Keep staging output outside `corpus/`; accepted terms are the only `*.lam` files that should land there.
3. Normalize each candidate with the fastest reducer (de Bruijn machine) and skip any whose de Bruijn NF is already present in `corpus/**/*.nf`.
4. Prefer the ingestion helper: `.venv/bin/python -m tools.ingest_stress <staging-dir>`. It checks closure, NF uniqueness, triviality, reducer agreement, and candidate `;; step-bound: N` headers.
5. If a term needs more than 10,000 steps, add `;; step-bound: N` as a leading comment in the candidate `.lam` file before ingestion.
6. Write the accepted term to `corpus/stress/<name>.lam` and its NF to `corpus/stress/<name>.nf`.
7. Run `make test`. It must remain green.

Stop adding stress terms when the unique-NF yield drops to filler (trivial numerals, pure variables, or repeated shapes). At that point, flag the project as ready to move from `active` to `maintained`.

### How to add a reducer

1. Create `reducers/<name>/`.
2. Implement parsing, reduction, and de Bruijn output. Suggested chunk order: parser → core → readback (if needed) → corpus replay.
3. Register the reducer in `tests/test_corpus.py` (`REDUCERS` for Python AST reducers, `RAW_REDUCERS` for subprocess reducers emitting de Bruijn strings).
4. Run `make test`. A reducer is accepted only when it reproduces the canonical NF of the entire existing corpus.

### Conventions

- Corpus terms should be closed (no free variables).
- `.nf` files are generated, not hand-written.
- The default step bound is 10,000 steps per `(term, reducer)` pair; divergence is a deterministic failure.
- Keep the bootstrap intact. Do not open new reducer work until `make test` is green.

### Files to know

- `README.md` — project overview, term format, and workflows.
- `Makefile` — `make test` is the only gate.
