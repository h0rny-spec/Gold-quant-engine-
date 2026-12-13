---
name: pinescript-architect
description: Builds non-repainting TradingView Pine Script v6 scalping strategies and indicator combinations.
---

# Pine Script Architect

## Instructions

1. **Version** — Always begin scripts with `//@version=6`.
2. **Prevent repainting** — Whenever calling higher timeframes via `request.security()`, always use `barmerge.lookahead_off` and index the series with `[1]`:
   ```pine
   htfClose = request.security(syminfo.tickerid, "15", close[1], barmerge.lookahead_off)
   ```
3. **Bar-close execution** — Never use `calc_on_every_tick=true` for backtest validation. Force bar-close execution (`calc_on_every_tick=false`, `process_orders_on_close=false`) so backtests match live fills.
4. **Realistic friction** — Include friction inputs in every `strategy()` declaration, e.g.:
   ```pine
   strategy("Gold Scalper", overlay=true,
        commission_type=strategy.commission.cash_per_contract, commission_value=0.62,
        slippage=2, calc_on_every_tick=false, process_orders_on_close=false)
   ```
   For spot XAU/USD, model spread via slippage ticks or explicit spread offsets on entry price.
5. **Code structure** — Organize every script in this order, with section header comments:
   1. Inputs
   2. Higher-Timeframe Filters
   3. Volatility / Session Gates
   4. Entry Signals
   5. Dynamic ATR Risk Management
   6. Webhook Alert Payloads

## Pairing
- Apply `gold-risk-engine` rules for sessions, sizing and kill-switches.
- Apply `webhook-automation` rules for `alert_message` payloads.
- Save scripts to `strategies/` and audit exports with `quant-auditor` before deployment.
