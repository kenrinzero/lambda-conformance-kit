"""Tests for the portable lambda-term parser."""
from __future__ import annotations

import pytest

from canonical.debruijn import to_debruijn_str
from tools.parse import ParseError, parse


def test_identifier_can_include_digits() -> None:
    assert to_debruijn_str(parse(r"(\x1. x1)")) == "(λ 0)"


def test_identifier_can_start_with_underscore() -> None:
    assert to_debruijn_str(parse(r"(\_v0. _v0)")) == "(λ 0)"


def test_identifier_can_include_underscore() -> None:
    assert to_debruijn_str(parse(r"(\foo_bar. foo_bar)")) == "(λ 0)"


def test_identifier_rejects_unicode_letters() -> None:
    with pytest.raises(ParseError):
        parse("(\\\u00e9. \u00e9)")
