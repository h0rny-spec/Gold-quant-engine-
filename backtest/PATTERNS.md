# Gold patterns: what held up and what didn't

Dec 27 2026. Tested on 6.5 million one-minute candles of spot gold in two separate stretches: 2008-2019 and
Feb 2020 - Dec 24 2026. A pattern counts as **held** only if it shows up in both. Afterwards the best ones were tried on prices
no test had touched before: gold 2004-2007, oil and 23 other markets.

## The short version
- **V11.0r as it is loses** in every stretch of gold.
- **The Asia version (section 1) is better than V11.0r in every stretch of gold, but it is not reliable.** It failed the test
  set for it, because the same rule loses on oil. It holds in no group of 23 other markets either.
- **An eval passes 37 to 43 times in 100 with it, 26 with V11.0r.** Only 9 to 16 in 100 ever pay out, 7 to 9 with V11.0r.
- **Reliable would mean about $90 a trade** on one micro (80 of 100 evals passed). The Asia version made $25 to $37 on the
  years it was picked on and $13 on the untouched ones. Nothing found here comes close to $90.

Money is per trade on **1 micro (MGC), after fees, at today's size of the market**. Gold moves about $97 on a normal day
now, which is $967 on one micro. Older years are scaled to that, so cheap and expensive gold count the same.

## 1. What improves V11.0r

| V11.0r, one change at a time | 2008-2019 | 2020-2026 | Years up (of 19) | Lucid 25K passed |
|---|---|---|---|---|
| As it is | -$4 | -$3 | 6 | 29% / 21% |
| New York and sweeps off (Asia only) | +$9 | -$1 | 13 | 46% / 18% |
| + stop 6 ATR instead of 1.5 | +$17 | +$23 | 15 | 47% / 42% |
| + no target, out at 4:15 PM | **+$25** | **+$37** | **17** | **46% / 41%** |

Lucid column: 1 micro, a new eval started on every trading day, passed within 6 months (2008-2019 / 2020-2026), with the
script's $250 safety buffer off. With it on, the last row is 40% / 36%.

**On prices never used before** (each test written down first, then run once):

| | V11.0r | Asia version |
|---|---|---|
| Gold 2004-2007 | -$13 a trade, 0 of 4 years up | +$13 a trade, 4 of 4 years up |
| Oil 2008-2015 | loses, 1 of 8 years up | loses, 2 of 8 years up |
| 23 other markets 2006-2020 (currencies, stock indexes, bonds, farm goods, gas) | not run | holds in no group of them |
| Gold from a second source 2006-2019 | not run | +$29 a trade, 12 of 14 years up |

The test counted gold and oil together, and together they lost: **failed**. The second source shows the gold numbers are no data
error. 268 trades in 2004-2007 are too few to prove that the pattern is real.

**What one eval is worth** (25K, 1 micro, up to a year for the eval and a year funded):

| | Pass | Ever pay out | Average money back per eval |
|---|---|---|---|
| V11.0r | 26 of 100 | 7 to 9 of 100 | about $66 |
| Asia version, edge as in the backtest | 43 of 100 | 13 to 16 of 100 | $127 to $285 |
| Asia version, edge as on the untouched years | 37 of 100 | 9 to 11 of 100 | $79 to $170 |
| No edge, best possible bets | 36 of 100 | | |

The first dollar figure uses the days in their real order, the second one days drawn at random. The payout rules come from other
sites, because Lucid's own help pages could not be opened from here.

**The four inputs:** Trade New York Session off, Enable Sweep Engine off, ATR Stop Multiple 6, Target (R) 50. The script
already skips 7 PM to midnight, so entries only happen from **midnight to 3:00 AM New York**. The wider stop also needs
Equity Risk Per Trade 3 and Asia Risk Size Multiplier 1, or the order size comes out as 0. Both Contracts inputs at 1 and
Eval Sprint Days at 0 keep it at one micro.

**What it feels like:** a trade on about half of all nights, 134 a year. 39% win. Average win $404, average loss $211. Up
to 15 losses in a row. Almost half of all months are red (worst about -$2,700). Deepest drop about $7,000, and up to two
years between new highs. Usual risk per trade $150 to $265.

**By year:** 2008 +$6,960, 2009 +$5,950, 2010 +$320, 2011 +$2,470, 2012 +$1,430, 2013 +$5,700, 2014 +$130, 2015 +$7,310,
2016 +$5,680, 2017 +$6,230, 2018 +$1,510, 2019 -$2,720, 2020 +$4,000, 2021 +$6,730, 2022 -$3,690, 2023 +$2,050,
2024 +$9,470, 2025 +$1,120, 2026 +$13,990.

**What speaks for it**
- Choosing only from the past: every January from 2011 on, take the best of 560 mixes of session, stop and exit on the
  years before and trade it for that year. It picked Asia with a wide stop every time and was up in 14 of 16 years.
- Luck: with the side of each day decided by a coin, the best of the 560 mixes never got that good in 4,000 tries.
- Nothing depends on one exact number: stops from 3 to 10 ATR, trend strength from 0 to 32, other trailing rules, entering
  up to an hour late and double slippage all stay above zero in both stretches.

**Weak points**
- It failed its test on new prices (see above), and on untouched gold it made less than half as much as before.
- The profit sits in few trades: without the best 50 of 2,536 almost nothing is left.
- About half of it is simply going with the last 12 hours. Sells made about 70% of the profit.
- One micro is still big for a $1,000 limit. An eval still fails more often than it passes.
- In November 2026 it made only about $220, against V11.0r's $3,430. It would have missed the great month.

## 2. How gold moves: 55 facts against a coin-flip chart
The coin-flip chart uses the same candles, each turned upside down at random. Whatever that chart does too is chance.
**The pattern that held: gold goes back and forth more than chance, from hour to hour and from day to day.**

| Fact | Gold 2008-19 / 2020-26 | Coin flip |
|---|---|---|
| An hour stays inside the hour before | 21% / 17% | 15% / 14% |
| An hour goes the same way as the one before | 45% / 47% | 49% / 50% |
| An hour that takes the last hour's high or low closes beyond it | 55% / 55% | 58% / 57% |
| A day stays inside the day before | 17% / 14% | 12% / 12% |
| A day goes the same way as the day before | 48% / 46% | 50% / 50% |
| A day takes yesterday's low | 44% / 44% | 50% / 50% |
| Yesterday closed in its bottom fifth: today takes that low | 78% / 79% | 85% / 86% |
| The day's high or low forms in Asia (6 PM - 3 AM) | 32% / 36% | 30% / 34% |
| The day's high or low forms from noon to 4:15 PM | 21% / 20% | 26% / 23% |
| Asia's range is broken later on one side only | 54% / 61% | 51% / 58% |
| Asia's range is broken later on both sides | 45% / 37% | 48% / 40% |
| The week's high or low forms on Friday | 26% / 27% | 30% / 30% |

These gaps are real but only a few points wide. No simple trade built on them paid the fees.

**Sounds like an edge, but a coin-flip chart does the same**
- When only one side of Asia's range breaks, the day closes beyond it 71-76% of the time.
- After yesterday's high or low is taken, the day closes beyond it 56-57% of the time.
- The side of Asia's range that breaks first: the day closes beyond it 51-52% of the time.
- Weeks and months: apart from Friday, and maybe Monday, nothing clearly differed from chance in both stretches. There are
  too few of them to be sure.

## 3. Highs and lows: the bigger the level, the better it is to follow the break
Enter when the 5-minute candle that first breaks the level also closes beyond it, out at 4:15 PM.

| Level | 2008-2019 | 2020-2026 | Trades a year |
|---|---|---|---|
| Last hour | -$11 | +$1 | 2,700 |
| Last 4 hours | -$6 | $0 | 760 |
| Yesterday | +$3 | +$2 | 140 |
| Last week | +$36 | +$59 | 30 (12 of 19 years up) |
| Last month | +$129 | +$62 | 7 (16 of 19 years up) |

Last month's break looked like the steadiest pattern here. On prices never used before, week and month breaks together made
$26 a trade on gold 2004-2007 (2 of 4 years up) and lost on oil: **failed**. They hold in no group of the other markets either.

**Fading a sweep loses.** Price takes a high or low, closes back inside, trade the other way: 13 of 14 tests lost, from the
last hour up to last week. V11.0r's own sweep setup lost in all seven years from 2020 to 2026 and is part of what drags it.

## 4. Sessions and hours
- Asia after midnight was best, London second, New York last, in both stretches. New York alone is about zero at best.
- 8 to 11 AM are the biggest hours: each covers about a third of a normal day's range. Other hours cover 10-26%.
- No hour and no weekday drifts enough to pay the fees in both stretches.

## 5. Stops, targets and break-evens: the steadiest result of all
884 exit rules on every V11.0r signal. The order from best to worst was nearly the same in both stretches (0.90 out of 1).
Results as a share of the money at risk per trade:

| Stop | 2008-2019 | 2020-2026 |
|---|---|---|
| 0.75 ATR | -17% | -21% |
| 1.5 ATR (V11.0r now) | -9% | -11% |
| 3 ATR | -1% | -3% |
| 6 ATR | +2% | +2% |
| Behind today's high or low | +2% | +2% |
| Behind yesterday's high or low | +2% | +3% |

- **Targets:** the closer, the worse. 1R -7% / -6%, 3R -3% / -4%, none -1% / -3%.
- **Break-even:** at 0.5R is the worst choice, at 2R with 0.3R locked in the best. V11.0r already does that.
- **Trailing:** close behind price costs money. A wide trail is about as good as none.
- **Closing after 15 to 60 minutes** costs money.

## 6. On and off switches
208 switches: hours, weekdays, trend, candle volume, volatility, levels. Which ones helped in 2020-2026 says nothing about
2008-2019 (close to 0 out of 1).
- **Busy candles** were the best filter of 2020-2026 and lost in 2008-2019. V13 was built on them and failed its test.
- Also reversed: after the narrowest day of seven, after a big day, bigger candles than normal.
- **Hurt in both:** stops of 1 ATR or less, New York from 11:30 AM to 3 PM, buying after the last 4 hours' low was taken
  (or selling after the high).
- **Helped in both, only a little:** trades near a round $50, trades after an inside day.
- **Going with the bigger move held.** Of 23 single readings that worked in both stretches (luck gives 1), all 23 say follow
  it: which half of the month's and the day's range price is in, this week's move, the last 12 hours.

## 7. Order flow
One year of real buy and sell volume from a gold perpetual. V11.0r guesses order flow from candle shapes, and the guess
barely matches the real thing (0.37 out of 1 on 5 minutes, 0.09 on 4 hours). Of 152 tests one held in both halves, and it was
worth far less than the fees. **Not useful for now.**

## 8. Monte Carlo, four ways
- **As an entry filter** (300 random futures drawn at every signal): no link with the real results, 0.00 to 0.03.
- **As a coin-flip chart** (section 2) and **as a luck test** (section 1): the most useful ones.
- **For pass odds:** reshuffled histories agree with the real order of events within about 7 points.

## 9. Can November come back?
V11.0r made 45 times its risk per trade that month. The next best of 83 months made 16, the average month lost 1.5. Nothing
measured the month before (trend, volatility, last result) told which month would be good. It cannot be switched on.

## Tested and failed, don't repeat
V11.0r as it is, the OTE setup, V13 (busy candles), New York only, fading sweeps, hourly and 4-hour levels, breaks of the
Asia, London or New York range, quick time exits, early break-even, small targets, the Monte Carlo entry filter, breaks of last
week's and last month's high or low, the Asia version on any market other than gold. Added Jan 2 2027: sitting out after
losses or a drop (119 rules, three strategies), silver as confirmation, the one-minute sweep + SMT + inversion method (details: V16).

The best-known published day-trading rule (S&P 500, "Beat the Market", 2024) is no way out either: an independent rebuild
(github.com/EmilOhligs/Case-Study-Intraday-Momentum-Strategy) shows it has earned about nothing since it was published.

## Repairing V11.0r, Dec 30 2026 (HistData spot gold, 2009-2025: a third price source)
Fixes were chosen on Jan 20 - Dec 28 2026 and the pass mark was written down before the run. 1 micro, after fees, today's size.
This feed has no volume, so the candle's range stood in for it. Its clock was checked: daily break and 8:30 jobs report line up.

| 2009-2025 | Total | Deepest drop | Win | Years up |
|---|---|---|---|---|
| V11.0r | -$26,684 | $34,133 | 36.4% | 3 of 17 |
| Sweeps off | -$27,090 | $34,876 | 36.5% | 5 of 17 |
| Sweeps off, stop 6 ATR | +$10,076 (t 0.4) | $19,966 | 42.2% | 10 of 17 |
| Same, trend strength 25 | +$4,283 (t 0.2) | $26,746 | 43.1% | 10 of 17 |
| Asia settings (`ASIA`) | +$49,631 (t 2.7) | $9,769 | 38.3% | 15 of 17 |

- No fix reached the mark (t of 1.65). `ASIA` was only a reference: it was designed on these same years, so this is no new proof.
- 72 Asia mixes, picked on 2009-2017 and checked on 2018-2025: 94% stayed above zero, none reached t 1.65. The best pick
  with 45% wins or more (stop 8 ATR, target 1.5R) fell from +$22,429 to +$1,634. A higher win rate did not last.
- `ASIA` itself fell from +$28 a trade (2009-2017) to +$15 (2018-2025).
- Retiring VWAP entries (the "Cleaned" script) did not help in 2026: +$961 against +$1,582 for V11.0r as it is.

## V14 (`pine/Gold_V14.pine`): the Asia version with a strong trend only, Dec 30 2026
`useNY=0 useSweep=0 stopAtr=6 rr=50 adxAsia=30`. Same prices, fees and size as the table above.

| | Trades | Total | Deepest drop | Win | t | Years up |
|---|---|---|---|---|---|---|
| V11.0r 2009-2025 | 7,700 | -$26,684 | $34,133 | 36% | -1.7 | 3 of 17 |
| V14 2009-2017 | 363 | +$20,711 | $3,050 | 43% | 2.3 | 8 of 9 |
| V14 2018-2025 | 348 | +$15,642 | $3,934 | 41% | 2.0 | 6 of 8 |
| **V14 2009-2025** | 711 | **+$36,354** | **$3,934** | 42% | 3.1 | 14 of 17 |
| V14 Jan 20 - Dec 28 2026 | 38 | +$11,985 | $668 | 63% | 3.5 | |

- Neighbours, 2009-2025: trend strength 17 +$49,631 (drop $9,769), 27 +$39,602 ($6,284), 33 +$29,707 ($4,062), 36 +$23,186 ($6,469).
- Slippage three times as high: +$23,749, 40% wins. Without the 10 best trades of 2009-2026: +$27,026 of +$48,339.
- Lucid 25K evals passed within 6 months, 1 micro: 50, 57, 41 and 49 of 100 in the four stretches of 2009-2025 (V11.0r 33, 26, 29, 22).
- Limits: 30 was chosen after seeing all these years, so the numbers are too kind. No unseen prices are left: only new days can prove it.
  About 43 trades a year, up to 10 losses in a row. The script's news guard was not part of the test. Not yet compiled in TradingView.
- Oct 20 - Dec 28 2026: 6 trades, +$845 (Oct 22, Oct 27, Nov 4, Nov 18, Nov 27, Dec 24). It misses V11.0r's great November.

**More trades for V14 (Dec 30 2026): nothing qualified.** Mark written first: on 2009-2017 the extra trades must average at least half
of V14's own $57. All at trend strength 30. Extra trades and their average, 2009-2017 / 2018-2025 / 2026:
pullbacks 205 at -$23 / 243 at +$37 / 31 at -$29; 7 PM to midnight 282 at +$25 / 311 at +$19 / 43 at -$19; London 3 to 6 AM 415 at +$1 /
347 at +$10 / 29 at +$36; London to 9:30 AM 766 at -$1 / 625 at $0 / 58 at +$6; New York to 11:30 AM 480 at -$5 / 349 at +$1 / 38 at -$19; all of
New York 786 at -$4 / 587 at -$4 / 71 at -$26. Mixed signals and Sunday evenings add no trades. The only dial is the trend strength itself:
27 gives 39% more trades and 9% more profit on 2009-2025 with a 60% deeper drop.

## V15 (`pine/Gold_V15.pine`): V14 plus breaks of the 10-day high or low, Dec 30 2026
The owner asked for many more trades with profit up and drawdown down. Second signal: the first 5-minute close of the day beyond the
highest high / lowest low of the 10 trading days before, 6 PM to 3 PM, stop 40% of the average range of the last 20 days, V14's exits.
One position at a time, 1 micro, out at 4:15 PM, done after 2 losses in a row.

| | Trades | Total | Deepest drop | Win | t | Years up |
|---|---|---|---|---|---|---|
| V14 2009-2025 | 713 | +$35,433 | $3,839 | 42% | 3.0 | 13 of 17 |
| **V15 2009-2025** | 1,723 | **+$64,269** | $6,111 | 46% | 3.4 | 14 of 17 |
| V15 2018-2025 | 828 | +$25,564 | $5,688 | 45% | 2.0 | 7 of 8 |
| V15 Jan 20 - Dec 28 2026 | 85 | +$11,878 (V14 +$12,326) | $1,277 | 51% | 2.4 | |

- **It failed the mark written before the run** (drop not above V14's). Trades, profit and win rate are up, the drop is 59% deeper.
- Neighbours 7, 8, 12, 15 days: +$61,065 to +$65,496. Stop 30% / 50% of a day: +$55,570 / +$58,945, weaker on 2018-2025 (t 1.4 / 1.5).
- Costs matter more than for V14: with slippage three times as high +$37,916, on 2018-2025 only t 1.0.
- Lucid 25K evals passed: 41, 56, 34, 38, 46 of 100 in the five stretches (V14 47, 63, 41, 47, 100). V14 is the better one for evals.
- Limits: 2018-2025 was looked at in several rounds, so these numbers are too kind. Breaks of last week's and month's high or low
  had failed a test that included oil; on gold they were positive. Spot prices have no contract rolls, MGC1! has: a roll can fake a break.
- Failed on the way: 768 mixes of all signals with a bigger-move filter (best pick fell from +$48,013 to +$8,871, drop $14,092);
  525 mixes of V14, breaks and evening entries (none keeps V14's drop); adding a second micro to winners (more profit, deeper drop).

## V16 (`pine/Gold_V16.pine`): strong breaks only, plus the videos' pullback entry, Jan 2 2027
The owner sent nine short videos and asked for one new strategy out of a sit-out rule (less drawdown), the videos' ideas and what
held in V11.0r. All marks were written before each run. Rerun the table with `python backtest/v16.py`.

**Clock repair first.** HistData's clock is an hour early since 2019 in the weeks when New York is on summer time and London is not
(seen in the daily break, now repaired). The V14 and V15 tables above still have that error, corrected numbers are below. The
"Repairing V11.0r" rounds were not rerun.

| | Trades | Total | Deepest drop | Win | t | Years up |
|---|---|---|---|---|---|---|
| V14 2009-2025 | 713 | +$38,321 | $3,153 | 43% | 3.2 | 13 of 17 |
| V15 2009-2025 | 1,725 | +$63,052 | $6,111 | 46% | 3.4 | 14 of 17 |
| V16 without pullback 2009-2025 | 1,287 | +$69,334 | $4,545 | 46% | 4.2 | 15 of 17 |
| **V16 2009-2025** | 1,621 | **+$76,235** | $4,139 | 44% | 4.3 | 17 of 17 |
| V16 2018-2025 (V15: +$24,346, drop $5,374) | 796 | +$31,037 | $4,139 | 44% | 2.5 | 8 of 8 |
| V16 Jan 20 2026 - Jan 1 2027 (V15: +$11,829, drop $1,277) | 87 | +$13,943 | $1,197 | 56% | 2.9 | |

Average win $440, average loss $262, longest losing streak 11, median stop $277. With slippage three times as high +$51,574.
Lucid 25K evals passed: 50, 53, 35, 49, 76 of 100 in the five stretches.

**What the videos teach** (Nasdaq futures, 30-second chart; 13 trades: 7 wins of 1.9 to 3R, 2 full losses, 4 about even; picked
clips, so no proof). Trade 9:33-10:10 AM and 2:15-2:35 PM New York. Have a side for the day. Wait until price has taken out a low or
high (the 9:30 "Judas" move, the 8:30 news lows, equal lows) or come back into a 5- or 15-minute gap or order block, at 50-79% of the
move (OTE). The S&P should not confirm the new low (SMT). Then a strong candle closes back through the last opposite gap (inversion):
enter at that close, stop near the low (0.05-0.115% of price), target the next untouched highs 1.8-3R away (equal highs, London highs,
midnight open), stop to entry after 1-1.5R, up to three tries on one idea.

**What the tests say**
- **The method by itself: fails.** 2,250 versions on Nasdaq with the S&P and 11,166 on gold with silver (five session windows),
  one-minute candles: none made money after fees in both halves. Before fees about zero; on gold fees eat 0.2-0.3R of every trade.
  Counting unclear candles as wins changes nothing. The same entries with V11.0r's hours and exits: the pick of 2009-2017 lost on
  2018-2025.
- **"Wait for a strong candle close": passes on gold.** Best of 135 video ideas on 2009-2017 and better than V15 on profit and drop in
  2018-2025 and 2026. Breaks on a weak candle (body under 70%) average -$5 / -$24 / -$5, on a strong one +$66 / +$31 / +$34. It helps
  for breaks of 3, 5, 7, 10, 15 and 20 days and beats 94% / 99% / 76% of random skips. Waiting for a later strong candle does not work.
  Not confirmed elsewhere: 10-day breaks on silver slightly better, on Nasdaq and S&P the opposite.
- **The pullback entry: the weaker part.** Found after all years had been seen. 506 trades, +$39 each; 78% of 432 neighbours are
  positive in all three periods. Entering at a fixed time in the same hours and trend also earns a little, so hour and trend do most
  of the work. It brings the number of trades back to V15's. Off: Signals = "Without the video pullback".
- **Sitting out: fails** on V15 and on V16. 119 rules (after 2-6 losses, after a drop, week and month limits, below its own average):
  every top pick of 2009-2017 made 2018-2025 worse. After losses the next trade wins as often as ever, so it skips good trades.
- **Silver as confirmation: fails.** 160 versions, 4 better in all three periods, luck alone gives 4.

**Limits.** 2009-2025 has been searched in many rounds, so these numbers are too kind. On a second 2026 feed (HistData, Jan 20 - Nov 13)
V16 made +$9,349 and V15 +$11,174 (first feed +$13,501 and +$11,519): strong breaks beat weak ones on both, the pullback earned
nothing on the second. From Nov 1 to Jan 1 the pullbacks lost $556 (6 trades). Nothing here is a promise; new days decide.
