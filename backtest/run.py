"""Backtests of V11.0r and the OTE setup on real gold prices. See README.md.

    pip install numpy pandas
    python backtest/run.py fetch       # Binance's public archive, about 70 MB, 1-minute prices
    python backtest/run.py check       # does this copy trade like TradingView did?
    python backtest/run.py v11         # V11.0r by month and by engine
    python backtest/run.py ote         # the OTE setup: slides version and the 15-minute version
    python backtest/run.py evals       # a Lucid eval started on every trading day
    python backtest/run.py years       # everything on spot gold, Feb 2020 - Nov 2026, year by year (needs spot.py first)
    python backtest/run.py decide      # the 15-minute version's one deciding test, Feb 2020 - May 2025
"""
import io, sys, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import Pool
import numpy as np, pandas as pd
from lab import DATA, Gold, line

GOLD = dict(src="xau"), "2026-01-20 18:00", "2026-12-24 17:00"  # XAUUSDT perpetual, follows the gold price
TOKEN = dict(src="paxg", start="2025-05-01", end="2026-01-25"), "2025-06-01 18:00", "2026-01-20 17:00"  # PAX Gold token
RULES = dict(research=1, tvPath=0)
SLIDES = dict(ote=1, oteProve=1, oteFVG=1, oteEntry=0, oteStop=0, oteTP=0, oteMinRR=2)
OTE15 = dict(ote=1, oteExcl=1, useSweep=0, oteProve=0, oteFVG=0, oteEntry=1, oteStop=2, oteTP=1, oteRR=3, oteMinRR=1)
# TradingView's own list for V11.0r on MGC1! 5m: entry (UTC), contracts, profit
TV = """11-06 07:35 2 616|11-09 16:05 2 -150|11-10 06:15 2 -140|11-10 15:55 1 201|11-11 16:50 2 -130|11-11 17:50 2 238
11-11 19:35 2 78|11-12 14:45 2 522|11-13 15:00 2 236|11-16 05:30 2 292|11-16 05:50 2 -198|11-16 17:45 2 256
11-17 07:15 2 452|11-17 19:00 2 164|11-18 05:00 2 -154|11-18 06:00 2 302|11-18 07:15 2 272|11-18 17:05 2 -200
11-18 17:30 2 348|11-19 15:10 2 376|11-19 16:55 2 240|11-20 15:15 2 -312|11-20 15:40 1 329|11-20 19:20 2 -272
11-20 19:50 1 15|11-23 09:45 1 -65|11-24 14:40 2 616|11-25 14:30 2 616|11-26 14:50 2 -178|11-27 06:30 2 350
12-01 05:30 2 -174|12-01 06:45 2 358|12-02 17:55 2 258|12-03 06:35 2 -194|12-03 07:55 1 -94|12-04 18:50 1 169
12-07 19:45 4 476|12-08 07:10 4 -300|12-08 14:55 1 -110|12-09 14:45 1 165|12-10 16:20 2 616|12-11 14:45 2 408"""


def fetch():
    base = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision/data/"
    months = lambda a, b: [str(m) for m in pd.period_range(a, b, freq="M")]
    last = pd.Timestamp.now("UTC").tz_localize(None).normalize()
    days = [f"{d:%Y-%m-%d}" for d in pd.date_range(last.replace(day=1), last - pd.Timedelta(days=1))]
    done = (last.to_period("M") - 1)
    jobs = {"xau": [f"futures/um/monthly/klines/XAUUSDT/1m/XAUUSDT-1m-{m}.zip" for m in months("2025-12", done)]
            + [f"futures/um/daily/klines/XAUUSDT/1m/XAUUSDT-1m-{d}.zip" for d in days],
            "paxg": [f"spot/monthly/klines/PAXGUSDT/1m/PAXGUSDT-1m-{m}.zip" for m in months("2020-08", "2026-01")]}

    def get(path):
        for tries in range(4):
            try:
                with urllib.request.urlopen(base + path, timeout=90) as r: raw = zipfile.ZipFile(io.BytesIO(r.read()))
                b = raw.read(raw.namelist()[0])
                d = pd.read_csv(io.BytesIO(b), header=0 if b[:9] == b"open_time" else None, usecols=range(6))
                d.columns = list("tohlcv")
                return d
            except Exception as e:
                err = e
        print("missing", path, err)

    DATA.mkdir(exist_ok=True)
    for name, paths in jobs.items():
        with ThreadPoolExecutor(8) as pool: d = pd.concat([x for x in pool.map(get, paths) if x is not None])
        d["t"] = np.where(d.t > 10**15, d.t // 10**6, d.t // 10**3).astype("int64")
        d = d.drop_duplicates("t").sort_values("t")
        np.savez_compressed(DATA / f"{name}.npz", **{k: d[k].to_numpy() for k in "tohlcv"})
        print(name, f"{len(d):,} minutes", pd.to_datetime(d.t.iloc[0], unit="s"), "to", pd.to_datetime(d.t.iloc[-1], unit="s"))


def check():
    g = Gold("xau")
    t = g.run(tvPath=1, startBar=g.at("2026-10-18 18:00"), endBar=g.at("2026-12-11 17:00"), lucStartBar=g.at("2026-12-06 18:00"))
    print(f"this copy {len(t)} trades ${t.pnl.sum():+.0f}, TradingView 61 trades $+8508 (Oct 18 - Dec 11)")
    left, hit, same = t.copy(), 0, 0
    for x in TV.replace("\n", "|").split("|"):
        a, b, _, pnl = x.split()
        near = left[(left.et - pd.Timestamp(f"2026-{a} {b}", tz="UTC")).abs() <= pd.Timedelta(minutes=10)]
        if len(near): hit += 1; same += (near.pnl.iloc[0] > 0) == (float(pnl) > 0); left = left.drop(near.index[0])
    print(f"{hit} of {TV.count(':')} listed trades found within 10 minutes, {same} with the same win or loss")


def v11():
    g = Gold(**GOLD[0]); t = g.run(**RULES, startBar=g.at(GOLD[1]))
    print(line(t, "V11.0r, 1 contract, Jan 20 - Dec 24")); cut = pd.Timestamp("2026-10-18", tz="America/New_York")
    print(line(t[t.et < cut], "before Oct 18 (not used for tuning)")); print(line(t[t.et >= cut], "since Oct 18 (tuned on this)")); print()
    for m, x in t.groupby(t.et.dt.strftime("%Y-%m")): print(line(x, m))
    print()
    for m, x in t.groupby("engine"): print(line(x, m))


def one(job):
    name, where, start, end, tf, kw = job
    g = Gold(**where, tf=tf)
    return name, g.run(**RULES, **kw, startBar=g.at(start), endBar=g.at(end))


def ote():
    only = dict(SLIDES, oteExcl=1)
    jobs = [("slides version alone, gold 2026", *GOLD, 5, only), ("slides version alone, token 2025", *TOKEN, 5, only),
            ("V11.0r, gold 2026", *GOLD, 5, {}), ("V11.0r + slides version, gold 2026", *GOLD, 5, SLIDES),
            ("15-minute version, gold 2026", *GOLD, 15, OTE15), ("15-minute version, token 2025", *TOKEN, 15, OTE15)]
    old = [("2020-09-01", "2022-01-01"), ("2021-12-01", "2023-06-01"), ("2023-05-01", "2024-06-01"), ("2024-05-01", "2025-05-25")]
    jobs += [("old", dict(src="paxg", start=a, end=b), str(pd.Timestamp(a) + pd.Timedelta(days=30)), b, 15, OTE15) for a, b in old]
    with Pool(4) as p: res = p.map(one, jobs, chunksize=1)
    for n, t in res:
        if n != "old": print(line(t, n))
    t = pd.concat([t for n, t in res if n == "old"]).drop_duplicates("et")
    print(line(t, "15-minute version, token 2020-May 25"), "(rough data: see README)")


def eval_job(job):
    name, (where, start, end), tf, kw, sessions, *year = job  # year: only starts in that year
    g = Gold(**where, tf=tf); lo, hi = g.at(start), g.at(end); out = []
    first = [g.at(pd.Timestamp(d) - pd.Timedelta(hours=6)) for d in g.days]
    for i in range(len(first) - sessions):
        if first[i] >= lo and first[i + sessions] <= hi and g.days[i].startswith(tuple(year) or ""):
            g.run(tvPath=0, evalStop=1, startBar=first[i], lucStartBar=first[i], endBar=first[i + sessions], **kw); out.append(g.eq[0])
    out = np.array(out)
    return f"{name:<38} {len(out):3d} starts  passed {100 * (out == 1).mean():3.0f}%  stopped at the floor {100 * (out > 1).mean():3.0f}%  still open {100 * (out == 0).mean():3.0f}%"


def evals():
    jobs = [(f"{n}, {w}", d, tf, kw, s) for s in (45, 110) for w, d in (("gold 2026", GOLD), ("token 2025", TOKEN))
            for n, tf, kw in (("V11.0r", 5, {}), ("V11.0r + slides OTE", 5, SLIDES), ("15-minute OTE", 15, OTE15))]
    with Pool(4) as p: res = p.map(eval_job, jobs, chunksize=1)
    for k, r in enumerate(res):
        if k % 6 == 0: print(f"\nLucid 25K eval started on every trading day, {jobs[k][4]} trading days each")
        print(r)


def day_range(t, n=5000):
    """95% range of the average trade, resampling whole days."""
    g = t.groupby("day").R.agg(["sum", "size"]).to_numpy()
    pick = g[np.random.default_rng(1).integers(0, len(g), (n, len(g)))].sum(axis=1)
    return np.quantile(pick[:, 0] / pick[:, 1], [.025, .975])


def year_job(job):
    name, tf, kw = job
    g = Gold("spot", tf=tf)
    t = g.run(**RULES, **kw, startBar=g.at("2020-02-01"), endBar=g.at("2026-11-10 17:00"))
    lo, hi = day_range(t)
    rows = [line(t, name), f"   95% range of the average trade: {lo:+.3f}R to {hi:+.3f}R"]
    return "\n".join(rows + ["   " + line(x, str(y)) for y, x in t.groupby(t.et.dt.tz_convert("America/New_York").dt.year)])


def years():
    rules = [("V11.0r", 5, {}), ("V11.0r + slides OTE", 5, SLIDES), ("slides OTE alone", 5, dict(SLIDES, oteExcl=1)),
             ("15-minute OTE (picked on Jun 2025 on)", 15, OTE15)]
    late = [("Jun 2025 - Jan 2026", (dict(src="spot", start="2025-04-15", end="2026-01-25"), "2025-06-01 18:00", "2026-01-20 17:00")),
            ("Jan 20 - Nov 10 2026", (dict(src="spot", start="2025-11-15"), "2026-01-20 18:00", "2026-11-10 17:00"))]
    with Pool(4) as p:
        print("\n".join(p.map(year_job, rules, chunksize=1)))
        for n in (45, 110):
            print(f"\nV11.0r in a Lucid 25K eval started on every trading day, {n} trading days each")
            for r in p.map(eval_job, [(name, where, 5, {}, n) for name, where in late], chunksize=1): print(r)


def decide_job(job):
    name, tf, kw = job
    g = Gold("spot", end="2025-06-01", tf=tf)
    when = dict(startBar=g.at("2020-02-01"), endBar=g.at("2025-05-31"))
    t, free = g.run(**RULES, **kw, **when), g.run(**RULES, **kw, **when, slip=0, comm=0)
    lo, hi = day_range(t)
    rows = [line(t, f"{name}, Feb 2020 - May 2025"), f"   95% range of the average trade: {lo:+.3f}R to {hi:+.3f}R"]
    rows += ["   " + line(x, str(y)) for y, x in t.groupby(t.et.dt.year)] + ["   " + line(free, "before any costs")]
    return "\n".join(rows)


def decide():
    rules = [("15-minute OTE", 15, OTE15), ("V11.0r", 5, {})]
    with Pool(4) as p:
        print("\n".join(p.map(decide_job, rules)))
        years = [(dict(src="spot", start=f"{y - 1}-11-15" if y > 2020 else None, end=f"{y + 1}-07-01" if y < 2025 else "2025-06-01"),
                  f"{y}-02-01 18:00" if y == 2020 else f"{y}-01-01 18:00", f"{y + 1}-06-30 17:00" if y < 2025 else "2025-05-30 17:00") for y in range(2020, 2025)]
        jobs = [(f"{n}, started in {w[1][:4]}", w, tf, kw, 110, w[1][:4]) for n, tf, kw in rules for w in years]
        print("\nLucid 25K eval started on every trading day, 110 trading days each")
        for r in p.map(eval_job, jobs, chunksize=1): print(r)


if __name__ == "__main__":
    todo = {"fetch": fetch, "check": check, "v11": v11, "ote": ote, "evals": evals, "years": years, "decide": decide}
    if len(sys.argv) != 2 or sys.argv[1] not in todo: sys.exit(__doc__)
    todo[sys.argv[1]]()
