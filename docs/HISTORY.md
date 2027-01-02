# Older handoff notes, newest first (until Dec 27 2026)

Kept word for word. Where they differ from `docs/HANDOFF.md`, the handoff is right.

## Dec 27 2026, latest: the Asia version failed its test on new prices
- The user answered the offer below with "we don't want worse we need better and reliable".
- Tested once each, written down first: ASIA and the week/month breaks on gold 2004-2007 (never used before) and oil: both FAIL.
  Gold alone was up (+$13 a trade, 4 of 4 years; V11.0r -$13, 0 of 4), oil down. On 24 other markets neither rule holds. A
  second gold feed gives the same result as the first (+$29, 12 of 14 years), so the data is fine.
- What one eval is worth (backtest/payouts.py): V11.0r passes 26 of 100, 7-9 ever pay out, about $66 back per eval. ASIA 43 of
  100, 13-16 pay out, $127-$285; with the edge of the untouched years 37 of 100, 9-11 pay out, $79-$170.
- With no edge the best possible bets pass 36 of 100. Passing 80 of 100 needs about $90 a trade; ASIA makes $13-$37.
- The eval of Dec 24 ($24,808) from where it stands, buffer off: V11.0r 8-9 of 100, ASIA 12-16, paused 0. The exact script
  copy on 19 years, with a dip through the floor counted as a fail, gives 10 and 18. Half of these tries are over in 5 trading
  days, 3 of 4 in 11. Only 3-6 of 100 ever pay out.
- Offered on Dec 27, not decided yet: one last try with the ASIA settings in the live script's own inputs, no new script (Trade
  New York off, Enable Sweep Engine off, Asia Risk Size Multiplier 1, Equity Risk 3, ATR Stop Multiple 6, Target (R) 50,
  Contracts Normally 1, safety buffer 0, then the sync values and a new alert). Otherwise stop: delete the alert, cancel
  CrossTrade and the paid TradingView plan.
- Kalshi is looked after in the user's server chat (keep 1 contract and today's settings). `tools/idea_lab.py` there is best run
  once on Jan 6: it scores data after Dec 25 separately, and recordings are pruned after 30 days, so not much later than that.
- Told the user: better than V11.0r yes, reliable no; do not buy an eval counting on it. Live script and alert unchanged.
- Do not search the same prices again for a better rule. New ideas need prices that no test has used.

## Dec 27 2026, later: what improves V11.0r (backtest/PATTERNS.md, plain words; backtest/README.md, details)
- The user asked for V11.0r with options on and off, hourly to monthly structure, stops, break-evens, order flow and Monte
  Carlo. Done on 2008-2019 and 2020-2026. All 19 years have now been looked at: only new trades can test a new rule.
- Best version, `backtest/asia.py` (it failed its later test on new prices, see above): Trade New York off, Enable Sweep
  Engine off, ATR Stop Multiple 6, Target (R) 50.
  Entries midnight to 3:00 AM New York, out at 4:15 PM at the latest. +3.04% of a day's range per trade (about $29 on one
  micro now), 17 of 19 years up; picked only from earlier years: 14 of 16 years up. V11.0r as it is: -$3 to -$4.
- For one micro it also needs Equity Risk Per Trade 3, Asia Risk Size Multiplier 1 (otherwise the order size is 0), both
  Contracts inputs 1, Eval Sprint Days 0.
- Honest limits: Lucid 25K passed 46% / 41% (2008-2019 / 2020-2026) against 29% / 21% for V11.0r, so still more fails than
  passes. Almost half of all months red, drops of about $7,000 per micro. In November 2026 it made about $220, V11.0r $3,430.
- With $210 of room left an eval passes 14-17% of the time with it, 7-9% with V11.0r (safety buffer off).
- Not on any chart. No Pine script was made; the live script and its alert are unchanged. Offered to the user: a separate
  ready-to-paste copy with these settings.
- On a TradingView chart (about two months of bars) it will look worse than V11.0r, because those months are the lucky ones.
- V13 (busy candles) failed its one test on 2008-2019. The pass odds of a first eval simulator were wrong because it skipped
  trades bigger than the room left; `backtest/lucid.py` is the corrected one and is tested against the script copy.

## Dec 27 2026: seven-year backtest, no edge (details: backtest/README.md)
- V11.0r lost in every year from 2020 to 2025 on real gold prices and was down in 2026 until Nov 10: 3,128 trades,
  -$14,721 on 1 micro after costs. Only Oct 18 - Dec 2026, its tuning period, was good. Evals started on every day: 0-8% pass (2020-2024), 23% (Jun 2025 -
  Jan 2026), 18% (2026). Do not quote the 72% / 0.55% odds in the script header.
- The OTE setup from the user's TikTok slides loses alone (651 trades, 24% win, -$4,410) and does not help V11.0r
  (-$14,361 with it). Its best version (15 minutes) was tested once with frozen rules on 2020 - May 2025 and failed:
  913 trades, -0.071R. No Pine script was written and none should be.
- 6,315 simple day-trading rules on the same data: nothing beats luck.
- Advice given: do not pay for a reset or a new eval to run V11.0r (V11.1 and V12 trade the same rules).
- Live script: pine/Gold_V11_0r_Live.pine since Dec 21, not changed. After the Dec 22 loss the room ($210) is under the
  $250 buffer, so the script pauses itself. The user decides whether to leave it paused.
- New gold ideas: test them with backtest/ on 2020-2025 before anything goes on a chart.

## Dec 21 2026, ~12:40 AM NY: LIVE ON PLAIN V11.0r (user's choice)
- Original pine/Gold_V11_0r_Lucid.pine (copy: Gold_V11_0r_Lucid.txt). Account Start (UTC box) 2026-12-21 05:30
  (12:30 AM NY). Sync -119 / 598 / 598 / 7. One alert ("Order fills and alert() function calls",
  {{strategy.order.alert_message}}). V12 alert deleted.
- CORRECTION: the V11.0r vs V12 gap (+7,887/52 trades vs +6,942/61) came from Account Start settings, not the
  anchor. V11.0r's chart had the default Dec 6 start with sync 0, so it simulated a fresh eval: sprint size, then
  "passed" and stopped before the Dec 15-18 losses. With the start on Dec 21, V11.0r shows +6,829 / 61 trades,
  about the same as V12. Any Account Start + sync change reshapes the backtest from that date on.
- Room about $283 with the $250 buffer: one loss over ~$33 -> V11.0r floor-pause for good -> reset the eval.
- First checks: 9:20 AM status note (since start ~-119, room ~283, paused no); first FLATPLACE delivered.

## Dec 18 2026: switch to V11.1 (superseded)
- On the same dates V11.0r beat V12 (+$7,887 / 65% / PF 3.86 vs +$6,942 / 59% / PF 3.05). Cause found: V12's anchor
  measured the drawdown guard on the real account (-$717 from the $598 best EOD = 2.8% > 1.5%), so from Dec 16 the risk
  budget halved and only tight-stop trades passed. V12 should not run live.
- New pine/Gold_V11_1_Lucid.pine = V11.0r trading rules unchanged + live fixes only (NY start box, silent flatten and
  reset at start, setup check, alert-started note, eval floor caps 25% / $150; both 0 = exact V11.0r sizing). No anchor.
  Parses with pynescript; not compiled in TradingView yet.
- Account Dec 18: profit about -$119, room about $283, $250 floor buffer -> one more loss over ~$33 stops all trading.
  Sync for V11.1: -119 / 598 / 598 / 7 (use the dashboard's exact numbers), Account Start after the Dec 18 flatten.

## Dec 17 2026, ~4 PM New York
- Alert recreated Dec 14 11:40 PM with the Dec 15 script (commit 07087ac; the digits-only NY-start parser 4723c3e is
  NOT pasted yet). Account Start = old UTC box 2026-12-14 22:00 (17:00 NY), NY text box empty. Note read:
  since start $317, room $719, passed no, anchor ON, setup OK. Orders reach Tradovate with stop + target.
- Live days since: Dec 15 -$219, Dec 16 -$79, Dec 17 -$74. Total profit about -$54, room about $348, floor $24,598.
- User confirmed the real trades match the chart. The red streak = chart's cold patch plus missed chart winners
  on Dec 10, 11, 14 (alert off/broken, about +$760). Decision: leave it running, no setting changes.
- Evening rule agreed Dec 18: user checks the Lucid balance. Balance below about $24,850 (profit under -$150)
  -> user deletes the alert after 4:15 PM and messages; then decide continue vs reset. Near the floor the script
  stops itself ($150 keep), so the risk is a stall, not a fail. Not switching back to V11.0r (same trades,
  loses the eval safety caps and live fixes).

(Older state below.)


Read this first in a new chat, then docs/LIVE_ALERT_CHECKLIST.md and docs/V12_ARCHITECTURE.md (section 8 = after-funding list).

## Account (Lucid Flex 25K eval, Tradovate via CrossTrade, MGC 5m)
- Real profit $317, highest end-of-day profit $598 (Dec 7), best day $598, trading days done 3.
- Floor (MLL) $24,598, room $719. Target $1,250 (+$933 to go). Consistency: best day <= 50% of total.
- No live trades placed since Dec 9. Dec 14: every chart trade was missed (see below).

## Script: pine/Gold_V12_0_Lucid.pine (user pastes it into TradingView from an iPhone)
- Defaults trade like V11.0r, plus eval safety: risk per trade <= 25% of room, a full stop must leave >= $150
  above the floor, sweep extra micro funded-only, Anchor ON (risk gate uses synced account, so the alert copy
  matches the chart).
- Repo has one fix the user has NOT pasted yet (commit 6e55d04): the tracker also starts at the first live
  bar if Account Start is in the future. Paste it at the next planned update (then recreate the alert).

## What went wrong on Dec 14 (all fixed or with a known workaround)
1. Anchor was OFF: the alert copy sized from its own backtest equity and skipped the 2:50 AM short (size-0).
2. "Tradovate Account Name" input held the webhook URL: CrossTrade rejected the 12:30 PM order (parse failed).
3. Account Start set in the future (4:30 PM): the live copy used the backtest tracker (room $218,
   floor-pause) and skipped the 1:05 PM and 2:05 PM shorts. Workaround: Account Start always in the past.
4. The user's screenshots showed part of the CrossTrade secret key and the full webhook URL:
   regenerate both when no trade is open, update group 14 and the alert webhook, recreate the alert.

## Dec 15 script fix (NOT pasted yet; paste it before recreating the alert)
Root cause of the repeat failures: the alert's copy keeps everything it simulated before Account Start (an open
trade, loss streak, cooldown, trade count, daily-loss base), and three inputs had to be typed perfectly (UTC start
time, account name, anchor). The fix:
- "Account Start In NEW YORK Time" text box (YYYY-MM-DD HH:MM, 24h); the UTC box is only a fallback.
- At Account Start an open simulated trade is closed with NO alert, and the loss streak, cooldown, trade count and
  daily-loss base reset: the chart no longer needs to be flat at the start time.
- Setup check: account name that looks like a URL / key= / XXXX, key that looks wrong, anchor OFF, or a bad start
  text -> "SETUP ERROR" in the status box and notes, and no entries on live bars (both copies stay flat).
- "V12 STATUS (alert started)" note on the first bar after the alert is created: proof within 5 minutes.
Not compiled in TradingView yet (no access): if it shows a compile error, send the error line.

## Pending
- DONE ~3:20 PM NY: Account Start = 2026-12-14 19:15 (UTC box = 2:15 PM New York), sync 317/598/598/3,
  alert recreated ("V12 eval", MGC1! 5m, message {{strategy.order.alert_message}}, the only alert).
  User then DELETED the alert (at work). New plan: no alert overnight; create it Dec 15 ~7-8 AM NY (before the
  08:30 sweep kill zone and 09:30 NY), Account Start = a past closed 5m bar after any overnight chart trade has
  closed (chart flat), sync from the Lucid dashboard, regenerate key + webhook first. Account Start cannot delay
  trading: there is no input for that; the only way to start later is to create the alert later.
  First check: the 9:20 AM Dec 15 status note.
- First real order still unproven end to end: the CrossTrade "command=FLATPLACE" entry must show
  account = the account name and Delivery to Tradovate completed; Tradovate must show stop + target.
- Next day: user sends the TradingView trade list CSV (times are UTC: use --csv-tz UTC) and the Lucid dashboard.

## Rules for whoever helps next
- Before giving any live-setup instruction, check what the script actually does on realtime bars
  (Account Start, Anchor, the tracker, what the alert's copy replays). Several Dec 14 misses came from
  instructions that were not checked against the code.
- Any trade the chart/alert simulated but the real account did not take poisons the tracker: re-sync with
  Account Start in the past, after that trade, at a flat moment; then recreate the alert.
- TradingView input time boxes show UTC; the phone and the alert log show New York time.
- Never ask for or repeat the key, account name or webhook URL.

## Dec 21 2026, about 3:30 AM NY: alert skipped a trade with "size-0", fixed in V11.0r Live

The 3:00 AM SELL was on the chart, but the alert logged "V11 SKIP SELL | size-0". The alert runs its own
copy of the script, and that copy's equity and drawdown differ from the chart's. V11.0r sized from
`strategy.equity` and halved risk after a 1.5% drawdown from its own peak. In the alert copy that halved
Asia budget (about $47) was smaller than the 1-micro stop, so the size was 0 and no order was made.
CrossTrade and Tradovate were not involved. Dec 14 2:50 AM was the same thing.

`pine/Gold_V11_0r_Live.pine` (also `Gold_V11_0r_Live.txt`) is V11.0r with one change. From Account Start on,
sizing, max exposure and the daily-loss stop use the real account (initial capital + sync profit + trades
since start), and the drawdown halving is off. Chart and alert then compute the same size. Before Account
Start, everything is identical to V11.0r.
