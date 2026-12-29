import math
from datetime import datetime
from zoneinfo import ZoneInfo

from .clock import local
from .costs import Costs
from .market import Market
from .models import Bar, Signal
from .store import Position, Store

LOT_STEP = 0.01
MAX_ENTRY_DELAY = 300  # a signal older than this is not filled (weekend, feed gap)
MIN_STOP_COSTS = 5


class Engine:
    """Paper fills. Bars are arguments, so backtest and live run the same code. Never talks to a broker."""

    def __init__(self, store: Store, strategies, costs: Costs, capital: float = 400.0, risk: float = 0.01):
        self.store, self.strategies, self.costs = store, strategies, costs
        self.capital, self.risk = capital, risk
        self.market = Market()
        self._open = {s.id: store.open_position(s.id) for s in strategies}
        self._entries: dict[str, tuple[Signal, int]] = {}
        self._exits: set[str] = set()

    def equity(self, strategy_id: str) -> float:
        return self.capital + self.store.closed_pnl(strategy_id)

    def on_bar(self, m1: Bar, allow_entry: bool = True, manage: bool = True) -> None:
        if manage:
            for s in self.strategies:
                self._fill_entry(s, m1, allow_entry)
                self._manage(s, m1)
        if not self.market.add(m1):
            return
        closed = self.market.bars[-1].time + 300
        for s in self.strategies:
            position = self._open[s.id]
            if position:
                if manage and s.should_exit(self.market, position.side):
                    self._exits.add(s.id)
                continue
            if not allow_entry:
                continue
            now = local(closed, s.tz)
            if not s.entry_from <= now.time() < s.entry_to or self.store.traded_on(s.id, now.date().isoformat()):
                continue
            signal = s.signal(self.market)
            if signal:
                self._entries[s.id] = (signal, closed)

    def _fill_entry(self, s, bar: Bar, allow_entry: bool) -> None:
        pending = self._entries.pop(s.id, None)
        if not pending or not allow_entry:
            return
        signal, closed = pending
        if bar.time - closed > MAX_ENTRY_DELAY or self._open[s.id]:
            return
        side, spread, slip = signal.side, self.costs.spread(bar), self.costs.slip
        price = bar.open + (spread if side == 1 else 0)
        entry = price + side * slip
        distance = side * (entry - signal.stop)
        target = None
        if signal.target_r is not None:
            target = entry + side * signal.target_r * distance
        elif signal.target_usd is not None:
            target = entry + side * signal.target_usd
        if side * (price - signal.stop) <= 0 or (target is not None and side * (target - price) <= 0):
            return self.store.log(bar.time, "PAST_LEVEL", s.id)
        if distance < MIN_STOP_COSTS * self.costs.round_trip_per_oz(bar):
            return self.store.log(bar.time, "COST_SKIP", s.id)
        per_lot = self.costs.oz_per_lot * distance + self.costs.commission_per_lot
        lots = math.floor(self.equity(s.id) * self.risk / per_lot / LOT_STEP + 1e-9) * LOT_STEP
        if lots < LOT_STEP:
            return self.store.log(bar.time, "MIN_LOT", s.id)
        day = local(closed, s.tz).date().isoformat()
        position = Position(None, s.id, side, day, "OPEN", round(lots, 2), entry, signal.stop, target, bar.time, cost_r=self.costs.round_trip_per_oz(bar) / distance)
        self.store.save(position)
        self._open[s.id] = position

    def _manage(self, s, bar: Bar) -> None:
        position = self._open[s.id]
        if not position:
            return
        side, spread = position.side, self.costs.spread(bar)
        # A long closes on the bid bar, a short on the ask.
        offset = 0 if side == 1 else spread
        opening, high, low = bar.open + offset, bar.high + offset, bar.low + offset
        flat = datetime.combine(datetime.fromisoformat(position.day).date(), s.flat_at, ZoneInfo(s.tz)).timestamp()
        if bar.time >= flat:
            return self._close(position, bar, opening, "TIME")
        if s.id in self._exits:
            return self._close(position, bar, opening, "SIGNAL")
        worst, best = (low, high) if side == 1 else (high, low)
        if side * (worst - position.stop) <= 0:
            gapped = side * (opening - position.stop) <= 0
            return self._close(position, bar, opening if gapped else position.stop, "STOP")
        if position.target is not None and side * (best - position.target) >= 0:
            return self._close(position, bar, position.target, "TARGET")

    def _close(self, position: Position, bar: Bar, price: float, reason: str) -> None:
        lots, oz = position.lots, self.costs.oz_per_lot
        position.exit_price = price - position.side * self.costs.slip
        position.pnl = position.side * (position.exit_price - position.entry) * lots * oz - self.costs.commission_per_lot * lots
        position.r = position.pnl / (lots * oz * abs(position.entry - position.stop))
        position.status, position.closed_at, position.exit_reason = "CLOSED", bar.time, reason
        self.store.save(position)
        self._open[position.strategy] = None
        self._exits.discard(position.strategy)
