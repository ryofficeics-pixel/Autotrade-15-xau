from datetime import datetime, timezone

from autotrade15.models import Bar


def epoch(y, m, d, h, mi=0):
    return int(datetime(y, m, d, h, mi, tzinfo=timezone.utc).timestamp())


def bar(time, close, spread=0.1, open=None, high=None, low=None):
    o = close if open is None else open
    return Bar(time, o, max(o, close) if high is None else high, min(o, close) if low is None else low, close, spread)


def minute_bars(start, closes, spread=0.1):
    return [bar(start + 60 * i, c, spread) for i, c in enumerate(closes)]


def feed_m5_closes(closes):
    from autotrade15.market import Market
    market = Market()
    for i, close in enumerate(closes):
        for minute in range(5):
            market.add(bar(i * 300 + minute * 60, close))
    return market


class FakeMarket:
    def __init__(self, bars, atr=1.0, emas=None):
        self.bars = bars
        self.atr = atr if isinstance(atr, list) else [atr] * len(bars)
        self._emas = {n: v if isinstance(v, list) else [v] * len(bars) for n, v in (emas or {}).items()}

    def ema(self, n):
        return self._emas[n]
