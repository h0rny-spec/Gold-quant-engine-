#!/usr/bin/env python3
"""
Gold Quant Engine - TradingView "List of Trades" CSV auditor.

Usage:
    python3 scripts/audit_trades.py backtest_exports/my_strategy.csv
    python3 scripts/audit_trades.py trades.csv --tz-offset -5 --mc-runs 1000 --seed 42

Reads a TradingView Strategy Tester "List of Trades" export, pairs entry/exit
rows, and prints a terminal report: net profit, win rate, profit factor,
expectancy, max drawdown, Sharpe/Sortino, consecutive losses, hourly (UTC) and
duration P&L breakdowns, and Monte Carlo reshuffled drawdown percentiles.
"""

from __future__ import annotations

import argparse
import re
import sys

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------- #
# Column detection
# --------------------------------------------------------------------------- #
COLUMN_CANDIDATES = {
    "trade": ["Trade #", "Trade number", "Trade No", "Trade"],
    "type": ["Type"],
    "datetime": ["Date/Time", "Date and time", "Date Time", "Time"],
    "price": ["Price USD", "Price"],
    "contracts": ["Contracts", "Quantity", "Position size (qty)", "Size (qty)", "Qty"],
    "profit": ["Net P&L USD", "Net PnL USD", "Profit USD", "Net P&L", "Net PnL", "Profit"],
    "profit_pct": ["Net P&L %", "Net PnL %", "Profit %", "Return %"],
    "signal": ["Signal"],
    "runup": ["Run-up USD", "Favorable excursion USD", "Run-up", "Run-up %"],
    "drawdown": ["Drawdown USD", "Adverse excursion USD", "Drawdown", "Drawdown %"],
}


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9%#&]", "", str(s).lower())


def detect_columns(df: pd.DataFrame) -> dict[str, str | None]:
    normalized = {_norm(c): c for c in df.columns}
    found: dict[str, str | None] = {}
    for key, candidates in COLUMN_CANDIDATES.items():
        found[key] = None
        for cand in candidates:
            if _norm(cand) in normalized:
                found[key] = normalized[_norm(cand)]
                break
        if found[key] is None:  # loose prefix match as fallback
            for nc, orig in normalized.items():
                if any(nc.startswith(_norm(c)) for c in candidates):
                    found[key] = orig
                    break
    return found


def to_number(series: pd.Series) -> pd.Series:
    """Convert TradingView-formatted numbers ('1,234.50', '−12.3', '(5.00)') to float."""
    s = (
        series.astype(str)
        .str.replace("−", "-", regex=False)  # unicode minus
        .str.replace(",", "", regex=False)
        .str.replace("$", "", regex=False)
        .str.replace("USD", "", regex=False)
        .str.replace("%", "", regex=False)
        .str.strip()
    )
    s = s.str.replace(r"^\((.*)\)$", r"-\1", regex=True)
    return pd.to_numeric(s, errors="coerce")


# --------------------------------------------------------------------------- #
# Loading
# --------------------------------------------------------------------------- #
def load_trades(path: str, tz_offset: float, source_tz: str, report_tz: str) -> pd.DataFrame:
    try:
        raw = pd.read_csv(path, sep=None, engine="python", encoding="utf-8-sig")
    except Exception as exc:  # noqa: BLE001
        sys.exit(f"ERROR: could not read CSV '{path}': {exc}")

    cols = detect_columns(raw)
    missing = [k for k in ("type", "datetime", "profit") if cols[k] is None]
    if missing:
        sys.exit(
            f"ERROR: required columns not found: {missing}\n"
            f"Columns present: {list(raw.columns)}"
        )

    df = raw.copy()
    df["_type"] = df[cols["type"]].astype(str).str.strip().str.lower()
    df["_dt"] = pd.to_datetime(df[cols["datetime"]], errors="coerce")
    if tz_offset:
        df["_dt"] = df["_dt"] - pd.Timedelta(hours=tz_offset)
    if source_tz != report_tz:
        df["_dt"] = (df["_dt"].dt.tz_localize(source_tz, ambiguous="NaT", nonexistent="NaT")
                     .dt.tz_convert(report_tz).dt.tz_localize(None))

    is_exit = df["_type"].str.startswith("exit")
    is_entry = df["_type"].str.startswith("entry")

    exits = df[is_exit].copy()
    if exits.empty:
        sys.exit("ERROR: no closed exit rows found (Type starting with 'Exit').")

    out = pd.DataFrame(index=exits.index)
    out["exit_time"] = exits["_dt"]
    out["pnl"] = to_number(exits[cols["profit"]])
    out["side"] = np.where(exits["_type"].str.contains("short"), "short", "long")
    out["runup"] = to_number(exits[cols["runup"]]) if cols["runup"] else np.nan
    out["mae"] = to_number(exits[cols["drawdown"]]).abs() if cols["drawdown"] else np.nan
    out["contracts"] = to_number(exits[cols["contracts"]]) if cols["contracts"] else np.nan

    # Pair entry times by Trade #
    out["entry_time"] = pd.NaT
    out["exit_signal"] = exits[cols["signal"]].astype(str).values if cols["signal"] else ""
    out["entry_signal"] = ""
    if cols["trade"] is not None:
        out["trade_id"] = exits[cols["trade"]].values
        entries = df[is_entry].drop_duplicates(subset=cols["trade"], keep="first")
        entry_map = dict(zip(entries[cols["trade"]], entries["_dt"]))
        out["entry_time"] = out["trade_id"].map(entry_map)
        if cols["signal"]:
            out["entry_signal"] = out["trade_id"].map(dict(zip(entries[cols["trade"]], entries[cols["signal"]].astype(str))))
        # Open trades appear with Type "Exit" + Signal "Open" in some exports; drop them
        if cols["signal"]:
            open_mask = exits[cols["signal"]].astype(str).str.strip().str.lower().eq("open")
            out = out[~open_mask.values]
    else:
        out["trade_id"] = np.arange(1, len(out) + 1)

    out = out.dropna(subset=["pnl"])
    sort_col = "entry_time" if out["entry_time"].notna().all() else "exit_time"
    out = out.sort_values([sort_col, "trade_id"]).reset_index(drop=True)
    out["duration_min"] = (out["exit_time"] - out["entry_time"]).dt.total_seconds() / 60.0
    return out


# --------------------------------------------------------------------------- #
# Metrics
# --------------------------------------------------------------------------- #
def max_drawdown(pnl: np.ndarray) -> float:
    """Max peak-to-trough drop of cumulative P&L (starting from 0), as positive USD."""
    equity = np.concatenate(([0.0], np.cumsum(pnl)))
    peak = np.maximum.accumulate(equity)
    return float((peak - equity).max())


def max_consecutive(mask: np.ndarray) -> int:
    best = cur = 0
    for m in mask:
        cur = cur + 1 if m else 0
        best = max(best, cur)
    return best


def monte_carlo_dd(pnl: np.ndarray, runs: int, seed: int | None) -> np.ndarray:
    rng = np.random.default_rng(seed)
    dds = np.empty(runs)
    for i in range(runs):
        dds[i] = max_drawdown(rng.permutation(pnl))
    return dds


def bucket_table(df: pd.DataFrame, key: pd.Series, label: str) -> pd.DataFrame:
    g = df.groupby(key, observed=True)["pnl"]
    tbl = pd.DataFrame(
        {
            "trades": g.size(),
            "net_pnl": g.sum(),
            "win_rate%": g.apply(lambda x: (x > 0).mean() * 100),
            "avg_pnl": g.mean(),
        }
    )
    tbl.index.name = label
    return tbl


# --------------------------------------------------------------------------- #
# Report
# --------------------------------------------------------------------------- #
def fmt_money(x: float) -> str:
    return f"${x:,.2f}" if np.isfinite(x) else "n/a"


def line(char: str = "=") -> str:
    return char * 64


def report(df: pd.DataFrame, path: str, mc_runs: int, seed: int | None, report_tz: str, day_roll: int) -> None:
    pnl = df["pnl"].to_numpy(dtype=float)
    n = len(pnl)
    wins, losses = pnl[pnl > 0], pnl[pnl < 0]

    net = pnl.sum()
    gross_win, gross_loss = wins.sum(), -losses.sum()
    win_rate = len(wins) / n if n else 0.0
    pf = gross_win / gross_loss if gross_loss > 0 else np.inf
    expectancy = pnl.mean()
    avg_win = wins.mean() if len(wins) else 0.0
    avg_loss = -losses.mean() if len(losses) else 0.0
    rr = avg_win / avg_loss if avg_loss > 0 else np.inf
    breakeven_wr = 1.0 / (1.0 + rr) if np.isfinite(rr) else 0.0
    mdd = max_drawdown(pnl)
    std = pnl.std(ddof=1) if n > 1 else np.nan
    sharpe = expectancy / std if std and std > 0 else np.nan
    downside = np.sqrt(np.mean(np.minimum(pnl, 0.0) ** 2))
    sortino = expectancy / downside if downside > 0 else np.nan
    max_cl = max_consecutive(pnl < 0)
    max_cw = max_consecutive(pnl > 0)

    print(line())
    print(" GOLD QUANT ENGINE - TRADE LOG AUDIT")
    print(line())
    print(f" File            : {path}")
    print(f" Closed trades   : {n}  (long {int((df.side == 'long').sum())} / short {int((df.side == 'short').sum())})")
    if df["exit_time"].notna().any():
        print(f" Period          : {df['exit_time'].min()}  ->  {df['exit_time'].max()}")
    if n < 100:
        print(" WARNING         : < 100 trades - statistically weak sample")

    print(line("-"))
    print(" CORE PERFORMANCE")
    print(line("-"))
    print(f" Net Profit      : {fmt_money(net)}")
    print(f" Gross Win/Loss  : {fmt_money(gross_win)} / {fmt_money(-gross_loss)}")
    print(f" Win Rate        : {win_rate * 100:.2f}%")
    print(f" Profit Factor   : {pf:.3f}" if np.isfinite(pf) else " Profit Factor   : inf (no losses)")
    print(f" Expectancy      : {fmt_money(expectancy)} / trade")
    print(f" Avg Win / Loss  : {fmt_money(avg_win)} / {fmt_money(-avg_loss)}")
    print(f" Reward:Risk     : {rr:.2f}" if np.isfinite(rr) else " Reward:Risk     : inf")
    print(f" Breakeven WR    : {breakeven_wr * 100:.2f}%  (edge: {(win_rate - breakeven_wr) * 100:+.2f} pts)")
    print(f" Max Drawdown    : {fmt_money(mdd)}  (closed-trade equity)")
    print(f" Sharpe (trade)  : {sharpe:.3f}" if np.isfinite(sharpe) else " Sharpe (trade)  : n/a")
    print(f" Sortino (trade) : {sortino:.3f}" if np.isfinite(sortino) else " Sortino (trade) : n/a")
    print(f" Max Consec L/W  : {max_cl} / {max_cw}")
    if df["contracts"].notna().all() and (df["contracts"] > 0).all():
        per_c = df["pnl"] / df["contracts"]
        print(f" Expectancy/ctr  : {fmt_money(per_c.mean())} per contract  (sizes used: "
              f"{', '.join(str(int(c)) for c in sorted(df['contracts'].unique()))})")
    if df["mae"].notna().any():
        print(f" Avg Adverse Exc : {fmt_money(df['mae'].mean())}   Avg Run-up: {fmt_money(df['runup'].mean())}")

    print(line("-"))
    print(f" MONTE CARLO ({mc_runs:,} reshuffles of trade order)")
    print(line("-"))
    if n >= 2:
        dds = monte_carlo_dd(pnl, mc_runs, seed)
        print(f" Median Max DD   : {fmt_money(np.percentile(dds, 50))}")
        print(f" 95th pct Max DD : {fmt_money(np.percentile(dds, 95))}")
        print(f" 99th pct Max DD : {fmt_money(np.percentile(dds, 99))}")
        print(f" Worst Max DD    : {fmt_money(dds.max())}")
        print(f" Historical DD vs MC95 ratio: {mdd / np.percentile(dds, 95):.2f}" if np.percentile(dds, 95) > 0 else "")
    else:
        print(" Not enough trades for Monte Carlo.")

    pd.set_option("display.width", 120)
    pd.set_option("display.float_format", lambda v: f"{v:,.2f}")

    time_col = "entry_time" if df["entry_time"].notna().any() else "exit_time"
    if df[time_col].notna().any():
        print(line("-"))
        print(f" P&L BY HOUR OF DAY ({report_tz}, by {time_col.replace('_', ' ')})")
        print(line("-"))
        hourly = bucket_table(df, df[time_col].dt.hour, "hour")
        print(hourly.to_string())
        leaks = hourly[(hourly["net_pnl"] < -leak_threshold(df)) & (hourly["trades"] >= 5)].sort_values("net_pnl")
        if not leaks.empty:
            print(f"\n Leaking hours (net loss > 1 avg loser, >= 5 trades): {', '.join(f'{h:02d}:00' for h in leaks.index)}")

    if df["duration_min"].notna().any():
        print(line("-"))
        print(" P&L BY TRADE DURATION")
        print(line("-"))
        bins = [-np.inf, 5, 15, 30, 60, 240, np.inf]
        labels = ["<=5m", "5-15m", "15-30m", "30-60m", "1-4h", ">4h"]
        dur = pd.cut(df["duration_min"], bins=bins, labels=labels)
        print(bucket_table(df, dur, "duration").to_string())

    if (df["entry_signal"] != "").any():
        print(line("-"))
        print(" P&L BY ENTRY SIGNAL")
        print(line("-"))
        fam = df["entry_signal"].str.split(" ").str[0]
        print(bucket_table(df, fam, "signal").sort_values("net_pnl").to_string())

    print(line("-"))
    print(" P&L BY SIDE")
    print(line("-"))
    print(bucket_table(df, df["side"], "side").to_string())

    if df["exit_time"].notna().any():
        print(line("-"))
        roll_txt = f", day starts {day_roll:02d}:00" if day_roll else ""
        print(f" DAILY P&L (by exit, {report_tz}{roll_txt})")
        print(line("-"))
        day = (df["exit_time"] + pd.Timedelta(hours=24 - day_roll if day_roll else 0)).dt.date
        daily = df.groupby(day)["pnl"].sum()
        green, red = int((daily > 0).sum()), int((daily < 0).sum())
        print(f" Days traded     : {len(daily)}  (green {green} / red {red} / flat {len(daily) - green - red})")
        print(f" Avg / median day: {fmt_money(daily.mean())} / {fmt_money(daily.median())}")
        print(f" Best / worst day: {fmt_money(daily.max())} ({daily.idxmax()}) / {fmt_money(daily.min())} ({daily.idxmin()})")
        if net > 0:
            print(f" Best day share  : {daily.max() / net * 100:.1f}% of net profit")
        print(f" Trades per day  : {n / len(daily):.2f}")

    print(line("-"))
    print(" ONE-AT-A-TIME RECOMMENDATION")
    print(line("-"))
    print(" " + recommend(df, time_col, report_tz))
    print(line())


def leak_threshold(df: pd.DataFrame) -> float:
    """A bucket only counts as a leak if it lost more than one average losing trade."""
    losses = df.loc[df["pnl"] < 0, "pnl"]
    return float(-losses.mean()) if len(losses) else 0.0


def recommend(df: pd.DataFrame, time_col: str, report_tz: str) -> str:
    """Pick the single largest, statistically non-trivial leak to address next."""
    thr = leak_threshold(df)
    candidates: list[tuple[float, str]] = []
    if df[time_col].notna().any():
        h = bucket_table(df, df[time_col].dt.hour, "h")
        h = h[(h["trades"] >= 5) & (h["net_pnl"] < -thr)]
        if not h.empty:
            worst = h["net_pnl"].idxmin()
            candidates.append(
                (h.loc[worst, "net_pnl"],
                 f"Block entries during {worst:02d}:00-{(worst + 1) % 24:02d}:00 {report_tz} "
                 f"({int(h.loc[worst, 'trades'])} trades, net {fmt_money(h.loc[worst, 'net_pnl'])}).")
            )
    for side in ("long", "short"):
        s = df[df.side == side]["pnl"]
        if len(s) >= 10 and s.sum() < -thr:
            candidates.append((s.sum(), f"Disable or add an HTF trend filter for {side}s "
                                         f"({len(s)} trades, net {fmt_money(s.sum())})."))
    if not candidates:
        return "No dominant leak detected. Validate out-of-sample / walk-forward before changing filters."
    candidates.sort(key=lambda c: c[0])
    return candidates[0][1] + " Re-export and re-audit before making any further change."


# --------------------------------------------------------------------------- #
def main() -> None:
    ap = argparse.ArgumentParser(description="Audit a TradingView 'List of Trades' CSV export.")
    ap.add_argument("csv", help="Path to TradingView List of Trades CSV")
    ap.add_argument("--tz-offset", type=float, default=0.0,
                    help="Chart timezone offset from UTC in hours (e.g. -5 for New York EST). Default 0 (UTC).")
    ap.add_argument("--source-tz", default="UTC",
                    help="IANA timezone the CSV times are in (the chart's timezone). Default UTC.")
    ap.add_argument("--report-tz", default="UTC",
                    help="IANA timezone for hour/day breakdowns, e.g. America/New_York. Default UTC.")
    ap.add_argument("--day-roll", type=int, default=0,
                    help="Hour (report tz) the trading day starts, e.g. 18 for CME futures. Default 0.")
    ap.add_argument("--mc-runs", type=int, default=1000, help="Monte Carlo iterations (default 1000)")
    ap.add_argument("--seed", type=int, default=None, help="Random seed for reproducible Monte Carlo")
    args = ap.parse_args()

    trades = load_trades(args.csv, args.tz_offset, args.source_tz, args.report_tz)
    report(trades, args.csv, args.mc_runs, args.seed, args.report_tz, args.day_roll)


if __name__ == "__main__":
    main()
