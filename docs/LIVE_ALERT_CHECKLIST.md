# Live alert checklist: V11.0r Live (TradingView -> CrossTrade -> Tradovate, Lucid eval)

Every line is a mistake that really happened in December 2026. Go through it whenever the script, a setting or the account
changes. (The list for V12 is in the git history, before Dec 30.)

## Before creating the alert (strategy settings, Inputs)
- [ ] Tradovate is flat and the chart has no open trade.
- [ ] Group 13: Lucid Mode on, Current Phase = Evaluation.
- [ ] Group 13, Account Start: the box is in **UTC** = New York + 5 hours (+ 4 from March 14 2027). The phone's time picker uses AM/PM:
      21:20 is 9:20 PM. Pick a time that is already **in the past** and **after the last chart trade the real account did not
      take**. Best: 21:20, which is 4:20 PM New York, right after the daily close-out. A start before such a trade makes the
      script count money the account never made (Dec 21), a start in the future breaks the tracker (Dec 14).
- [ ] Group 13, Sync: profit, highest end-of-day profit, best day and trading days, all from the Lucid dashboard.
- [ ] Group 14: messages on, the key only (no "key=", no URL), the account name exactly as CrossTrade -> My Account -> Brokers shows it
      (not the webhook URL), contract MGCG7 (MGCJ7 from late January), stop + target on, safety close on.
- [ ] Tap Ok, then Save the chart, so the phone does not fall back to old settings.
- Changing Account Start, a sync number or a rule reshapes the backtest on the chart. That is normal, nothing is broken.

## The alert
- [ ] Delete the old alert first. Two alerts mean double orders. An alert keeps the script and settings it was created with, so
      **every change needs a new alert**.
- [ ] Condition: the strategy, "Gold 24h Sessions MTF Zones + ... Live". Trigger: **Order fills and alert() function calls**.
- [ ] Message, exactly: `{{strategy.order.alert_message}}`
- [ ] Webhook URL on, with the CrossTrade webhook URL. This is the only place for that URL.
- [ ] Expiration as late as possible. Name: Eval.
- [ ] The alert list shows exactly one active alert.

## Proof that it works
- [ ] Status notes reach CrossTrade at **9:20 AM and 4:30 PM** New York, but only if the alert was created a few minutes earlier.
      Right is: since start = the real profit, room = Lucid balance minus floor, paused no.
- "PARSE FAILED" next to a note is normal: notes are text, not orders.
- "SKIP ... other filters" is normal too, the chart skips those signals as well. "floor-pause": the room is under the safety
  buffer. "size-0" was the bug fixed on Dec 21 and must not come back.
- [ ] First order: the entry with "command=FLATPLACE" says Delivery to Tradovate completed, and Tradovate shows a stop and a target.

## If the chart and the real account differ
The alert goes on counting a trade the real account never had. Wait until it is closed, set Account Start after it, sync again
from the dashboard, create a new alert, check the next note.

## Secrets
Never screenshot or paste the key, the account name line or the webhook URL. If one was shown anywhere, make a new one in
CrossTrade, enter it in group 14 or the alert, and create the alert again.
