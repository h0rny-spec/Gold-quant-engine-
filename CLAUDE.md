# Gold Quant Engine — Master Rules

## Primary Asset
- Gold: Spot **XAU/USD** and **Micro Gold Futures (MGC)**.

## Default Risk Profile
- Risk **0.5% – 1.0%** of equity per trade.
- Strict max daily drawdown circuit breaker: **2.5% daily loss limit** — trading halts for the day once hit.

## Core Tech Stack
- **TradingView Pine Script v6** for execution and signal generation.
- **Python (pandas, numpy, scipy)** for statistical backtest auditing.

## Workflow Rule
- **Never trust raw TradingView Strategy Tester net profit alone.**
- Always enforce realistic slippage and commission in every `strategy()` declaration.
- Always use non-repainting multi-timeframe calls (`barmerge.lookahead_off` + `[1]` offset).
- Verify every strategy version against its exported CSV trade log in `backtest_exports/` using the `quant-auditor` skill (`python3 scripts/audit_trades.py <csv>`) **before live deployment**.

## Skills
| Skill | Purpose |
|---|---|
| `pinescript-architect` | Non-repainting Pine Script v6 strategy/indicator construction |
| `gold-risk-engine` | Session filters, ATR volatility regimes, sizing, kill-switches |
| `quant-auditor` | CSV trade-log audit: expectancy, Monte Carlo DD, session leakage |
| `webhook-automation` | Idempotent JSON alert payloads for broker/webhook execution |

## Directory Layout
- `strategies/` — Pine Script v6 source (`.pine`), versioned.
- `backtest_exports/` — TradingView "List of Trades" CSV exports.
- `scripts/` — Python audit tooling.
