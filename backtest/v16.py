"""V14, V15 and V16 on 18 years of 1-minute gold, in dollars on 1 micro at today's size. Results in words: PATTERNS.md, section V16.

python backtest/run.py fetch    # Binance gold 2026 -> data/xau.npz
python backtest/v16.py fetch    # HistData spot gold 2009-2025 -> data/hist.npz (clock repaired, see fix_clock)
python backtest/v16.py          # the table
"""
import http.cookiejar, re, sys, urllib.parse, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import Pool

import numpy as np
import pandas as pd
from numba import njit

from lab import DATA, Gold
from v13 import day_range

SIZE = 967      # dollars per micro of an average day's range (December 2026); every result is scaled to it
# name: price file, first and last price loaded (warm-up included), first day that may trade
PARTS = dict(A=("hist", "2009-03-15", "2013-10-01", "2009-07-01"), B=("hist", "2013-07-15", "2018-01-01", "2013-10-01"),
             C=("hist", "2017-10-15", "2022-01-01", "2018-01-01"), D=("hist", "2021-10-15", "2025-12-31 17:00", "2022-01-01"),
             E=("xau", None, "2027-01-01 17:00", "2026-01-20"))
PERIODS = {"2009-17": "AB", "2018-25": "CD", "2009-25": "ABCD", "2026": "E"}


def fix_clock(t):
    """HistData runs an hour early since 2019 in the weeks when New York is on summer time and London is not (seen in the daily break)."""
    u = pd.to_datetime(t, unit="s", utc=True)
    ny, ld = u.tz_convert("America/New_York"), u.tz_convert("Europe/London")
    gap = (ld.tz_localize(None) - ny.tz_localize(None)).total_seconds().to_numpy() == 4 * 3600
    return t + 3600 * (gap & (ny.year.to_numpy() >= 2019))


def fetch(years=range(2009, 2026), sym="xauusd"):
    box = DATA / "histdata"
    box.mkdir(parents=True, exist_ok=True)

    def get(y):
        f = box / f"{sym}_{y}.zip"
        if not f.exists():
            u = f"https://www.histdata.com/download-free-forex-historical-data/?/ascii/1-minute-bar-quotes/{sym}/{y}"
            o = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            o.addheaders = [("User-Agent", "Mozilla/5.0"), ("Referer", u)]
            page = o.open(u, timeout=30).read().decode("latin1")
            form = {n: re.search(rf'name="{n}"[^>]*value="([^"]*)"', page).group(1) for n in ("tk", "date", "datemonth", "platform", "timeframe", "fxpair")}
            b = o.open("https://www.histdata.com/get.php", urllib.parse.urlencode(form).encode(), timeout=90).read()
            if b[:2] != b"PK":
                raise RuntimeError(f"{sym} {y}: no file")
            f.write_bytes(b)
        z = zipfile.ZipFile(f)
        name = next(n for n in z.namelist() if n.endswith(".csv"))
        return pd.read_csv(z.open(name), sep=";", header=None, names=list("dohlcv"))
    with ThreadPoolExecutor(4) as p:
        d = pd.concat(p.map(get, years))
    d["d"] = pd.to_datetime(d.d, format="%Y%m%d %H%M%S")
    d = d.drop_duplicates("d").sort_values("d")
    ny = d.d.dt.tz_localize("America/New_York", ambiguous=False, nonexistent="shift_forward")
    d["t"] = fix_clock(((ny - pd.Timestamp(0, tz="UTC")) // pd.Timedelta(seconds=1)).astype("int64").to_numpy())
    d = d.drop_duplicates("t").sort_values("t")
    d = d[(d.l > 0) & (d.h >= d[["o", "c"]].max(axis=1)) & (d.l <= d[["o", "c"]].min(axis=1))]
    d["v"] = (d.h - d.l) / d.c * 1e5 + 1        # no volume in this feed: the candle's range stands in for it
    np.savez(DATA / "hist.npz", **{k: d[k].to_numpy() for k in "tohlcv"})
    print(len(d), "minutes")


def wilder(x, n):
    return pd.Series(x).ewm(alpha=1 / n, adjust=False).mean().to_numpy()


def prepare(part):
    src, start, end, first = PARTS[part]
    g = Gold(src, start=start, end=end)
    bits, _ = g.signals(adxMin=0, adxAsia=0, adxLondon=0, useLondon=1, costRef=4000)
    o, h, l, c, day = g.o, g.h, g.l, g.c, g.day
    p = np.r_[c[0], c[:-1]]
    atr = wilder(np.maximum(h - l, np.maximum(abs(h - p), abs(l - p))), 14)
    up, dn = np.r_[0, h[1:] - h[:-1]], np.r_[0, l[:-1] - l[1:]]
    a = wilder(np.where((up > dn) & (up > 0), up, 0), 14) / atr
    b = wilder(np.where((dn > up) & (dn > 0), dn, 0), 14) / atr
    d = dict(o=o, h=h, l=l, c=c, day=day, t=g.t, atr=atr, adx=100 * wilder(abs(a - b) / np.maximum(a + b, 1e-9), 14), bits=bits,
             span=day_range(g), bm=g._keep[5], dow=g._keep[6], m0=g._keep[-2], m1=g._keep[-1], one=g._one,
             year=pd.to_datetime(g.days).year.to_numpy()[day])
    s, last = pd.Series, lambda n: np.r_[np.full(n, np.nan), c[:-n]]
    H, L = s(h).groupby(day).max(), s(l).groupby(day).min()
    mid20 = ((H.rolling(20).max() + L.rolling(20).min()) / 2).shift(1).reindex(day).to_numpy()
    today = (s(h).groupby(day).cummax() + s(l).groupby(day).cummin()).to_numpy() / 2
    week = s(o).groupby(g._keep[8]).transform("first").to_numpy()
    # the bigger move: +1 or -1 against the price 12 hours and 5 days ago, the week's open, the middle of 20 days and of today
    d["bias"] = np.nan_to_num(np.sign(np.c_[c - last(144), c - last(1380), c - week, c - mid20, c - today])).sum(1)
    d["live"] = (g.t >= pd.Timestamp(first, tz="America/New_York").timestamp()) & np.isfinite(d["span"]) & (d["dow"] != 0)
    return d


def midnight(d, adx=30):
    """V14: V11.0r's VWAP and zone signals, midnight to 3 AM, strong trend. +1 long, -1 short."""
    buy, sell = (d["bits"] & 6) > 0, ((d["bits"] >> 3) & 6) > 0
    return np.where(buy & ~sell, 1, np.where(sell & ~buy, -1, 0)) * (d["live"] & (d["bm"] < 180) & (d["adx"] >= adx))


def breaks(d, days=10, body=0.7):
    """First close of the day beyond the high / low of the days before, 6 PM to 3 PM; only if that candle is strong (V15: body=0)."""
    s, day, c = pd.Series, d["day"], d["c"]
    hi = s(d["h"]).groupby(day).max().rolling(days).max().shift(1).reindex(day).to_numpy()
    lo = s(d["l"]).groupby(day).min().rolling(days).min().shift(1).reindex(day).to_numpy()
    a = np.zeros(len(c), np.int64)
    for side, beyond in ((1, c > hi), (-1, c < lo)):
        i = np.flatnonzero(beyond)
        a[i[np.unique(day[i], return_index=True)[1]]] = side
    strength = (c - d["o"]) / np.maximum(d["h"] - d["l"], 1e-9) * a
    return a * (d["live"] & ((d["bm"] >= 1080) | (d["bm"] < 900)) & ((body == 0) | (strength >= body)))


@njit(cache=True)
def _pull(o, h, l, c, span, ok, W=24, push=0.15, back0=0.3, back1=0.8, near=8):
    a = np.zeros(len(c), np.int64)
    for i in range(2 * W + 20, len(c)):
        if not ok[i]:
            continue
        for s in (1, -1):
            if s * (c[i] - o[i]) <= 0:
                continue
            top = -1e18; b = i
            for q in range(i - W, i - 2):                       # end of the push
                v = h[q] if s > 0 else -l[q]
                if v >= top: top = v; b = q
            base = 1e18
            for q in range(b - W, b + 1): base = min(base, l[q] if s > 0 else -h[q])
            if top - base < push * span[i]: continue
            dip = 1e18; p = i
            for q in range(b + 1, i + 1):                       # end of the pullback
                v = l[q] if s > 0 else -h[q]
                if v <= dip: dip = v; p = q
            back = (top - dip) / (top - base)
            if back < back0 or back > back1 or i - p > near or p < b + 2: continue
            k = p                                               # start of the last counter-move
            while k > p - 3 and s * (c[k] - o[k]) > 0: k -= 1
            if s * (c[k] - o[k]) > 0: continue
            while k - 1 > p - 15 and s * (c[k - 1] - o[k - 1]) <= 0: k -= 1
            first = True
            for q in range(k, i):
                if s * c[q] > s * o[k]: first = False
            if s * c[i] > s * o[k] and first: a[i] = s
    return a


def pullback(d):
    """The videos' continuation entry, midnight to 3 AM, strong trend, with the bigger move. Same rules as f_v16Pull in the pine file."""
    a = _pull(d["o"], d["h"], d["l"], d["c"], d["span"], d["live"] & (d["bm"] < 180) & (d["adx"] >= 30))
    return a * (a * d["bias"] >= 1)


@njit(cache=True)
def _sim(sig, risk, h, l, c, atr, day, bm, m0, m1, O, H, L, span, slip):
    """One position at a time. Enter at the candle's close, fill exits minute by minute, stop first. Break-even at 2R (+0.3R),
    3 ATR trail from 3R, flat at 4:15 PM, done for the day after 2 losses in a row."""
    out = []; i = 0; cur = -1; row = 0; n = len(c)
    while i < n:
        if day[i] != cur: cur = day[i]; row = 0
        s = sig[i]
        if s == 0 or row >= 2: i += 1; continue
        e = c[i]; r = risk[i]; st = -r; best = 0.0; worst = 0.0; x = np.nan; j = i + 1; cost = 0.2 * e / 4000
        while j < n:
            if day[j] != cur: x = (c[j - 1] - e) * s; j -= 1; break
            for k in range(m0[j], m1[j]):
                op = (O[k] - e) * s; up = ((H[k] if s > 0 else L[k]) - e) * s; dn = ((L[k] if s > 0 else H[k]) - e) * s
                if op <= st: x = op; break
                if dn <= st: x = st; break
                best = max(best, up); worst = min(worst, dn)
            if not np.isnan(x): break
            if 975 <= bm[j] < 1080: x = (c[j] - e) * s; break
            if best >= 2 * r: st = max(st, 0.3 * r)
            if best >= 3 * r: st = max(st, best - 3 * atr[j])
            j += 1
        if np.isnan(x): break
        p = x - 2 * cost * slip - cost                          # slippage on both sides, commission
        out.append((i, p / span[i] * SIZE, r / span[i] * SIZE, min(worst, x) / span[i] * SIZE, best / span[i] * SIZE))
        row = row + 1 if p < 0 else 0
        i = max(j, i + 1)
    return out


def trades(d, version="V16", slip=1.0):
    a = midnight(d)
    b = a * 0 if version == "V14" else breaks(d, body=0 if version == "V15" else 0.7)
    e = pullback(d) if version == "V16" else a * 0
    sig = np.where(a != 0, a, np.where(b != 0, b, e)).astype(np.int64)
    risk = np.where((a == 0) & (b != 0), np.nan_to_num(0.4 * d["span"], nan=1.0), np.maximum(6 * d["atr"], 0.0015 * d["c"]))
    O, H, L = d["one"][:3]
    q = pd.DataFrame(_sim(sig, risk, d["h"], d["l"], d["c"], d["atr"], d["day"], d["bm"], d["m0"], d["m1"], O, H, L, d["span"], slip), columns=["i", "x", "stop", "mae", "mfe"])
    i = q.i.to_numpy(int)
    return q.assign(day=d["day"][i], year=d["year"][i], side=sig[i], time=pd.to_datetime(d["t"][i], unit="s", utc=True).tz_convert("America/New_York"),
                    kind=np.where(a[i] != 0, "midnight", np.where(b[i] != 0, "break", "pullback")))


def table(t):
    x, e = t.x.to_numpy(), np.r_[0, t.x.cumsum()]
    by_day = (t.x - x.mean()).groupby([t.part, t.day]).sum()
    y = t.groupby("year").x.sum()
    return (f"{len(x):5} trades  total {x.sum():7.0f}  deepest drop {(np.maximum.accumulate(e) - e).max():5.0f}  win {(x > 0).mean():.0%}"
            f"  t {x.sum() / np.sqrt((by_day ** 2).sum()):.1f}  years up {(y > 0).sum()} of {len(y)}")


VERSIONS = ("V14", "V15", "V16 without pullback", "V16")


def _job(part):
    d = prepare(part)
    return {v: trades(d, v).assign(part=part) for v in VERSIONS}


if __name__ == "__main__":
    if "fetch" in sys.argv:
        fetch()
    else:
        with Pool(4) as p:
            done = dict(zip(PARTS, p.map(_job, PARTS, chunksize=1)))
        for v in VERSIONS:
            for name, parts in PERIODS.items():
                print(f"{v:21} {name:8}", table(pd.concat([done[k][v] for k in parts], ignore_index=True)))
