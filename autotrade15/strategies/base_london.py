from datetime import time

from ..clock import local
from .base import Base


class London(Base):
    tz = "Europe/London"
    entry_to, flat_at = time(11), time(16)

    def today(self, m):
        """Indexes and local times of the bars on the last bar's London date."""
        day = local(m.bars[-1].time, self.tz).date()
        rows = []
        for i in range(len(m.bars) - 1, max(len(m.bars) - 300, 0) - 1, -1):
            stamp = local(m.bars[i].time, self.tz)
            if stamp.date() != day:
                break
            rows.append((i, stamp.time()))
        return rows[::-1]
