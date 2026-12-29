import random

from autotrade15.backtest import report, run
from autotrade15.costs import Costs
from autotrade15.models import Bar
from autotrade15.stats import summary
from autotrade15.store import Position
from autotrade15.strategies import all_strategies
from conftest import epoch


def trade(r, day=1):
    return Position(None, "x", 1, f"2026-03-0{day}", "CLOSED", 0.1, 2000, 1990, None, epoch(2026, 3, day, 8), epoch(2026, 3, day, 9), 2000, "TIME", r, r)


def test_summary_of_known_trades():
    s = summary([trade(r, i + 2) for i, r in enumerate([2, -1, -1, 2])])
    assert (s["trades"], s["mean_r"], s["profit_factor"], s["max_dd_r"]) == (4, 0.5, 2.0, 2.0)
    assert s["last20_mean_r"] == 2 and s["ci_low"] <= 0.5 <= s["ci_high"]


def test_summary_empty():
    s = summary([])
    assert s["trades"] == 0 and s["mean_r"] is None


def walk(days=6, seed=1):
    rng, price, bars = random.Random(seed), 2000.0, []
    for i in range(days * 1440):
        price, before = price + rng.gauss(0, 0.6), price
        bars.append(Bar(epoch(2026, 3, 2, 0) + 60 * i, before, max(before, price) + 0.2, min(before, price) - 0.2, price, 0.2))
    return bars


def test_run_is_deterministic_and_replays_without_lookahead():
    bars = walk()
    args = (all_strategies, Costs({}, 0.05, 0, 1), 400, 0.01)
    full = run(bars, args[0](), *args[1:]).trades()
    assert full and full == run(bars, args[0](), *args[1:]).trades()
    cut = len(bars) // 2
    closed = lambda rows: [t for t in rows if t.status == "CLOSED" and t.closed_at < bars[cut].time]
    key = lambda rows: sorted((t.strategy, t.opened_at, t.closed_at, t.exit_price) for t in closed(rows))
    assert key(run(bars[:cut], args[0](), *args[1:]).trades()) == key(full)


def test_report_lists_every_strategy_with_double_cost():
    text = report(walk(), Costs({}, 0.05, 0, 1), 400, 0.01)
    assert "mean_r_2x_cost" in text and "sha256" in text
    for s in all_strategies():
        assert f"| {s.id} |" in text


def test_double_cost_reprices_the_same_trades():
    trades = run(walk(), all_strategies(), Costs({}, 0.05, 0, 1), 400, 0.01).trades()
    assert trades and all(t.cost_r > 0 for t in trades)
    for row in report(walk(), Costs({}, 0.05, 0, 1), 400, 0.01).splitlines():
        cells = [c.strip() for c in row.split("|")]
        if len(cells) > 3 and cells[2].isdigit() and int(cells[2]):
            assert float(cells[9]) < float(cells[3])  # mean_r_2x_cost < mean_r
