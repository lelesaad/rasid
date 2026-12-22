"""Cost and latency arithmetic (notebook: Day 1, Lab 1)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Cost:
    daily: float
    per_thousand: float
    monthly: float


def cost(daily_requests: int, input_tokens: int, output_tokens: int,
         price_in: float, price_out: float, days: int) -> Cost:
    """Prices are in dollars per million tokens."""
    per_request = (input_tokens * price_in + output_tokens * price_out) / 1_000_000
    return Cost(per_request * daily_requests, per_request * 1000, per_request * daily_requests * days)


@dataclass(frozen=True)
class Load:
    writing_time: float
    latency: float
    peak_requests: float
    requests_per_second: float


def load(daily_requests: int, output_tokens: int, ttft: float,
         tokens_per_second: float, peak_percent: float) -> Load:
    """Seconds per reply, and the request rate if `peak_percent` of the day lands in one hour."""
    writing = output_tokens / tokens_per_second
    peak = daily_requests * peak_percent / 100
    return Load(writing, ttft + writing, peak, peak / 3600)
