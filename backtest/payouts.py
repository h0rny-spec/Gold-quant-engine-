"""What one eval is worth: how many pass, how many ever pay out and the average money back, on 22 years of gold. Needs numba.

    python backtest/payouts.py        needs data/old.npz and data/gold7.npz, see spot.py

Lucid Flex 25K, one micro at today's size, no safety buffer, up to a year for the eval and a year funded. The eval follows
lucid.py. Funded, as in the live script: a payout after five days of $100 or more, half of the profit, $500 to $1,000, 90% of
it is yours, the floor is fixed at +$100 afterwards, five payouts at most. Two ways: every start day in the real order of
events, and 200,000 evals on randomly drawn days. The real rules were not readable from here; other sites agree on these.
"""
from multiprocessing import Pool
import numpy as np, pandas as pd
from numba import njit, prange
from asia import ASIA, PERIODS, TODAY
from fresh import SETS
from lab import Gold
from v13 import BASE, day_range

PARTS = {"2004-2007": SETS["gold 2004-2007"][:5], **{n: (k, .1, dict(start=PERIODS[k][0]), *PERIODS[k][1:]) for n, k in (("2008-2019", "old"), ("2020-2026", "gold7"))}}


def history(job):
    part, rule = job
    src, tick, cut, a, b = PARTS[part]
    g = Gold(src, tick=tick, **cut)
    a, b, span = g.at(a), g.at(b), day_range(g)
    t = g.run(**BASE, **rule, startBar=a, endBar=b)
    i = t.eBar.to_numpy()
    ok = np.isfinite(span[i])
    day, usd = g.day[i][ok] - g.day[a], TODAY / span[i][ok]
    n = int(g.day[min(b, g.n - 1)] - g.day[a])
    return dict(n=n, first=np.searchsorted(day, np.arange(n)), last=np.searchsorted(day, np.arange(n), "right"), risk=t.stop.to_numpy()[ok] * usd,
                x=t.pnl.to_numpy()[ok] / 10 * usd, worst=t.mae.to_numpy()[ok] * usd, best=t.mfe.to_numpy()[ok] * usd)


@njit
def life(order, first, last, risk, x, worst, best, money, high, top, cap=620., year=252):
    """order: the sessions this account lives through. Returns passed (0 or 1), payouts and dollars received."""
    floor, d, passed = min(high - 1000, 100.), 0, False
    while d < min(year, len(order)) and not passed:
        morning = money
        for i in range(first[order[d]], last[order[d]]):
            today = money - morning
            goal = min(cap - today, max(1250 - money + 15, risk[i]))
            if risk[i] <= 550 + today and goal >= risk[i]:
                if money + worst[i] <= floor: return 0., 0., 0.
                money += goal - 4 if best[i] >= goal else x[i]
                if money <= floor: return 0., 0., 0.
                if money >= 1250 and max(top, money - morning) <= .5 * money:
                    passed = True
                    break
        top, high, d = max(top, money - morning), max(high, money), d + 1
        floor = max(floor, min(high - 1000, 100.))
    if not passed: return 0., 0., 0.
    money, high, floor, good, start, paid, k, end = 0., 0., -1000., 0, 0., 0., 0, d + year
    while d < min(end, len(order)) and k < 5:
        morning = money
        for i in range(first[order[d]], last[order[d]]):
            if money + worst[i] <= floor: return 1., float(k), paid
            money += x[i]
            if money <= floor: return 1., float(k), paid
        good, high, d = good + (money - morning >= 100), max(high, money), d + 1
        floor = max(floor, min(high - 1000, 100.))
        if good >= 5 and money > start and money >= 1000:
            out = min(1000., .5 * money)
            money, paid, k, good, floor = money - out, paid + .9 * out, k + 1, 0, 100.
            start = high = money
            if money <= floor: break
    return 1., float(k), paid


@njit(parallel=True)
def drawn(tries, seed, n, *h):
    out = np.zeros((tries, 3))
    for block in prange(64):
        np.random.seed(seed + block)
        for j in range(block, tries, 64): out[j] = life(np.random.randint(0, n, 504), *h)
    return out


@njit(parallel=True)
def in_order(n, *h):
    out = np.zeros((n - 504, 3))
    for s in prange(n - 504): out[s] = life(np.arange(s, s + 504), *h)
    return out


def shifted(h, move):
    return h["first"], h["last"], h["risk"], h["x"] + move, np.minimum(h["worst"] + move, 0), h["best"] + move


def worth(parts, edge=None, state=(0., 0., 0.), tries=200000):
    """edge: average dollars per trade to assume instead of the backtest's own; state: profit, highest day end, best day."""
    move = 0. if edge is None else edge - np.concatenate([h["x"] for h in parts]).mean()
    real = np.concatenate([in_order(h["n"], *shifted(h, move), *state) for h in parts if h["n"] > 504])
    trades, sessions, all_ = 0, 0, []
    for h in parts:
        f, l, *rest = shifted(h, move)
        all_.append((f + trades, l + trades, *rest))
        trades, sessions = trades + len(h["x"]), sessions + h["n"]
    luck = drawn(tries, 1, sessions, *(np.concatenate(k) for k in zip(*all_)), *state)
    return "   ".join(f"{100 * (o[:, 0] > 0).mean():4.0f} pass, {100 * (o[:, 1] > 0).mean():4.0f} pay out, ${o[:, 2].mean():.0f} back" for o in (real, luck))


def main():
    rules = {"V11.0r as it is": {}, "ASIA": ASIA}
    with Pool(3) as p: res = p.map(history, [(k, r) for r in rules.values() for k in PARTS], chunksize=1)
    h = {name: res[3 * i:3 * i + 3] for i, name in enumerate(rules)}
    print(f"{'of 100 evals':<44}{'days in their real order':<42}days drawn at random")
    for name in rules:
        for part, k in zip(PARTS, h[name]): print(f"{name + ', ' + part:<32}${k['x'].mean():+5.0f}/trade  {worth([k])}")
        print(f"{name + ', all years':<44}{worth(h[name])}")
    for edge in (0, 13, 50, 75, 100): print(f"{f'ASIA if a trade made ${edge}':<44}{worth(h['ASIA'], edge)}")
    print("\nthe eval of Dec 24 2026: $24,808, highest day end and best day $598")
    for name in rules: print(f"{name:<44}{worth(h[name], None, (-192., 598., 598.))}")
    print(f"{'ASIA if a trade made $13':<44}{worth(h['ASIA'], 13, (-192., 598., 598.))}")


if __name__ == "__main__":
    main()
