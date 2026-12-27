# backtest/: V11.0r and the OTE setup on more than a year of real gold prices

TradingView only shows about two months of 5-minute bars, and V11.0r was tuned on those two months. This folder copies
its trading rules (`gold.cpp`) and runs them on 1-minute prices from Binance's public archive: the XAUUSDT gold
perpetual (Dec 2025 on) and the PAX Gold token (from Aug 2020). Nothing here touches TradingView, alerts or an account.

```bash
pip install numpy pandas pytest        # plus g++
python backtest/run.py fetch           # then: check | v11 | ote | evals, each under 30 seconds
python -m pytest backtest -q           # no download needed; includes a no-look-ahead test
```

## Is the copy right?
On Nov 6 - Dec 11 it finds 32 of TradingView's 42 listed MGC trades within 10 minutes, and all 32 have the same win or
loss. The rest differ because volume (VWAP, the sweep engine's delta) is not the same on the perpetual.

## Results (Dec 27 2026; after 2 ticks slippage and $2 a round trip)
**V11.0r, 1 contract, no account limits**

| Period | Trades | Win | Profit factor | Avg per trade |
|---|---|---|---|---|
| Jan 20 - Oct 17 2026, never used for tuning | 331 | 34% | 0.93 | -0.06R |
| Oct 18 - Dec 24 2026, the tuning period | 90 | 56% | 2.47 | +0.69R |

**A Lucid 25K eval started on every trading day, 45 trading days each** (exact V11.0r sizing and account rules)

| | Gold, 2026 | Gold token, Jun 2025 - Jan 2026 |
|---|---|---|
| V11.0r | 22% passed, 75% stopped at the floor | 66% passed, 24% stopped |
| V11.0r + OTE as on the slides | 21% passed, 78% stopped | 60% passed, 26% stopped |

The pass odds in the V11.0r header came from the tuning period only, so they are far too high.

**OTE** (higher high, pullback into 61.8-79% of the leg, fair value gap, limit order, big target)
- As on the slides, alone on 5m: 106 trades, 20% win, -0.24R (gold 2026); 80 trades, 25% win, -0.04R (token 2025).
- 13,824 versions (1/3/5/15 minutes, limit or confirmation, stops, targets, hours) were picked on Jun 2025 - Jul 2026
  and judged on Aug - Dec 2026. The average version lost about 0.1R a trade; 5% made money in both periods.
- As a filter on V11.0r's entries, or as a depth rule for its sweep engine: no reliable gain.
- **One lead: the 15-minute version** (`OTE15` in `run.py`): 15m chart, new higher high, pullback of at least 61.8%, buy
  the first candle that closes green above the last candle's high, stop under the swing low, 3R target, 1-hour trend,
  V11.0r's hours. It ranked first on the older part and then made +0.73R a trade (37 trades) in the judging part.
  Jun 2025 - Dec 2026: 154 trades, 44% win, +0.40R ±0.27, 16 of 19 months up, both directions. Most one-setting
  changes, a one-candle delay and 4x slippage stay positive. About 1.5 trades a week, median stop $149 a micro.

**Not proven.** On the token from Sep 2020 to May 2025 the same frozen rules lost 0.22R a trade (617 trades). That data
is rough ($1 price steps, 40-70% of the 5-minute movement is bounce), and adding the same roughness to the clean 2026
prices cuts the edge from +0.62R to about zero, so it can neither confirm nor rule it out. It needs real 1-minute gold
prices for 2020-2025, run once with the rules frozen. Do not trade it live before that.

## The deciding test, written down before running it (Dec 27 2026)
- Data: the public spot gold archive (`spot.py`), Feb 1 2020 - May 31 2025. Never used for any choice above.
- Rules: `OTE15` exactly as committed in 6da40dc, 2 ticks slippage, $2 a round trip, 1 contract. One run.
- **Holds** if the average trade is above zero and its 95% range (resampled by day) is too. **Fails** if the average is
  zero or less. Anything between is **unproven**. Only "holds" leads to a TradingView script.
