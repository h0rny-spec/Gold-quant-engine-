"""Hour, day, week and month structure of gold against a coin-flip gold: the same candles, each one turned upside down at random.

    python backtest/structure.py         2020-2026 (data/gold7.npz)
    python backtest/structure.py old     2008-2019 (data/old.npz)

A fact is only interesting if real gold differs from the coin-flip chart (z of 2 or more) in both periods. PATTERNS.md has the list.
Needs numba.
"""
import sys
from functools import lru_cache
from multiprocessing import Pool
import numpy as np, pandas as pd
from numba import njit
from lab import Gold

PERIODS = {"old": ("2007-01-01", "2008-01-01 18:00", "2019-12-31 17:00"), "gold7": (None, "2020-02-01", "2026-12-24 17:00")}
COPIES = 40


@njit(cache=True)
def flipped(o, h, l, c, sign):
    """Rebuilds the chart candle by candle, mirroring each candle (and the gap before it) where sign is -1."""
    n = len(c)
    O, H, L, C = np.empty(n), np.empty(n), np.empty(n), np.empty(n)
    at, before = c[0], c[0]
    for i in range(n):
        s = sign[i]
        O[i] = at + ((o[i] - before) * s if i else 0.)
        up, dn = (h[i] - o[i]) * s, (l[i] - o[i]) * s
        if s < 0: up, dn = dn, up
        H[i], L[i], C[i] = O[i] + up, O[i] + dn, O[i] + (c[i] - o[i]) * s
        at, before = C[i], c[i]
    return O, H, L, C


class Calendar:
    """Which hour, day, week and month every candle belongs to. Minutes count from 18:00 New York, the start of the trading day."""

    def __init__(self, src):
        start, a, b = PERIODS[src]
        g = Gold(src, start=start)
        w = slice(g.at(a), g.at(b))
        self.prices = tuple(np.asarray(getattr(g, k)[w], float) for k in "ohlc")
        self.minute = (g._keep[5][w] - 1080) % 1440
        day, date = g.day[w], pd.to_datetime(g.days)
        self.n, self.year = len(day), date.year.to_numpy()[day]
        self.weekday = date.day_of_week.to_numpy()[day]
        month = (date.year * 12 + date.month).to_numpy()[day]
        ids = dict(hour=day * 24 + self.minute // 60, day=day, week=g._keep[8][w], month=month)
        self.start = {k: np.r_[0, np.flatnonzero(np.diff(v)) + 1] for k, v in ids.items()}
        self.of = {k: np.searchsorted(v, np.arange(self.n), "right") - 1 for k, v in self.start.items()}


def facts(cal, o, h, l, c):
    """{fact: (yes or no for every event, year of every event)}"""
    out, idx, n = {}, np.arange(cal.n), cal.n

    def add(name, yes, year, only=None):
        out[name] = (yes, year) if only is None else (yes[only], year[only])

    def first_time(hit, start, never):
        return np.minimum.reduceat(np.where(hit, idx, never), start)

    for k in ("hour", "day", "week", "month"):
        s = cal.start[k]
        H, L, O, C = np.maximum.reduceat(h, s), np.minimum.reduceat(l, s), o[s], c[np.r_[s[1:], n] - 1]
        year, up, dn, close = cal.year[s][1:], H[1:] > H[:-1], L[1:] < L[:-1], C[1:]
        add(f"{k}: takes the last {k}'s high", up, year)
        add(f"{k}: takes the last {k}'s low", dn, year)
        add(f"{k}: takes both", up & dn, year)
        add(f"{k}: stays inside the last {k}", ~up & ~dn, year)
        add(f"{k}: after taking the last high or low, closes beyond it", np.where(up, close > H[:-1], close < L[:-1]), year, up ^ dn)
        add(f"{k}: same direction as the {k} before", np.sign(close - O[1:]) == np.sign(C[:-1] - O[:-1]), year)
        where = (C[:-1] - L[:-1]) / np.maximum(H[:-1] - L[:-1], 1e-9)
        add(f"{k}: closed in its top fifth, the next one takes that high", up, year, where > .8)
        add(f"{k}: closed in its bottom fifth, the next one takes that low", dn, year, where < .2)
        if k in ("day", "week"):
            add(f"{k}: after an inside {k}, the next one closes outside it", (close > H[:-1]) | (close < L[:-1]), year, np.r_[False, (~up & ~dn)[:-1]])

    s, day = cal.start["day"], cal.of["day"]
    year, trading = cal.year[s], cal.minute < 1335  # up to 4:15 PM
    H = np.maximum.reduceat(np.where(trading, h, -np.inf), s)
    L = np.minimum.reduceat(np.where(trading, l, np.inf), s)
    close, both = c[np.maximum.reduceat(np.where(trading, idx, 0), s)], np.r_[year, year]
    at = np.r_[first_time(trading & (h == H[day]), s, n - 1), first_time(trading & (l == L[day]), s, n - 1)]
    for a, b, name in ((0, 540, "Asia (6 PM-3 AM)"), (540, 840, "London (3-8 AM)"), (840, 960, "8-10 AM"), (960, 1080, "10 AM-noon"), (1080, 1335, "noon-4:15 PM")):
        add(f"the day's high or low forms in {name}", (cal.minute[at] >= a) & (cal.minute[at] < b), both)
    for m, name in ((540, "3 AM"), (840, "8 AM"), (930, "9:30 AM"), (1080, "noon")):
        p = c[np.maximum(np.maximum.reduceat(np.where(cal.minute < m, idx, 0), s), s)]
        add(f"from {name} to 4:15 PM the day goes on the way it was going", np.sign(p - o[s]) == np.sign(close - p), year)
    asia, later = cal.minute < 480, (cal.minute >= 480) & trading
    ah, al = np.maximum.reduceat(np.where(asia, h, -np.inf), s), np.minimum.reduceat(np.where(asia, l, np.inf), s)
    up = np.maximum.reduceat(np.where(later, h, -np.inf), s) > ah
    dn = np.minimum.reduceat(np.where(later, l, np.inf), s) < al
    add("Asia range (6 PM-2 AM): broken later on one side only", up ^ dn, year)
    add("Asia range: broken later on both sides", up & dn, year)
    add("Asia range: never broken", ~up & ~dn, year)
    add("Asia range: broken on one side only, the day closes beyond it", np.where(up, close > ah, close < al), year, up ^ dn)
    fu, fd = first_time(later & (h > ah[day]), s, n + 5), first_time(later & (l < al[day]), s, n + 5)
    add("Asia range: the day closes beyond the side that broke first", np.where(fu < fd, close > ah, close < al), year, (up | dn) & (fu != fd))

    for k in ("week", "month"):
        s, of = cal.start[k], cal.of[k]
        top = first_time(h == np.maximum.reduceat(h, s)[of], s, n - 1)
        low = first_time(l == np.minimum.reduceat(l, s)[of], s, n - 1)
        at, y = np.r_[top, low], np.r_[cal.year[s], cal.year[s]]
        if k == "week":
            for d, name in enumerate(("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")):
                add(f"the week's high or low forms on {name}", cal.weekday[at] == d, y)
        else:
            count = day - day[s][of]  # sessions since the month began
            left = np.tile(count[np.r_[s[1:], n] - 1], 2) - count[at]
            add("the month's high or low forms in its first 5 sessions", count[at] < 5, y)
            add("the month's high or low forms in its last 5 sessions", left < 5, y)
    return out


calendar = lru_cache(Calendar)  # each worker reads the prices once


def copy(job):
    src, seed = job
    cal = calendar(src)
    sign = np.random.default_rng(seed).choice(np.array([-1., 1.]), cal.n)
    return [np.mean(yes) for yes, _ in facts(cal, *flipped(*cal.prices, sign)).values()]


def main(src):
    cal = calendar(src)
    real = facts(cal, *cal.prices)
    with Pool(2) as p: coin = np.array(p.map(copy, [(src, k) for k in range(1, COPIES + 1)], chunksize=COPIES // 2))
    d = pd.DataFrame([dict(fact=k, events=len(yes), real=100 * np.mean(yes), lowest_year=100 * pd.Series(yes).groupby(y).mean().min(),
                           highest_year=100 * pd.Series(yes).groupby(y).mean().max()) for k, (yes, y) in real.items()])
    d["coin_flip"], d["z"] = 100 * coin.mean(0), (d.real / 100 - coin.mean(0)) / coin.std(0)
    print(d.round(1).to_string(index=False))


if __name__ == "__main__":
    main("old" if sys.argv[1:] == ["old"] else "gold7")
