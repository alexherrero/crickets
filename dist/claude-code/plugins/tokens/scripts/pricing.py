#!/usr/bin/env python3
"""Pinned pricing table for Claude models (per MTok, USD).

ONE source of truth — Part C (status-line meter) imports this module rather than
maintaining a second table. To update pricing: edit PRICING here only.

Verified 2026-07-03 from the Anthropic pricing page (platform.claude.com/docs/en/about-claude/pricing).
cache_write_per_mtok = 5-minute TTL rate (1.25× input). A 1-hour cache write costs
2× input on every model (same page, read 2026-12-22), so it is computed from
input_per_mtok rather than stored; see cache_write_1h_tokens().
The Claude 5.x rows (opus-5-5, sonnet-5-5, haiku-5-5, fable-5-2) were added
2026-11-22 from the Claude API reference's current-models table (cached
2026-11-03); cache reads are its stated rates, cache writes 1.25× input.
Haiku 5.5's cache-read rate isn't stated there: it uses the reference's
general 0.1× input, and its prices hold for prompts up to 100K tokens.
The older rows stay so token-audit can price old transcripts.
claude-opus-5 ($5/$25, cache reads $0.50) and claude-fable-5-1 ($10/$50,
cache reads $0.25) were added 2026-12-04 from the same reference's
current-models table and model notes; both are still served, and agentm's
rollup listed them as unpriced. Cache writes 1.25x input, as above.
claude-sonnet-5 is $2/$10 input/output, cache writes $2.50 and cache reads
$0.20: the same reference (cached 2026-11-03) states these as its current
rates, so the earlier note that a $3/$15 rate would follow on 2026-09-01 is
retired.
claude-opus-5-6 and claude-sonnet-5-6 were added 2026-12-22 from the pricing
page: the same prices as their 5.5 versions.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_DATE_SUFFIX_RE = re.compile(r"-\d{8}$")
_CACHE_WRITE_1H_MULTIPLIER = 2.0


@dataclass(frozen=True)
class ModelPricing:
    input_per_mtok: float
    output_per_mtok: float
    cache_write_per_mtok: float
    cache_read_per_mtok: float


PRICING: dict[str, ModelPricing] = {
    "claude-opus-4-8": ModelPricing(
        input_per_mtok=5.00,
        output_per_mtok=25.00,
        cache_write_per_mtok=6.25,
        cache_read_per_mtok=0.50,
    ),
    "claude-sonnet-4-6": ModelPricing(
        input_per_mtok=3.00,
        output_per_mtok=15.00,
        cache_write_per_mtok=3.75,
        cache_read_per_mtok=0.30,
    ),
    "claude-haiku-4-5": ModelPricing(
        input_per_mtok=1.00,
        output_per_mtok=5.00,
        cache_write_per_mtok=1.25,
        cache_read_per_mtok=0.10,
    ),
    "claude-fable-5": ModelPricing(
        input_per_mtok=10.00,
        output_per_mtok=50.00,
        cache_write_per_mtok=12.50,
        cache_read_per_mtok=1.00,
    ),
    "claude-sonnet-5": ModelPricing(
        input_per_mtok=2.00,
        output_per_mtok=10.00,
        cache_write_per_mtok=2.50,
        cache_read_per_mtok=0.20,
    ),
    "claude-opus-5": ModelPricing(
        input_per_mtok=5.00,
        output_per_mtok=25.00,
        cache_write_per_mtok=6.25,
        cache_read_per_mtok=0.50,
    ),
    "claude-fable-5-1": ModelPricing(
        input_per_mtok=10.00,
        output_per_mtok=50.00,
        cache_write_per_mtok=12.50,
        cache_read_per_mtok=0.25,
    ),
    "claude-opus-5-5": ModelPricing(
        input_per_mtok=4.00,
        output_per_mtok=20.00,
        cache_write_per_mtok=5.00,
        cache_read_per_mtok=0.20,
    ),
    "claude-sonnet-5-5": ModelPricing(
        input_per_mtok=2.00,
        output_per_mtok=10.00,
        cache_write_per_mtok=2.50,
        cache_read_per_mtok=0.10,
    ),
    "claude-opus-5-6": ModelPricing(
        input_per_mtok=4.00,
        output_per_mtok=20.00,
        cache_write_per_mtok=5.00,
        cache_read_per_mtok=0.20,
    ),
    "claude-sonnet-5-6": ModelPricing(
        input_per_mtok=2.00,
        output_per_mtok=10.00,
        cache_write_per_mtok=2.50,
        cache_read_per_mtok=0.10,
    ),
    "claude-haiku-5-5": ModelPricing(
        input_per_mtok=0.10,
        output_per_mtok=0.50,
        cache_write_per_mtok=0.125,
        cache_read_per_mtok=0.01,
    ),
    "claude-fable-5-2": ModelPricing(
        input_per_mtok=8.00,
        output_per_mtok=40.00,
        cache_write_per_mtok=10.00,
        cache_read_per_mtok=0.20,
    ),
}


def lookup_pricing(model: str) -> ModelPricing | None:
    """Return ModelPricing for `model`, stripping a trailing `-YYYYMMDD` date
    suffix when the exact versioned ID is not listed explicitly."""
    p = PRICING.get(model)
    if p is not None:
        return p
    stripped = _DATE_SUFFIX_RE.sub("", model)
    if stripped != model:
        return PRICING.get(stripped)
    return None


def cache_write_1h_tokens(usage: dict) -> int:
    """The part of `cache_creation_input_tokens` written with a 1-hour lifetime.

    0 when the usage doesn't say (older transcripts and events), so those stay
    at the 5-minute rate. Never more than the cache-write total.
    """
    split = usage.get("cache_creation")
    if not isinstance(split, dict):
        return 0
    total = int(usage.get("cache_creation_input_tokens", 0) or 0)
    return max(0, min(int(split.get("ephemeral_1h_input_tokens", 0) or 0), total))


def cost_usd_or_none(usage: dict, model: str) -> float | None:
    """Return total cost in USD for one message's usage dict, or None when
    `model` has no pricing row (explicitly unpriced rather than $0)."""
    p = lookup_pricing(model)
    if p is None:
        return None
    it = int(usage.get("input_tokens", 0))
    cw = int(usage.get("cache_creation_input_tokens", 0))
    cw_1h = cache_write_1h_tokens(usage)
    cr = int(usage.get("cache_read_input_tokens", 0))
    ot = int(usage.get("output_tokens", 0))
    return (
        it * p.input_per_mtok / 1_000_000
        + (cw - cw_1h) * p.cache_write_per_mtok / 1_000_000
        + cw_1h * p.input_per_mtok * _CACHE_WRITE_1H_MULTIPLIER / 1_000_000
        + cr * p.cache_read_per_mtok / 1_000_000
        + ot * p.output_per_mtok / 1_000_000
    )


def cost_usd(usage: dict, model: str) -> float:
    """Return total cost in USD for one message's usage dict.

    Returns 0.0 and prints a WARNING for unknown models so the caller doesn't
    crash; the operator can add a row to PRICING.
    """
    cost = cost_usd_or_none(usage, model)
    if cost is None:
        import sys
        print(f"WARNING: unknown model {model!r} — priced at $0. Add a row to pricing.py.", file=sys.stderr)
        return 0.0
    return cost
