# Start here (Jan 2 2027)

Read this first in a new chat. Open the others only when needed: `docs/LIVE_ALERT_CHECKLIST.md` (before any step on the live
script or its alert), `backtest/PATTERNS.md` (test results in plain words), `backtest/README.md` (details, how to rerun),
`docs/HISTORY.md` (older notes), `docs/V12_ARCHITECTURE.md` (V12, not in use).

`main` is old (Dec 13). Everything is on `claude/epic-goodall-yxtshj`, and a new working branch can fast-forward to it:
`git fetch origin claude/epic-goodall-yxtshj && git merge --ff-only FETCH_HEAD`. This repo is public.

## Where things stand
- The owner runs `pine/Gold_V11_0r_Live.pine` on a TradingView MGC 5-minute chart. One alert ("Eval") sends its orders through
  CrossTrade to Tradovate, on a Lucid Flex 25K eval. Working since Dec 21: +$51 that day, -$125 after it.
- Last numbers from the owner (Dec 23): balance $24,808 (-$192), floor $24,598, room $210, highest day end and best day $598,
  10 trading days. Target +$1,250, and the best day may be at most half of the profit.
- The room is under the script's $250 safety buffer, so it should have paused itself ("paused YES" in its notes; not confirmed
  by a screenshot). No trades are expected. Nothing was changed since Dec 21.
- Inputs of the running alert: Account Start 2026-12-21 13:40 UTC, sync -119 / 598 / 598 / 7.

## Newest: V16 (Jan 2)
`pine/Gold_V16.pine`, order messages off. V14's midnight entries, 10-day breaks only on a strong candle (body at least 70%), and the
pullback entry from the owner's nine videos (the weaker part, can be switched off). In testing about 98 trades a year, more profit
and about a third less drop than V15. Sit-out rules, silver and the videos' method by itself failed. Numbers, what the videos teach and
limits: last section of `backtest/PATTERNS.md`; tester: `backtest/v16.py`. The owner only wants to go forward from here: never suggest
going back to V11.0r, and keeps sending new ideas to add. Next: check its first TradingView result (Nov 1 - Jan 1 here: 17 trades,
+$146: midnight +$765, breaks -$63, pullbacks -$556; without the pullback 12 trades, +$359).

## Before it: V15 (Dec 30)
`pine/Gold_V15.pine`: V14's midnight entries plus every break of the 10-day high or low (Nov 1 - Jan 1 here: 16 trades, +$208).

## Before it: V14 (Dec 30)
`pine/Gold_V14.pine`, built at the owner's request; the eval is parked. V11.0r's code with two switches on top (rules, account rules),
order messages off. Results and limits: its section in `backtest/PATTERNS.md`.

## Open decision (parked by the owner on Dec 30)
- **A. One last try with the Asia settings.** From these numbers it passes about 15 times in 100 (V11.0r with the buffer off: 8 to
  10). 3 of 4 tries are over within about two weeks. Only about 1 try in 20 ever pays out. Steps below.
- **B. Stop.** Delete the alert, cancel CrossTrade and the paid TradingView plan. The Kalshi bot needs neither.

Advice given: A, because the fee is spent and a paused eval cannot pass, but only if no extra month of CrossTrade or TradingView
has to be paid for it. Otherwise B. No new eval and no reset either way.

## Steps for the last try (only if the owner picks A)
No new script. Do it on a weekday between 4:20 PM and 11:55 PM New York: the script closes everything at 4:15 PM, and with these
settings it opens nothing before midnight.
1. Read the Lucid dashboard. If its numbers differ from the ones above, use the dashboard's.
2. Strategy settings, Inputs:

| Group | Input | Now | New |
|---|---|---|---|
| 01 | Trade New York Session | on | **off** |
| 03b | Asia: Risk Size Multiplier | 0.5 | **1** |
| 06 | Equity Risk Per Trade (%) | 0.75 | **3** |
| 06 | ATR Stop Multiple | 1.5 | **6** |
| 06 | Target (R) For R Multiple Mode / Fallback | 2 | **50** |
| 09 | Enable Sweep Engine | on | **off** |
| 13 | Contracts (MGC) Normally | 2 | **1** |
| 13 | Safety: No New Trades Within $ Of The Floor | 250 | **0** |

3. Group 13 as well: Account Start = today's date, time 21:20 (UTC, 9:20 PM in the picker, = 4:20 PM New York). Sync: profit -192,
   highest end-of-day profit 598, best day 598, trading days 10.
4. Delete the old alert and create a new one, see "The alert" in the checklist.
5. What to expect: the chart's past profit drops a lot. That is normal, these settings missed the lucky autumn. Until the first trade
   the 9:20 AM and 4:30 PM notes say since start $-192, room $210, paused no. Trades open between midnight and 3 AM New York
   and close by 4:15 PM.
   One full stop ($150 to $265) can end the eval.
6. If it passes, the script stops by itself. Work out the funded settings (group 13, Current Phase) before the next alert.

## What the tests showed (gold 2004 - Dec 24 2026, 1 micro, after fees, at today's size)
- **V11.0r loses in every stretch:** -$13, -$4 and -$3 a trade in 2004-07, 2008-19 and 2020-26. The autumn of 2026, on which it was
  tuned, was a lucky exception. V11.1 and V12 trade the same rules.
- **The Asia version** (entries only from midnight to 3 AM New York, stop 6 ATR, no target) made +$13, +$25 and +$37. It failed the test
  written down for it: the same rule loses on oil and holds in no group of 23 other markets. Better, not reliable.
- **Out of 100 new 25K evals:** V11.0r passes 26, and 7 to 9 ever pay out. Asia passes 37 to 43, and 9 to 16 pay out. Passing 80 would
  take about $90 a trade. With no edge at all the best possible bets pass 36.
- **After passing:** trading normally to +$1,000 and then one small trade a day (about +$112 or -$200) until five $100 days are done
  raises the chance of a first payout from about 30% to 41%, but not the average money.
- **Failed, don't repeat:** the OTE setup, V13 (busy candles), New York only, fading sweeps, breaks of hourly to monthly highs and
  lows and of session ranges, tight stops, close targets, early break-even, time exits, order flow, a Monte Carlo entry
  filter, 6,315 simple day-trading rules.
- **Repairs of V11.0r** (Dec 30: sweeps off, wider stop, trend filter, 72 Asia mixes, no VWAP) failed their marks too. Table at the end
  of `backtest/PATTERNS.md`.
- All these gold prices are used up. A new idea needs prices no test has seen, and its pass mark committed before its one run.
- Don't quote the 72% / 0.55% odds in the script's header. They are wrong.

## Rules
- Never ask for, repeat or commit the CrossTrade key, the Tradovate account name or the webhook URL.
- Never change the live script or suggest changing its inputs or alert unless the owner asks for it.
- Before giving any live step, check in the Pine code what the script does on live bars. Unchecked steps cost the owner real
  trades in December.
- Only the owner can use TradingView, CrossTrade, Tradovate and Lucid. Send exact steps.
- Losses are reported as losses. Nothing is called reliable without a passed test on unseen prices.
- `python -m pytest backtest validation -q` before a commit (39 tests, no download). Commit author: h0rny-spec,
  h0rny-spec@users.noreply.github.com.

## How the owner likes to work
- From an iPhone. Plain words, short answers, exact step lists, commands as one copy-paste line.
- No work that wasn't asked for or doesn't help: long chats use up their Claude limits.
- Say a warning once, then move on. Admit mistakes plainly.

## Kalshi bot: separate
It has its own repo (`kalshi-btc-bot`), its own chat on the server and its own handoff there. Leave it alone from a gold chat.
One thing this chat left open: `tools/idea_lab.py` there is best run once, on Jan 6. It scores data after Dec 25 separately, and
recordings are pruned after 30 days.
