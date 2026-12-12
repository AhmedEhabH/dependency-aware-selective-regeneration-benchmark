"""Actual cost counters, kept separate from N (=scope-review decisions)."""
from __future__ import annotations

from dataclasses import dataclass

from .contracts import StopGate


@dataclass(frozen=True, slots=True)
class ActualUsage:
    n_scope_decisions: int
    coder_calls: int
    embedding_calls: int
    other_model_calls: int
    http_attempts: int
    retrieval_calls: int
    tool_calls: int
    input_uncached_tokens: int
    input_cached_tokens: int
    output_tokens: int
    api_cost_usd: float
    retrieval_compute_usd: float
    index_setup_amortized_usd: float
    index_update_usd: float
    elapsed_s: float

    @property
    def actual_model_calls(self) -> int:
        return self.coder_calls + self.embedding_calls + self.other_model_calls

    def static_check(self) -> None:
        integer_names = (
            "n_scope_decisions", "coder_calls", "embedding_calls", "other_model_calls",
            "http_attempts", "retrieval_calls", "tool_calls", "input_uncached_tokens",
            "input_cached_tokens", "output_tokens",
        )
        for name in integer_names:
            v = getattr(self, name)
            if type(v) is not int or v < 0:
                raise StopGate(f"negative/non-integer usage: {name}")
        if self.n_scope_decisions not in (1, 2, 3):
            raise StopGate("N must be 1, 2 or 3; not an API call count")
        if self.http_attempts < self.actual_model_calls:
            raise StopGate("attempt count cannot be smaller than actual model calls")
        for name in (
            "api_cost_usd", "retrieval_compute_usd", "index_setup_amortized_usd",
            "index_update_usd", "elapsed_s",
        ):
            v = getattr(self, name)
            if not isinstance(v, (int, float)) or v < 0 or v != v or v == float("inf"):
                raise StopGate(f"invalid numeric accounting: {name}")
