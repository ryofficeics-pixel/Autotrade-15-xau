from datetime import time

from ..models import Signal
from .base_london import London


class AsiaSweep(London):
    id = "asia_sweep"
    entry_from = time(7)

    def signal(self, m):
        if not m.bars:
            return None
        rows = self.today(m)
        asia = [m.bars[i] for i, at in rows if at < time(7)]
        if not asia:
            return None
        low, high = min(b.low for b in asia), max(b.high for b in asia)
        later = [i for i, at in rows if at >= time(7)]
        found = [s for s in (self._side(m, later, 1, low, high), self._side(m, later, -1, high, low)) if s]
        return found[0] if found else None

    def _side(self, m, indexes, side, level, other):
        """A sweep episode starts when price pierces the level and ends at the first close back inside."""
        start = extreme = None
        for i in indexes:
            bar = m.bars[i]
            tip = bar.low if side == 1 else bar.high
            if start is None:
                if m.atr[i] is None or side * (tip - level) > -0.1 * m.atr[i]:
                    continue
                start, extreme = i, tip
            extreme = min(extreme, tip) if side == 1 else max(extreme, tip)
            if side * (bar.close - level) > 0 and side * (other - bar.close) > 0:
                if i == indexes[-1] and i - start <= 2:
                    return Signal(side, extreme - side * 0.1 * m.atr[i], target_r=2.0)
                start = None
        return None
