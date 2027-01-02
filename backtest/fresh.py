"""ASIA (asia.py) on prices no earlier test had touched: gold June 2004 - Dec 2007 and oil 2008 - 2015.

    python backtest/fresh.py

Needs data/old.npz and data/oil.npz, see spot.py. The test was written down before its first run, see README.md.
Results are in % of a normal day's range after fees.
"""
from multiprocessing import Pool
import numpy as np, pandas as pd
from asia import ASIA, tvalue
from lab import Gold
from v13 import BASE, day_range

FEE = 1.1  # % of a normal day's range: what gold's fees were on ASIA's trades of 2008-2026
SETS = {"gold 2004-2007": ("old", .1, dict(end="2008-01-10"), "2004-07-12 18:00", "2007-12-31 17:00", None),
        "oil 2008-2015": ("oil", .01, dict(start="2007-06-01"), "2008-01-01 18:00", "2015-12-31 17:00", FEE)}


def trades(name, rule=ASIA):
    src, tick, part, a, b, fee = SETS[name]
    g = Gold(src, tick=tick, **part)
    t = g.run(**BASE, **rule, startBar=g.at(a), endBar=g.at(b), **({} if fee is None else dict(slip=0, comm=0)))
    i = t.eBar.to_numpy()
    t = t.assign(day=g.day[i], year=pd.to_datetime(g.days).year.to_numpy()[g.day[i]], x=t.pnl / 10 / day_range(g)[i] * 100 - (fee or 0))
    return t[np.isfinite(t.x)]


def main():
    jobs = [(n, r) for r in (ASIA, {}) for n in SETS]
    with Pool(4) as p: res = p.starmap(trades, jobs)
    for (name, rule), t in zip(jobs, res):
        years = t.groupby("year").x.sum().round().astype(int)
        print(f"{'ASIA' if rule else 'V11.0r as it is':<16}{name:<16}{len(t):5d} trades {t.x.mean():+.2f}% (t {tvalue(t.x, t.day):+.1f}), {(t.x > 0).mean() * 100:.0f}% wins, "
              f"{(years > 0).sum()} of {len(years)} years up {years.to_dict()}")
    both = pd.concat([t.assign(day=t.day + k * 10 ** 6) for k, t in enumerate(res[:2])])
    avg, t = both.x.mean(), tvalue(both.x, both.day)
    print(f"\nTogether {len(both)} trades {avg:+.2f}% (t {t:+.1f}). DECIDING TEST:",
          "HOLDS" if t >= 1.65 and all(r.x.mean() > 0 for r in res[:2]) else "FAILS" if avg <= 0 else "UNPROVEN")


if __name__ == "__main__":
    main()
