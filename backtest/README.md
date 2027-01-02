# backtest/: V11.0r, the OTE setup and gold's own patterns on 22 years of real prices

**Result (Dec 27 2026).** V11.0r as it is loses: every year from 2020 to 2025, and 13 of 19 years when old prices are
scaled to today's. The OTE setup, V13 and breaks of last week's or month's high or low failed the tests they had to pass.
**V11.0r with four inputs changed** (`asia.py`: entries only from midnight to 3:00 AM New York, a wide stop, no target) is better
on every stretch of gold, untouched years included, but it **failed its test too**: it loses on oil and holds in no group of 24
other markets. It passes 37 to 43 of 100 Lucid 25K evals, V11.0r 26. Nothing here is reliable. **Plain-words summary: `PATTERNS.md`.**

TradingView only shows about two months of 5-minute bars, and V11.0r was tuned on those two months. This folder copies
its trading rules (`gold.cpp`) and runs them on public 1-minute prices: spot gold (2008 on), Binance's XAUUSDT gold
perpetual (Dec 2025 on) and the PAX Gold token. Nothing here touches TradingView, alerts or an account.

```bash
pip install numpy pandas numba pytest  # plus g++
python backtest/run.py fetch           # Binance prices, then: check | v11 | ote | evals
python backtest/spot.py <archive>      # spot gold (clone command inside the file), then: run.py years, run.py decide, ideas.py
python backtest/spot.py old <archives>  # 2004-2019; and spot.py join for 2020 to Dec 2026 in one file
python backtest/asia.py                # then also: structure.py [old], v13.py [old], payouts.py (what one eval is worth)
python backtest/spot.py oil <archive>  # then: fresh.py, breaks.py [new]; for the other markets see markets.py
python -m pytest backtest -q           # no download needed; includes a no-look-ahead test
```

## The best version: `asia.py`
Results are in % of a normal day's range per trade after fees (1% is about $10 on one micro now). Trades of one day count
together in the t-values. Lucid: passed/failed within 6 months, 1 micro, no safety buffer, started on every trading day.

| | 2008-2019 | 2020-2026 | All | Years up | Lucid 25K |
|---|---|---|---|---|---|
| V11.0r as it is | -0.37 | -0.35 | -0.36 (t -1.9) | 6 of 19 | 29/71, 21/79 |
| `useNY=0 useSweep=0` | +0.88 | -0.11 | +0.51 (t +1.6) | 13 | 46/42, 18/70 |
| + `stopAtr=6` | +1.71 | +2.38 | +1.95 (t +3.0) | 15 | 47/53, 42/58 |
| + `rr=50` (= `ASIA`) | +2.62 (1,618 trades) | +3.79 (918) | **+3.04 (t +3.8)** | 17 | 46/54, 41/59 |

It was put together after all 19 years had been seen, so the t-value is too kind. **It failed its test on new prices** (next
section). Two tests on the same years that allow for the search:
- **Choose from the past:** every January from 2011 take the best of 560 mixes (7 session choices, 10 stops, 8 exits) on all
  earlier years and trade it that year: +2.78% per trade (t 3.2), 14 of 16 years up, Asia every time. V11.0r's own mix over
  the same years: -0.59%, 3 of 16.
- **Luck:** with random sides per day the best of the 560 never reached the real best (t 4.3) in 4,000 tries.

Controls, 2008-2019 / 2020-2026 (first version: no break-even, no trailing, +2.62 / +4.40): 15, 30 and 60 minutes late
+2.34 / +3.18, +1.87 / +3.63, +2.39 / +3.19; 4 ticks slippage a side +1.81 / +3.80, 10 ticks -0.64 / +1.68; the other side
-3.38 / -2.25; random minutes from midnight to 3 AM with a random side -0.50 / -0.04, with the side of the last 12 hours
+0.99 / +2.22, so about half of the result is plain trend following. Trend strength of at least 25 gives +3.53 / +6.43 on half
the trades. From Jan 20 to Nov 10 2026 spot gives +13.4 and the gold perpetual +11.4. With fees in old dollars instead of
today's share of the price 2008-2019 is -0.07.

The live script's news guard closes trades at 8:20 AM on CPI, jobs and PCE days. The backtest does not. Closing on all days
with a big 8:30 candle would cost 0.4 to 0.8 of the result.

## ASIA on prices it has never seen: `fresh.py` (written down before the first run)
Every study so far started in January 2008. The gold archive goes back to June 2004: those years were left out because they
have fewer minutes (200-250 of 276 five-minute candles a day), and no rule was ever run on them. The oil archive (WTI,
2005-2015) was downloaded today for this test. Checked before the run, without any trading result: no bad prints, and both
clocks are right (jobs report at 8:30, oil report at 10:30 New York, summer and winter).

The rule is `ASIA` with nothing changed. Gold: July 12 2004 - Dec 31 2007, fees at today's share of the price. Oil: 2008-2015,
the years with full sessions, less 1.1% of a normal day's range per trade, which is what gold's fees were on ASIA's trades of
2008-2026 (real oil fees are higher; the question is whether the pattern exists, not whether to trade oil). Run once:
- **HOLDS** if gold and oil are each above zero after fees and together have a t of at least 1.65;
- **FAILS** if together they are at zero or below;
- **UNPROVEN** otherwise.

If the edge is as big here as in 2008-2026 it passes about 9 times in 10; if it is half as big, about 4 in 10.

**Result (run once): FAILS.** Gold 2004-2007: 268 trades, +1.33% per trade (t 0.6), up in all 4 years; V11.0r as it is on the
same prices -1.35% (t -2.7), 0 of 4. Oil: 1,032 trades, -1.56% (t -2.0), 2 of 8 years up; V11.0r -1.07% (t -4.8). Together
-0.97% (t -1.2). So the pattern is not a general one, and on unseen gold it was less than half as big as in 2008-2026.

## Breaks of last week's and last month's high or low: `breaks.py` (written down before its run on unseen prices)
Seen on 2008-2026: the first 5-minute candle of a week or month that trades beyond the last one's high or low and closes there,
followed to 4:15 PM with a stop of 40% of a normal day's range: 685 trades, +5.5% (2008-2019) and +6.1% (2020-2026) per trade
after fees. Same unseen prices, same fees and same three outcomes as for `ASIA` above; week and month trades count together,
trades of one day once. If the edge is as big as before it passes about 7 times in 10; if half as big, 3 in 10.

**Result (run once): FAILS.** Gold 2004-2007: 143 trades, +2.7% (t 0.6), 2 of 4 years up. Oil: 274 trades, -3.6% (t -1.3), 2 of
8. Together -1.45% (t -0.6).

## Both rules on 24 other markets: `markets.py` (written down before its first run)
If one of the rules works on a group of related markets, trading several at once would make results steadier. Prices: Oanda's
1-minute history, January 2006 - May 14 2020, all clocks checked with the 8:30 jobs report and the 10:30 oil and gas reports.
Rules unchanged, 1.1% of a normal day's range off every trade. Five groups (currencies, US stock indexes, other stock indexes,
bonds, other commodities), two rules, so ten tries: a group **holds** at t of at least 2.6 with trades of one day counted once,
is **worth a closer look** from 1.65, otherwise it does not hold. Not deciding, only printed: oil 2016-2020, and gold from this
second feed (2006-2019), which shows whether the gold result depends on the source of the prices.

**Result (run once): nothing holds, no group reaches even 1.65.** Per trade, t in brackets:

| | ASIA | Week and month breaks |
|---|---|---|
| Currencies (6) | -0.73% (-1.6) | -1.86% (-1.7) |
| US stock indexes (3) | -2.08% (-3.1) | -3.34% (-2.0) |
| Other stock indexes (5) | +1.07% (+1.0) | +0.99% (+0.6) |
| Bonds (4) | -3.76% (-2.8) | -3.61% (-2.9) |
| Other commodities (5) | -0.99% (-1.3) | +0.96% (+0.9) |
| Oil 2016-2020 | -1.60% (-1.6) | -0.85% (-0.2) |
| **Gold, second feed 2006-2019** | **+2.96% (+3.4), 12 of 14 years up** | +4.47% (+1.9), 9 of 14 |

So the gold result does not come from one broker's prices, but the pattern is gold's alone and cannot be spread over markets.

## What one eval is worth: `payouts.py`
Eval and funded stage played to the end, 1 micro, no buffer, up to a year each; of 100 evals, with the days in their real order /
drawn at random. The payout rules are those in the live script (other sites agree; Lucid's own pages could not be opened).

| | Pass | Ever pay out | Money back per eval |
|---|---|---|---|
| V11.0r as it is | 26 / 26 | 9 / 7 | $66 / $66 |
| ASIA | 43 / 44 | 13 / 16 | $127 / $285 |
| ASIA if a trade made $13 (untouched gold) | 37 / 37 | 9 / 11 | $79 / $170 |
| ASIA if a trade made $0 | 32 / 31 | 6 / 8 | $47 / $106 |
| ASIA if a trade made $100 | 83 / 84 | 69 / 65 | $2,157 / $2,095 |

With no edge the best possible sequence of bets passes a 25K eval 36% of the time (38% without any costs), worked out exactly by
going backwards from the target. So settings alone cannot do it; 80% needs an edge of about $90 a trade. Several sites say that
Lucid bans all-or-nothing trading (a trade that wins or loses 80% of the loss limit), so no plan may rely on that.

## Pass odds: `lucid.py`
It plays an eval trade by trade with the live script's own rules and fails the account when price touches the floor. Seen
like the script (closed trades only) it ends 178 of 178 evals of `ASIA` in 2026 the same way as the exact copy, and 90-94% of
V11.0r's, whose odds it overstates by about 6 points. The same trades with the edge and the fees taken out pass
32-37% of the time.

## Seven years: Feb 1 2020 - Nov 10 2026, spot gold
1 micro contract, no account limits, after 2 ticks slippage and $2 a round trip.

| | Trades | Win | Profit factor | Avg per trade (95% range) | Total |
|---|---|---|---|---|---|
| V11.0r | 3,128 | 35% | 0.85 | -0.126R (-0.177 to -0.077) | -$14,721 |
| V11.0r + OTE as on the slides | 3,320 | 34% | 0.86 | -0.121R (-0.171 to -0.070) | -$14,361 |
| OTE as on the slides, alone | 651 | 24% | 0.78 | -0.192R (-0.333 to -0.044) | -$4,410 |

V11.0r by year, 2020 to 2026: -$2,478, -$1,965, -$2,079, -$2,092, -$1,710, -$3,384, -$1,014.

A Lucid 25K eval with V11.0r, started on every trading day, 110 trading days each:

| Started in | 2020 | 2021 | 2022 | 2023 | 2024 | Jun 2025 - Jan 2026 | Jan 20 - Nov 10 2026 |
|---|---|---|---|---|---|---|---|
| Passed | 5% | 0% | 3% | 1% | 8% | 23% | 18% |
| Hit the floor | 95% | 100% | 97% | 96% | 92% | 77% | 82% |

## The deciding test of the 15-minute OTE: Feb 1 2020 - May 31 2025
The period was never used to choose anything. Written down before the run: **holds** if the average and its 95% range are
above zero, **fails** if the average is zero or less, anything between is unproven.

| | Trades | Win | Profit factor | Avg per trade (95% range) | Total | With zero costs |
|---|---|---|---|---|---|---|
| 15-minute OTE (`OTE15`, rules frozen) | 913 | 33% | 0.92 | -0.071R (-0.162 to +0.025) | -$2,382 | +$2,211 |
| V11.0r, same dates | 2,466 | 35% | 0.79 | -0.155R (-0.210 to -0.101) | -$12,936 | +$946 |

It **fails**, so there is no TradingView script for it. By year: +$162, -$485, -$1,150, -$1,988, +$1,113, -$34. Evals
started in 2020 passed 24%, in 2021-2024 2% to 4%. Cheaper gold makes fixed fees weigh more, but with all prices doubled
to about today's level the 15-minute OTE (-0.068R) and V11.0r (-0.044R) still lose.

## V13 and its deciding test (written down before any price older than 2020 was read)
V13 (`v13.py`) was found on 2020-2026: V11.0r's pullback, VWAP and zone signals (no sweeps), only when the signal candle
has at least 1.25x the usual volume of its clock time, New York + Asia + London windows, stop 6 ATR, no target, no
break-even, no trailing, flat at 4:15 PM, at most 2 trades per session. It was picked from 2,160 combinations, so its
2020-2026 result (+4.9% of a day's range per trade, up in 7 of 7 years) is too kind by an unknown amount.

The test: the same author's 2004-2019 archives, every year with at least 200 sessions of 1,000+ minutes, fees at today's
share of the gold price, all other settings frozen. Run once. V13 **holds** only if all three are true, otherwise it **fails**:
1. average per trade after fees above zero with t of at least 1.65 (trades of one day count together);
2. more than half of the years up;
3. a better average than V11.0r as it is on the same prices.

Printed beside it but not deciding: 2R target, no volume filter, each session alone, and the trend vote at 8:00 AM (its
own mark: t of at least 1.96 and more than half of the years up). If V13 fails there is no TradingView script for it.

**Result: V13 FAILS** (run once, 2008-2019): 2,611 trades, +0.01% per trade (t 0.0), 5 of 12 years up. V11.0r as it is
-0.37%, trend vote -0.97% (fails its own mark too), 2R target -0.42%, no volume filter +0.29%, New York -1.32%, London +0.97%,
Asia +1.62% (t 1.0). Busy candles, its main idea, did worse than quiet ones in those years.

## Simple ideas (`ideas.py`)
6,315 rules: fixed hours, with the trend, following or fading an earlier move, opening ranges, yesterday's high and low.
After costs every family lost on 2020-2022. The best rule's t-value is 1.5, and markets with random daily directions give
a best of 1.8. Two overlapping rules (follow the 21:00-01:00 move to 10:00, the 22:00-23:00 move to 15:00) were up in all
seven years; random markets do at least that in 8% of cases, so that is not evidence. **No edge found.**

## Structure of the chart: `structure.py`
55 facts about hours, days, weeks and months against 40 coin-flip charts made of the same candles. 18 or 19 (one is
borderline) differ in both periods. The list is in `PATTERNS.md`, together with the results of the studies whose scripts are
not kept here: 208 switches, 884 exit rules, 1,269 single readings, breaks of highs and lows, real order flow, the Monte Carlo
entry filter, and a machine-learning model on day, week and month readings (yearly retraining, after fees: Sharpe 0.7-1.0
over 2012-2026, about the same as the simple Asia version).

## Is the copy right?
On Nov 6 - Dec 11 it finds 32 of TradingView's 42 listed MGC trades within 10 minutes, all 32 with the same win or loss.
Per contract its wins are $9 smaller and its losses $5 smaller, so it is not harsher. The other trades differ because
volume (VWAP, the sweep engine's delta) is not the same. Spot and perpetual agree on Jan 20 - Nov 10 2026: 359 trades,
profit factor 1.02 against 362 trades, 1.02.

The spot archive says UTC, but most of its files before mid-2025 are on an Eastern European clock. `spot.py` repairs
that: afterwards no price falls inside the daily market break, and all 75 months line up with the Binance prices.

## Earlier results on Binance prices, 2025-2026
- V11.0r on the perpetual: Jan 20 - Oct 17 2026, never used for tuning, 331 trades, profit factor 0.93, -0.06R; Oct 18 -
  Dec 24 2026, the tuning period, 90 trades, 2.47, +0.69R. The pass odds in the V11.0r header came from that period only.
- The gold token made V11.0r look good for Jun 2025 - Jan 2026 (evals: 66% passed in 45 trading days, 88% in 110). Spot
  gold says 40% and 23%. Do not quote the token's numbers.
- OTE search: 13,824 versions were picked on Jun 2025 - Jul 2026 and judged on Aug - Dec 2026. The average version lost
  about 0.1R a trade; 5% made money in both periods. As a filter on V11.0r's entries: no reliable gain.
- The best one, `OTE15`, made +0.40R a trade over Jun 2025 - Dec 2026 (154 trades, 16 of 19 months up). It then failed the
  deciding test above: picking the best of thousands on 19 months found luck, or a period that suited it, not an edge.
