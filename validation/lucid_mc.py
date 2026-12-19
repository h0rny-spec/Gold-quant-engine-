#!/usr/bin/env python3
"""
lucid_mc.py - validation toolkit for the Gold V12.0 Lucid strategy.

It reads TradingView "List of trades" exports (Strategy Tester > List of trades > Export, CSV or XLSX)
and answers the questions that decide whether a configuration may go live on the Lucid 25K Flex account.

Subcommands
  report   one export: trade, day, week, module, regime, session and exit-reason statistics
  mc       Monte Carlo (stationary day-block bootstrap, 30,000 paths by default):
             1) as-traded drawdown / worst-day / green-day / 4-of-5-week distributions
             2) Lucid evaluation simulation (sprint, EOD trailing floor, DLL, day cap, consistency, green-day guard)
             3) Lucid funded simulation (room sizing, payouts, floor lock)
           under baseline, stress and severe execution, then the PASS/FAIL acceptance table
  compare  paired A/B test of two exports over the same dates (Parity vs V12, Skip vs Allow vs Boost, ...)
  wfo      walk-forward selection across several exports of the same period + PBO (CSCV)
  synth    write a SYNTHETIC TradingView-format export, only to test this tool (it is not market data)

Trading day: a trade belongs to the trading day it CLOSED in; the day rolls at 18:00 New York (CME/Lucid).
The script's entry comments carry "|R<risk $> <regime letter>" (group 16 "Tag Entry Comments"), which gives
each trade its R-multiple and regime; without the tag R is estimated from the median losing trade.

Requires: python 3.9+, numpy, pandas (openpyxl only for .xlsx). See validation/README.md.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
import re
import sys
from dataclasses import dataclass, asdict, field
from datetime import timedelta

import numpy as np
import pandas as pd

NY = "America/New_York"
MINUS = "−"

# ----------------------------------------------------------------------------------------------------------------
# 1. Loading TradingView exports
# ----------------------------------------------------------------------------------------------------------------


def _norm(c) -> str:
    return re.sub(r"[^a-z0-9%]", "", str(c).lower())


# first matching column wins; '%' columns are never money columns
_COLS = {
    "trade": lambda n: n.startswith("trade"),
    "type": lambda n: n == "type",
    "signal": lambda n: n.startswith("signal") or n == "comment",
    "time": lambda n: "date" in n or n.startswith("time"),
    "price": lambda n: n.startswith("price"),
    "qty": lambda n: ("contracts" in n or "qty" in n or "quantity" in n) and "%" not in n and "value" not in n,
    "pnl": lambda n: (("netpl" in n or "pnl" in n or n.startswith("profit") or n.startswith("pl") or "netprofit" in n)
                      and "%" not in n and "cum" not in n),
    "runup": lambda n: ("runup" in n or "favorable" in n) and "%" not in n,
    "adverse": lambda n: ("drawdown" in n or "adverse" in n) and "%" not in n,
    "note": lambda n: n == "note",
}


def _num(x) -> float:
    if x is None:
        return np.nan
    if isinstance(x, (int, float, np.integer, np.floating)):
        return float(x)
    s = str(x).strip().replace(MINUS, "-").replace(",", "").replace("$", "").replace("USD", "").replace(" ", "")
    if s in ("", "-", "nan", "NaN", "None"):
        return np.nan
    try:
        return float(s)
    except ValueError:
        return np.nan


def _read_table(path: str) -> pd.DataFrame:
    if path.lower().endswith((".xlsx", ".xls")):
        xl = pd.ExcelFile(path)
        sheet = next((s for s in xl.sheet_names if "trade" in s.lower()), xl.sheet_names[0])
        return xl.parse(sheet, dtype=str)
    return pd.read_csv(path, sep=None, engine="python", encoding="utf-8-sig", dtype=str)


def trading_day(ts: pd.Series, roll_hour: int = 18) -> pd.Series:
    """Trading date of New York timestamps: the day rolls at roll_hour (18:00 = CME / Lucid)."""
    return (ts + pd.Timedelta(hours=24 - roll_hour)).dt.date


def session_of(ts: pd.Series) -> pd.Series:
    """Entry session by New York clock: Asia 18:00-02:00, London 02:00-08:00, NY 08:00-18:00."""
    h = ts.dt.hour
    return pd.Series(np.where((h >= 18) | (h < 2), "Asia", np.where(h < 8, "London", "NY")), index=ts.index)


_TAG = re.compile(r"\|R(-?\d+(?:\.\d+)?)(?:\s+([TBC\-]))?")


def module_of(sig: str) -> str:
    s = str(sig).split("|R")[0].strip()
    if s.startswith("MR VWAP"):
        return "A VWAP fade"
    if s.startswith("ORB Break"):
        return "B ORB break"
    if s.startswith("ORB Fade"):
        return "B ORB fade"
    if s.startswith("London BO"):
        return "C London BO"
    if s.startswith("Sweep"):
        return "Sweep"
    if s.startswith("Bounce"):
        return "Bounce"
    if " + " in s:
        return "Mixed"
    return s if s else "Other"


def exit_reason(sig: str, pnl: float) -> str:
    s = str(sig)
    if "Partial" in s:
        return "partial"
    if "Take Profit" in s:
        return "target"
    if "Time Exit" in s:
        return "time exit"
    if "Fail" in s:
        return "failed-break exit"
    if any(k in s for k in ("EOD", "Holiday", "News", "Flat", "Close")):
        return "flat (EOD/news/holiday)"
    if pnl > 0:
        return "lock/trail stop (profit)"
    if pnl > -5:
        return "break-even stop"
    return "stop loss"


def load_trades(path: str, csv_tz: str = NY, roll_hour: int = 18, verbose: bool = True) -> pd.DataFrame:
    raw = _read_table(path)
    mapping = {}
    for key, test in _COLS.items():
        for c in raw.columns:
            if c not in mapping.values() and test(_norm(c)):
                mapping[key] = c
                break
    missing = [k for k in ("trade", "type", "time", "pnl") if k not in mapping]
    if missing:
        raise SystemExit(f"{path}: cannot find column(s) {missing}. Columns seen: {list(raw.columns)}")
    df = pd.DataFrame({k: raw[c] for k, c in mapping.items()})
    synthetic = "note" in df and df["note"].astype(str).str.contains("SYNTHETIC", case=False).any()
    df["typ"] = df["type"].astype(str).str.lower()
    t = pd.to_datetime(df["time"], errors="coerce")
    if t.dt.tz is None:
        t = t.dt.tz_localize(csv_tz, ambiguous=np.zeros(len(t), dtype=bool), nonexistent="shift_forward")
    df["t"] = t.dt.tz_convert(NY)
    for k in ("pnl", "qty", "price", "runup", "adverse"):
        df[k] = df[k].map(_num) if k in df else np.nan
    if "signal" not in df:
        df["signal"] = ""
    df["signal"] = df["signal"].fillna("").astype(str)

    recs, n_open = [], 0
    for tn, g in df.groupby(df["trade"].map(_num)):
        en = g[g["typ"].str.contains("entry")]
        ex = g[g["typ"].str.contains("exit")]
        if en.empty:
            continue
        en = en.iloc[0]
        if ex.empty or pd.isna(ex.iloc[-1]["t"]) or ex.iloc[-1]["signal"].strip().lower() == "open":
            n_open += 1
            continue
        ex = ex.iloc[-1]
        pnl = ex["pnl"] if not np.isnan(ex["pnl"]) else en["pnl"]
        qty = ex["qty"] if not np.isnan(ex["qty"]) else en["qty"]
        qty = qty if qty and qty > 0 else 1.0
        runup = ex["runup"] if not np.isnan(ex["runup"]) else en["runup"]
        adverse = ex["adverse"] if not np.isnan(ex["adverse"]) else en["adverse"]
        m = _TAG.search(en["signal"])
        recs.append(dict(
            n=int(tn), side="long" if "long" in en["typ"] else "short", entry_time=en["t"], exit_time=ex["t"],
            qty=float(qty), pnl=float(pnl), runup=abs(runup) if not np.isnan(runup) else np.nan,
            adverse=abs(adverse) if not np.isnan(adverse) else np.nan, signal=en["signal"],
            exit_signal=ex["signal"], risk_usd=float(m.group(1)) if m else np.nan,
            regime=(m.group(2) or "-") if m else "-"))
    if not recs:
        raise SystemExit(f"{path}: no closed trades found")
    tr = pd.DataFrame(recs).sort_values(["exit_time", "n"]).reset_index(drop=True)
    tr["day"] = trading_day(tr["exit_time"], roll_hour)
    tr["session"] = session_of(tr["entry_time"])
    tr["module"] = tr["signal"].map(module_of)
    tr["exit_reason"] = [exit_reason(s, p) for s, p in zip(tr["exit_signal"], tr["pnl"])]
    tr["regime"] = tr["regime"].map({"T": "Trend", "B": "Balanced", "C": "Chop"}).fillna("untagged")
    # R-multiples: from the risk tag, else estimated (1R = median losing trade per contract)
    tagged = tr["risk_usd"].notna() & (tr["risk_usd"] > 0)
    pc_loss = (tr.loc[tr["pnl"] < 0, "pnl"] / tr.loc[tr["pnl"] < 0, "qty"]).abs()
    est_unit = float(pc_loss.median()) if len(pc_loss) else float(tr["pnl"].abs().median() or 1.0)
    tr["risk_pc"] = np.where(tagged, tr["risk_usd"] / tr["qty"], est_unit)
    tr["R"] = tr["pnl"] / (tr["risk_pc"] * tr["qty"])
    tr["pnl_pc"] = tr["pnl"] / tr["qty"]
    # excursions per contract; fallbacks when the export has no run-up / drawdown columns
    tr["mae_pc"] = np.where(tr["adverse"].notna(), tr["adverse"] / tr["qty"],
                            np.where(tr["pnl"] < 0, -tr["pnl_pc"], 0.5 * tr["risk_pc"]))
    tr["mfe_pc"] = np.where(tr["runup"].notna(), tr["runup"] / tr["qty"], np.maximum(tr["pnl_pc"], 0.0))
    tr.attrs.update(path=path, n_open=n_open, synthetic=bool(synthetic), r_tagged=float(tagged.mean()),
                    r_unit_est=est_unit, has_excursions=bool(tr["adverse"].notna().any()))
    # the script flattens at 16:15 New York: flattens stamped at another hour mean the export is in another time zone
    eod = tr.loc[tr["exit_signal"].str.contains("EOD", na=False), "exit_time"]
    if len(eod) and (eod.dt.hour != 16).mean() > 0.5:
        hrs = sorted(set(eod.dt.strftime("%H:%M")))
        tr.attrs["tz_warning"] = (f"'EOD Flat' exits read as {', '.join(hrs)} New York, not 16:15: the export's times are "
                                  f"probably not New York. Re-run with --csv-tz UTC (or your chart's time zone).")
    if verbose:
        if tr.attrs.get("tz_warning"):
            print("WARNING: " + tr.attrs["tz_warning"])
        if synthetic:
            print("!" * 100 + "\n!!  SYNTHETIC TEST DATA - NOT A BACKTEST. Numbers below only test this tool.\n" + "!" * 100)
        print(f"loaded {len(tr)} closed trades from {path}  (open/unfinished skipped: {n_open}; "
              f"risk-tagged: {tagged.mean():.0%}; excursion columns: {'yes' if tr.attrs['has_excursions'] else 'NO'})")
        if tagged.mean() < 1:
            print(f"  note: {1 - tagged.mean():.0%} of trades have no |R tag: 1R estimated as {_usd(est_unit)} per contract")
    return tr


def calendar_of(tr: pd.DataFrame, extra=None) -> list:
    """Weekday calendar (Mon-Fri) from the first to the last trading day. Holidays appear as 0-trade days."""
    days = list(tr["day"]) + (list(extra) if extra is not None else [])
    return sorted(set(pd.bdate_range(min(days), max(days)).date) | set(days))


# ----------------------------------------------------------------------------------------------------------------
# 2. Statistics
# ----------------------------------------------------------------------------------------------------------------


def _pf(x: np.ndarray) -> float:
    gw, gl = x[x > 0].sum(), -x[x < 0].sum()
    return float(gw / gl) if gl > 0 else (float("inf") if gw > 0 else float("nan"))


def max_runs(flags) -> int:
    best = cur = 0
    for f in flags:
        cur = cur + 1 if f else 0
        best = max(best, cur)
    return best


def daily_frame(tr: pd.DataFrame, cal: list) -> pd.DataFrame:
    g = tr.groupby("day")
    d = pd.DataFrame(index=pd.Index(cal, name="day"))
    d["pnl"] = g["pnl"].sum().reindex(cal).fillna(0.0)
    d["trades"] = g.size().reindex(cal).fillna(0).astype(int)
    # intraday low of the day vs the day's start, from closed P&L before each trade and its adverse excursion
    lows = {}
    for day, gg in g:
        cum, low = 0.0, 0.0
        for p, a in zip(gg["pnl"], gg["mae_pc"] * gg["qty"]):
            low = min(low, cum - a, cum + p)
            cum += p
        lows[day] = low
    d["low"] = pd.Series(lows).reindex(cal).fillna(0.0)
    return d


def drawdowns(tr: pd.DataFrame, d: pd.DataFrame, max_loss=1000.0, lock_at=100.0) -> dict:
    cum = tr["pnl"].cumsum().to_numpy()
    before = np.concatenate([[0.0], cum[:-1]])
    low = before - (tr["mae_pc"] * tr["qty"]).to_numpy()
    peak_c = np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]
    peak_b = np.maximum.accumulate(np.concatenate([[0.0], cum]))[:-1]
    dd_closed = float(np.max(peak_c - cum, initial=0.0))
    dd_open = float(max(np.max(peak_b - low, initial=0.0), dd_closed))
    # Lucid: EOD trailing floor (max loss below the highest end-of-day balance, locks at start + lock_at)
    eod = d["pnl"].cumsum().to_numpy()
    start = np.concatenate([[0.0], eod[:-1]])
    eod_peak_prev = np.maximum.accumulate(np.concatenate([[0.0], eod]))[:-1]
    intraday_low = start + d["low"].to_numpy()
    use = eod_peak_prev - intraday_low
    floor = np.where((lock_at > 0) & (eod_peak_prev - max_loss >= lock_at), lock_at, eod_peak_prev - max_loss)
    return dict(max_dd_closed=dd_closed, max_dd_open=dd_open, max_eod_trail_use=float(np.max(use, initial=0.0)),
                min_floor_margin=float(np.min(intraday_low - floor, initial=max_loss)))


def summarize(tr: pd.DataFrame, cal: list | None = None) -> dict:
    cal = cal or calendar_of(tr)
    d = daily_frame(tr, cal)
    pnl = tr["pnl"].to_numpy()
    traded = d[d["trades"] > 0]
    green = traded["pnl"] > 0
    wk = traded.assign(g=green.astype(int), wkey=[(x.isocalendar()[0], x.isocalendar()[1]) for x in traded.index])
    weeks = wk.groupby("wkey").agg(g=("g", "sum"), n=("g", "size"))
    dd = drawdowns(tr, d)
    daily = d["pnl"].to_numpy()
    sd = daily.std(ddof=1) if len(daily) > 1 else float("nan")
    down = math.sqrt(np.mean(np.minimum(daily, 0.0) ** 2)) if len(daily) else float("nan")
    total = float(pnl.sum())
    best_day = float(traded["pnl"].max()) if len(traded) else 0.0
    wins, losses = pnl[pnl > 0], pnl[pnl < 0]
    return dict(
        trades=int(len(tr)), net=total, win_rate=float((pnl > 0).mean()), pf=_pf(pnl),
        exp_usd=float(pnl.mean()), exp_R=float(tr["R"].mean()), avg_win=float(wins.mean()) if len(wins) else 0.0,
        avg_loss=float(losses.mean()) if len(losses) else 0.0,
        sessions=len(cal), traded_days=int(len(traded)), active_pct=len(traded) / max(len(cal), 1),
        green_days=int(green.sum()), green_pct=float(green.mean()) if len(traded) else float("nan"),
        days_100=int((traded["pnl"] >= 100).sum()), worst_day=float(traded["pnl"].min()) if len(traded) else 0.0,
        worst_day_intraday=float(d["low"].min()), best_day=best_day,
        best_day_share=best_day / total if total > 0 else float("nan"),
        max_red_run=max_runs(list(~green)), weeks=int(len(weeks)), weeks_4green=int((weeks["g"] >= 4).sum()),
        weeks_4green_pct=float((weeks["g"] >= 4).mean()) if len(weeks) else float("nan"),
        weeks_80pct=float((weeks["g"] / weeks["n"] >= 0.8).mean()) if len(weeks) else float("nan"),
        sharpe=float(daily.mean() / sd * math.sqrt(252)) if sd and sd > 0 else float("nan"),
        sortino=float(daily.mean() / down * math.sqrt(252)) if down > 0 else float("nan"),
        calmar=float(daily.mean() * 252 / dd["max_dd_open"]) if dd["max_dd_open"] > 0 else float("nan"),
        **dd)


def _usd(v, dec=0) -> str:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "-"
    return ("-$" if v < 0 else "$") + f"{abs(v):,.{dec}f}"


def _fmt(v, kind="num"):
    if v is None or (isinstance(v, float) and (math.isnan(v))):
        return "-"
    if kind == "usd":
        return _usd(v)
    if kind == "pct":
        return f"{v:.1%}"
    if kind == "r":
        return f"{v:+.2f}R"
    if isinstance(v, float):
        return "inf" if math.isinf(v) else f"{v:.2f}"
    return str(v)


def print_summary(s: dict, title: str):
    rows = [("Trades", s["trades"], ""), ("Net profit", s["net"], "usd"), ("Win rate", s["win_rate"], "pct"),
            ("Profit factor", s["pf"], ""), ("Expectancy / trade", s["exp_usd"], "usd"),
            ("Expectancy / trade (R)", s["exp_R"], "r"), ("Average win / loss", f"{_usd(s['avg_win'])} / {_usd(s['avg_loss'])}", ""),
            ("Sessions in range / traded", f"{s['sessions']} / {s['traded_days']} ({s['active_pct']:.0%} active)", ""),
            ("Green days (of traded days)", f"{s['green_days']} ({_fmt(s['green_pct'], 'pct')})", ""),
            ("$100+ days (Lucid payout days)", s["days_100"], ""),
            ("Weeks with 4+ green days", f"{s['weeks_4green']} / {s['weeks']} ({_fmt(s['weeks_4green_pct'], 'pct')})", ""),
            ("Weeks with 80%+ of traded days green", s["weeks_80pct"], "pct"),
            ("Max consecutive red days", s["max_red_run"], ""), ("Worst day (closed / intraday low)",
                                                                  f"{_usd(s['worst_day'])} / {_usd(s['worst_day_intraday'])}", ""),
            ("Best day / share of net (consistency)", f"{_usd(s['best_day'])} / {_fmt(s['best_day_share'], 'pct')}", ""),
            ("Max drawdown, closed trades", s["max_dd_closed"], "usd"),
            ("Max drawdown, incl. open adverse excursion", s["max_dd_open"], "usd"),
            ("Max use of the EOD trailing floor", s["max_eod_trail_use"], "usd"),
            ("Sharpe (daily, x sqrt 252)", s["sharpe"], ""), ("Sortino", s["sortino"], ""),
            ("Calmar ($/yr over max DD)", s["calmar"], "")]
    print(f"\n== {title} ==")
    for name, v, k in rows:
        print(f"  {name:<44} {_fmt(v, k) if k else (v if isinstance(v, str) else _fmt(v))}")


def breakdown(tr: pd.DataFrame, col: str) -> pd.DataFrame:
    g = tr.groupby(col)
    out = pd.DataFrame({
        "trades": g.size(), "win%": g["pnl"].apply(lambda x: (x > 0).mean() * 100).round(1),
        "net$": g["pnl"].sum().round(0), "PF": g["pnl"].apply(lambda x: _pf(x.to_numpy())).round(2),
        "exp$": g["pnl"].mean().round(1), "expR": g["R"].mean().round(2)})
    return out.sort_values("trades", ascending=False)


# ----------------------------------------------------------------------------------------------------------------
# 3. Monte Carlo engine
# ----------------------------------------------------------------------------------------------------------------


@dataclass
class Scenario:
    name: str
    extra_ticks: float = 0.0      # extra slippage per side per contract, in ticks (the export already has 2 + $1/side)
    haircut: float = 0.0          # winners: size mode = P&L x (1 - haircut); rate mode = this share of winners -> -1R
    haircut_mode: str = "size"
    miss: float = 0.0             # share of WINNING trades that never fill (adverse selection)


def scenarios(mode: str) -> list:
    return [Scenario("baseline"),
            Scenario("stress", extra_ticks=1.0, haircut=0.20, haircut_mode=mode, miss=0.05),
            Scenario("severe", extra_ticks=2.0, haircut=0.30, haircut_mode=mode, miss=0.05)]


@dataclass
class Rules:
    """Lucid 25K Flex rules and the V12 script's own Lucid sizing (group 13 + group 21 defaults)."""
    phase: str = "eval"
    max_loss: float = 1000.0      # EOD trailing max loss
    lock_at: float = 100.0        # floor locks at start + this once the EOD peak is max_loss + lock_at above start
    buffer: float = 250.0         # script: no new trades within $ of the floor
    dll: float = 600.0            # daily loss limit (0 = none)
    dll_buf: float = 50.0
    dll_hard: bool = False        # True: touching the DLL fails the account (default: soft, day over)
    target: float = 1250.0
    cons: float = 50.0            # eval consistency: best day <= cons% of profit
    day_cap: float = 620.0        # eval daily profit cap
    goal_cap: bool = True         # eval: aim only for what is left to pass
    base_c: int = 1
    max_c: int = 2
    step_up: float = 0.0
    down_usd: float = 300.0
    sprint_days: int = 5
    sprint_pct: float = 30.0
    sprint_max_c: int = 4
    sprint_abort: float = 400.0
    cush_on: bool = True          # funded: size by % of room above the floor
    cush_pct: float = 15.0
    fund_min_c: int = 2
    fund_max_c: int = 4
    pay_on: bool = True
    pay_max: float = 1000.0
    gd_on: bool = True            # V12 green-day guard
    gd_arm: float = 150.0
    gd_lock: float = 50.0
    gd_mult: float = 0.5
    streak: int = 2               # max losses in a row per day
    rt_cost: float = 6.0          # round trip per contract: $2 commission + 2 x 2 ticks slippage
    comm_rt: float = 2.0          # commission round trip per contract (target fills have no slippage)
    tick_value: float = 1.0       # MGC: 0.1 point x $10


class DayTable:
    """Per-contract trade arrays of shape (days, max trades per day), in closing order."""

    @classmethod
    def from_arrays(cls, valid, pnl, qty, risk, mae, mfe) -> "DayTable":
        """Build a table directly from (days, slots) arrays (tests and custom studies)."""
        self = cls.__new__(cls)
        self.valid = np.asarray(valid, dtype=bool)
        self.D, self.M = self.valid.shape
        for attr, val in (("pnl", pnl), ("qty", qty), ("risk", risk), ("mae", mae), ("mfe", mfe)):
            setattr(self, attr, np.broadcast_to(np.asarray(val, dtype=float), self.valid.shape).copy())
        self.risk = np.maximum(self.risk, 1e-9)
        return self

    @classmethod
    def trade_pool(cls, tr: pd.DataFrame, cal: list, n_days: int, rng) -> "DayTable":
        """Synthetic days: the number of trades from the empirical day distribution (0-trade days included),
        each trade drawn independently from all trades. Creates day combinations the history never showed
        (two max-size losses, a loss after a big win, ...): the worst-day and floor gates use the worse resampler."""
        counts = daily_frame(tr, cal)["trades"].to_numpy()
        n = rng.choice(counts, size=n_days)
        self = cls.__new__(cls)
        self.D, self.M = n_days, max(1, int(n.max()))
        rows = rng.integers(0, len(tr), size=(n_days, self.M))
        self.valid = np.arange(self.M)[None, :] < n[:, None]
        for attr, col, dflt in (("pnl", "pnl_pc", 0.0), ("qty", "qty", 0.0), ("risk", "risk_pc", 1.0),
                                ("mae", "mae_pc", 0.0), ("mfe", "mfe_pc", 0.0)):
            setattr(self, attr, np.where(self.valid, tr[col].to_numpy(dtype=float)[rows], dflt))
        self.risk = np.maximum(self.risk, 1e-9)
        return self

    def __init__(self, tr: pd.DataFrame, cal: list):
        pos = {d: i for i, d in enumerate(cal)}
        cnt = np.zeros(len(cal), dtype=int)
        for d in tr["day"]:
            cnt[pos[d]] += 1
        self.D, self.M = len(cal), max(1, int(cnt.max()))
        shape = (self.D, self.M)
        self.valid = np.zeros(shape, dtype=bool)
        self.pnl = np.zeros(shape)
        self.qty = np.zeros(shape)
        self.risk = np.ones(shape)
        self.mae = np.zeros(shape)
        self.mfe = np.zeros(shape)
        k = np.zeros(len(cal), dtype=int)
        for r in tr.itertuples():
            i = pos[r.day]
            j = k[i]
            k[i] += 1
            self.valid[i, j] = True
            self.pnl[i, j] = r.pnl_pc
            self.qty[i, j] = r.qty
            self.risk[i, j] = max(r.risk_pc, 1e-9)
            self.mae[i, j] = r.mae_pc
            self.mfe[i, j] = r.mfe_pc


def stationary_bootstrap(n_days: int, horizon: int, n_paths: int, mean_block: float, rng) -> np.ndarray:
    """Politis-Romano stationary bootstrap of day indices (circular). Keeps runs of good and bad days together."""
    p = 1.0 / max(mean_block, 1.0)
    idx = np.empty((n_paths, horizon), dtype=np.int64)
    idx[:, 0] = rng.integers(0, n_days, n_paths)
    jump = rng.random((n_paths, horizon)) < p
    fresh = rng.integers(0, n_days, (n_paths, horizon))
    for t in range(1, horizon):
        idx[:, t] = np.where(jump[:, t], fresh[:, t], (idx[:, t - 1] + 1) % n_days)
    return idx


def stress_slot(tab: DayTable, d: np.ndarray, m: int, sc: Scenario, rules: Rules, rng):
    """Per-contract P&L, risk, MAE, MFE and validity of slot m on days d, after the scenario's execution haircuts."""
    v = tab.valid[d, m].copy()
    pnl, risk = tab.pnl[d, m].copy(), tab.risk[d, m]
    mae, mfe = tab.mae[d, m].copy(), tab.mfe[d, m].copy()
    win = pnl > 0
    if sc.miss > 0:
        v &= ~(win & (rng.random(len(d)) < sc.miss))
    if sc.haircut > 0:
        if sc.haircut_mode == "rate":
            flip = win & (rng.random(len(d)) < sc.haircut)
            pnl = np.where(flip, -(risk + rules.rt_cost), pnl)
            mae = np.where(flip, np.maximum(mae, risk), mae)
            mfe = np.where(flip, np.minimum(mfe, 0.5 * risk), mfe)
        else:
            pnl = np.where(win, pnl * (1.0 - sc.haircut), pnl)
    pnl = pnl - sc.extra_ticks * 2.0 * rules.tick_value
    return pnl, risk, mae, mfe, v


def _week_stats(dp: np.ndarray, traded: np.ndarray):
    P, H = dp.shape
    W = H // 5
    if W == 0:
        return np.full(P, np.nan), np.full(P, np.nan)
    g = ((dp > 0) & traded)[:, :W * 5].reshape(P, W, 5).sum(axis=2)
    tw = traded[:, :W * 5].reshape(P, W, 5).any(axis=2)
    with np.errstate(invalid="ignore", divide="ignore"):
        share4 = np.where(tw.sum(1) > 0, ((g >= 4) & tw).sum(1) / tw.sum(1), np.nan)
    return share4, g.mean(1)


def mc_as_traded(tab: DayTable, idx: np.ndarray, sc: Scenario, rules: Rules, rng, qty_override=None) -> dict:
    """Resample the export's own trades (its own sizing): drawdown, floor use, worst day, green days, PF."""
    P, H = idx.shape
    eq, peak, eod_peak = np.zeros(P), np.zeros(P), np.zeros(P)
    dd_closed, dd_open, trail_use = np.zeros(P), np.zeros(P), np.zeros(P)
    breach = np.zeros(P, dtype=bool)
    dp, traded, dlow = np.zeros((P, H)), np.zeros((P, H), dtype=bool), np.zeros((P, H))
    gw, gl, ntr, rsum = np.zeros(P), np.zeros(P), np.zeros(P), np.zeros(P)
    for t in range(H):
        d = idx[:, t]
        start = eq.copy()
        low_day = np.zeros(P)
        streak = np.zeros(P, dtype=int)
        floor = np.where((rules.lock_at > 0) & (eod_peak - rules.max_loss >= rules.lock_at), rules.lock_at,
                         eod_peak - rules.max_loss)
        for m in range(tab.M):
            if not tab.valid[d, m].any():
                continue
            pnl_pc, risk, mae, mfe, v = stress_slot(tab, d, m, sc, rules, rng)
            v &= streak < rules.streak          # the script stops for the day after this many losses in a row
            q = tab.qty[d, m] if not qty_override else float(qty_override)
            pnl = np.where(v, pnl_pc * q, 0.0)
            low = eq - np.where(v, mae * q, 0.0)
            trail_use = np.maximum(trail_use, eod_peak - low)
            dd_open = np.maximum(dd_open, peak - low)
            breach |= v & (low <= floor)
            low_day = np.minimum(low_day, low - start)
            eq = eq + pnl
            low_day = np.minimum(low_day, eq - start)
            peak = np.maximum(peak, eq)
            dd_closed = np.maximum(dd_closed, peak - eq)
            gw += np.maximum(pnl, 0.0)
            gl += np.maximum(-pnl, 0.0)
            ntr += v
            rsum += np.where(v, pnl_pc / risk, 0.0)
            streak = np.where(v, np.where(pnl < 0, streak + 1, 0), streak)
            traded[:, t] |= v
        dp[:, t] = eq - start
        dlow[:, t] = low_day
        eod_peak = np.maximum(eod_peak, eq)
    dd_open = np.maximum(dd_open, dd_closed)
    with np.errstate(invalid="ignore", divide="ignore"):
        green_pct = np.where(traded.sum(1) > 0, ((dp > 0) & traded).sum(1) / traded.sum(1), np.nan)
        pf = np.where(gl > 0, gw / gl, np.nan)
        exp_usd = np.where(ntr > 0, (gw - gl) / ntr, np.nan)
        exp_r = np.where(ntr > 0, rsum / ntr, np.nan)
        sd = dp.std(axis=1, ddof=1)
        sharpe = np.where(sd > 0, dp.mean(1) / sd * math.sqrt(252), np.nan)
    wk4, _ = _week_stats(dp, traded)
    red_run = np.array([max_runs(row[tr_] <= 0) for row, tr_ in zip(dp, traded)]) if P <= 50000 else np.full(P, np.nan)
    return dict(net=eq, dd_closed=dd_closed, dd_open=dd_open, trail_use=trail_use, breach=breach,
                worst_day=dp.min(1), worst_intraday=dlow.min(1), green_pct=green_pct, weeks4=wk4, pf=pf,
                exp_usd=exp_usd, exp_r=exp_r, sharpe=sharpe, red_run=red_run,
                active_pct=traded.mean(1))


def sim_lucid(tab: DayTable, idx: np.ndarray, sc: Scenario, rules: Rules, rng) -> dict:
    """Lucid evaluation or funded account, re-sizing every trade per contract the way the V12 script does."""
    P, H = idx.shape
    ev = rules.phase == "eval"
    prof, eod_peak, peak, best = np.zeros(P), np.zeros(P), np.zeros(P), np.zeros(P)
    sprint_off = np.zeros(P, dtype=bool)
    passed, failed = np.zeros(P, dtype=bool), np.zeros(P, dtype=bool)
    pass_t, fail_t = np.full(P, -1), np.full(P, -1)
    tdays = np.zeros(P, dtype=int)
    paid, pay_days, pay_cnt, first_pay = np.zeros(P), np.zeros(P, dtype=int), np.zeros(P, dtype=int), np.full(P, -1)
    cycle_base = np.zeros(P)
    dll_hit = np.zeros(P, dtype=int)
    worst_day = np.zeros(P)
    trail_use = np.zeros(P)
    use_peak = np.zeros(P)          # EOD peak for the floor-use statistic; restarts after each payout
    for t in range(H):
        d = idx[:, t]
        start = prof.copy()
        dpk = np.zeros(P)
        streak = np.zeros(P, dtype=int)
        done = np.zeros(P, dtype=bool)
        traded_today = np.zeros(P, dtype=bool)
        for m in range(tab.M):
            if not tab.valid[d, m].any():
                continue
            pnl_pc, risk, mae, mfe, v = stress_slot(tab, d, m, sc, rules, rng)
            alive = v & ~passed & ~failed & ~done
            if not alive.any():
                continue
            day = prof - start
            floor = np.where((rules.lock_at > 0) & ((paid > 0) | (eod_peak - rules.max_loss >= rules.lock_at)),
                             rules.lock_at, eod_peak - rules.max_loss)
            room = prof - floor
            if rules.sprint_abort > 0:
                sprint_off |= peak - prof >= rules.sprint_abort
            qty = np.where((prof >= rules.step_up) & ((rules.down_usd == 0) | (peak - prof < rules.down_usd)),
                           rules.max_c, rules.base_c).astype(float)
            if not ev and rules.cush_on:
                qty = np.minimum(rules.fund_max_c, np.maximum(rules.fund_min_c, np.floor(room * rules.cush_pct / 100 / risk)))
            if ev and rules.sprint_days > 0:
                spr = (t < rules.sprint_days) & ~sprint_off
                qty = np.where(spr, np.minimum(rules.sprint_max_c, np.maximum(1, np.floor(room * rules.sprint_pct / 100 / risk))), qty)
            if rules.gd_on:
                armed = dpk >= rules.gd_arm
                cap = np.floor(np.maximum(day - rules.gd_lock / 100 * dpk, 0.0) / (risk + rules.rt_cost))
                qty = np.where(armed, np.minimum(np.maximum(1, np.floor(qty * rules.gd_mult)), cap), qty)
            if rules.dll > 0:
                qty = np.minimum(qty, np.maximum(0, np.floor((rules.dll - rules.dll_buf + day) / risk)))
            tp_cap = np.full(P, np.inf)
            block = np.zeros(P, dtype=bool)
            if ev and rules.day_cap > 0:
                remain = rules.day_cap - day
                rem_g = np.minimum(remain, np.maximum(rules.target - prof + 15, risk)) if rules.goal_cap else remain
                shrink = (qty > 0) & (rem_g > 0) & (rem_g / np.maximum(qty, 1) < risk)
                qty = np.where(shrink, np.floor(rem_g / risk), qty)
                tp_cap = np.where(qty > 0, rem_g / np.maximum(qty, 1), np.inf)
                block = (rem_g <= 0) | (tp_cap < risk)
            take = alive & (room > rules.buffer) & (streak < rules.streak) & (qty > 0) & ~block
            if not take.any():
                continue
            # a target trimmed by the day cap / goal is hit when the trade's run-up reached it (same haircuts as winners)
            capped = take & (mfe >= tp_cap)
            cap_pc = tp_cap - rules.comm_rt - sc.extra_ticks * 2.0 * rules.tick_value
            if sc.haircut > 0 and sc.haircut_mode == "size":
                cap_pc = np.where(cap_pc > 0, cap_pc * (1.0 - sc.haircut), cap_pc)
            res = np.where(capped, cap_pc, pnl_pc) * qty
            low = prof - mae * qty
            if rules.dll > 0:
                line = start - rules.dll
                hit = take & (low <= line)
                dll_hit += hit
                if rules.dll_hard:
                    newf = hit & ~failed
                    failed |= hit
                    fail_t = np.where(newf, t, fail_t)
                else:
                    # soft DLL: Lucid liquidates at the line, so a line above the floor protects the floor
                    res = np.where(hit, line - prof, res)
                    low = np.where(hit, np.maximum(low, line), low)
                done |= hit
            trail_use = np.maximum(trail_use, np.where(take, use_peak - low, 0.0))
            br = take & (low <= floor)
            newf = br & ~failed
            failed |= br
            fail_t = np.where(newf & (fail_t < 0), t, fail_t)
            res = np.where(br, floor - prof, res)
            before = prof.copy()
            prof = np.where(take, prof + res, prof)
            peak = np.maximum(peak, np.where(take, np.maximum(prof, before + mfe * qty), peak))
            dpk = np.maximum(dpk, prof - start)
            streak = np.where(take, np.where(res < 0, streak + 1, 0), streak)
            traded_today |= take
            if ev:
                ok = (prof >= rules.target) & (np.maximum(best, prof - start) <= prof * rules.cons / 100) & ~failed
                passed_new = ok & ~passed
                passed |= ok
                pass_t = np.where(passed_new, t, pass_t)
        dpnl = prof - start
        worst_day = np.minimum(worst_day, dpnl)
        best = np.maximum(best, dpnl)
        tdays += traded_today
        eod_peak = np.maximum(eod_peak, prof)
        use_peak = np.maximum(use_peak, prof)
        if ev:
            ok = (prof >= rules.target) & (best <= prof * rules.cons / 100) & ~failed
            passed_new = ok & ~passed
            passed |= ok
            pass_t = np.where(passed_new, t, pass_t)
        elif rules.pay_on:
            alive_acct = ~failed
            pay_days += (dpnl >= 100) & alive_acct
            amt = np.minimum(0.5 * prof, rules.pay_max)
            pay = alive_acct & (pay_days >= 5) & (prof - cycle_base > 0) & (prof > 0) & (amt >= 500)
            paid += np.where(pay, amt, 0.0)
            prof = np.where(pay, prof - amt, prof)
            first_pay = np.where(pay & (first_pay < 0), t, first_pay)
            pay_cnt += pay
            pay_days = np.where(pay, 0, pay_days)
            cycle_base = np.where(pay, prof, cycle_base)
            use_peak = np.where(pay, prof, use_peak)
    return dict(passed=passed, failed=failed, pass_t=pass_t, fail_t=fail_t, prof=prof, paid=paid, pay_cnt=pay_cnt,
                first_pay=first_pay, tdays=tdays, dll_hit=dll_hit, worst_day=worst_day, best=best, trail_use=trail_use)


def q(x, p):
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    return float(np.percentile(x, p)) if len(x) else float("nan")


# ----------------------------------------------------------------------------------------------------------------
# 4. Acceptance criteria (docs/V12_ARCHITECTURE.md section 5)
# ----------------------------------------------------------------------------------------------------------------

HARD = dict(min_trades=100, min_days=40, bt_dd=500.0, mc_p95_trail=1000.0, mc_p95_worst_day=-600.0,
            eval_fail_base=0.01, eval_fail_stress=0.02, bt_pf=1.5, stress_pf=1.2, funded_breach_stress=0.05)
GOAL = dict(green_pct=0.80, weeks4=0.50, eval_pass10=0.50, mc_p95_trail=750.0)


def _worst(res: dict, scn: str, part: str, key: str, high_is_bad: bool = True):
    """The worse of the day-block and the trade-level resampler for one statistic."""
    vals = [r.get(part, {}).get(key) for r in (res.get(scn, {}), res.get(scn, {}).get("iid", {}))]
    vals = [v for v in vals if v is not None and not (isinstance(v, float) and math.isnan(v))]
    if not vals:
        return None
    return max(vals) if high_is_bad else min(vals)


def acceptance(bt: dict, res: dict) -> list:
    """Rows of (gate, kind, threshold, value, ok). 'hard' gates decide GO / NO-GO; 'goal' rows are targets.
    Monte Carlo gates use the worse of the two resamplers (day-block and trade-level)."""
    rows = []

    def add(name, kind, thr, val, ok):
        rows.append((name, kind, thr, val, bool(ok) if ok is not None else None))

    add("Sample: closed trades", "hard", f">= {HARD['min_trades']}", bt["trades"], bt["trades"] >= HARD["min_trades"])
    add("Sample: traded days", "hard", f">= {HARD['min_days']}", bt["traded_days"], bt["traded_days"] >= HARD["min_days"])
    add("Backtest max DD incl. open excursion", "hard", f"<= {_usd(HARD['bt_dd'])}", _usd(bt["max_dd_open"]),
        bt["max_dd_open"] <= HARD["bt_dd"])
    add("Backtest profit factor", "hard", f">= {HARD['bt_pf']}", _fmt(bt["pf"]), bt["pf"] >= HARD["bt_pf"])
    for scn in ("baseline", "stress"):
        if scn not in res:
            continue
        tu, tu99 = _worst(res, scn, "as_traded", "trail_use_p95"), _worst(res, scn, "as_traded", "trail_use_p99")
        add(f"MC {scn}: P95 use of the EOD trailing floor", "hard", f"< {_usd(HARD['mc_p95_trail'])}",
            f"{_usd(tu)} (P99 {_usd(tu99)})", tu < HARD["mc_p95_trail"])
        wd = _worst(res, scn, "as_traded", "worst_intraday_p5", high_is_bad=False)
        add(f"MC {scn}: P95 worst day (intraday)", "hard", f"> {_usd(HARD['mc_p95_worst_day'])}", _usd(wd),
            wd > HARD["mc_p95_worst_day"])
        ex = _worst(res, scn, "as_traded", "exp_usd_med", high_is_bad=False)
        add(f"MC {scn}: expectancy per trade", "hard", "> $0", _usd(ex, 1), ex > 0)
    if "stress" in res:
        pf = _worst(res, "stress", "as_traded", "pf_med", high_is_bad=False)
        add("MC stress: median profit factor", "hard", f">= {HARD['stress_pf']}", _fmt(pf), pf >= HARD["stress_pf"])
    for scn, thr in (("baseline", HARD["eval_fail_base"]), ("stress", HARD["eval_fail_stress"])):
        fr = _worst(res, scn, "eval", "fail")
        if fr is not None:
            add(f"Eval {scn}: fail rate (floor breached)", "hard", f"< {thr:.0%}", f"{fr:.2%}", fr < thr)
    br = _worst(res, "stress", "funded", "breach")
    if br is not None:
        add("Funded stress: floor breach rate", "hard", f"< {HARD['funded_breach_stress']:.0%}", f"{br:.2%}",
            br < HARD["funded_breach_stress"])
    add("Green days (backtest, of traded days)", "goal", f">= {GOAL['green_pct']:.0%}", _fmt(bt["green_pct"], "pct"),
        bt["green_pct"] >= GOAL["green_pct"])
    add("Weeks with 4+ green days (backtest)", "goal", f">= {GOAL['weeks4']:.0%}", _fmt(bt["weeks_4green_pct"], "pct"),
        bt["weeks_4green_pct"] >= GOAL["weeks4"])
    if "baseline" in res:
        tu = _worst(res, "baseline", "as_traded", "trail_use_p95")
        add("MC baseline: P95 floor use leaves the $250 buffer", "goal", f"<= {_usd(GOAL['mc_p95_trail'])}", _usd(tu),
            tu <= GOAL["mc_p95_trail"])
        gm = res["baseline"]["as_traded"]["green_med"]
        add("MC baseline: median green days", "goal", f">= {GOAL['green_pct']:.0%}", _fmt(gm, "pct"), gm >= GOAL["green_pct"])
    e = res.get("baseline", {}).get("eval")
    if e is not None:
        add("Eval baseline: pass within 10 sessions", "goal", f">= {GOAL['eval_pass10']:.0%}", f"{e['pass10']:.1%}",
            e["pass10"] >= GOAL["eval_pass10"])
    return rows


def print_acceptance(rows: list) -> bool:
    print("\n== ACCEPTANCE (hard gates decide; goals are targets) ==")
    print(f"  {'gate':<52}{'kind':<6}{'threshold':<14}{'value':<28}result")
    hard_ok = True
    for name, kind, thr, val, ok in rows:
        res = "PASS" if ok else "FAIL"
        if kind == "goal":
            res = "met" if ok else "not met"
        elif not ok:
            hard_ok = False
        print(f"  {name:<52}{kind:<6}{thr:<14}{str(val):<28}{res}")
    print(f"\n  VERDICT: {'GO (all hard gates pass)' if hard_ok else 'NO-GO (a hard gate failed: see above)'}")
    print("  Before real money also: WFO efficiency >= 0.5, PBO < 0.30 (wfo), and the live checklist in the docs.")
    return hard_ok


# ----------------------------------------------------------------------------------------------------------------
# 5. Subcommands
# ----------------------------------------------------------------------------------------------------------------


def cmd_report(a):
    tr = load_trades(a.csv, a.csv_tz, a.roll_hour)
    s = summarize(tr)
    print_summary(s, f"REPORT {a.csv}  ({tr['day'].min()} to {tr['day'].max()})")
    pd.set_option("display.width", 160)
    for col, title in (("module", "by engine / module"), ("regime", "by regime at entry"),
                       ("session", "by entry session (NY clock)"), ("side", "by side"), ("exit_reason", "by exit reason")):
        print(f"\n-- {title} --")
        print(breakdown(tr, col).to_string())
    # binomial reality check for the 4-of-5 goal
    p = s["green_pct"]
    if not math.isnan(p):
        p45 = sum(math.comb(5, k) * p ** k * (1 - p) ** (5 - k) for k in (4, 5))
        print(f"\n  With a {p:.0%} green-day rate and 5 traded days a week, P(4+ green) = {p45:.0%} by chance alone "
              f"(80% green days -> 74%, 70% -> 53%, 64% -> 43%).")
    if a.json:
        json.dump(dict(summary=s), open(a.json, "w"), indent=2, default=str)
        print(f"\nwrote {a.json}")


def _mc_block(tab, sc, rules_eval, rules_fund, a, seed_off, block):
    out = {}
    rng = np.random.default_rng(a.seed + seed_off)
    idx = stationary_bootstrap(tab.D, a.horizon, a.paths, block, rng)
    r = mc_as_traded(tab, idx, sc, rules_eval, rng, a.as_traded_qty)
    out["as_traded"] = dict(
        net_med=q(r["net"], 50), net_p5=q(r["net"], 5), dd_open_med=q(r["dd_open"], 50), dd_open_p95=q(r["dd_open"], 95),
        dd_open_p99=q(r["dd_open"], 99), trail_use_med=q(r["trail_use"], 50), trail_use_p95=q(r["trail_use"], 95),
        trail_use_p99=q(r["trail_use"], 99), breach=float(r["breach"].mean()), worst_day_p5=q(r["worst_day"], 5),
        worst_intraday_p5=q(r["worst_intraday"], 5), worst_intraday_p1=q(r["worst_intraday"], 1),
        green_med=q(r["green_pct"], 50), green_p5=q(r["green_pct"], 5), weeks4_med=q(r["weeks4"], 50),
        pf_med=q(r["pf"], 50), pf_p5=q(r["pf"], 5), exp_usd_med=q(r["exp_usd"], 50), exp_r_med=q(r["exp_r"], 50),
        sharpe_med=q(r["sharpe"], 50), red_run_p95=q(r["red_run"], 95), active_med=q(r["active_pct"], 50))
    if a.phase in ("eval", "both"):
        rng = np.random.default_rng(a.seed + 100 + seed_off)
        idx = stationary_bootstrap(tab.D, a.eval_horizon, a.paths, block, rng)
        e = sim_lucid(tab, idx, sc, rules_eval, rng)
        pt = e["pass_t"]
        out["eval"] = dict(pass5=float(((pt >= 0) & (pt < 5)).mean()), pass10=float(((pt >= 0) & (pt < 10)).mean()),
                           pass20=float(((pt >= 0) & (pt < 20)).mean()), pass_all=float(e["passed"].mean()),
                           fail=float(e["failed"].mean()),
                           unresolved=float((~e["passed"] & ~e["failed"]).mean()),
                           median_pass_session=q(np.where(pt >= 0, pt + 1, np.nan), 50),
                           dll_touch=float((e["dll_hit"] > 0).mean()), worst_day_p5=q(e["worst_day"], 5),
                           trail_use_p95=q(e["trail_use"], 95), trail_use_p99=q(e["trail_use"], 99))
    if a.phase in ("funded", "both"):
        rng = np.random.default_rng(a.seed + 200 + seed_off)
        idx = stationary_bootstrap(tab.D, a.funded_horizon, a.paths, block, rng)
        f = sim_lucid(tab, idx, sc, rules_fund, rng)
        out["funded"] = dict(breach=float(f["failed"].mean()), paid_med=q(f["paid"], 50), paid_mean=float(f["paid"].mean()),
                             pay_any=float((f["pay_cnt"] > 0).mean()),
                             first_pay_med=q(np.where(f["first_pay"] >= 0, f["first_pay"] + 1, np.nan), 50),
                             end_profit_med=q(f["prof"], 50), worst_day_p5=q(f["worst_day"], 5),
                             trail_use_p95=q(f["trail_use"], 95), trail_use_p99=q(f["trail_use"], 99))
    return out


def _rules_from_args(a, phase: str) -> Rules:
    r = Rules(phase=phase)
    for k in ("max_loss", "lock_at", "buffer", "dll", "dll_buf", "target", "cons", "day_cap", "base_c", "max_c",
              "down_usd", "sprint_days", "sprint_pct", "sprint_max_c", "sprint_abort", "cush_pct", "fund_min_c",
              "fund_max_c", "gd_arm", "gd_lock", "gd_mult", "streak", "rt_cost", "tick_value"):
        v = getattr(a, k, None)
        if v is not None:
            setattr(r, k, type(getattr(r, k))(v))
    r.dll_hard = a.dll_hard
    r.gd_on = not a.no_guard
    r.pay_on = not a.no_payouts
    return r


def _print_block(title, r, a, rules):
    x = r["as_traded"]
    print(f"  [{title}]")
    print(f"    as traded ({a.horizon} sessions): net median {_usd(x['net_med'])} (P5 {_usd(x['net_p5'])}) | "
          f"PF median {x['pf_med']:.2f} (P5 {x['pf_p5']:.2f}) | expectancy {_usd(x['exp_usd_med'], 1)} = {x['exp_r_med']:+.2f}R "
          f"| Sharpe {x['sharpe_med']:.2f}")
    print(f"      max DD incl. open: median {_usd(x['dd_open_med'])}  P95 {_usd(x['dd_open_p95'])}  P99 {_usd(x['dd_open_p99'])}")
    print(f"      EOD-trailing floor use: median {_usd(x['trail_use_med'])}  P95 {_usd(x['trail_use_p95'])}  "
          f"P99 {_usd(x['trail_use_p99'])}  | floor breached in {x['breach']:.2%} of paths (as-traded size)")
    print(f"      worst day: P95 closed {_usd(x['worst_day_p5'])}, intraday {_usd(x['worst_intraday_p5'])} (P99 "
          f"{_usd(x['worst_intraday_p1'])}) | DLL {_usd(rules.dll)}")
    print(f"      green days median {x['green_med']:.0%} (P5 {x['green_p5']:.0%}) | weeks with 4+ green median "
          f"{x['weeks4_med']:.0%} | red-day run P95 {x['red_run_p95']:.0f} | active sessions {x['active_med']:.0%}")
    if "eval" in r:
        e = r["eval"]
        print(f"    Lucid eval ({a.eval_horizon} sessions): pass <=5 {e['pass5']:.1%} | <=10 {e['pass10']:.1%} | "
              f"<=20 {e['pass20']:.1%} | all {e['pass_all']:.1%} | FAIL {e['fail']:.2%} | unresolved "
              f"{e['unresolved']:.1%} | median pass session {e['median_pass_session']:.0f} | DLL touched {e['dll_touch']:.1%}")
        print(f"      eval sizing: floor use P95 {_usd(e['trail_use_p95'])} (P99 {_usd(e['trail_use_p99'])}) | "
              f"P95 worst day {_usd(e['worst_day_p5'])}")
    if "funded" in r:
        f = r["funded"]
        print(f"    Lucid funded ({a.funded_horizon} sessions): breach {f['breach']:.2%} | any payout {f['pay_any']:.1%} | "
              f"paid median {_usd(f['paid_med'])} (mean {_usd(f['paid_mean'])}) | first payout median session "
              f"{f['first_pay_med']:.0f} | P95 worst day {_usd(f['worst_day_p5'])} | floor use P95 "
              f"{_usd(f['trail_use_p95'])} (P99 {_usd(f['trail_use_p99'])})")


def cmd_mc(a):
    tr = load_trades(a.csv, a.csv_tz, a.roll_hour)
    cal = calendar_of(tr)
    tr_bt = tr
    if a.as_traded_qty:
        # the backtest gates are judged at the size the as-traded Monte Carlo uses
        tr_bt = tr.assign(pnl=tr["pnl_pc"] * a.as_traded_qty, qty=float(a.as_traded_qty))
    bt = summarize(tr_bt, cal)
    print_summary(bt, f"BACKTEST {a.csv}" + (f" (re-sized to {a.as_traded_qty:g} micros per trade)" if a.as_traded_qty else ""))
    tab = DayTable(tr, cal)
    rules_e, rules_f = _rules_from_args(a, "eval"), _rules_from_args(a, "funded")
    print(f"\nMonte Carlo: {a.paths:,} paths, stationary day-block bootstrap (mean block {a.block} sessions) over "
          f"{tab.D} sessions ({bt['traded_days']} traded); horizons: as-traded {a.horizon}, eval {a.eval_horizon}, "
          f"funded {a.funded_horizon} sessions; seed {a.seed}")
    if tab.D < 40:
        print("  WARNING: fewer than 40 sessions: the bootstrap only reshuffles a short history. Treat results as fragile.")
    pool = DayTable.trade_pool(tr, cal, max(20000, 50 * tab.D), np.random.default_rng(a.seed + 999))
    res = {}
    for i, sc in enumerate(scenarios(a.haircut_mode)):
        print(f"\n== MC {sc.name.upper()}: +{sc.extra_ticks:g} tick/side, winners {sc.haircut_mode} haircut "
              f"{sc.haircut:.0%}, {sc.miss:.0%} missed winners ==")
        res[sc.name] = _mc_block(tab, sc, rules_e, rules_f, a, i, a.block)
        res[sc.name]["iid"] = _mc_block(pool, sc, rules_e, rules_f, a, 50 + i, 1.0)
        _print_block("day-block bootstrap (keeps real days and streaks)", res[sc.name], a, rules_e)
        _print_block("trade-level resample (new day combinations)", res[sc.name]["iid"], a, rules_e)
    rows = acceptance(bt, res)
    go = print_acceptance(rows)
    if tr.attrs.get("synthetic"):
        print("\n  (SYNTHETIC input: this verdict only shows that the tool runs.)")
    if a.json:
        json.dump(dict(backtest=bt, mc=res, acceptance=[dict(zip(("gate", "kind", "threshold", "value", "ok"), r)) for r in rows],
                       go=go, args=vars(a)), open(a.json, "w"), indent=2, default=str)
        print(f"wrote {a.json}")
    return 0 if go else 2


def _daily_vector(tr, cal):
    d = daily_frame(tr, cal)
    return d["pnl"].to_numpy(), d["trades"].to_numpy() > 0


def _path_stats(x: np.ndarray, traded: np.ndarray) -> dict:
    eq = np.cumsum(x, axis=1)
    peak = np.maximum.accumulate(np.concatenate([np.zeros((x.shape[0], 1)), eq], axis=1), axis=1)[:, 1:]
    with np.errstate(invalid="ignore", divide="ignore"):
        sd = x.std(axis=1, ddof=1)
        return dict(net=eq[:, -1], maxdd=(peak - eq).max(1), worst=x.min(1),
                    green=np.where(traded.sum(1) > 0, ((x > 0) & traded).sum(1) / traded.sum(1), np.nan),
                    sharpe=np.where(sd > 0, x.mean(1) / sd * math.sqrt(252), np.nan))


def cmd_compare(a):
    ta, tb = load_trades(a.a, a.csv_tz, a.roll_hour), load_trades(a.b, a.csv_tz, a.roll_hour)
    na, nb = a.names
    lo, hi = max(ta["day"].min(), tb["day"].min()), min(ta["day"].max(), tb["day"].max())
    if lo > hi:
        raise SystemExit("the two exports do not overlap in time")
    if ta["day"].min() != tb["day"].min() or ta["day"].max() != tb["day"].max():
        print(f"  note: comparing the overlap only, {lo} to {hi}")
    ta, tb = ta[(ta["day"] >= lo) & (ta["day"] <= hi)], tb[(tb["day"] >= lo) & (tb["day"] <= hi)]
    cal = sorted(set(pd.bdate_range(lo, hi).date) | set(ta["day"]) | set(tb["day"]))
    sa, sb = summarize(ta, cal), summarize(tb, cal)
    keys = [("trades", ""), ("net", "usd"), ("win_rate", "pct"), ("pf", ""), ("exp_R", "r"), ("green_pct", "pct"),
            ("weeks_4green_pct", "pct"), ("max_dd_open", "usd"), ("worst_day_intraday", "usd"), ("sharpe", ""),
            ("traded_days", ""), ("days_100", "")]
    print(f"\n== COMPARE {na} vs {nb} ({lo} to {hi}, {len(cal)} sessions) ==")
    print(f"  {'metric':<24}{na:>16}{nb:>16}")
    for k, kind in keys:
        print(f"  {k:<24}{_fmt(sa[k], kind):>16}{_fmt(sb[k], kind):>16}")
    xa, ga = _daily_vector(ta, cal)
    xb, gb = _daily_vector(tb, cal)
    rng = np.random.default_rng(a.seed)
    idx = stationary_bootstrap(len(cal), len(cal), a.paths, a.block, rng)
    pa, pb = _path_stats(xa[idx], ga[idx]), _path_stats(xb[idx], gb[idx])
    print(f"\n  paired day-block bootstrap ({a.paths:,} paths, same days for both): {nb} minus {na}")
    print(f"  {'metric':<16}{'mean diff':>12}{'5%':>12}{'95%':>12}{'P(' + nb + ' better)':>22}")
    verdict = {}
    for k, better_high, kind in (("net", True, "usd"), ("green", True, "pct"), ("maxdd", False, "usd"),
                                 ("worst", True, "usd"), ("sharpe", True, "")):
        dlt = pb[k] - pa[k]
        dlt = dlt[~np.isnan(dlt)]
        pbet = float((dlt > 0).mean() if better_high else (dlt < 0).mean())
        verdict[k] = pbet
        f = (lambda v: f"{v:+.1%}") if kind == "pct" else (lambda v: f"{v:+,.0f}") if kind == "usd" else (lambda v: f"{v:+.2f}")
        print(f"  {k:<16}{f(dlt.mean()):>12}{f(np.percentile(dlt, 5)):>12}{f(np.percentile(dlt, 95)):>12}{pbet:>22.1%}")
    if a.rule == "profit":
        keep = verdict["net"] >= 0.80 and verdict["maxdd"] >= 0.40
        rule = f"profit rule: keep {nb} if P(better net) >= 80% and P(lower max DD) >= 40%"
    else:
        keep = (verdict["green"] >= 0.70 or verdict["maxdd"] >= 0.70) and verdict["net"] >= 0.30
        rule = (f"protective rule: keep {nb} if (P(more green days) >= 70% or P(lower max DD) >= 70%) "
                f"and P(better net) >= 30%")
    print(f"\n  {rule}\n  -> {'KEEP ' + nb if keep else 'KEEP ' + na + ' (not enough evidence for ' + nb + ')'}")
    if len(cal) < 40:
        print("  WARNING: under 40 sessions: low power; do not decide on this alone.")
    if a.json:
        json.dump(dict(a=sa, b=sb, names=[na, nb], p_better=verdict, keep_b=keep), open(a.json, "w"), indent=2, default=str)
        print(f"wrote {a.json}")


def cmd_wfo(a):
    names = a.names or [f"cfg{i + 1}" for i in range(len(a.csvs))]
    if len(names) != len(a.csvs):
        raise SystemExit("--names must match the number of exports")
    trs = [load_trades(p, a.csv_tz, a.roll_hour, verbose=True) for p in a.csvs]
    lo, hi = max(t["day"].min() for t in trs), min(t["day"].max() for t in trs)
    cal = sorted(set(pd.bdate_range(lo, hi).date) | {d for t in trs for d in t["day"] if lo <= d <= hi})
    X = np.stack([_daily_vector(t[(t["day"] >= lo) & (t["day"] <= hi)], cal)[0] for t in trs], axis=1)  # (T, C)
    T, C = X.shape

    def score(x):
        if a.objective == "net":
            return x.sum()
        if a.objective == "green":
            tr_ = x != 0
            return (x[tr_] > 0).mean() if tr_.any() else -1
        eq = np.cumsum(x)
        dd = np.max(np.maximum.accumulate(np.concatenate([[0], eq]))[1:] - eq, initial=0)
        if a.objective == "calmar":
            return x.mean() / dd if dd > 0 else x.mean() * 1e3
        sd = x.std(ddof=1)
        return x.mean() / sd if sd > 0 else -1e9

    folds = np.array_split(np.arange(T), a.folds)
    print(f"\n== WALK-FORWARD ({a.mode}, {a.folds} folds, objective {a.objective}) over {T} sessions, {C} configs ==")
    oos_all, eff, fold_log, pbo, e = [], [], [], float("nan"), float("nan")
    for k in range(1, a.folds):
        is_idx = np.concatenate(folds[:k]) if a.mode == "anchored" else folds[k - 1]
        oos_idx = folds[k]
        sc_is = [score(X[is_idx, c]) for c in range(C)]
        best = int(np.argmax(sc_is))
        is_m, oos_m = X[is_idx, best].mean(), X[oos_idx, best].mean()
        oos_all.append(X[oos_idx, best])
        if is_m > 0:
            eff.append(oos_m / is_m)
        fold_log.append(dict(fold=k, pick=names[best], is_per_day=float(is_m), oos_per_day=float(oos_m)))
        print(f"  fold {k}: IS {cal[is_idx[0]]}..{cal[is_idx[-1]]} picks {names[best]:<14} IS {_usd(is_m, 1)}/day -> "
              f"OOS {cal[oos_idx[0]]}..{cal[oos_idx[-1]]} {_usd(oos_m, 1)}/day "
              f"(OOS best was {names[int(np.argmax([score(X[oos_idx, c]) for c in range(C)]))]})")
    oos = np.concatenate(oos_all) if oos_all else np.array([])
    if len(oos):
        e = float(np.mean(eff)) if eff else float("nan")
        print(f"  stitched OOS: {_usd(oos.sum())} over {len(oos)} sessions, green {(oos[oos != 0] > 0).mean():.0%} of "
              f"traded days | WFO efficiency (OOS/IS per day) {e:.2f} -> {'PASS' if e >= 0.5 else 'FAIL'} (>= 0.5)")
    # PBO by combinatorially symmetric cross-validation (Bailey, Borwein, Lopez de Prado, Zhu)
    if C >= 2:
        S = a.cscv_blocks - (a.cscv_blocks % 2)
        blocks = np.array_split(np.arange(T), S)
        lam = []
        for comb in itertools.combinations(range(S), S // 2):
            is_i = np.concatenate([blocks[j] for j in comb])
            oos_i = np.concatenate([blocks[j] for j in range(S) if j not in comb])
            best = int(np.argmax([score(X[is_i, c]) for c in range(C)]))
            oos_sc = np.array([score(X[oos_i, c]) for c in range(C)])
            w = (np.sum(oos_sc < oos_sc[best]) + 0.5 * (np.sum(oos_sc == oos_sc[best]) - 1) + 1) / (C + 1)
            lam.append(math.log(w / (1 - w)))
        pbo = float(np.mean(np.array(lam) <= 0))
        print(f"  PBO (CSCV, {S} blocks, {len(lam)} splits): {pbo:.0%} -> {'PASS' if pbo < 0.30 else 'FAIL'} (< 30%). "
              f"High PBO = the in-sample winner is often below median out of sample.")
    if a.json:
        json.dump(dict(folds=fold_log, wfo_efficiency=e, pbo=pbo, names=names), open(a.json, "w"), indent=2, default=str)
        print(f"  wrote {a.json}")
    print("\n  full-period per config:")
    for c in range(C):
        x = X[:, c]
        tr_ = x != 0
        print(f"    {names[c]:<16} net {_usd(x.sum()):>9} | green {(x[tr_] > 0).mean() if tr_.any() else float('nan'):.0%} | "
              f"score {score(x):.3f}")


def cmd_synth(a):
    """SYNTHETIC TradingView-format export (new column names), for testing this tool only."""
    rng = np.random.default_rng(a.seed)
    rows, n = [], 0
    days = pd.bdate_range("2026-10-19", periods=a.weeks * 5)
    mods = [("Pullback", 0.30), ("VWAP", 0.20), ("Zone", 0.15), ("Sweep Asia High > 1m CHoCH", 0.15),
            ("Bounce", 0.08), ("London BO", 0.07), ("Pullback + VWAP", 0.05)]
    labels, probs = zip(*mods)
    for d in days:
        k = rng.choice([0, 1, 2, 3], p=[0.15, 0.45, 0.30, 0.10])
        t = pd.Timestamp(d) + pd.Timedelta(hours=float(rng.uniform(3, 6)))
        for _ in range(k):
            n += 1
            lab = labels[rng.choice(len(labels), p=np.array(probs) / sum(probs))]
            side = "long" if rng.random() < 0.55 else "short"
            qty = int(rng.choice([1, 2], p=[0.4, 0.6]))
            stop = float(rng.uniform(4, 12))                         # points
            risk = stop * 10 * qty
            reg = rng.choice(["T", "B", "C"], p=[0.4, 0.45, 0.15])
            u = rng.random()
            if u < 0.48:
                r_mult, mfe_r = 2.0, 2.0 + rng.uniform(0, 0.5)         # target
                reason = "Long Take Profit" if side == "long" else "Short Take Profit"
            elif u < 0.62:
                r_mult, mfe_r = float(rng.choice([0.2, 0.8])), rng.uniform(1.3, 1.9)   # ladder lock
                reason = "Long Stop Loss" if side == "long" else "Short Stop Loss"
            else:
                r_mult, mfe_r = -1.0, rng.uniform(0, 1.2)
                reason = "Long Stop Loss" if side == "long" else "Short Stop Loss"
            pnl = r_mult * risk - 6 * qty
            mae = risk * (1.0 if r_mult < 0 else rng.uniform(0.1, 0.8))
            hold = pd.Timedelta(minutes=float(rng.uniform(10, 150)))
            px = 2650 + rng.normal(0, 20)
            ex_px = px + (1 if side == "long" else -1) * r_mult * stop
            sig = f"{lab} |R{risk:.0f} {reg}"
            base = {"Trade #": n, "Position size (qty)": qty, "Net P&L USD": f"{pnl:.2f}",
                    "Favorable excursion USD": f"{mfe_r * risk:.2f}", "Adverse excursion USD": f"{-mae:.2f}".replace("-", MINUS),
                    "Note": "SYNTHETIC TEST DATA - NOT A BACKTEST"}
            rows.append({**base, "Type": f"Exit {side}", "Date/Time": (t + hold).strftime("%Y-%m-%d %H:%M"),
                         "Signal": reason, "Price USD": f"{ex_px:.1f}"})
            rows.append({**base, "Type": f"Entry {side}", "Date/Time": t.strftime("%Y-%m-%d %H:%M"), "Signal": sig,
                         "Price USD": f"{px:.1f}"})
            t = t + hold + pd.Timedelta(minutes=float(rng.uniform(20, 240)))
    out = pd.DataFrame(rows)[["Trade #", "Type", "Date/Time", "Signal", "Price USD", "Position size (qty)", "Net P&L USD",
                              "Favorable excursion USD", "Adverse excursion USD", "Note"]]
    out = out.iloc[::-1]   # TradingView lists the newest trade first
    out.to_csv(a.out, index=False)
    print(f"wrote {len(out) // 2} SYNTHETIC trades to {a.out} (test data only, not market data)")


def build_parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--csv-tz", default=NY, help="time zone of the export's Date/Time column (default New York: "
                                                      "set the chart's time zone to New York before exporting)")
        sp.add_argument("--roll-hour", type=int, default=18, help="trading-day roll hour, New York (default 18)")
        sp.add_argument("--json", help="also write the results to this JSON file")
        sp.add_argument("--seed", type=int, default=7)

    r = sub.add_parser("report", help="statistics of one export")
    r.add_argument("csv")
    common(r)
    r.set_defaults(fn=cmd_report)

    m = sub.add_parser("mc", help="Monte Carlo + Lucid simulation + acceptance table")
    m.add_argument("csv")
    common(m)
    m.add_argument("--paths", type=int, default=30000)
    m.add_argument("--horizon", type=int, default=60, help="as-traded horizon in sessions (default 60 = ~3 months)")
    m.add_argument("--eval-horizon", type=int, default=40)
    m.add_argument("--funded-horizon", type=int, default=60)
    m.add_argument("--block", type=float, default=5.0, help="mean block length in sessions (default 5)")
    m.add_argument("--phase", choices=["eval", "funded", "both"], default="both")
    m.add_argument("--haircut-mode", choices=["size", "rate"], default="size",
                   help="size: winners lose 20%%/30%% of their P&L; rate: that share of winners become -1R losers")
    for k, v in asdict(Rules()).items():
        if k in ("phase", "dll_hard", "gd_on", "pay_on", "cush_on", "goal_cap", "comm_rt", "step_up"):
            continue
        m.add_argument("--" + k.replace("_", "-"), dest=k, type=type(v), default=None, help=f"default {v}")
    m.add_argument("--as-traded-qty", type=float, default=None,
                   help="as-traded MC: trade this many micros on every trade instead of the export's own size")
    m.add_argument("--dll-hard", action="store_true", help="touching the DLL fails the account (default: day over)")
    m.add_argument("--no-guard", action="store_true", help="simulate without the V12 green-day guard")
    m.add_argument("--no-payouts", action="store_true")
    m.set_defaults(fn=cmd_mc)

    c = sub.add_parser("compare", help="paired A/B test of two exports")
    c.add_argument("a")
    c.add_argument("b")
    c.add_argument("--names", nargs=2, default=["A", "B"])
    c.add_argument("--rule", choices=["profit", "protective"], default="profit",
                   help="profit: new engines, Allow/Boost, Kelly. protective: ladder, guard, red-day, time decay")
    c.add_argument("--paths", type=int, default=20000)
    c.add_argument("--block", type=float, default=5.0)
    common(c)
    c.set_defaults(fn=cmd_compare)

    w = sub.add_parser("wfo", help="walk-forward selection across config exports + PBO")
    w.add_argument("csvs", nargs="+")
    w.add_argument("--names", nargs="+")
    w.add_argument("--folds", type=int, default=4)
    w.add_argument("--mode", choices=["anchored", "rolling"], default="anchored")
    w.add_argument("--objective", choices=["sharpe", "net", "green", "calmar"], default="sharpe")
    w.add_argument("--cscv-blocks", type=int, default=8)
    common(w)
    w.set_defaults(fn=cmd_wfo)

    s = sub.add_parser("synth", help="write a SYNTHETIC export to test the tool")
    s.add_argument("out")
    s.add_argument("--weeks", type=int, default=12)
    s.add_argument("--seed", type=int, default=1)
    s.set_defaults(fn=cmd_synth)
    return p


def main(argv=None):
    a = build_parser().parse_args(argv)
    rc = a.fn(a)
    return rc or 0


if __name__ == "__main__":
    sys.exit(main())
