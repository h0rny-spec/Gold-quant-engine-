"""6,000 simple gold day-trading rules on seven years of prices: does anything beat luck?

    python backtest/spot.py <archive>      # once
    python backtest/ideas.py               # about 20 seconds

Every rule trades at most once a session, on 5-minute closes, and is flat by 16:15 New York. Results are in units of a
normal day's range (average of the 20 sessions before), after $0.60 an ounce for slippage and fees. Rules are ranked on
2020-2022 and judged on 2023-2026. The luck test gives every day a random direction and counts how often rules then look
as good as the real ones.
"""
from itertools import combinations, product
import numpy as np, pandas as pd
from lab import Gold

COST, FLAT = 0.60, 266  # 266 = the 5-minute candle that closes at 16:15


def slot(hh, mm=0): return ((hh * 60 + mm - 1080) % 1440) // 5  # candles since 18:00 New York


def clock(s): return "%02d:%02d" % divmod((s * 5 + 1080) % 1440, 60)


def sessions():
    """Open, high, low, close as sessions x 5-minute slots. Gaps carry the last close forward."""
    g = Gold("spot", tf=5)
    s = np.asarray((g.ny.hour * 60 + g.ny.minute - 1080) % 1440 // 5)
    ok = s < 276
    def grid(x):
        m = np.full((len(g.days), 276), np.nan)
        m[g.day[ok], s[ok]] = x[ok]
        return m
    o, h, l, c = map(grid, (g.o, g.h, g.l, g.c))
    full = np.isfinite(c).sum(axis=1) >= 250
    o, h, l, c = o[full], h[full], l[full], c[full]
    c = c.copy()
    c[:, 0] = np.where(np.isfinite(c[:, 0]), c[:, 0], pd.DataFrame(o).bfill(axis=1)[0])
    return h, l, pd.DataFrame(c).ffill(axis=1).to_numpy(), pd.to_datetime(g.days)[full]


def opening_range(H, L, C, s, k, target):
    """Trade the first close outside the first k candles from s; stop one range away, optional target, else out at 16:15."""
    hi, lo = np.fmax.reduce(H[:, s:s + k], axis=1), np.fmin.reduce(L[:, s:s + k], axis=1)  # nan if no candle at all
    out = np.full(len(C), np.nan)
    for q in np.flatnonzero(hi > lo):
        c = C[q, s + k:FLAT]
        broke = np.flatnonzero((c > hi[q]) | (c < lo[q]))
        if not len(broke): continue
        x = s + k + broke[0]
        d = 1 if C[q, x] > hi[q] else -1
        risk = C[q, x] - lo[q] if d > 0 else hi[q] - C[q, x]
        for i in range(x + 1, FLAT + 1):
            worst, best = (L[q, i] - C[q, x], H[q, i] - C[q, x]) if d > 0 else (C[q, x] - H[q, i], C[q, x] - L[q, i])
            if worst <= -risk: out[q] = -risk; break
            if target and best >= target * risk: out[q] = target * risk; break
        else:
            out[q] = d * (C[q, FLAT] - C[q, x])
    return out


def rules(H, L, C):
    half = list(range(5, FLAT + 1, 6))  # candles that close on the hour or half hour
    for i, j in combinations(half, 2):
        for d, side in ((1, "buy"), (-1, "sell")): yield "fixed hours", f"{side} {clock(i + 1)}-{clock(j + 1)}", d * (C[:, j] - C[:, i])
    close = pd.Series(C[:, FLAT])
    for n in (5, 20, 50):
        trend = np.sign(close - close.rolling(n).mean()).shift(1).replace(0, np.nan).to_numpy()
        for i, j in combinations(half[::2], 2): yield f"fixed hours with the {n}-day trend", f"{clock(i + 1)}-{clock(j + 1)}", trend * (C[:, j] - C[:, i])
    for a, b, e in combinations([0] + half[1::2], 3):
        s = np.sign(C[:, b] - C[:, a])
        move = np.where(s != 0, s, np.nan) * (C[:, e] - C[:, b])
        name = f"move {clock(a + 1)}-{clock(b + 1)}, hold to {clock(e + 1)}"
        yield "follow the earlier move", name, move
        yield "fade the earlier move", name, -move
    for (hh, mm), k, tp in product([(18, 0), (19, 0), (20, 0), (2, 0), (3, 0), (8, 20), (9, 30)], (3, 6, 12, 24, 48), (0, 1, 2, 3)):
        yield "break of an opening range", f"{hh:02d}:{mm:02d}, first {k * 5} min, " + (f"target {tp}R" if tp else "no target"), opening_range(H, L, C, slot(hh, mm), k, tp)
    yh, yl = np.r_[np.nan, np.nanmax(H, axis=1)[:-1]], np.r_[np.nan, np.nanmin(L, axis=1)[:-1]]
    for a, b, hold in product((slot(18), slot(2), slot(8)), (slot(8), slot(12), slot(15)), (12, 36, 999)):
        if b <= a: continue
        c = C[:, a:b]
        out = (c > yh[:, None]) | (c < yl[:, None])
        q = np.flatnonzero(out.any(axis=1))
        x = a + out[q].argmax(axis=1)
        p = np.full(len(C), np.nan)
        p[q] = np.where(C[q, x] > yh[q], 1, -1) * (C[q, np.minimum(FLAT, x + hold)] - C[q, x])
        name = f"{clock(a)}-{clock(b)}, hold " + ("to 16:15" if hold == 999 else f"{hold * 5} min")
        yield "break of yesterday's range", name, p
        yield "fade a break of yesterday's range", name, -p


def main():
    H, L, C, day = sessions()
    size = pd.Series(np.nanmax(H, axis=1) - np.nanmin(L, axis=1)).rolling(20).mean().shift(1).to_numpy()
    use = np.isfinite(size)
    fam, name, P = zip(*rules(H, L, C))
    P, size, year = np.array(P).T[use], size[use, None], day.year.to_numpy()[use]
    traded = np.isfinite(P)
    move, cost = np.where(traded, P / size, 0), np.where(traded, COST / size, 0)
    first = year <= 2022
    years = np.unique(year)

    def score(flip):
        """Average and t-value on 2020-22, average on 2023-26, number of years up, for every rule."""
        r = move * flip[:, None] - cost
        n = traded[first].sum(axis=0)
        avg = r[first].sum(axis=0) / n
        t = avg / np.sqrt((r[first] ** 2).sum(axis=0) / n - avg ** 2) * np.sqrt(n)
        return avg, t, r[~first].sum(axis=0) / traded[~first].sum(axis=0), sum(r[year == y].sum(axis=0) > 0 for y in years)

    avg, t, later, up = score(np.ones(len(year)))
    d = pd.DataFrame(dict(family=fam, rule=name, avg_2020_22=avg, t=t, avg_2023_26=later, years_up=up))
    print(f"{len(year)} sessions, {len(d)} rules, after costs, in units of a normal day's range\n")
    print(d.groupby("family")[["avg_2020_22", "avg_2023_26"]].mean().round(3).to_string())
    print("\nbest five on 2020-22 and what they did after"); print(d.nlargest(5, "t").round(3).to_string(index=False))
    print(f"\nup in all {len(years)} years"); print(d[d.years_up == len(years)].round(3).to_string(index=False))
    rng = np.random.default_rng(1)
    luck = [score(rng.choice([-1, 1], len(year))) for _ in range(60)]
    best, every = np.array([x[1].max() for x in luck]), np.array([(x[3] == len(years)).sum() for x in luck])
    print(f"\nluck test, 60 random markets: best t-value {np.median(best):.1f} (real {t.max():.1f}), as high as the real one in {(best >= t.max()).mean():.0%};"
          f" rules up every year {every.mean():.1f} on average (real {(up == len(years)).sum()}), at least as many in {(every >= (up == len(years)).sum()).mean():.0%}")


if __name__ == "__main__":
    main()
