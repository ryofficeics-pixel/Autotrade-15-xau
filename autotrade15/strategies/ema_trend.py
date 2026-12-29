from ..models import Signal
from .base import Base


def trend(m, i) -> int:
    fast, mid, slow = m.ema(21)[i], m.ema(50)[i], m.ema(200)[i]
    if slow is None:
        return 0
    if fast > mid and fast > slow:
        return 1
    return -1 if fast < mid and fast < slow else 0


class EmaTrend(Base):
    id = "ema_trend"

    def signal(self, m):
        if len(m.bars) < 2 or m.atr[-1] is None or m.ema(200)[-2] is None:
            return None
        side = trend(m, -1)
        if not side or trend(m, -2) == side:
            return None
        return Signal(side, m.bars[-1].close - side * 2 * m.atr[-1])

    def should_exit(self, m, side):
        return trend(m, -1) != side
