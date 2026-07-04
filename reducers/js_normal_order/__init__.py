"""JS normal-order reducer — Python wrapper.

The reducer is implemented in JavaScript at reduce.js and runs via Node.js.
This module shells out, passing the term as pretty-printed source on stdin
and receiving the canonical de Bruijn string on stdout.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from tools.pretty import pretty
from tools.stepbound import StepBound, StepBoundExceeded
from tools.terms import Term

_REDUCER_JS = Path(__file__).parent / "reduce.js"


def normalize(term: Term, bound: StepBound) -> str:
    """Reduce term using the JS normal-order reducer.

    Returns the canonical de Bruijn string directly (not a Term),
    so the harness should use the result as-is rather than passing
    it through to_debruijn_str().
    """
    source = pretty(term)
    try:
        result = subprocess.run(
            ["node", str(_REDUCER_JS), str(bound.max_steps)],
            input=source,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(
            "Node.js executable ('node') not found on PATH; install Node.js "
            "to run the js_normal_order reducer"
        ) from exc
    if result.returncode == 1:
        raise RuntimeError(f"JS reducer parse error: {result.stderr.strip()}")
    if result.returncode == 2:
        raise StepBoundExceeded(result.stderr.strip())
    if result.returncode != 0:
        raise RuntimeError(
            f"JS reducer exited {result.returncode}: {result.stderr.strip()}"
        )
    return result.stdout.strip()
