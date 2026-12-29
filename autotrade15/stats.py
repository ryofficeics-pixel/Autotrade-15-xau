import random
from datetime import datetime, timezone

SAMPLES, SEED = 2000, 15


def summary(trades) -> dict:
    closed = sorted((t for t in trades if t.status == "CLOSED"), key=lambda t: (t.closed_at, t.opened_at))
    r = [t.r for t in closed]
    out = dict(trades=len(r), mean_r=None, ci_low=None, ci_high=None, profit_factor=None, max_dd_r=0.0, last20_mean_r=None)
    if not r:
        return out
    weeks: dict[tuple, list[float]] = {}
    for t in closed:
        weeks.setdefault(tuple(datetime.fromtimestamp(t.opened_at, timezone.utc).isocalendar()[:2]), []).append(t.r)
    groups = list(weeks.values())
    rng, means = random.Random(SEED), []
    for _ in range(SAMPLES):
        sample = [x for group in rng.choices(groups, k=len(groups)) for x in group]
        means.append(sum(sample) / len(sample))
    means.sort()
    total = peak = drawdown = 0.0
    for x in r:
        total += x
        peak = max(peak, total)
        drawdown = max(drawdown, peak - total)
    gains, losses = sum(x for x in r if x > 0), -sum(x for x in r if x < 0)
    tail = r[-max(1, -(-len(r) // 5)):]
    out.update(mean_r=sum(r) / len(r), ci_low=means[int(0.025 * SAMPLES)], ci_high=means[int(0.975 * SAMPLES) - 1],
               profit_factor=gains / losses if losses else None, max_dd_r=drawdown, last20_mean_r=sum(tail) / len(tail))
    return out
