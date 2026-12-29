from .models import Bar

EMAS = (13, 21, 50, 200)
ATR = 14


class Market:
    """Builds M5 bars from closed M1 bars and keeps indicators beside them."""

    def __init__(self):
        self.bars: list[Bar] = []
        self.atr: list[float | None] = []
        self._emas: dict[int, list[float | None]] = {n: [] for n in EMAS}
        self._part: list[Bar] = []
        self._tr: list[float] = []
        self._last = -1

    def ema(self, n: int) -> list[float | None]:
        return self._emas[n]

    def add(self, m1: Bar) -> bool:
        if m1.time <= self._last:
            return False
        self._last = m1.time
        done = False
        slot = m1.time - m1.time % 300
        if self._part and self._part[0].time - self._part[0].time % 300 != slot:
            self._close()
            done = True
        self._part.append(m1)
        # ponytail: one M5 per call; after a gap the next slot closes on a later M1.
        if not done and m1.time % 300 == 240:
            self._close()
            done = True
        return done

    def _close(self) -> None:
        part, self._part = self._part, []
        bar = Bar(part[0].time - part[0].time % 300, part[0].open, max(b.high for b in part), min(b.low for b in part), part[-1].close, part[-1].spread)
        previous = self.bars[-1].close if self.bars else bar.open
        self.bars.append(bar)
        true_range = max(bar.high - bar.low, abs(bar.high - previous), abs(bar.low - previous))
        count = len(self.bars)
        if count < ATR:
            self._tr.append(true_range)
            self.atr.append(None)
        elif count == ATR:
            self.atr.append((sum(self._tr) + true_range) / ATR)
        else:
            self.atr.append((self.atr[-1] * (ATR - 1) + true_range) / ATR)
        for n, values in self._emas.items():
            if count < n:
                values.append(None)
            elif count == n:
                values.append(sum(b.close for b in self.bars) / n)
            else:
                values.append(values[-1] + (bar.close - values[-1]) * 2 / (n + 1))
