from datetime import time

import pytest

from autotrade15.costs import Costs
from autotrade15.engine import Engine
from autotrade15.models import Signal
from autotrade15.store import Store
from conftest import bar, epoch

START = epoch(2026, 3, 3, 8)  # Tuesday


class Scripted:
    """Signals keyed by the index of the M5 bar that just closed."""
    tz = "UTC"
    entry_from, entry_to, flat_at = time(0), time(23, 59), time(23, 30)

    def __init__(self, signals, id="scripted", exit_on=None):
        self.id, self.signals, self.exit_on = id, signals, exit_on

    def signal(self, m):
        return self.signals.get(len(m.bars) - 1)

    def should_exit(self, m, side):
        return len(m.bars) - 1 == self.exit_on


def engine(signals, capital=10000.0, oz=100.0, **kw):
    store = Store(":memory:")
    return store, Engine(store, [Scripted(signals, **kw)], Costs({}, 0.05, 0, oz), capital, 0.01)


def m1(i, price=2000.0, high=None, low=None, open=None, start=START):
    return bar(start + 60 * i, price, 0.3, open=open, high=high, low=low)


def warm(e, start=START, price=2000.0):
    for i in range(5):
        e.on_bar(m1(i, price, start=start))


def long(stop=1990.0, **kw):
    return Signal(1, stop, **({"target_r": 2.0} | kw))


def test_long_entry_pays_spread_and_slip():
    store, e = engine({0: long()})
    warm(e)
    e.on_bar(m1(5))
    pos = store.trades()[0]
    assert pos.entry == pytest.approx(2000.35)
    assert pos.target == pytest.approx(2000.35 + 2 * 10.35)


def test_stop_wins_when_bar_touches_both():
    store, e = engine({0: long()})
    warm(e)
    e.on_bar(m1(5, high=2050, low=1980))
    pos = store.trades()[0]
    assert pos.exit_reason == "STOP" and pos.r < -0.99


def test_gap_through_stop_exits_at_open():
    store, e = engine({0: long()})
    warm(e)
    e.on_bar(m1(5))
    e.on_bar(m1(6, 1980))
    assert store.trades()[0].exit_price == pytest.approx(1979.95)


def test_target_pays_two_r_less_slip():
    store, e = engine({0: long()})
    warm(e)
    e.on_bar(m1(5))
    e.on_bar(m1(6, high=2030))
    pos = store.trades()[0]
    assert pos.exit_reason == "TARGET" and pos.exit_price == pytest.approx(2021.05 - 0.05)


def test_short_stop_is_hit_on_the_ask():
    store, e = engine({0: Signal(-1, 2010.0, target_r=2.0)})
    warm(e)
    e.on_bar(m1(5))
    e.on_bar(m1(6, high=2009.8))  # bid below the stop, ask 2010.1 above
    pos = store.trades()[0]
    assert pos.entry == pytest.approx(1999.95)
    assert pos.exit_reason == "STOP" and pos.exit_price == pytest.approx(2010.05)


def test_one_trade_per_day():
    store, e = engine({0: long(), 2: long()})
    warm(e)
    e.on_bar(m1(5, low=1980))
    for i in range(6, 25):
        e.on_bar(m1(i))
    assert len(store.trades("scripted")) == 1


def test_no_entry_when_not_allowed():
    store, e = engine({0: long()})
    for i in range(7):
        e.on_bar(m1(i), allow_entry=False)
    assert store.trades() == []


def test_tiny_stop_is_skipped():
    store, e = engine({0: long(1999.85)})  # 0.5 from a 2000.35 entry
    warm(e)
    e.on_bar(m1(5))
    assert store.trades() == [] and store.events(1)[0]["code"] == "COST_SKIP"


def test_open_past_stop_is_skipped():
    store, e = engine({0: long(2005)})
    warm(e)
    e.on_bar(m1(5))
    assert store.trades() == [] and store.events(1)[0]["code"] == "PAST_LEVEL"


def test_entry_expires_across_a_gap():
    store, e = engine({0: long()})
    warm(e)
    e.on_bar(m1(3000))
    assert store.trades() == []


def test_lot_size_risks_one_percent():
    store, e = engine({0: long(1990.35)})
    warm(e)
    e.on_bar(m1(5))
    assert store.trades()[0].lots == pytest.approx(0.10)


def test_small_account_skips_min_lot():
    store, e = engine({0: long(1990.35)}, capital=400)
    warm(e)
    e.on_bar(m1(5))
    assert store.trades() == [] and store.events(1)[0]["code"] == "MIN_LOT"
    assert store.count("MIN_LOT", "scripted") == 1


def test_cent_account_sizes_small_capital():
    store, e = engine({0: long(1990.35)}, capital=400, oz=1)
    warm(e)
    e.on_bar(m1(5))
    assert store.trades()[0].lots == pytest.approx(0.40)


def test_equity_follows_closed_pnl():
    store, e = engine({0: long(1990.35)})
    warm(e)
    e.on_bar(m1(5))
    e.on_bar(m1(6, 1980))
    assert e.equity("scripted") == pytest.approx(10000 + (1979.95 - 2000.35) * 0.10 * 100)


def test_flat_time_closes():
    start = epoch(2026, 3, 3, 23, 20)
    store, e = engine({0: long()})
    warm(e, start)
    for i in range(5, 11):
        e.on_bar(m1(i, start=start))
    pos = store.trades()[0]
    assert pos.exit_reason == "TIME" and pos.closed_at == epoch(2026, 3, 3, 23, 30)


def test_signal_exit_at_next_open():
    store, e = engine({0: long()}, exit_on=1)
    for i in range(11):
        e.on_bar(m1(i))
    pos = store.trades()[0]
    assert pos.exit_reason == "SIGNAL" and pos.closed_at == START + 600


def test_manage_false_leaves_positions_alone():
    store, e = engine({0: long()})
    warm(e)
    e.on_bar(m1(5))
    e.on_bar(m1(6, 1980), manage=False)
    assert store.trades()[0].status == "OPEN"
