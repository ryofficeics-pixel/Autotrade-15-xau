from ..models import Bar, Signal
from .base import Base

LOOKBACK, MAX_AGE, WING = 120, 48, 3


def flip(b: Bar) -> Bar:
    return Bar(b.time, -b.open, -b.low, -b.high, -b.close, b.spread)


def retest(bars, atr):
    """Long side: the zone low when the last bar is the first touch of a live zone, else None."""
    swings = [p for p in range(WING, len(bars) - WING)
              if bars[p].high > max(b.high for b in bars[p - WING:p]) and bars[p].high > max(b.high for b in bars[p + 1:p + WING + 1])]
    zone = None  # (index of the zone candle, index of the break bar)
    used = set()
    last = len(bars) - 1
    for t in range(1, len(bars)):
        if zone:
            candle, born = bars[zone[0]], zone[1]
            if t - born > MAX_AGE or bars[t].close < candle.low:
                zone = None
            elif bars[t].low <= candle.high:
                if t == last:
                    return candle.low
                zone = None
        for k in (1, 2, 3):
            start = t - k + 1
            if start < 1 or atr[start - 1] is None or bars[t].close - bars[start].open < 1.5 * atr[start - 1]:
                continue
            level = next((bars[p].high for p in reversed(swings) if p + WING < start), None)
            if level is None or not bars[start - 1].close <= level < bars[t].close:
                continue
            index = next((i for i in range(start - 1, max(start - 11, -1), -1) if bars[i].close < bars[i].open), None)
            if index is not None and index not in used:
                zone = (index, t)
                used.add(index)
            break
    return None


class Zone(Base):
    id = "zone"

    def signal(self, m):
        atr = m.atr[-LOOKBACK:]
        bars = m.bars[-LOOKBACK:]
        if not bars or atr[-1] is None:
            return None
        for side in (1, -1):
            low = retest(bars if side == 1 else [flip(b) for b in bars], atr)
            if low is not None:
                return Signal(side, side * (low - 0.1 * atr[-1]), target_r=3.0)
        return None
