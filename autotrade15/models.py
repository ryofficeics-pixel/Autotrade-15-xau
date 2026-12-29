from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Bar:
    """Bid bar. time = UTC epoch seconds of the bar open; spread in USD."""
    time: int
    open: float
    high: float
    low: float
    close: float
    spread: float


@dataclass(frozen=True, slots=True)
class Signal:
    side: int  # 1 long, -1 short
    stop: float
    target_r: float | None = None
    target_usd: float | None = None
