from types import SimpleNamespace

from conftest import epoch

OFFSET = 2 * 3600  # ny+7 in early March 2026
START = epoch(2026, 3, 3, 8)


class FakeMt5:
    TIMEFRAME_M1, COPY_TICKS_INFO = 1, 2

    def __init__(self, symbol="XAUUSD", offset=OFFSET):
        self.symbol, self.offset = symbol, offset
        self.rates, self.down = [], False
        self.now = START
        self.ticks = []

    def add(self, close=2000.0, low=None, n=1):
        """Append M1 bars; the last one is still forming."""
        for _ in range(n):
            t = START + 60 * len(self.rates)
            self.rates.append(dict(time=t + self.offset, open=close, high=close, low=close if low is None else low, close=close, spread=30))
            self.now = t + 5

    def initialize(self, *args, **kwargs):
        return not self.down

    def shutdown(self):
        pass

    def last_error(self):
        return (-1, "terminal not running")

    def symbol_info(self, name):
        return SimpleNamespace(point=0.01) if name == self.symbol else None

    def symbols_get(self):
        return [SimpleNamespace(name=n) for n in ("EURUSD", self.symbol)]

    def symbol_select(self, name, enable):
        return True

    def copy_rates_from_pos(self, symbol, timeframe, start, count):
        if self.down:
            return None
        end = len(self.rates) - start
        return self.rates[max(end - count, 0):max(end, 0)]

    def symbol_info_tick(self, name):
        return None if self.down else SimpleNamespace(time=self.now + self.offset)

    def copy_ticks_range(self, symbol, date_from, date_to, flags):
        return [t for t in self.ticks if date_from.timestamp() <= t["time"] < date_to.timestamp()]
