# validation/: lucid_mc.py

A Monte Carlo and validation tool for TradingView "List of trades" exports of the Gold V12.0 Lucid strategy. The
acceptance criteria and the test order are in `docs/V12_ARCHITECTURE.md`, sections 5 and 6.

```bash
pip install -r validation/requirements.txt      # numpy, pandas (+ openpyxl for .xlsx exports)

python validation/lucid_mc.py report  trades.csv                      # statistics, by module / regime / session / exit
python validation/lucid_mc.py mc      raw.csv --as-traded-qty 2       # Monte Carlo + Lucid sims + PASS/FAIL table
python validation/lucid_mc.py compare A.csv B.csv --names V11 V12 --rule protective
python validation/lucid_mc.py wfo     skip.csv allow.csv boost.csv --names skip allow boost
python validation/lucid_mc.py synth   test.csv                        # SYNTHETIC data, only to try the tool
python -m pytest validation -q                                        # or: python validation/test_lucid_mc.py
```

`mc` exits with code 0 when every hard gate passes and 2 when one fails (NO-GO), so it can run in a script.

## What `mc` does

**Two resamplers.** The gates use the worse of the two.

| Resampler | What it does |
|---|---|
| Day-block bootstrap | Stationary bootstrap (Politis–Romano), mean block 5 sessions. It resamples whole trading days, including 0-trade weekdays, so real intraday sequences and runs of bad days stay together. |
| Trade-level resample | Builds days from the empirical trades-per-day distribution and draws each trade independently. It creates days the history never had, such as two maximum-size losses. |

**Three scenarios.**

| Scenario | Slippage | Winners | Missed fills |
|---|---|---|---|
| baseline | the export as is (2 ticks + $1/side) | as is | none |
| stress | +1 tick per side | −20% | 5% of winners |
| severe | +2 ticks per side | −30% | 5% of winners |

`--haircut-mode rate` changes the haircut: that share of winners becomes −1R losers instead.

**Three simulations per scenario** (30,000 paths by default).

1. **As traded.** The export's own sizing, or `--as-traded-qty N` micros on every trade. It reports drawdown, the
   EOD-trailing floor use (from the EOD peak to the intraday low), the worst day, green days, weeks with 4+ green, PF,
   expectancy ($ and R), Sharpe and the red-day runs. It applies the script's 2-loss streak stop.
2. **Lucid evaluation (40 sessions).** It re-sizes every trade per contract the way the script does:
   - Contracts: 2 normally, 1 below start or $300 under the peak.
   - Sprint: 5 sessions, 30% of room, 1–4 micros; it ends for good at $400 below the peak.
   - Green-Day Guard: arms at $150, locks 50%, ×0.5 size, with a cap so a full stop keeps the lock.
   - DLL cap: $600 − $50.
   - Day cap $620 and "aim only for what is left", with the target trimmed (hit if the trade's run-up reached it).
   - The $250 floor buffer.
   - EOD trailing floor $1,000, locking at +$100.
   - 50% consistency and the $1,250 target.

   It reports pass within 5 / 10 / 20 sessions, the fail rate, unresolved paths, the median pass session and the
   floor-use P95.
3. **Lucid funded (60 sessions).** Room sizing (15%, 2–4 micros), payouts (after 5 days of $100+: 50% of profit, at most
   $1,000, at least $500; the floor locks at +$100 after the first payout), the DLL and the guard. It reports the breach
   rate, payouts and the first-payout session.

Every rule value is a flag: see `python validation/lucid_mc.py mc -h`. Examples: `--dll 0`, `--dll-hard`, `--no-guard`,
`--gd-arm 200`, `--sprint-days 0`. Lucid changes its rules from time to time: check the current ones on Lucid's site
and pass them as flags.

## Input

Use a TradingView CSV or XLSX trade list, old or new column names. The columns are matched loosely: Trade #, Type,
Date/Time, Signal, Price, Contracts / Position size (qty), Profit / Net P&L, Run-up / Favorable excursion and
Drawdown / Adverse excursion.

- The minus sign U+2212, thousands separators, newest-first order and open trades are all handled.
- Set the chart's time zone to New York before exporting, or pass `--csv-tz`.
- A trade belongs to the trading day it closed in. The day rolls at 18:00 New York.
- Keep "Tag Entry Comments" (group 16) on. Entry comments then end in `|R<risk $> <T|B|C>`, which gives the
  R-multiples and the regime split. Without the tag, 1R is estimated from the median losing trade.
- Without run-up and drawdown columns, the adverse excursion falls back to the loss (losers) or 0.5R (winners).

## Limits (read before trusting a number)

- **The bootstrap only reshuffles the history you give it.** A short or one-regime sample, such as two months of
  trend, gives confident-looking but fragile numbers. H1 requires ≥ 100 trades and ≥ 40 traded days for that reason,
  and the walk-forward and PBO gates (`wfo`) exist for the same reason.
- **Trade selection is as backtested.** The sims re-size trades and stop the day by account rules. They cannot
  replay which signals a different account state would have taken: the red-day A-grade filter, cooldowns, and so on.
- **Holidays appear as 0-trade weekdays.** This is slightly conservative for "pass within N sessions".
- **A trimmed target counts as hit when the trade's run-up reached it.** The adverse excursion before that point is
  taken as the trade's full adverse excursion, which is conservative.
- **Data labelled SYNTHETIC is generated test data, not a backtest.** The tool prints a banner whenever it reads such
  a file.
