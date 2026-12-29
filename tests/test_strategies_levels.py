import pytest

from autotrade15.models import Bar
from autotrade15.strategies import all_strategies
from autotrade15.strategies.asia_sweep import AsiaSweep
from autotrade15.strategies.orb import Orb
from autotrade15.strategies.zone import Zone
from conftest import FakeMarket, epoch


def series(start, ohlc, atr=1.0):
    return FakeMarket([Bar(start + 300 * i, o, h, l, c, 0.1) for i, (o, h, l, c) in enumerate(ohlc)], atr)


def mirror(m):
    return FakeMarket([Bar(b.time, -b.open, -b.low, -b.high, -b.close, b.spread) for b in m.bars], m.atr)


QUIET = (100.0, 100.5, 99.5, 100.0)
# swing high 103 at index 3, bearish zone candle 99.0-100.5 at index 7, break at index 8
BREAK = [QUIET] * 3 + [(100.0, 103.0, 99.5, 100.0)] + [QUIET] * 3 + [(100.4, 100.5, 99.0, 99.6), (99.6, 105.0, 99.6, 104.5), (104.5, 105.0, 103.0, 104.0)]
RETEST = (104.0, 104.2, 100.2, 101.0)


def zone(ohlc):
    return Zone().signal(series(epoch(2026, 3, 3, 1), ohlc))


def test_zone_first_retest_long():
    s = zone(BREAK + [RETEST])
    assert (s.side, s.target_r) == (1, 3.0) and s.stop == pytest.approx(98.9)


def test_zone_first_retest_short():
    s = Zone().signal(mirror(series(epoch(2026, 3, 3, 1), BREAK + [RETEST])))
    assert s.side == -1 and s.stop == pytest.approx(-98.9)


def test_zone_no_signal_before_retest():
    assert zone(BREAK) is None


def test_zone_second_touch_ignored():
    assert zone(BREAK + [RETEST, RETEST]) is None


def test_zone_broken_by_close_below():
    assert zone(BREAK + [(104.0, 104.2, 98.0, 98.5)]) is None
    assert zone(BREAK + [(104.0, 104.2, 98.0, 98.5), (98.5, 100.2, 98.4, 100.0)]) is None


def test_zone_expires_after_48_bars():
    idle = (104.0, 104.5, 103.5, 104.0)
    assert zone(BREAK + [idle] * 48 + [RETEST]) is None


# Asia range 00:00-07:00 London = 95..105. March 3 2026: London = UTC.
def asia(after, day=(2026, 3, 3), utc_offset=0):
    start = epoch(*day, 0) - utc_offset * 3600
    return series(start, [(100.0, 105.0, 95.0, 100.0)] + [QUIET] * 83 + after)


SWEEP = (96.0, 96.5, 94.0, 94.5)
BACK = (94.5, 96.5, 94.4, 96.0)
BELOW = (94.5, 94.8, 94.2, 94.6)


def test_sweep_and_reclaim_long():
    s = AsiaSweep().signal(asia([SWEEP, BELOW, BACK]))
    assert (s.side, s.target_r) == (1, 2.0) and s.stop == pytest.approx(93.9)


def test_sweep_same_bar_reclaim_short():
    s = AsiaSweep().signal(asia([(104.0, 106.0, 103.9, 104.5)]))
    assert s.side == -1 and s.stop == pytest.approx(106.1)


def test_sweep_reclaim_on_4th_bar_is_none():
    assert AsiaSweep().signal(asia([SWEEP, BELOW, BELOW, BACK])) is None


def test_sweep_signals_only_once():
    assert AsiaSweep().signal(asia([SWEEP, BACK, (96.0, 96.5, 95.5, 96.0)])) is None


def test_sweep_uses_london_summer_time():
    # July: 00:00 London = 23:00 UTC the day before; the range ends 06:00 UTC.
    m = asia([SWEEP, BACK], day=(2026, 7, 7), utc_offset=1)
    assert m.bars[84].time == epoch(2026, 7, 7, 6)
    assert AsiaSweep().signal(m).side == 1


# Opening range 08:00-08:30 London = 98..102
def orb(after):
    return series(epoch(2026, 3, 3, 8), [(100.0, 102.0, 98.0, 100.0)] * 6 + after)


OUT = (101.0, 103.0, 101.0, 102.5)


def test_orb_first_breakout_only():
    s = Orb().signal(orb([OUT]))
    assert (s.side, s.stop, s.target_r) == (1, 98.0, 2.0)
    assert Orb().signal(orb([OUT, OUT])) is None


def test_orb_needs_close_beyond_buffer():
    assert Orb().signal(orb([(101.0, 103.0, 101.0, 102.05)])) is None


def test_orb_short():
    s = Orb().signal(orb([(99.0, 99.0, 97.0, 97.5)]))
    assert (s.side, s.stop) == (-1, 102.0)


def test_no_range_bars_is_none():
    m = series(epoch(2026, 3, 3, 9), [OUT])
    assert Orb().signal(m) is None and AsiaSweep().signal(m) is None


def test_all_strategies_ids():
    assert [s.id for s in all_strategies()] == ["ema_trend", "pullback", "squeeze", "zone", "asia_sweep", "orb"]
