"""V11.0r with four inputs changed: entries only from midnight to 3:00 AM New York, stop 6 ATR, no target, out at 4:15 PM.

    python backtest/asia.py          what each change does, Lucid pass odds, choose-from-the-past test, luck test (a minute)

Reads data/old.npz (2008-2019) and data/gold7.npz (2020-2026), see spot.py. Needs numba. Results are in % of a normal
day's range after fees, like v13.py; one micro moves about $967 on a normal day now, so 1% is about $10.
"""
from multiprocessing import Pool
import numpy as np, pandas as pd
from numba import njit, prange
from lab import Gold
from lucid import pass_odds
from v13 import BASE, day_range

TODAY = 967  # dollars one micro moves on a normal day: average of the 20 sessions before Dec 24 2026
ASIA = dict(useNY=0, useSweep=0, stopAtr=6, rr=50)  # the live script itself already skips 7 PM to midnight
STEPS = {"V11.0r as it is": {}, "New York and sweeps off": dict(useNY=0, useSweep=0),
         "+ stop 6 ATR instead of 1.5": dict(useNY=0, useSweep=0, stopAtr=6), "+ no target (ASIA)": ASIA}
PERIODS = {"old": ("2007-01-01", "2008-01-01 18:00", "2019-12-31 17:00"), "gold7": (None, "2020-02-01", "2026-12-24 17:00")}
SESSIONS = {"Asia 0:00-3:00": (0, 180), "London 3:00-9:30": (180, 570), "New York 9:30-15:00": (570, 900)}
STOPS = [1, 1.5, 2, 3, 4, 6, 8, 10, "today's low/high", "yesterday's low/high"]  # numbers are ATR
EXITS = {"1R": (1, 0, 0, 0, 0), "2R": (2, 0, 0, 0, 0), "3R": (3, 0, 0, 0, 0), "5R": (5, 0, 0, 0, 0), "ride": (0, 0, 0, 0, 0),
         "ride, break-even at 2R": (0, 2, .3, 0, 0), "ride, trail 1R from 2R": (0, 0, 0, 2, 1),
         "ride, break-even at 2R, trail from 3R": (0, 2, .3, 3, 1)}  # target, break-even at, lock, trail from, trail distance


@njit(parallel=True, cache=True)
def play(first, last, side, price, stop, exits, bar, o, h, l, c):
    """Every entry with every exit on 1-minute prices, in dollars per ounce before fees, and whether it ended at the target.
    Inside a minute the nearer end of the candle comes first; stops move when a 5-minute candle closes, like the script."""
    n, m = len(first), len(exits)
    gain, at_target = np.full((n, m), np.nan), np.zeros((n, m), np.bool_)
    for i in prange(n):
        for j in range(m):
            target, be, lock, trail, behind = exits[j] * stop[i]
            low, best, x = -stop[i], 0., np.nan
            for k in range(first[i], last[i] + 1):
                op, up, dn = (o[k] - price[i]) * side[i], (h[k] - price[i]) * side[i], (l[k] - price[i]) * side[i]
                if side[i] < 0: up, dn = dn, up
                won = target > 0 and up >= target
                if op <= low or (target > 0 and op >= target): x = op; break
                if dn <= low and not (won and up - op < op - dn): x = low; break
                if won: x = target; break
                best = max(best, up)
                if k == last[i] or bar[k + 1] != bar[k]:
                    if be > 0 and best >= be: low = max(low, lock)
                    if trail > 0 and best >= trail: low = max(low, best - behind)
            if np.isnan(x): x = (c[last[i]] - price[i]) * side[i]
            elif target > 0 and x >= target: at_target[i, j] = True
            gain[i, j] = x
    return gain, at_target


def both_sides(g, a, b):
    """The first V11.0r signal (no sweeps, no trend-strength floor) of every session: its result with every stop and exit,
    for the real side and for the opposite side."""
    bm, m0, m1 = g._keep[5], g._keep[-2], g._keep[-1]
    bits = g.signals(adxMin=0, adxAsia=0, adxLondon=0)[0]
    span, c, day = day_range(g), g.c, g.day
    before = np.r_[c[0], c[:-1]]
    atr = pd.Series(np.maximum(g.h - g.l, np.maximum(abs(g.h - before), abs(g.l - before)))).ewm(alpha=1 / 14, adjust=False).mean().to_numpy()
    session = np.full(g.n, -1)
    for k, (x, y) in enumerate(SESSIONS.values()): session[(bm >= x) & (bm < y)] = k
    last = np.zeros(day.max() + 1, int)
    open_ = np.flatnonzero((bm < 975) | (bm >= 1080))
    np.maximum.at(last, day[open_], open_)
    end = m1[last[day]] - 1  # last minute before 4:15 PM
    buy, sell = (bits & 7) > 0, (bits & 56) > 0
    i = np.flatnonzero((buy ^ sell) & (session >= 0) & (m1 < end - 10) & np.isfinite(span))
    i = i[(i >= a) & (i < b)]
    i = i[np.unique(day[i] * 3 + session[i], return_index=True)[1]]
    today = pd.Series(g.h).groupby(day).cummax().to_numpy(), pd.Series(g.l).groupby(day).cummin().to_numpy()
    d = pd.DataFrame(dict(h=g.h, l=g.l)).groupby(day)
    yesterday = d.h.max().shift(1).to_numpy()[day], d.l.min().shift(1).to_numpy()[day]
    minute = np.repeat(np.arange(g.n), m1 - m0)
    fee = c[i] / 4000 * .2
    out = {}
    for name, side in (("real", np.where(buy[i], 1., -1.)), ("opposite", np.where(buy[i], -1., 1.))):
        cols = []
        for s in STOPS:
            if isinstance(s, str):
                hi, lo = today if s[0] == "t" else yesterday
                dist = np.where(side > 0, c[i] - lo[i], hi[i] - c[i]) + .1 * atr[i]
                dist = np.clip(dist, .7 * atr[i], (20 if s[0] == "t" else 40) * atr[i])
            else:
                dist = np.maximum(s * atr[i], .0005 * c[i])
            x, hit = play(m1[i].astype(np.int64), end[i].astype(np.int64), side, c[i], dist, np.array(list(EXITS.values()), float), minute, *g._one[:4])
            cols.append((x - fee[:, None] * (2 + ~hit)) / span[i][:, None] * 100)  # slippage in, slippage out unless a target order, commission
        out[name] = np.concatenate(cols, 1)
    return dict(day=day[i], session=session[i], year=pd.to_datetime(g.days).year.to_numpy()[day[i]], **out)


def study(src):
    start, a, b = PERIODS[src]
    g = Gold(src, start=start)
    a, b, span = g.at(a), g.at(b), day_range(g)
    year, steps = pd.to_datetime(g.days).year.to_numpy()[g.day], {}
    for name, rule in STEPS.items():
        t = g.run(**BASE, **rule, startBar=a, endBar=b)
        i = t.eBar.to_numpy()
        t = t.assign(day=g.day[i], year=year[i], x=t.pnl / 10 / span[i], **{k: t[k] / span[i] for k in ("stop", "mae", "mfe")})
        steps[name] = t[np.isfinite(t.x)]
    return dict(steps=steps, days=(int(g.day[a]), int(g.day[min(b, g.n - 1)])), sides=both_sides(g, a, b))


def tvalue(x, day):
    """Average over its error, with the trades of one day counted together."""
    e = pd.Series(np.asarray(x) - np.mean(x)).groupby(np.asarray(day)).sum()
    return np.mean(x) / (np.sqrt((e ** 2).sum()) / len(x))


def show_steps(res):
    print("% of a normal day's range per trade after fees; Lucid 25K with 1 micro at today's size, started every day, 6 months: passed/failed\n")
    for name in STEPS:
        parts = [r["steps"][name].assign(day=lambda t, k=k: t.day + k * 10 ** 6) for k, r in enumerate(res)]
        line = []
        for t, r in zip(parts, res):
            trades = (t.day.to_numpy() % 10 ** 6, *(t[k].to_numpy() * TODAY for k in ("stop", "x", "mae", "mfe")))
            ok = pass_odds(trades, *r["days"])
            line.append(f"{len(t):5d} trades {t.x.mean() * 100:+.2f} (t {tvalue(t.x, t.day):+.1f}) Lucid {ok[0]:.0f}/{ok[1]:.0f}")
        t = pd.concat(parts)
        years = t.groupby("year").x.sum()
        print(f"{name:<30} 2008-19 {line[0]} | 2020-26 {line[1]} | all {t.x.mean() * 100:+.2f} (t {tvalue(t.x, t.day):+.1f}), {(years > 0).sum()} of {len(years)} years up, {(t.x > 0).mean() * 100:.0f}% wins")
    print("\nASIA by year, dollars on one micro at today's size:", (years * TODAY).round(-1).astype(int).to_dict())


def mixes(res):
    """Day by day results of all 560 mixes: 7 choices of sessions x 10 stops x 8 exits."""
    s = [r["sides"] for r in res]
    day = np.concatenate([x["day"] + k * 10 ** 6 for k, x in enumerate(s)])
    session, year, real, opposite = (np.concatenate([x[k] for x in s]) for k in ("session", "year", "real", "opposite"))
    days, at = np.unique(day, return_inverse=True)
    names, R, O, N = [], [], [], []
    for pick in ((0,), (1,), (2,), (0, 1), (0, 2), (1, 2), (0, 1, 2)):
        m = np.isin(session, pick)
        r, o, n = np.zeros((len(days), real.shape[1])), np.zeros((len(days), real.shape[1])), np.zeros(len(days))
        np.add.at(r, at[m], real[m]), np.add.at(o, at[m], opposite[m]), np.add.at(n, at[m], 1)
        R.append(r), O.append(o), N.append(np.repeat(n[:, None], real.shape[1], 1))
        where = " + ".join(list(SESSIONS)[k].split(" 0:")[0].split(" 3:")[0].split(" 9:")[0] for k in pick)
        names += [f"{where}, stop {a if isinstance(a, str) else f'{a} ATR'}, {b}" for a in STOPS for b in EXITS]
    return names, *(np.concatenate(x, 1) for x in (R, O, N)), pd.Series(year).groupby(at).first().to_numpy()


def tvalues(total, squares, cross, trades, trades2):
    m = total / trades
    return m / (np.sqrt(np.maximum(squares - 2 * m * cross + m * m * trades2, 1e-9)) / trades)


def luck(R, O, N, tries=4000):
    """Best t of all mixes when every day's side is a coin flip, many times over."""
    f = np.random.default_rng(1).integers(0, 2, (tries, len(R))).astype(float)
    pick = lambda x, y: y.sum(0) + f @ (x - y)
    return tvalues(pick(R, O), pick(R ** 2, O ** 2), pick(R * N, O * N), N.sum(0), (N ** 2).sum(0))


def main():
    with Pool(2) as p: res = p.map(study, PERIODS)
    show_steps(res)
    names, R, O, N, year = mixes(res)
    t = lambda q: tvalues(R[q].sum(0), (R[q] ** 2).sum(0), (R[q] * N[q]).sum(0), N[q].sum(0), (N[q] ** 2).sum(0))
    every = t(year > 0)
    best = int(every.argmax())
    flips = luck(R, O, N)
    print(f"\nLUCK TEST: best of {len(names)} mixes over all years: {names[best]}, t {every[best]:+.1f}. With random sides the best of all mixes gets there in "
          f"{(flips.max(1) >= every[best]).mean() * 100:.1f}% of {len(flips)} tries (typical best {np.median(flips.max(1)):.1f}).")
    print("\nCHOOSE-FROM-THE-PAST TEST: every January take the mix with the best t on all earlier years and trade it that year")
    rows = []
    for y in range(2011, 2027):
        j, q = int(t(year < y).argmax()), year == y
        rows.append((R[q, j].sum(), N[q, j].sum()))
        print(f"  {y} {rows[-1][0]:+6.0f}%  {rows[-1][1]:3.0f} trades  {names[j]}")
    total, trades = np.array(rows).T
    own = names.index("Asia + London + New York, stop 1.5 ATR, 2R")
    q = year >= 2011
    print(f"  together {total.sum() / trades.sum():+.2f}% per trade, {(total > 0).sum()} of {len(rows)} years up. V11.0r's own stop and target in all three sessions: "
          f"{R[q, own].sum() / N[q, own].sum():+.2f}%, {sum(R[year == y, own].sum() > 0 for y in range(2011, 2027))} of {len(rows)} years up")


if __name__ == "__main__":
    main()
