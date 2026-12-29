from ..models import Signal
from .base import Base, swing_stop


class Pullback(Base):
    id = "pullback"

    def signal(self, m):
        fast, mid, slow, atr = m.ema(21)[-1], m.ema(50)[-1], m.ema(200)[-1], m.atr[-1]
        if slow is None or atr is None:
            return None
        bar = m.bars[-1]
        if fast > mid > slow and bar.low <= mid < bar.close and bar.close > bar.open:
            side = 1
        elif fast < mid < slow and bar.high >= mid > bar.close and bar.close < bar.open:
            side = -1
        else:
            return None
        return Signal(side, swing_stop(m, side, atr), target_r=2.0)
