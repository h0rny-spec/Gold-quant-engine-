"""Reads the public spot gold archives (1-minute XAUUSD) and repairs their clock.

    git clone --depth 1 https://github.com/parshant65-lang/gold-xauusd-1m-2020-2025-historical-data <folder>
    python backtest/spot.py <folder>                    2020 to Nov 2026 -> data/spot.npz
    python backtest/spot.py old <folder> [<folder> ...]  the same author's 2004-2019 archives -> data/old.npz
    python backtest/spot.py join                        spot, then Binance's gold perpetual from Nov 10 2026 -> data/gold7.npz
    python backtest/spot.py oil <folder>                 the author's WTI crude oil 2005-2015 -> data/oil.npz

The older archives have the same address with 2015-2019, 2010-2014 or 2004-2009. `join` needs `run.py fetch` first.

The archive says its times are UTC. Most daily files before mid-2025 are really on an Eastern European broker clock
(2-3 hours ahead), and 2025 mixes both. The daily market break (17:00-18:00 New York) shows which clock a file uses.
Files before May 9 2011 are one hour different (Central European time): their daily activity curve fits only that clock.
"""
import sys
from multiprocessing import Pool
from pathlib import Path
import numpy as np, pandas as pd
from lab import DATA

CENTRAL_UNTIL = pd.Timestamp("2011-05-09")


def read(f):
    return pd.read_csv(f, usecols=["timestamp", "open", "high", "low", "close", "volume"]).to_numpy(float)


def to_utc(t):
    """Archive seconds -> true UTC seconds, plus a flag for the files that already were UTC."""
    ts = pd.to_datetime(t, unit="s")
    date = ts.strftime("%Y-%m-%d").to_numpy()
    n = pd.crosstab(date, ts.hour.to_numpy()).reindex(columns=range(24), fill_value=0)  # minutes in each hour of each file
    sunday = pd.to_datetime(n.index).day_of_week == 6
    east = (n[21] >= 20) & (n[22] >= 20) & ((n[0] <= 5) | (n[23] <= 5)) & ~sunday
    utc = ((n[0] >= 20) & ((n[21] <= 5) | (n[22] <= 5))) | sunday
    clock = pd.Series(np.where(utc, "utc", np.where(east, "east", None)), index=n.index).ffill().bfill()  # short holidays: as the day before
    is_utc = (clock.loc[date] == "utc").to_numpy()
    out = t.copy()
    for zone, part in (("Europe/Berlin", ~is_utc & (ts < CENTRAL_UNTIL)), ("Europe/Athens", ~is_utc & (ts >= CENTRAL_UNTIL))):
        fixed = ts[part].tz_localize(zone, ambiguous=False, nonexistent="shift_forward").tz_convert("UTC").tz_localize(None)
        out[part] = ((fixed - pd.Timestamp(0)) // pd.Timedelta(seconds=1)).to_numpy()
    return out, is_utc


def main(folders, name="spot"):
    files = sorted(f for x in folders for f in Path(x).glob("XAUUSD/1m/*/*/*.csv"))
    with Pool(4) as p: d = pd.DataFrame(np.concatenate(p.map(read, files, chunksize=50)), columns=list("tohlcv"))
    d["t"], d["utc"] = to_utc((d.t // 1000).astype("int64").to_numpy())
    d = d.sort_values(["t", "utc"]).drop_duplicates("t", keep="last")
    assert (d.h >= d[["o", "c"]].max(axis=1)).all() and (d.l <= d[["o", "c"]].min(axis=1)).all() and (d.l > 0).all()
    ny = pd.to_datetime(d.t, unit="s", utc=True).dt.tz_convert("America/New_York")
    inside = int(((ny.dt.hour == 17) & (ny.dt.day_of_week < 4)).sum())
    DATA.mkdir(exist_ok=True)
    np.savez_compressed(DATA / f"{name}.npz", **{k: d[k].to_numpy() for k in "tohlcv"})
    print(f"{name} {len(d):,} minutes, {ny.iloc[0]:%Y-%m-%d} to {ny.iloc[-1]:%Y-%m-%d}; {inside} of them inside the daily break (should be about 0)")


def oil(folder):
    """This archive's clock is right: the Wednesday oil report comes at 10:30 New York in every year, summer and winter."""
    with Pool(4) as p: d = pd.DataFrame(np.concatenate(p.map(read, sorted(Path(folder).glob("USOIL/1m/*/*/*.csv")), chunksize=50)), columns=list("tohlcv"))
    d["t"] = (d.t // 1000).astype("int64")
    d = d.sort_values("t").drop_duplicates("t")
    DATA.mkdir(exist_ok=True)
    np.savez_compressed(DATA / "oil.npz", **{k: d[k].to_numpy() for k in "tohlcv"})
    print(f"oil {len(d):,} minutes")


def join():
    """The perpetual is scaled to spot's price and volume of the last day both have."""
    spot, perp = (np.load(DATA / f"{k}.npz") for k in ("spot", "xau"))
    cut = int(pd.Timestamp("2026-11-10 17:30", tz="America/New_York").timestamp())
    t, i, j = np.intersect1d(spot["t"], perp["t"], return_indices=True)
    day = (t >= cut - 86400) & (t < cut)
    i, j = i[day], j[day]
    price, volume = np.median(spot["c"][i] / perp["c"][j]), np.median(spot["v"][i] / np.maximum(perp["v"][j], 1e-9))
    scale = dict(t=1, v=volume, **dict.fromkeys("ohlc", price))
    a, b = spot["t"] < cut, perp["t"] >= cut
    d = {k: np.r_[spot[k][a], perp[k][b] * scale[k]] for k in "tohlcv"}
    np.savez_compressed(DATA / "gold7.npz", **d)
    print(f"gold7 {len(d['t']):,} minutes, prices of the perpetual times {price:.5f}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args in (["old"], ["oil"]): sys.exit(__doc__)
    if args == ["join"]: join()
    elif args[0] == "oil": oil(args[1])
    elif args[0] == "old": main(args[1:], "old")
    else: main(args[:1])
