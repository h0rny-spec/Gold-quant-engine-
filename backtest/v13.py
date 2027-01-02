"""V13: V11.0r's own signals, but only on busy candles, with a wide stop and no target, held to 4:15 PM at the latest.

    python backtest/v13.py                    the rule on 2020-2026, where it was found
    python backtest/v13.py old                the deciding test on 2004-2019 (written down first, see README.md)

Results are in % of a normal day's range (average of the 20 sessions before), so cheap and expensive gold count the same.
"""
import sys
import numpy as np, pandas as pd
from lab import Gold

BUSY = 1.25  # the signal candle needs this many times the usual volume of its clock time (last 20 sessions)
RULE = dict(useSweep=0, stopAtr=6, minStopPct=.05, rr=50, useBE=0, useTrail=0, capDay=2, capAsia=2, capLondon=2, bonus=0, useLondon=1)
BASE = dict(research=1, tvPath=0, riskPct=100, costRef=4000)  # one micro, no account limits, fees at today's share of the gold price


def busy(g, k=20):
    """Volume of each candle / mean volume of the same clock time in the last k sessions. Uses no later candle."""
    slot = ((g.ny.hour * 60 + g.ny.minute - 1080) % 1440 // 5).to_numpy()
    v = pd.Series(g.v)
    usual = v.groupby(slot).transform(lambda x: x.rolling(k, min_periods=5).mean().shift(1))
    return np.nan_to_num((v / usual.where(usual > 0)).to_numpy())


def day_range(g):
    """Average high-low range of the 20 sessions before, for every candle."""
    d = pd.DataFrame(dict(d=g.day, h=g.h, l=g.l)).groupby("d").agg(h=("h", "max"), l=("l", "min"))
    return (d.h - d.l).rolling(20).mean().shift(1).to_numpy()[g.day]


def trades(g, rule=RULE, need=BUSY, **window):
    ok = busy(g) >= need
    g.gates(ok, ok)
    t = g.run(**BASE, **rule, **window, gate=1)
    t["x"] = t.pnl / 10 / day_range(g)[t.eBar.to_numpy()] * 100
    return t[np.isfinite(t.x)]


def trend_vote(g, minute=480):
    """Side rule: at 8:00 AM go the way most of ten plain trend readings point and hold to 4:15 PM."""
    c, day, bm = g.c, g.day, (g.ny.hour * 60 + g.ny.minute).to_numpy()
    s = pd.Series(c)
    ends = np.r_[np.flatnonzero(np.diff(day)), g.n - 1]
    td = pd.to_datetime(g.days)
    dc = pd.Series(c[ends])
    before = lambda x: x.shift(1).to_numpy()[day]
    first = lambda key: s.groupby(key).transform("size").index.to_series().groupby(key).transform("min").to_numpy()
    week = pd.factorize(td - pd.to_timedelta(td.day_of_week, unit="D"))[0][day]
    month = pd.factorize(td.year * 100 + td.month)[0][day]
    tp = (g.h + g.l + c) / 3
    vwap = (pd.Series(tp * g.v).groupby(day).cumsum() / pd.Series(g.v).groupby(day).cumsum()).to_numpy()
    ema = lambda n: s.ewm(span=n, adjust=False).mean().to_numpy()
    hours = [c - s.shift(144).to_numpy(), c - ema(240), c - ema(600), c - g.o[first(day)], c - vwap]
    slow = [c - g.o[first(week)], c - g.o[first(month)], c - before(dc.rolling(20).mean()), c - before(dc.rolling(50).mean()), before(dc - dc.shift(60))]
    vote = sum(np.sign(np.nan_to_num(x)) for x in hours + slow)
    flat = np.zeros(day.max() + 1, int)
    ok = np.flatnonzero((bm < 975) | (bm >= 1080))
    np.maximum.at(flat, day[ok], ok)
    i = np.flatnonzero((bm == minute - 5) & (vote != 0))
    i = i[flat[day[i]] > i + 2]
    out, side = flat[day[i]], np.sign(vote[i])
    x = ((c[out] - c[i]) * side - c[i] / 4000 * .6) / day_range(g)[i] * 100  # 2 ticks each way + $2 a micro at $4,000
    d = pd.DataFrame(dict(eBar=i, dir=side, x=x))
    return d[np.isfinite(d.x)]


def judge(g, t):
    """Average, t-value (trades of one day count together) and result of every year."""
    i, x = t.eBar.to_numpy(), t.x.to_numpy()
    e = pd.Series(x - x.mean()).groupby(g.day[i]).sum()
    year = pd.to_datetime(g.days).year.to_numpy()[g.day[i]]
    return dict(trades=len(x), avg=x.mean(), t=x.mean() / (np.sqrt((e ** 2).sum()) / len(x)), years=pd.Series(x).groupby(year).sum().round().astype(int).to_dict())


def report(g, **window):
    old = lambda d: d[(d.eBar >= window.get("startBar", 0)) & (d.eBar < window.get("endBar", g.n))]
    kinds = {"V13": trades(g, **window), "V11.0r as it is": trades(g, {}, 0, **window),
             "side rule: trend vote at 8:00": old(trend_vote(g)), "V13 with a 2R target": trades(g, {**RULE, "rr": 2}, **window),
             "V13 without the volume filter": trades(g, need=0, **window), "V13 New York": trades(g, {**RULE, "useAsia": 0, "useLondon": 0}, **window),
             "V13 Asia": trades(g, {**RULE, "useNY": 0, "useLondon": 0}, **window), "V13 London": trades(g, {**RULE, "useNY": 0, "useAsia": 0}, **window)}
    r = {k: judge(g, t) for k, t in kinds.items() if len(t) > 5}
    for k, v in r.items():
        print(f"{k:<32}{v['trades']:6d} trades {v['avg']:+6.2f}% of a day's range (t {v['t']:+.1f})  years {v['years']}")
    return r


if __name__ == "__main__":
    if sys.argv[1:] == ["old"]:
        g = Gold("old")
        whole = pd.Series(g._one[4]).groupby(np.repeat(g.day, np.diff(np.r_[g._keep[-2], len(g._one[4])]))).size() >= 1000  # sessions with most of their minutes
        full = whole.groupby(pd.to_datetime(g.days).year).sum()
        years = [int(y) for y in full.index[full >= 200]]
        print("full sessions a year:", full.to_dict(), "\nyears used:", years)
        window = dict(startBar=g.at(f"{years[0] - 1}-12-31 18:00"), endBar=g.at(f"{years[-1]}-12-31 17:00"))
        assert years == list(range(years[0], years[-1] + 1)), "a year in the middle has too little data"
        r = report(g, **window)
        v, b = r["V13"], r["V11.0r as it is"]
        up = sum(x > 0 for x in v["years"].values())
        print("\nDECIDING TEST:", "HOLDS" if v["t"] >= 1.65 and up * 2 > len(v["years"]) and v["avg"] > b["avg"] else "FAILS")
    else:
        g = Gold("gold7")
        report(g, startBar=g.at("2020-02-01"), endBar=g.at("2026-12-24 17:00"))
