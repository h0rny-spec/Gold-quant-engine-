"""The two frozen gold rules (asia.py, breaks.py) on 24 other markets, 2006 - May 2020, and on a second gold feed.

    git clone --depth 1 https://github.com/FutureSharks/financial-data <folder>    5.7 GB, 1-minute prices from Oanda
    python backtest/markets.py load <folder>       -> data/oanda/*.npz (three minutes)
    python backtest/markets.py                     the test (written down before its first run, see README.md)

Results are in % of a normal day's range per trade, less 1.1% for fees (gold's own share; real fees elsewhere are mostly higher).
"""
import sys
from multiprocessing import Pool
from pathlib import Path
import numpy as np, pandas as pd
import breaks
from asia import ASIA, tvalue
from lab import DATA, Gold
from v13 import BASE, day_range

GROUPS = {"currencies": "EUR_USD GBP_USD AUD_USD USD_CAD EUR_JPY AUD_JPY", "US stock indexes": "SPX500_USD NAS100_USD US2000_USD",
          "other stock indexes": "UK100_GBP FR40_EUR NL25_EUR JP225_USD AU200_AUD", "bonds": "USB10Y_USD USB02Y_USD DE10YB_EUR UK10YB_GBP",
          "other commodities": "NATGAS_USD CORN_USD SOYBN_USD WHEAT_USD SUGAR_USD", "oil 2016-2020": "WTICO_USD", "gold, second feed": "XAU_USD"}
FEE, NEED = 1.1, 2.6  # t needed: 5 groups x 2 rules are tried, 2.6 is passed by luck alone about once in 20 such tries


def load(job):
    folder, name = job
    d = pd.concat(pd.read_csv(f, usecols=["time", "open", "high", "low", "close", "volume"]) for f in sorted(Path(folder).glob(f"pyfinancialdata/data/currencies/oanda/{name}/*/*.csv")))
    t = ((pd.to_datetime(d.time) - pd.Timestamp(0)) // pd.Timedelta(seconds=1)).to_numpy("int64")
    t, i = np.unique(t, return_index=True)
    v = {k[0]: d[k].to_numpy(float)[i] for k in ("open", "high", "low", "close", "volume")}
    ok = np.isfinite(v["c"]) & (v["l"] > 0) & (v["h"] >= np.maximum(v["o"], v["c"])) & (v["l"] <= np.minimum(v["o"], v["c"]))
    scale = 10. ** np.round(3 - np.log10(np.median(v["c"][ok])))  # prices around 1,000, so that one tick size fits all
    np.savez(DATA / "oanda" / f"{name}.npz", t=t[ok], v=v["v"][ok], **{k: v[k][ok] * scale for k in "ohlc"})
    return f"{name} {ok.sum():,} minutes, {(~ok).sum()} dropped"


def study(name):
    z = np.load(DATA / "oanda" / f"{name}.npz")
    g = Gold({k: z[k] for k in "tohlcv"}, tick=.01)
    a, b = g.at("2015-12-31 18:00" if name == "WTICO_USD" else "2006-01-01 18:00"), g.at("2020-05-14 17:00")
    if name == "XAU_USD": b = g.at("2019-12-31 17:00")
    t = g.run(**BASE, **ASIA, startBar=a, endBar=b, slip=0, comm=0)
    i, date = t.eBar.to_numpy(), pd.to_datetime(g.days)
    x = t.pnl.to_numpy() / 10 / day_range(g)[i] * 100 - FEE
    asia = pd.DataFrame(dict(market=name, day=date[g.day[i]], x=x))[np.isfinite(x)]
    w = breaks.trades(g, a, b, FEE)
    return asia, pd.DataFrame(dict(market=name, day=date[w.day], x=w.x))


def main():
    names = [k for v in GROUPS.values() for k in v.split()]
    with Pool(4) as p: res = dict(zip(names, p.map(study, names, chunksize=1)))
    for r, rule in enumerate(("ASIA, unchanged", "breaks of last week's and last month's high or low, unchanged")):
        print("\n" + rule)
        for group, members in GROUPS.items():
            d = pd.concat([res[k][r] for k in members.split()])
            t, years = tvalue(d.x, d.day), d.groupby(d.day.dt.year).x.sum()
            verdict = "" if group in ("oil 2016-2020", "gold, second feed") else "HOLDS" if t >= NEED else "worth a closer look" if t >= 1.65 else "does not hold"
            print(f"{group:<20}{len(d):6d} trades {d.x.mean():+.2f}% (t {t:+.1f}), {(years > 0).sum():2d} of {len(years)} years up  {verdict:<20}"
                  + ", ".join(f"{k.split('_')[0]} {res[k][r].x.mean():+.1f}" for k in members.split()))


if __name__ == "__main__":
    if sys.argv[1:2] == ["load"]:
        (DATA / "oanda").mkdir(parents=True, exist_ok=True)
        with Pool(4) as p:
            for line in p.imap_unordered(load, [(sys.argv[2], k) for v in GROUPS.values() for k in v.split()]): print(line, flush=True)
    else: main()
