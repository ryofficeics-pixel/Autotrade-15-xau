from dataclasses import dataclass

from .models import Bar


@dataclass
class Costs:
    hourly_spread: dict[int, float]
    slippage: float
    commission_per_lot: float
    oz_per_lot: float = 100.0
    multiplier: float = 1.0

    def spread(self, bar: Bar) -> float:
        return max(bar.spread, self.hourly_spread.get(bar.time // 3600 % 24, 0.0)) * self.multiplier

    @property
    def slip(self) -> float:
        return self.slippage * self.multiplier

    @property
    def commission_per_oz(self) -> float:
        return self.commission_per_lot / self.oz_per_lot * self.multiplier

    def round_trip_per_oz(self, bar: Bar) -> float:
        return self.spread(bar) + 2 * self.slip + self.commission_per_oz
