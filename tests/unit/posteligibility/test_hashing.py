"""Tests for hashing primitives (B01 foundation)."""
from __future__ import annotations

from benchmark.posteligibility.hashing import (
    canonical_json,
    canonical_sha256,
    membership_sha256,
    text_sha256,
)


def test_canonical_json_sorted_keys() -> None:
    a = canonical_json({"b": 1, "a": 2})
    b = canonical_json({"a": 2, "b": 1})
    assert a == b
    assert a == '{"a":2,"b":1}'


def test_canonical_sha256_is_deterministic() -> None:
    assert canonical_sha256({"x": [1, 2], "y": "z"}) == canonical_sha256({"y": "z", "x": [1, 2]})


def test_canonical_sha256_sensitive_to_value() -> None:
    assert canonical_sha256({"a": 1}) != canonical_sha256({"a": 2})


def test_text_sha256() -> None:
    assert len(text_sha256("hello")) == 64
    assert text_sha256("hello") == text_sha256("hello")


def test_membership_sha256_order_independent() -> None:
    assert membership_sha256(["b", "a", "a"]) == membership_sha256(["a", "b"])
