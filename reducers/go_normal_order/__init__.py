"""Go normal-order reducer — Python wrapper.

The reducer is implemented in Go at reduce.go and runs via the Go toolchain.
This module builds the binary once per process (cached), passes the term as
pretty-printed source on stdin, and receives the canonical de Bruijn string
on stdout.

Returns the canonical de Bruijn string directly (not a Term), so the harness
uses the result as-is rather than passing it through to_debruijn_str().
"""
from __future__ import annotations

import atexit
import subprocess
import tempfile
from pathlib import Path

from tools.pretty import pretty
from tools.stepbound import StepBound, StepBoundExceeded
from tools.terms import Term

_PKG_DIR = Path(__file__).parent
_SOURCE = _PKG_DIR / "reduce.go"
_BINARY: Path | None = None
_BUILD_DIR: tempfile.TemporaryDirectory[str] | None = None


def _cleanup_build_dir() -> None:
    """Remove the cached Go reducer build directory, if one exists."""
    global _BINARY, _BUILD_DIR
    if _BUILD_DIR is not None:
        _BUILD_DIR.cleanup()
    _BINARY = None
    _BUILD_DIR = None


atexit.register(_cleanup_build_dir)


def _ensure_binary() -> Path:
    """Build the Go reducer once per process and cache the binary path."""
    global _BINARY, _BUILD_DIR
    if _BINARY is not None and _BINARY.exists():
        return _BINARY
    _cleanup_build_dir()
    build_dir = tempfile.TemporaryDirectory(prefix="lck-go-")
    tmp = Path(build_dir.name)
    binary = tmp / "reduce"
    try:
        result = subprocess.run(
            ["go", "build", "-o", str(binary), "."],
            cwd=str(_PKG_DIR),
            capture_output=True,
            text=True,
            timeout=60,
        )
    except FileNotFoundError as exc:
        build_dir.cleanup()
        raise RuntimeError(
            "Go toolchain ('go') not found on PATH; install Go to run the "
            "go_normal_order reducer"
        ) from exc
    if result.returncode != 0:
        build_dir.cleanup()
        raise RuntimeError(
            f"go build failed for go_normal_order reducer: {result.stderr.strip()}"
        )
    _BUILD_DIR = build_dir
    _BINARY = binary
    return binary


def normalize(term: Term, bound: StepBound) -> str:
    """Reduce term using the Go normal-order reducer.

    Returns the canonical de Bruijn string directly (not a Term).
    """
    binary = _ensure_binary()
    source = pretty(term)
    result = subprocess.run(
        [str(binary), str(bound.max_steps)],
        input=source,
        capture_output=True,
        text=True,
        timeout=30,
    )
    if result.returncode == 1:
        raise RuntimeError(f"Go reducer parse error: {result.stderr.strip()}")
    if result.returncode == 2:
        raise StepBoundExceeded(result.stderr.strip())
    if result.returncode != 0:
        raise RuntimeError(
            f"Go reducer exited {result.returncode}: {result.stderr.strip()}"
        )
    return result.stdout.strip()
