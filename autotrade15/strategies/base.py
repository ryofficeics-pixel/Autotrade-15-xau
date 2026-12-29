from datetime import time


class Base:
    """Stateless: every signal is derived from the bars, so a restart needs no saved state."""
    tz = "Asia/Jakarta"
    entry_from, entry_to, flat_at = time(7), time(17), time(17)

    def should_exit(self, m, side) -> bool:
        return False


def swing_stop(m, side, atr) -> float:
    recent = m.bars[-5:]
    return min(b.low for b in recent) - 0.1 * atr if side == 1 else max(b.high for b in recent) + 0.1 * atr
