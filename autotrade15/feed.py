"""Read-only MT5 access. This module reads prices; it has no way to place a trade."""
import statistics
import time
from datetime import datetime, timedelta, timezone

from .clock import server_to_utc
from .models import Bar

CHUNK = 50_000
CLOCK_TOLERANCE = 120


class FeedError(Exception):
    pass


class Mt5Feed:
    def __init__(self, config, mt5=None, now=time.time):
        self.config, self.mt5, self.now = config, mt5, now
        self.point = None
        self._tick = None
        self._clock = None

    def connect(self) -> None:
        if self.mt5 is None:
            try:
                import MetaTrader5
            except ImportError as error:
                raise FeedError("MetaTrader5 package is not installed (Windows only)") from error
            self.mt5 = MetaTrader5
        args = (self.config.terminal_path,) if self.config.terminal_path else ()
        if not self.mt5.initialize(*args):
            raise FeedError(f"cannot reach MT5, is the terminal open and logged in? {self.mt5.last_error()}")
        info = self.mt5.symbol_info(self.config.symbol)
        if info is None or not self.mt5.symbol_select(self.config.symbol, True):
            gold = [s.name for s in self.mt5.symbols_get() or [] if "XAU" in s.name.upper() or "GOLD" in s.name.upper()]
            raise FeedError(f"symbol {self.config.symbol!r} not found. Gold symbols at your broker: {', '.join(gold) or 'none'}")
        self.point = info.point

    def _utc(self, ts) -> int:
        return server_to_utc(int(ts), self.config.server_time)

    def history(self, since: int | None, limit: int | None = None) -> list[Bar]:
        """Closed M1 bars, oldest first. Position 0 is the forming bar and is never read."""
        if self.point is None:
            self.connect()
        out: list[Bar] = []
        position, size = 1, 500 if since is not None else CHUNK
        while limit is None or len(out) < limit:
            count = size if limit is None else min(size, limit - len(out))
            rates = self.mt5.copy_rates_from_pos(self.config.symbol, self.mt5.TIMEFRAME_M1, position, count)
            if rates is None:
                if count > 1000:  # the terminal refuses more bars than it keeps
                    size = count // 2
                    continue
                if not out:
                    raise FeedError(f"MT5 returned no bars: {self.mt5.last_error()}")
                break
            bars = [Bar(self._utc(r["time"]), float(r["open"]), float(r["high"]), float(r["low"]), float(r["close"]), float(r["spread"]) * self.point) for r in rates]
            out = bars + out
            if len(bars) < count or (since is not None and bars[0].time <= since):
                break
            position += len(bars)
            size = min(CHUNK, size * 10)
        return out if since is None else [b for b in out if b.time > since]

    def hourly_spread(self, days: int = 30) -> dict[int, float]:
        """Median tick spread in USD per UTC hour (bar spreads can be too small)."""
        if self.point is None:
            self.connect()
        hours: dict[int, list[float]] = {}
        end = datetime.fromtimestamp(self.now(), timezone.utc) + timedelta(days=1)
        for back in range(days + 1, 0, -1):
            ticks = self.mt5.copy_ticks_range(self.config.symbol, end - timedelta(days=back), end - timedelta(days=back - 1), self.mt5.COPY_TICKS_INFO)
            if ticks is None:
                continue
            for tick in ticks[::20]:
                spread = float(tick["ask"]) - float(tick["bid"])
                if spread > 0:
                    hours.setdefault(self._utc(tick["time"]) // 3600 % 24, []).append(spread)
        return {hour: statistics.median(values) for hour, values in hours.items()}

    def clock_ok(self) -> bool | None:
        """True: ticks are current. False: ticks move but the time is off. None: cannot tell (market closed)."""
        tick = self.mt5.symbol_info_tick(self.config.symbol)
        if tick is None:
            return None
        moved = self._tick is not None and tick.time > self._tick
        self._tick = tick.time
        if abs(self.now() - self._utc(tick.time)) <= CLOCK_TOLERANCE:
            self._clock = True
        elif moved:
            self._clock = False
        elif self._clock is True:
            self._clock = None
        return self._clock
