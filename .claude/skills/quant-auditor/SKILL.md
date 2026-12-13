---
name: quant-auditor
description: Audits TradingView exported CSV trade logs using Python for Monte Carlo drawdowns, expectancy, and session leakage.
---

# Quant Auditor

## Instructions

1. When asked to audit a strategy or a CSV in `backtest_exports/`, run:
   ```bash
   python3 scripts/audit_trades.py <path_to_csv>
   ```
2. Analyze:
   - Profit Factor
   - Expectancy per trade
   - Win Rate vs. Risk-Reward ratio (breakeven win rate = 1 / (1 + R:R))
   - Max Consecutive Losses
   - Sharpe and Sortino ratios (per-trade)
3. Perform a **1,000-iteration Monte Carlo reshuffle** of trade returns and report the **95th and 99th percentile** worst-case drawdowns.
4. Break down profitability by **hour-of-day (UTC)** and **trade duration** to identify exact session leaks.
5. Recommend **one targeted filter update at a time** to avoid curve-fitting. Re-export and re-audit after each change.

## Notes
- TradingView exports times in the chart's timezone. Pass `--source-tz <IANA zone>` if the chart is not on UTC, and `--report-tz America/New_York --day-roll 18` to break hours and trading days down the way CME/Lucid count them (DST-safe).
- The report also covers P&L by entry signal, by side, per contract, and daily green/red counts with best-day share (consistency rules).
- Closed-trade max DD can be below TradingView's figure, which includes open-trade drawdown.
- Flag sample sizes under 100 trades as statistically weak.
