from ..models import Signal
from .base import Base, swing_stop


class Squeeze(Base):
    id = "squeeze"

    def signal(self, m):
        e13, e21, e50, atr = m.ema(13), m.ema(21), m.ema(50), m.atr
        if e50[-1] is None or atr[-1] is None:
            return None
        squeezed = any(e13[i] is not None and e21[i] is not None and atr[i] is not None and abs(e13[i] - e21[i]) <= 0.1 * atr[i]
                       for i in range(-min(12, len(m.bars)), 0))
        if not squeezed:
            return None
        bar = m.bars[-1]
        if e21[-1] > e50[-1] and bar.low <= e50[-1] < bar.close:
            side = 1
        elif e21[-1] < e50[-1] and bar.high >= e50[-1] > bar.close:
            side = -1
        else:
            return None
        return Signal(side, swing_stop(m, side, atr[-1]), target_usd=5.0)
