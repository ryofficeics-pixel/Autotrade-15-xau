# AUTOTRADE 15 (XAUUSD)

Six gold strategies side by side on your own computer. **Paper only: it reads prices from MT5 and never sends an order.** Profit is not proven for any of them.

## Start (Windows)
1. Install Python 3.12 and MetaTrader 5; log in to your **demo** account and leave the terminal open.
2. MT5: Tools > Options > Charts > "Max bars in chart" = Unlimited, then restart MT5.
3. Double-click `start.bat`. On the first run Notepad opens `config.toml`: set `symbol` (as in Market Watch), `commission_per_lot`, `oz_per_lot` (1 = cent account, 100 = standard).
4. The dashboard opens at http://127.0.0.1:8015.

## Backtest
```
.venv\Scripts\python.exe -m autotrade15.backtest
```
Writes `data\REPORT.md` from the history your broker provides. A long history takes a few minutes.

## Strategies
`ema_trend`, `pullback`, `squeeze`, `zone`, `asia_sweep`, `orb`: rules in [the design](docs/superpowers/specs/2026-12-29-autotrade-15-design.md).

## Picking a winner
At least 100 trades and positive mean R, then confirm on new data. With six tries the best one can be luck.

## Limits
- No news filter.
- One trade per strategy per day, so 100 trades takes about five months or more. Use the backtest for an earlier look.
- Trades are only opened while the program and MT5 are running.
- Settings `capital`, `risk` and `oz_per_lot` should stay fixed during a test; to start over, delete `data\at15.db`.

## Test
```
pip install -e .[dev]
pytest
```
