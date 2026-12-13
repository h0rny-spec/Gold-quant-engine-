---
name: webhook-automation
description: Formats Pine Script strategy alerts into clean, idempotent JSON payloads for automated broker/webhook execution.
---

# Webhook Automation

## Instructions

1. Generate structured JSON strings inside the `alert_message` parameter on `strategy.entry` and `strategy.exit` calls.
2. Every payload includes these fields:
   `"ticker"`, `"action"`, `"contracts"`, `"price"`, `"stop_loss"`, `"take_profit"`, `"strategy_id"`, `"timestamp": "{{timenow}}"`.
   ```pine
   f_payload(string action, float qty, float px, float sl, float tp) =>
       '{"ticker":"' + syminfo.ticker + '","action":"' + action +
       '","contracts":' + str.tostring(qty) +
       ',"price":' + str.tostring(px, format.mintick) +
       ',"stop_loss":' + str.tostring(sl, format.mintick) +
       ',"take_profit":' + str.tostring(tp, format.mintick) +
       ',"strategy_id":"' + strategyId + '","timestamp":"{{timenow}}"}'

   strategy.entry("Long", strategy.long, qty=qty, alert_message=f_payload("buy", qty, close, sl, tp))
   strategy.exit("Long Exit", "Long", stop=sl, limit=tp, alert_message=f_payload("exit_long", qty, close, sl, tp))
   ```
   Create the TradingView alert with message `{{strategy.order.alert_message}}`.
3. **Idempotency / no conflicts on the same bar**:
   - Gate entries with `strategy.position_size == 0` (or explicit direction checks) so a bar can't fire both a long and a short.
   - Track `var int lastEntryBar` and skip entries when `bar_index == lastEntryBar`.
   - Use unique, stable order IDs per direction so re-triggers modify rather than duplicate orders.
   - Keep execution on bar close (no `calc_on_every_tick`) so alerts fire once per bar.
