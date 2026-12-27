# backtest/: V11.0r and the OTE setup on seven years of real gold prices

**Result (Dec 27 2026): none of it makes money.** V11.0r lost in every year from 2020 to 2025 and was down in 2026
until November; only the two months it was tuned on were good. The OTE setup from the slides loses alone and does not
help V11.0r. The best OTE version failed the one test it had to pass. Do not buy or reset an eval to run any of them.

TradingView only shows about two months of 5-minute bars, and V11.0r was tuned on those two months. This folder copies
its trading rules (`gold.cpp`) and runs them on public 1-minute prices: spot gold (2020 on), Binance's XAUUSDT gold
perpetual (Dec 2025 on) and the PAX Gold token. Nothing here touches TradingView, alerts or an account.

```bash
pip install numpy pandas pytest        # plus g++
python backtest/run.py fetch           # Binance prices, then: check | v11 | ote | evals
python backtest/spot.py <archive>      # spot gold (clone command inside the file), then: run.py years, run.py decide, ideas.py
python -m pytest backtest -q           # no download needed; includes a no-look-ahead test
```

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

## Simple ideas (`ideas.py`)
6,315 rules: fixed hours, with the trend, following or fading an earlier move, opening ranges, yesterday's high and low.
After costs every family lost on 2020-2022. The best rule's t-value is 1.5, and markets with random daily directions give
a best of 1.8. Two overlapping rules (follow the 21:00-01:00 move to 10:00, the 22:00-23:00 move to 15:00) were up in all
seven years; random markets do at least that in 8% of cases, so that is not evidence. **No edge found.**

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
