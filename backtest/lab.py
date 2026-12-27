"""Loads 1-minute gold prices, builds MGC-style bars (New York time, daily break, holidays) and runs gold.cpp."""
import ctypes, subprocess, sys
from pathlib import Path
import numpy as np, pandas as pd
from dateutil.easter import easter

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
NY = "America/New_York"
# COMEX holidays: no session at all / trading stops 14:30 / trading stops 13:45 (New York)
CLOSED = set("""2020-04-10 2020-12-25 2021-01-01 2021-04-02 2021-12-24 2022-04-15 2022-12-26 2023-01-02 2023-04-07 2023-12-25
2024-01-01 2024-03-29 2024-12-25 2025-01-01 2025-04-18 2025-12-25 2026-01-01 2026-04-03 2026-12-25""".split())
HALT_1430 = set("""2020-01-20 2020-02-17 2020-05-25 2020-07-03 2020-09-07 2020-11-26 2021-01-18 2021-02-15 2021-05-31 2021-07-05
2021-09-06 2021-11-25 2022-01-17 2022-02-21 2022-05-30 2022-06-20 2022-07-04 2022-09-05 2022-11-24 2023-01-16 2023-02-20
2023-05-29 2023-06-19 2023-07-04 2023-09-04 2023-11-23 2024-01-15 2024-02-19 2024-05-27 2024-06-19 2024-07-04 2024-09-02
2024-11-28 2025-01-20 2025-02-17 2025-05-26 2025-06-19 2025-07-04 2025-09-01 2025-11-27 2026-01-19 2026-02-16 2026-05-25
2026-06-19 2026-07-03 2026-09-07 2026-11-26""".split())
HALT_1345 = set("""2020-11-27 2020-12-24 2021-11-26 2022-11-25 2023-11-24 2024-07-03 2024-11-29 2024-12-24 2025-07-03 2025-11-28
2025-12-24 2026-11-27 2026-12-24""".split())


def holidays(y):
    """The same three lists by rule, for years before 2020: (closed, stops 14:30, stops 13:45)."""
    day = lambda m, d: pd.Timestamp(y, m, d)
    monday = lambda m, n: day(m, 1) + pd.Timedelta(days=(0 - day(m, 1).day_of_week) % 7 + 7 * (n - 1))
    moved = lambda x: x + pd.Timedelta(days={5: -1, 6: 1}.get(x.day_of_week, 0))  # Saturday -> Friday, Sunday -> Monday
    memorial = day(5, 31) - pd.Timedelta(days=day(5, 31).day_of_week)
    thanks = day(11, 1) + pd.Timedelta(days=(3 - day(11, 1).day_of_week) % 7 + 21)
    new_year = [] if day(1, 1).day_of_week == 5 else [moved(day(1, 1))]
    closed = new_year + [pd.Timestamp(easter(y)) - pd.Timedelta(days=2), moved(day(12, 25))]
    early = [x for x in (thanks + pd.Timedelta(days=1), day(12, 24)) if x.day_of_week < 5 and x not in closed]
    return [{f"{x:%Y-%m-%d}" for x in k} for k in (closed, [monday(1, 3), monday(2, 3), memorial, moved(day(7, 4)), monday(9, 1), thanks], early)]


for _y in range(2003, 2020):
    for _all, _new in zip((CLOSED, HALT_1430, HALT_1345), holidays(_y)): _all |= _new
COLS = ["eBar", "xBar", "dir", "qty", "ePx", "xPx", "pnl", "stop", "tp", "eng", "why", "mfe", "mae", "extra"]
ENGINE = {1: "pullback", 2: "vwap", 3: "zone", 4: "sweep", 5: "ote"}
EXIT = {1: "stop", 2: "target", 3: "4:15 flat", 4: "holiday/news", 5: "time stop"}


def library():
    so, src = HERE / "gold.so", [HERE / "gold.cpp", HERE / "ote.h"]
    if not so.exists() or so.stat().st_mtime < max(f.stat().st_mtime for f in src):
        tmp = so.with_suffix(f".{np.random.default_rng().integers(1 << 40)}")
        subprocess.run(["g++", "-O2", "-shared", "-fPIC", "-std=c++17", "-o", str(tmp), str(src[0])], check=True)
        tmp.replace(so)
    return ctypes.CDLL(str(so))


class Gold:
    """One price history at one chart size (tf minutes). Only one can be active per process: the C++ side keeps it."""

    def __init__(self, src, start=None, end=None, tf=5, tick=0.1):
        z = src if isinstance(src, dict) else np.load(DATA / f"{src}.npz")
        d = pd.DataFrame({k: z[k] for k in "tohlcv"})
        ny = pd.to_datetime(d.t, unit="s", utc=True).dt.tz_convert(NY)
        keep = np.ones(len(d), bool)
        if start: keep &= (ny >= pd.Timestamp(start, tz=NY)).to_numpy()
        if end: keep &= (ny < pd.Timestamp(end, tz=NY)).to_numpy()
        bm, dow = (ny.dt.hour * 60 + ny.dt.minute).to_numpy(), (ny.dt.day_of_week.to_numpy() + 1) % 7  # Sunday = 0
        date = ny.dt.strftime("%Y-%m-%d").to_numpy()
        tday = (ny + pd.Timedelta(hours=6)).dt.strftime("%Y-%m-%d").to_numpy()  # the trading day starts at 18:00
        keep &= ~((dow == 6) | ((dow == 0) & (bm < 1080)) | ((dow == 5) & (bm >= 1020)) | ((bm >= 1020) & (bm < 1080)))
        keep &= ~np.isin(tday, list(CLOSED))
        keep &= ~(np.isin(date, list(HALT_1430)) & (bm >= 870) & (bm < 1080))
        keep &= ~(np.isin(date, list(HALT_1345)) & (bm >= 825) & (bm < 1080))
        d, bm, dow, date, tday = d[keep], bm[keep], dow[keep], date[keep], tday[keep]
        o, h, l, c = (np.ascontiguousarray(np.round(np.round(d[k].to_numpy(float) / tick) * tick, 4)) for k in "ohlc")
        v = np.ascontiguousarray(d.v.to_numpy(float))
        g = d.t.to_numpy() // (60 * tf)
        m0 = np.flatnonzero(np.r_[True, g[1:] != g[:-1]])
        m1 = np.r_[m0[1:], len(g)]
        self.n, self.t = len(m0), g[m0] * 60 * tf
        self.o, self.c = o[m0].copy(), c[m1 - 1].copy()
        self.h, self.l, self.v = np.maximum.reduceat(h, m0), np.minimum.reduceat(l, m0), np.add.reduceat(v, m0)
        self.tday, self.ny = tday[m0], pd.to_datetime(self.t, unit="s", utc=True).tz_convert(NY)
        self.days, day = np.unique(self.tday, return_inverse=True)
        td = pd.to_datetime(self.tday)
        week = np.unique((td - pd.to_timedelta(td.day_of_week, unit="D")).strftime("%Y-%m-%d"), return_inverse=True)[1]
        self.day = day.astype(np.int32)
        ints = [bm[m0] // tf * tf, dow[m0], day, week, np.isin(date[m0], list(HALT_1430 | HALT_1345)),
                np.where(date[m0] == "2026-12-23", 2, 0), m0, m1]
        self._keep = [self.o, self.h, self.l, self.c, self.v] + [np.ascontiguousarray(x, dtype=np.int32) for x in ints]
        self._one = [o, h, l, c, v]
        D, I = ctypes.POINTER(ctypes.c_double), ctypes.POINTER(ctypes.c_int)
        ptr = lambda x: x.ctypes.data_as(D if x.dtype == np.float64 else I)
        self.lib, self._ptr = library(), ptr
        self.lib.setup(self.n, *map(ptr, self._keep), len(o), *map(ptr, self._one))
        self.buf, self.eq = np.zeros((20000, len(COLS))), np.zeros(self.n)

    def at(self, when):
        return int(np.searchsorted(self.t, int(pd.Timestamp(when, tz=NY).timestamp())))

    def gates(self, long=None, short=None, stop=None, target=None):
        """Outside switches for run(gate=1, xStop=1, xTarget=1): where buys / sells may open, and (long, short) distances per bar."""
        ones = np.ones(self.n, bool)
        b = [np.ascontiguousarray(ones if x is None else x, dtype=np.uint8) for x in (long, short)]
        f = [None if x is None else np.ascontiguousarray(x, dtype=np.float64) for x in (*(stop or (None, None)), *(target or (None, None)))]
        assert all(len(x) == self.n for x in b + f if x is not None)
        self._gates = b, f  # keep them alive: the C++ side only holds pointers
        U = ctypes.POINTER(ctypes.c_ubyte)
        self.lib.gates(*(x.ctypes.data_as(U) for x in b), *(None if x is None else self._ptr(x) for x in f))

    def run(self, **kw):
        args = " ".join(f"{k}={float(v)!r}" for k, v in kw.items()).encode()
        n = self.lib.simulate(args, self._ptr(self.buf), len(self.buf), self._ptr(self.eq))
        if n < 0: raise ValueError(f"unknown setting in {kw}")
        t = pd.DataFrame(self.buf[:n].copy(), columns=COLS)
        t["eBar"], t["xBar"] = t.eBar.astype(int), t.xBar.astype(int)
        t["et"], t["xt"] = self.ny[t.eBar], self.ny[t.xBar]
        t["day"] = self.tday[t.eBar] if n else []
        t["R"] = t.pnl / (t.stop * 10 * t.qty)
        t["engine"], t["exit"] = t.eng.map(ENGINE), t.why.map(EXIT)
        return t


    def signals(self, **kw):
        """Every raw signal of the script (bit mask per bar, see gold.cpp) and its stop distance, without position or day rules."""
        self.run(**{**dict(dump=1, pbSkipAsia=0, eveSkip=0), **kw})
        bits, stop = np.zeros(self.n, np.int32), np.zeros(self.n)
        self.lib.signals(bits.ctypes.data_as(ctypes.POINTER(ctypes.c_int)), self._ptr(stop))
        return bits, stop


def line(t, name=""):
    if len(t) < 2: return f"{name:<36} {len(t)} trades"
    win, loss, r = t.pnl[t.pnl > 0].sum(), -t.pnl[t.pnl < 0].sum(), t.R
    eq = t.pnl.cumsum()
    dd = (eq.cummax().clip(lower=0) - eq).max()
    return (f"{name:<36} {len(t):4d} trades  win {100 * (t.pnl > 0).mean():3.0f}%  PF {win / loss if loss else np.inf:5.2f}  "
            f"avg {r.mean():+.3f}R ±{1.96 * r.std() / np.sqrt(len(r)):.2f}  ${t.pnl.sum():+7.0f}  max drawdown ${dd:.0f}")
