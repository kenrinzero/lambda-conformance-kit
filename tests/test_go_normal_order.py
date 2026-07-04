"""Regression tests for the Go normal-order reducer wrapper."""
from __future__ import annotations

import subprocess
from pathlib import Path

import reducers.go_normal_order as go_wrapper


def test_go_build_directory_can_be_cleaned(monkeypatch) -> None:
    """The cached Go build directory must not be an untracked temp leak."""
    go_wrapper._cleanup_build_dir()

    def fake_run(args, **kwargs):
        binary = Path(args[3])
        binary.write_text("fake binary\n")
        return subprocess.CompletedProcess(args=args, returncode=0, stderr="")

    monkeypatch.setattr(go_wrapper.subprocess, "run", fake_run)

    binary = go_wrapper._ensure_binary()
    build_dir = binary.parent
    try:
        assert binary.exists()
        assert build_dir.exists()
    finally:
        go_wrapper._cleanup_build_dir()

    assert not build_dir.exists()
