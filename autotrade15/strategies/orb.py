from datetime import time

from ..models import Signal
from .base_london import London


class Orb(London):
    id = "orb"
    entry_from = time(8, 30)

    def signal(self, m):
        if not m.bars:
            return None
        rows = self.today(m)
        opening = [m.bars[i] for i, at in rows if time(8) <= at < time(8, 30)]
        if not opening:
            return None
        low, high = min(b.low for b in opening), max(b.high for b in opening)
        for i, at in rows:
            if at < time(8, 30) or m.atr[i] is None:
                continue
            close, buffer = m.bars[i].close, 0.1 * m.atr[i]
            side = 1 if close > high + buffer else -1 if close < low - buffer else 0
            if side:
                return Signal(side, low if side == 1 else high, target_r=2.0) if i == len(m.bars) - 1 else None
        return None
