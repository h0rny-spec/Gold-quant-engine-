# V12 live alert checklist (Lucid eval via CrossTrade -> Tradovate)

Written Dec 14 2026 after the first live day. Every item below is a mistake that actually happened or could
silently stop orders. Do the whole list every time the script, the settings or the account changes.

## A. Before creating the alert (strategy settings -> Inputs)

Group 13 (Lucid)
- [ ] Lucid Mode ON, Current Phase = Evaluation (Funded after passing)
- [ ] "Account Start In NEW YORK Time" text box (script from Dec 15 on): type `YYYY-MM-DD HH:MM`, 24h, New York,
      e.g. `2026-12-14 17:00`. No UTC, no AM/PM. Pick a time IN THE PAST when the REAL account was flat, with no chart
      trade after it that the real account missed (the trade list shows none). Easiest: just before you tap Create,
      the last full 5 minutes (creating at 6:42 PM -> `2026-12-14 18:35`), or 17:00 if it is 6-7 PM and nothing traded.
      A chart trade still open at that time is closed by the script with no alert, and the loss streak, cooldown and
      trade count reset, so the chart does NOT need to be flat. Never a future time: a future start makes the tracker
      start at the first live bar, which resets again if TradingView ever restarts the alert.
- [ ] Sync numbers from the Lucid dashboard: real profit, highest end-of-day profit, best day, trading days done
- [ ] Max risk % of room = 25, keep above floor = 150, daily profit cap = 620

Group 14 (CrossTrade)
- [ ] Write CrossTrade Alert Messages ON
- [ ] Secret Key = the key only (no "key=", no URL)
- [ ] Tradovate Account Name = the name exactly as CrossTrade -> My Account -> Brokers shows it (NOT the webhook URL)
- [ ] Contract = MGCG7 (switch to MGCJ7 in late January)
- [ ] Send Stop + Target ON, Safety Close Alerts ON

Group 16
- [ ] Anchor ON (otherwise the alert's copy can size differently from the chart and skip trades)
- [ ] Parity OFF, Ladder OFF

Group 21
- [ ] Sweep Extra Micros: Funded Phase Only ON

- [ ] Tap Ok. The chart's status box shows floor and room matching the Lucid dashboard.

## B. The alert

- [ ] Old alerts for this strategy deleted (Alerts -> List). Two alerts = double orders.
- [ ] Condition: the V12 strategy, then "Order fills and alert() function calls"
- [ ] Message box contains exactly: {{strategy.order.alert_message}}
- [ ] Webhook URL ON, set to the CrossTrade webhook URL (this is the only place the URL goes)
- [ ] Expiration as far out as possible
- [ ] Alerts -> List shows exactly one active alert

Any change to inputs or the script after this point needs the alert deleted and created again.

## C. Prove it works

- [ ] Within 5 minutes of creating the alert, CrossTrade alert history shows "V12 STATUS (alert started)" with
      the tracker start in NY time, since start = real profit, room = Lucid balance minus minimum balance,
      paused no, anchor ON and "setup OK". Any "SETUP ERROR" in that note blocks all entries: fix the named input,
      delete and recreate the alert. (Older scripts without this note: wait for the 9:20 AM note.)
- [ ] Next status note (9:20 AM or 4:30 PM New York, in CrossTrade alert history) reads:
      since start = real profit, room = Lucid balance minus minimum balance, paused no, anchor ON
- [ ] Status / SKIP / BUY-SELL text notes show "NT8 / Parse failed": normal, they are not orders
- [ ] First real order: the CrossTrade entry starting "command=FLATPLACE" shows
      account = the account name (not a URL), destination = tradovate, Delivery to Tradovate completed
- [ ] Tradovate shows the position with its stop and target attached
- [ ] Every chart SELL NOW / BUY NOW has a matching FLATPLACE entry in CrossTrade at the same 5-minute bar

## D. If the chart and the real account ever differ

The alert's copy keeps believing in any trade the real account missed (profit, room and day cap go wrong).
- [ ] Wait until that trade is closed (or past the 4:15 PM New York flatten)
- [ ] Set Account Start to a time after it, sync numbers from the Lucid dashboard
- [ ] Delete and recreate the alert; check the next status note

## E. Secrets

- [ ] Never screenshot or paste the key, the account name line or the webhook URL. Crop them.
- [ ] If one was shown anywhere, regenerate it in CrossTrade, update group 14 / the alert webhook, recreate the alert.
