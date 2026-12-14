# Gold V12.0 Lucid: architecture, audit, defaults and validation protocol

Files:
- `pine/Gold_V12_0_Lucid.pine`: the strategy (Pine Script v6).
- `pine/Gold_V11_0r_Lucid.pine`: the unchanged V11.0r baseline.
- `validation/lucid_mc.py`: the report, Monte Carlo, A/B and walk-forward tool.

> **Status: V12.0 is not backtested.** It was written and checked without TradingView or MGC data:
> - It parses with a Pine v6 grammar (pynescript).
> - Every name is declared before use.
> - It has about 880 global variables (under Pine's per-scope limit), 12 `request.*` calls (limit 40) and 37 plots
>   (limit 64).
> - Every V12 change can be switched off with one input (group 16 "V11.0r Parity Mode").
>
> Each number below that is not marked as yours is a design value to test, not a result. Section 6 is the
> protocol that turns these values into evidence before any real-money use.

---

## 1. Audit of V11.0r

### 1.1 Lookahead and repaint audit

All 12 data requests in V12, with a verdict for each:

| Line | Request | Verdict |
|---|---|---|
| 904–909 | `request.security(tf, ta.ema(close, n)[1], lookahead_on)` for tf1, tf2, classicHtf | **Safe.** `[1]` with lookahead_on returns the last *completed* higher-timeframe bar. History and realtime give the same value. |
| 1241 | `f_htf()` returns `[lph[1], lpl[1], bias[1]]` with lookahead_on | **Safe.** Every element is offset by one HTF bar. |
| 1242–1243 | PDH/PDL and PWH/PWL as `[high[1], low[1]]` on D/W with lookahead_on | **Safe.** The previous session and week only. |
| 956 (V12) | Regime HTF efficiency ratio `f_kerPrev()` = `k[1]` with lookahead_on | **Safe.** Same idiom. |
| 2241 (V12) | 20-day average daily range `ta.sma(high-low, 20)[1]` on D with lookahead_on | **Safe.** Completed daily bars only. |
| 1292 | `request.security_lower_tf("1", …)` | **Safe at bar close.** The strategy computes on bar close (`calc_on_every_tick` off), so the arrays hold the closed 1m bars of the closed 5m bar. Two caveats: the 1m history is shorter than the 5m history, and the "delta" is a close-location estimate (`v·((c−l)−(h−c))/(h−l)`), not exchange-reported CVD. |

None of the requests repaint. The real backtest-versus-live gaps are execution, not lookahead:

- `process_orders_on_close=true` fills market entries at the signal bar's close. Live, the alert fires at that close and
  CrossTrade fills a moment later, at about the next bar's open. The 2-tick slippage setting is the only allowance for this, so
  section 6 adds +1 and +2 ticks per side as stress.
- TradingView fills take-profit limit orders on a touch, with no slippage and no queue position. Enable **Bar Magnifier**
  (Properties) if your plan has it. It makes the order of stop and target hits inside a bar realistic.
- Stop and target hits inside one 5m bar are resolved by TradingView's bar model unless Bar Magnifier is on.

### 1.2 Dead break-even (fixed)

`beR = 2.0` with a `2.0R` target: the target fills first, so the break-even never moves the stop. The
`trailActR = 3.0` trail can never act on 2R targets either. Fix: the **profit-lock ladder** (section 2.6). The
configuration warning in the script now flags a break-even that is not below the target.

### 1.3 "Skip Mixed Signals" (kept, and made testable)

This is not a bug. It was added on purpose in V9.1, and it is an *inverted* confluence filter: two engines agreeing on
one candle usually means late, extended price, not a better entry. Whether that holds for MGC is an empirical question,
so it is now `Mixed Signals = Skip (V11.0r) | Allow | Boost (+1 micro)` (group 11). Run all three exports through
`wfo` (section 6.4) and keep Skip unless Allow or Boost wins out of sample, with PBO < 30%.

### 1.4 Hidden max-stop gate in Lucid mode (documented, unchanged by default)

In Lucid mode the contracts come from the Lucid rules. The `% risk` quantity (`0.75% × session × bounce × sweep ×
drawdown multiplier` of equity) only has to be above 0, so it acts as a hidden **maximum stop** filter. At $25K:

| Session | Max stop |
|---|---|
| Asia | ≈ 8.97 points |
| London | ≈ 13.7 points |
| NY | ≈ 18.35 points |

The drawdown guard halves all three. The session multipliers have no other effect on Lucid size. V12 keeps this
behaviour, because it is part of what produced your results. `lucMultOn` (group 21) lets you test applying the
multipliers to the micros instead.

### 1.5 Gates measured on the whole backtest history (fixed after Account Start)

V11 measured three things on `strategy.equity` / `eqPeak` of the *whole backtest*:
- the % risk gate above,
- the daily loss % (`maxDailyLossPct`),
- the drawdown guard (`ddGuardPct`).

The chart copy and the alert copy start their history on different bars, so after a losing month they can disagree on
whether a trade is allowed. With `v12Anchor` (group 16, on), after Account Start these use the Lucid account's own
balance and peak. Before Account Start, and in Parity Mode, the behaviour is V11.0r's.

### 1.6 Other findings

- **LB Long counted as short** in the long/short statistics and the exit label: `entry_id == "Long"` missed "LB Long".
  This is a display fix only (`str.contains`).
- **`tradesToday` resets per VWAP session** (Asia, London, NY), not per trading day. `Max Trades` is therefore a
  per-session cap. Unchanged, for parity; noted so the number is read correctly.
- **The 1m data limit:** TradingView keeps less 1m intrabar history than 5m history. A backtest that starts before the
  1m history begins runs the sweep engine's 1m confirmation and the V12 delta filters as "no data". Start backtests where
  1m data exists, or judge the 1m-dependent engines only on that part.

### 1.7 Modules switched off in V11.0r

These cannot be judged without data. Each is a test case in section 6.3 rather than a guess:

| Input | V11.0r | Hypothesis to test |
|---|---|---|
| `useLondon` | off | London (02:00–08:00) carries the day's first real move in gold. The V11 engines were tuned for NY and Asia. With the hidden max-stop gate at 13.7 points, London trades also need the London ADX floor. Test it on its own. |
| `swUseKz3` | off | The NY PM kill zone after 13:30 sees thinner liquidity and the 16:15 flatten cuts the runway. Expect fewer, lower-quality sweeps. |
| `useFVG` | off | FVGs add targets and POIs, so more trades, but each FVG gate also loosens the zone filter. Test it with Next Zone targets only. |
| `bounceMode` | Off | Counter-trend zone bounces: Module A (VWAP band fade) is a stricter version of the same idea, gated to the Balanced regime. Test A first. |
| `lbOn` | off | Replaced by Module C (London breakout+). Test the V12 version. |

---

## 2. V12 architecture

```
closed 5m bar ──► session state, VWAP + volume-weighted SD bands, day/week counters
             ──► indicators (EMA, ADX/DI, ATR) ──► 60m/15m/classic trend gates   (all [1] + lookahead_on)
             ──► REGIME ENGINE (section 10b): Trend / Balanced / Chop
             ──► V11 engines, unchanged: Pullback, VWAP, Zone, Bounce, Sweep (1m confirm)
             ──► V12 modules, only when every V11 engine is silent:  B (NY opening range) > A (VWAP fade)
             ──► router: label, mixed flag, A-grade flag, stop/target per engine
             ──► gates: sessions/kill zones, mixed mode, red-day protocol, green-day guard, day-done, regime block
             ──► sizing: Lucid contracts → funded room / eval sprint → Kelly (optional) → module multipliers
                         → mixed boost → red-day risk cap → green-day guard cap → DLL cap → eval day-cap trim
             ──► entry: FLATPLACE market order + Tradovate bracket (unchanged CrossTrade strings)
             ──► exits: Tradovate bracket = original stop/target (backstop)
                        TradingView-managed: ladder, optional open-profit lock, time decay, trail, EOD/news/holiday
                        flatten → one full CLOSEPOSITION; safety closes 5 and 15 min after the flatten
London breakout+ (Module C) runs beside the core engines as before (1 micro, ids "LB Long"/"LB Short").
```

The design rule was **V11.0r stays intact**. The new engines only trade when V11 is silent, and Parity Mode
reproduces V11.0r, so any A/B difference comes from V12.

### 2.1 Regime engine (group 17)

Every input is a closed bar. The higher-timeframe value comes from the previous completed 60m bar.

- **Trend points (0–5)**, one for each of:
  - 5m Kaufman efficiency ratio ≥ 0.30;
  - 60m efficiency ratio ≥ 0.25;
  - ADX ≥ 20 and rising versus 3 bars ago;
  - Choppiness Index(14) ≤ 45;
  - |session-VWAP slope| ≥ 0.30 ATR over 6 bars.
- **Trend** = 3 or more points.
- **Chop** = ATR percentile rank ≥ 90% over 150 bars, together with an efficiency ratio < 0.18 or Choppiness ≥ 61.8.
  That is high volatility with no direction: the regime that stops out both trend and fade entries.
- **Balanced** = everything else.
- **Squeeze** (Bollinger 20/2 inside Keltner 20/1.5) and **squeeze fired in the last 4 bars** feed Module A. A fade
  right after a squeeze release fights the expansion.

The regime engine only routes the V12 modules. Blocking the V11 engines in Chop (`rgBlockChop`) is off until tested.
The status box and the data window show the regime, the points and every input, so you can check the classifier on
the chart before trusting it.

### 2.2 Module A: VWAP σ-band mean reversion (group 18, off)

**Rationale.** On non-trend days, intraday futures tend to revert toward the session VWAP once price reaches about 2
volume-weighted standard deviations. On trend days the bands "walk" and fades lose.

**Edge conditions.** Every one of these must hold:
- Balanced regime, ADX ≤ 22, no squeeze release.
- Tag of the 2σ band within 3 bars.
- RSI(7) exhausted (≤ 25 / ≥ 75) and turning.
- A reversal candle closes back inside the band, on the far side of VWAP.
- Fewer than 3 of the last 6 closes outside the band (no band walk).
- 1m delta agrees.

**Trend-day cut-off.** A close beyond 3σ ends fades on that side for the session.

**Exits.**
- Stop: beyond the 3-bar extreme plus 0.2 ATR, at least 0.6 ATR.
- Target: VWAP (or 0.5σ short of it, or fixed R), capped at 2.5R. Skipped when under 1R.

**Exposure.** 1 trade per session, half size. Windows: NY 10:00–14:45 and Asia 20:00–02:00. The NY open's first 30
minutes are left to Module B.

### 2.3 Module B: NY opening range (group 19, off)

**Range.** 09:30–09:45 by default. The COMEX gold pit opens at 08:20, so test 08:20–08:35 as well.

**Breakout.**
- The first 5m close beyond the range by 0.1 ATR.
- A displacement body of at least 0.5 ATR.
- The 60m trend gate and the 1m delta agree.
- Stop at the range middle (or the far side); 2R target.

**Failed breakout.**
- Price trades beyond the range, then a rejection candle closes back inside.
- Stop beyond the sweep extreme.
- Target: the range middle (or the far side), at least 1R. Balanced regime only.

**Limits.** One ORB trade per day, and none in Chop.

### 2.4 Module C: London breakout+ (group 20; the add-on switch stays in group 15)

The V11.0r add-on (stop orders 2 ticks beyond the 20:00–01:00 Asian range, placed at 00:55) gets four upgrades:

- **Compression filter.** Trade only if the Asian range is ≤ 45% of the 20-day average daily range. Breakouts from
  compressed ranges have room; wide Asian ranges have already spent the move.
- **Optional 5m close confirmation** instead of stop orders. Entry on the first 01:00–05:00 close beyond the range by
  0.1 ATR, with a 0.3 ATR body, EMA 20/50 and the London ADX floor agreeing. It removes the wick fakeouts that trigger
  stop orders, at the price of a worse entry.
- **Failed-break exit.** If price closes back inside the range by 25% of its width, close the trade. The breakout
  thesis is dead, so don't wait for the full stop.
- **Range-mid stop option.**

### 2.5 Module D: the "adaptive R:R green-day builder", and why it is *not* a lower first-trade target

The brief asked for a 1.25–1.75R target on the first trade of the day. Your own Dec 13 hold-out (Nov 21–Dec 11)
rejects that:

| Configuration | Result |
|---|---|
| 0.10 body, **2R** | +$8,178 |
| 0.05 body, 3R | +$7,142 |
| 0.05 body, **1.75R** | +$5,765 |

Your conclusion was "never set the target below 2R". V12 respects it and builds green days without cutting the target:

1. **Profit-lock ladder** (section 2.6). Trades that went 1.25R in your favour can no longer end red.
2. **Green-Day Guard.** Once the day's closed profit reaches $150, at least 50% of the day's best closed profit is locked.
   The next trade is sized so a full stop (plus round-trip costs) still leaves the day at or above the lock. If no micro
   fits, the day is done, and the status box says "GREEN DAY LOCKED".
3. **Red-day protocol.** After a loss leaves the day red, the next trade must be A-grade: a sweep, 2+ engines, a
   zone-backed fade, an ORB in the Trend regime, or a core trade in Trend with the HTF bias agreeing. The 2-losses
   streak stop stays.

Why the red-day protocol **does not cut size** by default (`gdT2Mult = 1.0`):

- With integer micros, 0.75 × 2 micros floors to 1 micro.
- A 2R win on 1 micro after a 1R loss on 2 micros nets 2R × 1 − 1R × 2 = 0 before costs. The day stays red after
  commissions.
- A size cut on trade 2 therefore turns "recover the day" into "lose less", and it costs green days.
- Filter quality instead (A-grade only) and keep the size.

### 2.6 Module E: CrossTrade-safe exits (group 16)

There are no partial exits. CrossTrade's PARTIAL syntax could not be verified, and a partial fill that gets out of sync
with Tradovate is the worst failure mode for a prop account.

**Ladder levels** (the stop only moves in your favour):

| When the trade reaches | Stop locks at |
|---|---|
| 1.25R | +0.20R |
| 1.60R | +0.80R |
| 2.20R | +1.50R (only relevant for sweeps at 3.5R and Next-Zone targets) |

**How it fills.**
- The ladder moves only the TradingView stop. When it fills, the alert is the same full `CLOSEPOSITION` as every V11
  exit.
- The Tradovate bracket keeps the original stop and target, so a missed alert can't leave the trade unprotected.

**The trade-off.** With no drift after the entry (a martingale), the ladder is expectancy-neutral. From 1.25R:
- With the ladder, P(reach 2R before falling to +0.2R) = (1.25 − 0.2)/(2 − 0.2) = 58.3%, so E = 0.583 × 2 + 0.417 × 0.2 = 1.25R.
- Without it, P(reach 2R before −1R) = 2.25/3 = 75%, so E = 0.75 × 2 − 0.25 = 1.25R.

So the ladder trades some full 2R wins for **no full losses after 1.25R**: more winning trades, fewer red days, lower
variance. If trades that reach 1.25R tend to keep going (positive drift, momentum), the ladder costs some expectancy.
That is exactly what the A/B test in section 6.3 measures.

**Time-decay exit (off).** After 15 bars, if the trade never reached 0.5R and momentum stalls (close back through EMA 20,
or the 3-bar 1m delta against it), V12 either tightens the stop to −0.5R or exits at market.

**Open-profit day lock (off).** While a trade is open, the stop follows the day's lock (50% of the best of closed profit
and closed-plus-open profit) once that reaches $150.

### 2.7 Sizing inside the Lucid limits (group 21)

**Fractional Kelly (off; funded only by default).** f\* = W − (1 − W)/b, computed from the last 40 trades' R-multiples.

- W and b are shrunk toward a prior of 20 trades at W = 0.55, b = 1.6. With a small sample the prior dominates, which
  keeps the estimate stable.
- Risk = ¼ f\* × the room above the floor × the drawdown multiplier. That is between 1 micro and the Max Micros setting.
- Sizing on the *room above the floor*, rather than on equity, is the drawdown-constrained optimum (Grossman–Zhou / CPPI).
  It is the same principle as the script's funded "15% of room" rule, made adaptive.
- Kelly is off in the evaluation, because the eval sprint is already a deliberate high-variance choice.

**Every other limit still applies after Kelly:**
- DLL cap: no trade whose full stop could cross $600 − $50;
- eval day cap ($620) and the target trim;
- $250 floor buffer;
- 2-loss streak stop.

---

## 3. Recommended settings

Since the Dec 13 parity test, the V12 defaults reproduce V11.0r trade for trade, plus one change: +1 micro on
sweep trades (group 21; funded only since the Dec 13 eval update, which also caps eval risk at 25% of the room above the floor and keeps $150 above it). The ladder, the account anchor, the Green-Day Guard and the red-day rule are off: on
V11.0r's Oct 19 – Dec 11 data they could only remove or shrink winning trades. Each one stays available to test.

### 3.1 Lucid evaluation (50% consistency)

| Group | Setting | Value | Why |
|---|---|---|---|
| 13 | Phase | Evaluation | |
| 13 | Contracts normally / in a drawdown | 2 / 1 | V11.0r |
| 13 | Eval sprint | 5 days, 30% of room, max 4 micros, ends at $400 below peak | V11.0r value. Keep it only while `mc` shows eval fail < 1% (baseline) and < 2% (stress). |
| 13 | Daily profit cap | $620 | Just under 50% of $1,250, so one day can never break consistency |
| 13 | Aim only for what is left / stop once passed | on / on | |
| 13 | DLL / buffer / floor buffer | $600 / $50 / $250 | |
| 13 | Eval: max risk per trade, % of room above the floor | 25% | Dec 13 eval sim from the live account ($719 room): pass 83% (unchanged); stressed (20% of winners become losers, 25% worse fills) 57% → 67%. |
| 13 | Keep above the floor after a full stop | $150 | A trade whose full stop would leave less is shrunk or skipped (London breakout too). |
| 16 | Parity Mode | off | |
| 16 | Anchor gates to the account | off | Keeps the live alert identical to V11.0r; test before using |
| 16 | Profit-lock ladder | **off** | Failed step 2 on Dec 13: vs Parity (Oct 19–Dec 11) it cut 9 shared trades by $1,831, 8 of which reached 2R, and the smaller equity then triggered the V11 drawdown guard and 1-micro sizing. |
| 16 | Time-decay exit | off | |
| 11 | Mixed signals | Skip (V11.0r) | Until `wfo` says otherwise |
| 17 | Regime engine | on (routes modules only); block core in Chop off | |
| 18/19 | Modules A/B | off | Test order in 6.3 |
| 15/20 | London breakout | off; when tested: "5m close confirm", compression 0.45, failed-break exit on | |
| 21 | Green-Day Guard | off | Removed winning trades in the Dec 13 test |
| 21 | Red-day protocol | off | Same |
| 21 | Sweep extra micros | +1, max 4, **funded only** | Dec 13 backtest: +$503 net (+$9,011 vs +$8,508), open DD $446 → $569; in the eval three of the six boosted sweeps hit the $620 day cap anyway, so it is funded only. Only 6 sweep trades: re-check on a longer backtest. |
| 21 | Kelly, Lucid multipliers, day-done, open lock | off | |

### 3.2 Lucid funded

Same as the evaluation except:

| Group | Setting | Value | Why |
|---|---|---|---|
| 13 | Phase | Funded | |
| 13 | Room sizing | on, 15%, 2–4 micros | V11.0r. Also test min 1: the 2-micro minimum dominates while the room is under ~$1,350 at a 10-point stop. |
| 13 | Simulate payouts | on | |
| 21 | Green-Day Guard | off for now; if tested: arm **$200**, lock 50% | Lucid payouts need 5 days of $100+, so the $100+ day is the funded KPI. At $200 × 50% the lock is ≥ $100: once armed, the day stays a payout day. At $150 the lock is only $75. |
| 21 | Kelly | optional, only after 40+ funded trades, ¼ Kelly, max 4 micros | Compare against 15% of room with `compare --rule profit` |

### 3.3 Parity baseline (for every A/B test)

Group 16 → "V11.0r Parity Mode" on. Everything else as in 3.1. This must reproduce the V11.0r trade list
(section 6.3, step 0).

---

## 4. Reality check on the goals

**Green days.** With one trade a day, the green-day rate equals the win rate. Your V11.0r Oct 18–Dec 11 test showed a
64% win rate. 80% green days therefore needs one of two things: more winning trades on the same days (the ladder), or
days that recover from a first loss (the red-day protocol plus the guard).

**4 of 5 green days a week.** By pure chance, P(4+ green days in 5 traded days) is:

| Daily green rate | P(4+ green of 5) |
|---|---|
| 64% | 43% |
| 70% | 53% |
| 80% | 74% |
| 85% | 84% |

Even at 80% green days, about 1 week in 4 misses the 4-of-5 goal. It is a goal, not a gate (section 5).

**More active days versus green days.** More trades per day raise the number of active days but expose each green
day to more trades. The guard is what lets V12 add trades without giving green days back. Watch two numbers together:
the active-days % and the green % (`report` prints both).

**Payouts.** For Lucid Flex payouts, what counts is the number of **$100+ days**. A $20 green day does not count.

---

## 5. Acceptance criteria (exact; `lucid_mc.py mc` prints this table)

The Monte Carlo gates use the **worse** of two resamplers:
- a stationary day-block bootstrap (it keeps real days and losing streaks);
- a trade-level resample (it builds day combinations the history never showed).

**Hard gates: one failure = NO-GO**

| # | Gate | Threshold |
|---|---|---|
| H1 | Sample size | ≥ 100 closed trades and ≥ 40 traded days. Fewer = "insufficient", never a pass. |
| H2 | Backtest max drawdown including open adverse excursion | ≤ $500 |
| H3 | Backtest profit factor | ≥ 1.5 |
| H4 | MC P95 use of the EOD trailing floor (EOD peak → intraday low), baseline **and** stress | < $1,000 |
| H5 | MC P95 worst day (intraday), baseline and stress | > −$600 |
| H6 | MC median expectancy per trade, baseline and stress | > $0 |
| H7 | MC stress median profit factor | ≥ 1.2 |
| H8 | Lucid eval fail rate (floor breached within 40 sessions) | < 1% baseline, < 2% stress |
| H9 | Lucid funded floor-breach rate within 60 sessions, stress | < 5% |
| H10 | Walk-forward efficiency (OOS / IS profit per day), `wfo` | ≥ 0.5 |
| H11 | Probability of backtest overfitting (CSCV), `wfo` across the tested variants | < 30% |
| H12 | Forward test: ≥ 10 sim sessions through CrossTrade, chart vs alert status notes match, and measured slippage ≤ the stress setting (3 ticks per side) | all true |

Stress = +1 tick per side (3 in total), winners −20%, 5% of winners missed. Severe = +2 ticks per side (4 in total),
winners −30%, 5% missed (reported, not gated). `--haircut-mode rate` turns the haircut into "this share of winners
become −1R losers", a harsher test.

**Goals (reported, not gating):**
- green days ≥ 80% of traded days;
- weeks with 4+ green days ≥ 50%;
- MC baseline P95 floor use ≤ $750 (keeps the $250 buffer);
- eval pass within 10 sessions ≥ 50%.

---

## 6. Validation protocol

### 6.1 Exports (TradingView)

1. Chart: MGC1! (or the front month), 5m, **chart time zone = New York** (the tool's default; otherwise pass `--csv-tz`).
2. Properties: enable **Bar Magnifier** if your plan has it. Keep commission $1/side and slippage 2 ticks.
3. Strategy Tester → List of trades → Export (CSV or XLSX).
4. Make two exports per configuration:
   - **As configured.** Your real eval or funded settings. This export is for the backtest gates (H2, H3) and for `report`.
   - **Raw stream, the Monte Carlo input.** Phase = Funded, room sizing off, contracts 1 / 1, payouts off, Green-Day
     Guard off, Account Start = the first day of the test. In Evaluation mode the backtest stops trading once
     "passed", and the guard's dollar thresholds depend on the size. The raw stream avoids both. `mc` then re-applies
     the Lucid rules, the sprint, 2 micros, the DLL, the day cap and the guard itself. Use `--as-traded-qty 2` to judge
     the as-traded gates at 2 micros.
5. Keep "Tag Entry Comments" (group 16) on. It gives every trade its risk in $ and its regime.

### 6.2 Commands

```bash
pip install -r validation/requirements.txt
python validation/lucid_mc.py report  v12_eval.csv
python validation/lucid_mc.py mc      v12_raw.csv --as-traded-qty 2 --json v12_mc.json      # exit code 2 = NO-GO
python validation/lucid_mc.py compare parity_raw.csv v12_raw.csv --names V11 V12 --rule protective
python validation/lucid_mc.py wfo     skip.csv allow.csv boost.csv --names skip allow boost --folds 4
python -m pytest validation -q                                                              # the tool's own tests
```

### 6.3 Test order (one change at a time, each against the previous accepted state)

| Step | Change | Command and keep rule |
|---|---|---|
| 0 | Parity Mode vs the original V11.0r script | The trade lists must be identical (same count, times, P&L). Any difference = a V12 bug: stop and report it. |
| 1 | Anchor on vs off | No change before Account Start. After it, compare the status notes of the chart and the alert copy. |
| 2 | Ladder on vs off | `compare --rule protective`. Then try 1.25/0.20 vs 1.0/0.0 vs 1.5/0.5 (plateau check). |
| 3 | Green-Day Guard on vs off | `mc` on both raw exports (`--no-guard` simulates off). Keep if eval fail and floor-use P95 don't get worse and green days improve. |
| 4 | Red-day protocol on vs off | `compare --rule protective` |
| 5 | Mixed: Skip vs Allow vs Boost | `wfo` (all three). Keep Skip unless another wins with WFO efficiency ≥ 0.5 and PBO < 30%. |
| 6 | Module C London breakout: stop orders vs close confirm, compression 0 / 0.35 / 0.45 / 0.6 | `compare --rule profit` per mode; `wfo` across the compression values |
| 7 | Module B ORB (09:30 and 08:20 windows; each mode alone) | `compare --rule profit`. Module trades also need ≥ 30 trades of their own (`report`, by module). |
| 8 | Module A VWAP fade | as step 7 |
| 9 | Block the V11 engines in Chop | `compare --rule protective` |
| 10 | Time-decay exit, open-profit lock | `compare --rule protective` |
| 11 | Kelly (funded only) | `mc --phase funded` on both; keep if breach rate stays < 5% stress and paid median rises |
| 12 | Final candidate | Full `mc` (all gates), then `wfo` across the variants you tried. Count every variant, including the rejected ones: PBO needs them. |

**Plateau rule.** For every kept numeric setting, ±20% must not flip a hard gate. A setting that only works at one
value is a fit to noise.

### 6.4 Walk-forward and the limited history

TradingView's intraday history (5m, and less for 1m) covers months, not years, depending on your plan. Treat
Oct 18 – Nov 20 as the first in-sample block and Nov 21 – Dec 11 (your existing hold-out) as out-of-sample.

Then forward-test: paper or sim from Dec 14, at least 20 sessions, before the hold-out is "spent". `wfo` with 4 anchored
folds re-picks the best variant on each growing window and scores it on the next fold. CSCV (8 blocks, 70 splits)
estimates how often the in-sample winner lands below the median out of sample. If your plan offers Deep Backtesting,
use it to extend the sample. MGC1! continuous contracts include roll gaps, so avoid trading across roll dates in the
tests.

---

## 7. Go-live checklist (Tradovate via CrossTrade)

1. Every hard gate in section 5 passes on the final candidate, including H10–H12.
2. Delete and recreate **every** TradingView alert after changing the script or any input. Alerts keep the version
   they were created with. Use Message = `{{strategy.order.alert_message}}`, and once per bar close.
3. Parity check: run the V12 alert copy and the chart for 5 sessions and compare the "V12 STATUS" notes at 09:15 and
   after the flatten: same position, trades today, today $, room and regime. Any mismatch → stop.
4. In Tradovate sim, check that:
   - a FLATPLACE entry creates the bracket;
   - CLOSEPOSITION after a ladder stop leaves no working orders;
   - the 16:15 flatten and the two safety closes work.
5. Sync the Lucid tracker (group 13): Account Start, profit, highest EOD profit, best day, days done.
6. Set "Green-Day Statistics From" (group 21) to the first live day, so the box reports live green days only.
7. First live week at the eval settings, with no module A/B/C on, unless it passed section 6.3.
8. Never share the CrossTrade key. The script keeps it in an input that only you see; it is never in this repository.

## 8. After funding: backlog (agreed Dec 14 2026)

Test these only once the account is funded and a week of live trades has matched the chart. One change per
backtest, compared with `lucid_mc.py compare` against the same-dates baseline.

1. **Asia budget.** With the anchor on, the Asia risk budget is about $95 a trade (25,317 x 0.75% x 0.5);
   the backtest ran at about $125-165 because its equity had grown. Test Asia risk multiplier 0.5 -> 0.75 / 1.0,
   or a fixed $ budget per session, and see whether the extra wide-stop Asia trades pay.
2. **More London.** London earned the most per trade (10 trades, +$1,974, $197 each, Oct 19 - Dec 11).
   Test London risk multiplier 0.75 -> 1.0 and the London trade cap 4 -> 5.
3. **Sweep extra micro** in funded (already on: group 21, funded only). Recheck on a longer backtest.
4. **Longer backtest** (June onward, Deep Backtesting) before trusting any of the above: Oct-Dec was a falling market.
5. **Better entries for green days** (red days are mostly first-trade losses; day locks and stop-after-loss did not help).
6. Optional: a direct Tradovate API bot instead of TradingView -> CrossTrade, only if the alert route keeps failing.
