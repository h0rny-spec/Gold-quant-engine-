---
name: gold-risk-engine
description: Enforces gold-specific session filters, ATR volatility regimes, and automated drawdown circuit breakers.
---

# Gold Risk Engine

## Instructions

1. **Session filtering** — Include customizable UTC/Exchange session toggles isolating:
   - London Open: **07:00–10:00 UTC**
   - NY/London Overlap: **12:00–16:00 UTC**

   Block the low-liquidity Asian session by default unless explicitly requested.
   ```pine
   useLondon  = input.bool(true,  "London Open 07-10 UTC")
   useOverlap = input.bool(true,  "NY/London Overlap 12-16 UTC")
   useAsia    = input.bool(false, "Asian Session (off by default)")
   inLondon  = not na(time(timeframe.period, "0700-1000", "UTC"))
   inOverlap = not na(time(timeframe.period, "1200-1600", "UTC"))
   inAsia    = not na(time(timeframe.period, "0000-0600", "UTC"))
   sessionOK = (useLondon and inLondon) or (useOverlap and inOverlap) or (useAsia and inAsia)
   ```
2. **Volatility regime filter** — Use an ATR ratio (fast vs slow) and/or minimum ATR threshold to avoid scalping in dead consolidation or extreme macro news spikes.
   ```pine
   atrRatio = ta.atr(14) / ta.atr(100)
   volOK    = atrRatio > minRatio and atrRatio < maxRatio and ta.atr(14) > minAtr
   ```
3. **Dynamic position sizing** —
   `qty = (Account Equity * Risk %) / (Stop Loss Distance in Ticks * syminfo.mintick * syminfo.pointvalue)`
   (stop distance in ticks × mintick converts back to price points). Round down to the instrument's contract step; floor at the minimum size and skip the trade if risk would exceed the cap.
   ```pine
   stopDist = atrMult * ta.atr(14)
   stopTicks = stopDist / syminfo.mintick
   qty = math.floor((strategy.equity * riskPct / 100) / (stopTicks * syminfo.mintick * syminfo.pointvalue))
   ```
4. **Hard kill-switches** — Always embed in every automated strategy:
   ```pine
   strategy.risk.max_intraday_loss(value=2.5, type=strategy.percent_of_equity)
   ```
   plus a **consecutive-loss cooldown counter** (e.g., after N consecutive losing trades, block entries for M bars or until next session).
   ```pine
   var int consecLosses = 0
   var int cooldownUntil = 0
   if strategy.closedtrades > strategy.closedtrades[1]
       pnl = strategy.closedtrades.profit(strategy.closedtrades - 1)
       consecLosses := pnl < 0 ? consecLosses + 1 : 0
       if consecLosses >= maxConsecLosses
           cooldownUntil := bar_index + cooldownBars
           consecLosses := 0
   cooldownOK = bar_index >= cooldownUntil
   ```

## Defaults
- Risk per trade: 0.5%–1.0% of equity.
- Daily loss limit: 2.5% of equity.
