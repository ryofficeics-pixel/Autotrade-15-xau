import argparse
import hashlib
from datetime import datetime, timezone
from pathlib import Path

from .costs import Costs
from .engine import Engine
from .stats import summary
from .store import Store
from .strategies import all_strategies

COLUMNS = ["trades", "mean_r", "ci_low", "ci_high", "profit_factor", "max_dd_r", "last20_mean_r", "mean_r_2x_cost", "skipped_min_lot", "candidate"]


def run(bars, strategies, costs, capital, risk) -> Store:
    store = Store(":memory:")
    engine = Engine(store, strategies, costs, capital, risk)
    for bar in bars:
        engine.on_bar(bar)
    return store


def cell(value) -> str:
    return "-" if value is None else f"{value:.3f}" if isinstance(value, float) else str(value)


def report(bars, costs: Costs, capital: float, risk: float) -> str:
    bars = list(bars)
    if not bars:
        raise ValueError("no bars")
    digest = hashlib.sha256("".join(f"{b.time},{b.open},{b.high},{b.low},{b.close},{b.spread}\n" for b in bars).encode()).hexdigest()
    base = run(bars, all_strategies(), costs, capital, risk)
    day = lambda ts: datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%d")
    lines = ["# Backtest", "", f"Data: {day(bars[0].time)} to {day(bars[-1].time)}, {len(bars)} M1 bars, sha256 {digest}",
             f"Capital {capital} USD per strategy, risk {risk:.2%}, {costs.oz_per_lot} oz per lot.", "",
             "| strategy | " + " | ".join(COLUMNS) + " |", "|---" * (len(COLUMNS) + 1) + "|"]
    for s in all_strategies():
        row = summary(base.trades(s.id))
        # Same trades, one more round trip of cost: a second run would drop the trades costs hurt most.
        closed = [t for t in base.trades(s.id) if t.status == "CLOSED"]
        row["mean_r_2x_cost"] = sum(t.r - t.cost_r for t in closed) / len(closed) if closed else None
        row["skipped_min_lot"] = base.count("MIN_LOT", s.id)
        row["candidate"] = "yes" if row["trades"] >= 100 and row["mean_r"] > 0 else "no"
        lines.append(f"| {s.id} | " + " | ".join(cell(row[c]) for c in COLUMNS) + " |")
    lines += ["", "6 strategies were tried: the best one can be luck. A CI that includes 0 is not proof. Confirm on new paper data."]
    return "\n".join(lines) + "\n"


def main() -> None:
    from .config import load
    from .feed import Mt5Feed

    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.toml")
    config = load(parser.parse_args().config)
    feed = Mt5Feed(config)
    feed.connect()
    costs = Costs(feed.hourly_spread(), config.slippage, config.commission_per_lot, config.oz_per_lot)
    text = report(feed.history(None), costs, config.capital, config.risk)
    out = Path("data/REPORT.md")
    out.parent.mkdir(exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
