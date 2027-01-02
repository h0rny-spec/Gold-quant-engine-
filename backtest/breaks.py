"""Follow the first break of last week's and last month's high or low.

    python backtest/breaks.py          2008-2019 and 2020-2026, where the pattern was seen
    python backtest/breaks.py new      its test on gold 2004-2007 and oil 2008-2015 (written down first, see README.md)

Entry: the first 5-minute candle of the week (month) that trades beyond last week's (month's) high or low also closes beyond
it. Stop 40% of a normal day's range, no target, out at 4:15 PM. Results are in % of a normal day's range after fees.
"""
import sys
from multiprocessing import Pool
import numpy as np, pandas as pd
from asia import PERIODS, play, tvalue
from fresh import SETS
from lab import Gold
from v13 import day_range


def trades(g, a, b, fee=None):
    """fee: % of a normal day's range per trade; None = gold's fees at today's share of the price."""
    td, day, span = pd.to_datetime(g.days), g.day, day_range(g)
    bm, m1 = g._keep[5], g._keep[-1]
    last = np.zeros(day.max() + 1, int)
    open_ = np.flatnonzero((bm < 975) | (bm >= 1080))
    np.maximum.at(last, day[open_], open_)
    end, idx, out = m1[last[day]] - 1, np.arange(g.n), []
    for kind, key in (("week", td - pd.to_timedelta(td.day_of_week, unit="D")), ("month", td.to_period("M"))):
        k = pd.factorize(key)[0][day]
        for side, x in ((1., g.h), (-1., -g.l)):
            s = pd.Series(x)
            level = s.groupby(k).max().shift(1).to_numpy()[k]
            i = pd.Series(idx[x > level]).groupby(k[x > level]).first().to_numpy()  # first candle of the period beyond the level
            i = i[(i >= a) & (i < b) & (i < last[day[i]]) & np.isfinite(span[i]) & (side * g.c[i] > level[i]) & (m1[i] < end[i] - 14)]
            out.append(pd.DataFrame(dict(kind=kind, i=i, side=side)))
    t = pd.concat(out).reset_index(drop=True)
    i, side = t.i.to_numpy(), t.side.to_numpy()
    minute = np.repeat(idx, m1 - g._keep[-2])
    gain, _ = play(m1[i].astype(np.int64), end[i].astype(np.int64), side, g.c[i], .4 * span[i], np.zeros((1, 5)), minute, *g._one[:4])
    cost = .6 * g.c[i] / 4000 / span[i] * 100 if fee is None else fee
    return t.assign(day=day[i], year=td.year.to_numpy()[day[i]], x=gain[:, 0] / span[i] * 100 - cost)


def show(name, t):
    for what, q in (("last week", t[t.kind == "week"]), ("last month", t[t.kind == "month"]), ("both", t)):
        years = q.groupby("year").x.sum().round().astype(int)
        print(f"{name:<16}{what:<12}{len(q):4d} trades {q.x.mean():+.1f}% (t {tvalue(q.x, q.day):+.1f}), {(q.x > 0).mean() * 100:.0f}% wins, {(years > 0).sum()} of {len(years)} years up {years.to_dict()}")


def study(src):
    start, a, b = PERIODS[src]
    g = Gold(src, start=start)
    return trades(g, g.at(a), g.at(b))


def unseen(name):
    src, tick, part, a, b, fee = SETS[name]
    g = Gold(src, tick=tick, **part)
    return trades(g, g.at(a), g.at(b), fee)


if __name__ == "__main__":
    new = sys.argv[1:] == ["new"]
    with Pool(2) as p: res = p.map(unseen, SETS) if new else p.map(study, PERIODS)
    for name, t in zip(SETS if new else ("2008-2019", "2020-2026"), res): show(name, t)
    if new:
        both = pd.concat([t.assign(day=t.day + k * 10 ** 6) for k, t in enumerate(res)])
        avg, t = both.x.mean(), tvalue(both.x, both.day)
        print(f"\nTogether {len(both)} trades {avg:+.2f}% (t {t:+.1f}). DECIDING TEST:",
              "HOLDS" if t >= 1.65 and all(r.x.mean() > 0 for r in res) else "FAILS" if avg <= 0 else "UNPROVEN")
