# AUTOTRADE 15 (XAUUSD): design

## Intent
Run 6 XAUUSD strategies side by side on a localhost dashboard, paper only, then pick the best one. Like AUTOTRADE 14, but gold only.

**Goals:** fair comparison (same data, costs, capital, risk); same strategy code in backtest and live; one-click start.
**Non-goals:** real or demo orders, AI/LLM, ML, news filter, VPS, notifications, control buttons.
**Anti-goals:** tuning parameters until a backtest looks good; martingale/grid; a trade without a stop.

## Approaches
| | Trade-off | |
|---|---|---|
| **Python only** | One language, one strategy code; AT14 ideas copied, not code | **Chosen by operator** |
| AT14 TypeScript + Python bridge | Familiar stack; engine is crypto-specific, two languages | |

Earlier choices: 6 strategies in parallel (operator), price data from the operator's MT5 demo (operator).

## Constraints
- Windows PC with a logged-in MT5 demo terminal. Python 3.12. `MetaTrader5` package.
- Dashboard binds 127.0.0.1 only.
- The program never calls any MT5 order function.

## Data and time
- Input: closed M1 bid bars with spread. M5 is built from M1.
- Broker server time = New York time + 7 h (setting `server_time`). Checked against a live tick at start; mismatch blocks entries.
- Spread used per bar: max(bar spread, median tick spread of that UTC hour, measured over the last 30 days).

## Costs and fills
- Long: enter at ask, exit at bid. Short: the reverse. ask = bid + spread.
- Slippage 0.05 USD per side. Commission per lot (round turn) must be set by the operator; no default.
- Entry: open of the first M1 bar after the signal's M5 bar closes.
- Stop and target in one M1 bar: stop first. Open beyond the stop: exit at the open.
- Skip a trade when stop distance < 5 × round-trip cost per ounce, or when the open is already past stop or target.

## Accounts and risk
- One virtual account per strategy, 400 USD (operator's capital), risk 1% of equity per trade, lot step and minimum 0.01.
- Ounces per lot is a setting `oz_per_lot`: 100 standard account, 1 cent account. A trade whose minimum lot risks more than 1% is skipped and counted (`MIN_LOT`); the dashboard shows the count.
- One open position and at most one trade per day per strategy.
- No daily-loss or drawdown halt (it would cut samples unevenly).

## Strategies
Closed M5 bars. EMA on close; ATR(14) Wilder. Short rules mirror long rules. WIB = Asia/Jakarta, LDN = Europe/London.
Numbers not given by a source are Claude's choice.

| id | Long rule | Stop | Exit | Entry window / forced flat |
|---|---|---|---|---|
| `ema_trend` | EMA21 > EMA50 and > EMA200 becomes true | 2 ATR | condition false, no target | 07–17 WIB / 17:00 |
| `pullback` | EMA21>50>200; low ≤ EMA50; close > EMA50 and > open | lowest low of 5 bars − 0.1 ATR | 2R | 07–17 WIB / 17:00 |
| `squeeze` | \|EMA13−EMA21\| ≤ 0.1 ATR in last 12 bars; EMA21>EMA50; low ≤ EMA50 < close | lowest low of 5 bars − 0.1 ATR | 5.00 USD | 07–17 WIB / 17:00 |
| `zone` | below | zone low − 0.1 ATR | 3R | 07–17 WIB / 17:00 |
| `asia_sweep` | range 00–07 LDN; low ≤ range low − 0.1 ATR; within 3 bars (incl. sweep bar) first close back inside | sweep low − 0.1 ATR | 2R | 07–11 LDN / 16:00 |
| `orb` | range 08:00–08:30 LDN; first close > range high + 0.1 ATR | range low | 2R | 08:30–11 LDN / 16:00 |

**zone:** swing high = high above the 3 bars on each side (known 3 bars later). Break at bar t: for some k in 1..3, start = t−k+1, close[t] − open[start] ≥ 1.5 ATR[start−1], close[start−1] ≤ last swing high < close[t]. Zone = the last bearish candle in the 10 bars before start. Signal = the first later bar with low ≤ zone high, if it closes above zone low. A close below zone low, 48 bars, or a newer zone ends it.

## Live behaviour
- Only bars younger than 2 minutes may open trades; older ones (after downtime) only manage open positions.
- Restart resumes open positions and does not repeat a trade.
- MT5 unreachable, symbol missing, commission unset: say so plainly; no entries.

## Backtest and picking
- Same engine over MT5 M1 history (as far back as the broker gives; span is reported).
- Per strategy: trades, mean net R, 95% CI (weekly bootstrap), profit factor, max drawdown (R), mean R of last 20%, mean R at 2× costs (same trades, one extra round trip of cost).
- Candidate: ≥ 100 trades and mean R > 0. Then confirm on new paper data. Best of 6 can be luck; a CI that includes 0 is not proof.

## Dashboard
MT5 status; table of the 6 strategies (trades, net R, profit factor, max drawdown, equity, open position, "≥100 trades"); M5 chart with the selected strategy's trades; journal.

## Left to the builder
File internals, page styling.
