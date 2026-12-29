from datetime import time
from typing import Protocol

from ..market import Market
from ..models import Signal


class Strategy(Protocol):
    id: str
    tz: str
    entry_from: time
    entry_to: time
    flat_at: time

    def signal(self, m: Market) -> Signal | None: ...
    def should_exit(self, m: Market, side: int) -> bool: ...


def all_strategies() -> list[Strategy]:
    from .asia_sweep import AsiaSweep
    from .ema_trend import EmaTrend
    from .orb import Orb
    from .pullback import Pullback
    from .squeeze import Squeeze
    from .zone import Zone
    return [EmaTrend(), Pullback(), Squeeze(), Zone(), AsiaSweep(), Orb()]
