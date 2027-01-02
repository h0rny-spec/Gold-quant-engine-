"""
Tests for lucid_mc.py. Run:  python -m pytest validation -q   (or: python validation/test_lucid_mc.py)

The Lucid rule tests use hand-built days whose results are worked out in the comments, so a change in the
simulation that breaks the account arithmetic fails here before it can mislead a go-live decision.
"""
import math
import os
import subprocess
import sys
import tempfile

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lucid_mc as L  # noqa: E402

NEW_FMT = """Trade #,Type,Date/Time,Signal,Price USD,Position size (qty),Net P&L USD,Net P&L %,Favorable excursion USD,Adverse excursion USD,Cumulative P&L USD
3,Exit short,2026-12-08 10:40,Open,2650.0,2,0,0,0,0,0
3,Entry short,2026-12-08 10:05,VWAP |R180 B,2655.0,2,0,0,0,0,0
2,Exit long,2026-12-07 18:40,Long Stop Loss,2641.0,1,−106.00,−0.4,12.00,−104.00,−6.00
2,Entry long,2026-12-07 18:05,Sweep Asia Low > 1m CHoCH |R100 C,2651.0,1,−106.00,−0.4,12.00,−104.00,−6.00
1,Exit long,2026-12-04 16:10,Long Take Profit,2672.0,2,"1,000.00",4.0,"1,050.00",−60.00,"1,000.00"
1,Entry long,2026-12-04 09:50,Pullback + VWAP |R494 T,2647.0,2,"1,000.00",4.0,"1,050.00",−60.00,"1,000.00"
"""

OLD_FMT = """Trade #,Type,Signal,Date/Time,Price USD,Contracts,Profit USD,Profit %,Cum. Profit USD,Cum. Profit %,Run-up USD,Run-up %,Drawdown USD,Drawdown %
1,Entry Long,London BO |R85 -,2026-12-01 02:00,2640.0,1,79.0,0.3,79.0,0.3,90.0,0.3,-20.0,-0.1
1,Exit Long,LB Take Profit,2026-12-01 03:15,2648.0,1,79.0,0.3,79.0,0.3,90.0,0.3,-20.0,-0.1
2,Entry Short,Zone,2026-12-01 10:00,2650.0,1,-55.0,-0.2,24.0,0.1,5.0,0.0,-55.0,-0.2
2,Exit Short,Short Stop Loss,2026-12-01 10:30,2655.0,1,-55.0,-0.2,24.0,0.1,5.0,0.0,-55.0,-0.2
"""


def _write(txt, name):
    d = tempfile.mkdtemp()
    p = os.path.join(d, name)
    with open(p, "w", encoding="utf-8") as f:
        f.write(txt)
    return p


def test_loader_new_format():
    tr = L.load_trades(_write(NEW_FMT, "new.csv"), verbose=False)
    assert len(tr) == 2 and tr.attrs["n_open"] == 1            # trade 3 is still open
    t1, t2 = tr.iloc[0], tr.iloc[1]
    assert t1["pnl"] == 1000.0 and t1["qty"] == 2 and t1["risk_usd"] == 494 and t1["regime"] == "Trend"
    assert t1["module"] == "Mixed" and t1["exit_reason"] == "target"
    assert t2["pnl"] == -106.0 and t2["adverse"] == 104.0 and t2["module"] == "Sweep" and t2["regime"] == "Chop"
    assert abs(t1["R"] - 1000 / 494) < 1e-9
    # Friday 16:10 belongs to Friday; Monday 18:40 rolls to Tuesday
    assert str(t1["day"]) == "2026-12-04" and str(t2["day"]) == "2026-12-08"
    assert t2["session"] == "Asia" and t1["session"] == "NY"


def test_loader_old_format():
    tr = L.load_trades(_write(OLD_FMT, "old.csv"), verbose=False)
    assert list(tr["pnl"]) == [79.0, -55.0]
    assert tr.iloc[0]["module"] == "C London BO" and tr.iloc[0]["regime"] == "untagged"
    assert math.isnan(tr.iloc[1]["risk_usd"])                 # no tag: R estimated from the losing trade
    assert abs(tr.iloc[1]["R"] - (-1.0)) < 1e-9
    assert tr.iloc[0]["session"] == "London"


NEWEST_FMT = """Trade number,Type,Date and time,Signal,Price USD,Size (qty),Size (value),Net PnL USD,Return %,Commission USD,Favorable excursion USD,Favorable excursion %,Adverse excursion USD,Adverse excursion %,Cumulative PnL USD,Cumulative PnL %,Duration (bars)
1,Exit short,2026-10-19 18:05,Short Stop Loss,4168,2,83230,-134,-0.16,4,116,0.14,-132,-0.16,-134,-0.54,21
1,Entry short,2026-10-19 16:20,Pullback |R125 B,4161.5,2,83230,-134,-0.16,4,116,0.14,-132,-0.16,-134,-0.54,21
2,Exit short,2026-10-20 20:15,EOD Flat,4141.6,1,41416,-2,0.00,2,42,0.10,-42,-0.10,-136,-0.36,29
2,Entry short,2026-10-20 17:50,Zone |R62 B,4141.6,1,41416,-2,0.00,2,42,0.10,-42,-0.10,-136,-0.36,29
"""


def test_loader_newest_format_and_utc():
    p = _write(NEWEST_FMT, "newest.csv")
    tr = L.load_trades(p, verbose=False)
    assert list(tr["pnl"]) == [-134.0, -2.0] and "tz_warning" in tr.attrs   # read as New York: flatten at 20:15
    tr = L.load_trades(p, csv_tz="UTC", verbose=False)
    assert "tz_warning" not in tr.attrs and tr.iloc[1]["exit_time"].strftime("%H:%M") == "16:15"
    assert str(tr.iloc[0]["day"]) == "2026-10-19" and tr.iloc[0]["session"] == "NY"   # 16:20 UTC = 12:20 NY


def test_trading_day_roll():
    ts = pd.Series(pd.to_datetime(["2026-12-06 18:05", "2026-12-04 16:10", "2026-12-07 23:30", "2026-12-08 17:59"])
                   ).dt.tz_localize(L.NY)
    assert [str(x) for x in L.trading_day(ts)] == ["2026-12-07", "2026-12-04", "2026-12-08", "2026-12-08"]


def test_drawdowns_and_floor():
    tr = pd.DataFrame(dict(pnl=[300.0, -200.0, -400.0, 500.0], qty=[1.0] * 4, mae_pc=[50.0, 200.0, 450.0, 10.0],
                           day=pd.bdate_range("2026-12-01", periods=4).date))
    cal = list(tr["day"])
    d = L.daily_frame(tr, cal)
    dd = L.drawdowns(tr, d)
    assert dd["max_dd_closed"] == 600.0                        # peak 300 -> -300
    assert dd["max_dd_open"] == 650.0                          # 300 peak, then -100 before the 450 adverse move
    assert dd["max_eod_trail_use"] == 650.0


def _sim(days, rules=None, phase="eval"):
    """days: list of lists of (pnl_pc, risk_pc, mae_pc, mfe_pc) per trade. One path through them in order."""
    M = max(1, max(len(x) for x in days))
    shape = (len(days), M)
    valid = np.zeros(shape, bool)
    arr = {k: np.zeros(shape) for k in ("pnl", "risk", "mae", "mfe")}
    arr["risk"][:] = 1.0
    for i, day in enumerate(days):
        for j, (p, r, a, f) in enumerate(day):
            valid[i, j] = True
            arr["pnl"][i, j], arr["risk"][i, j], arr["mae"][i, j], arr["mfe"][i, j] = p, r, a, f
    tab = L.DayTable.from_arrays(valid, arr["pnl"], 1.0, arr["risk"], arr["mae"], arr["mfe"])
    idx = np.arange(len(days))[None, :]
    rules = rules or L.Rules(phase=phase)
    return L.sim_lucid(tab, idx, L.Scenario("baseline"), rules, np.random.default_rng(0))


def test_eval_sprint_cap_and_pass():
    # Day 1: sprint qty = floor(1000 room x 30% / $100) = 3. The day cap leaves $620: target trimmed to $206.67 per
    # micro, the run-up ($250) reaches it: (206.67 - 2 commission) x 3 = $614. A 2nd trade then has $6 left: 0 micros.
    # Day 2: same, $1,228. Day 3: $22 still needed: aim min(620, max(22 + 15, 100)) = $100: 1 micro at $100, +$98.
    # Profit $1,326 >= $1,250 and the best day $614 <= 50% of $1,326 = $663: passed on session 3.
    win = (180.0, 100.0, 20.0, 250.0)
    r = _sim([[win, win], [win], [win]])
    assert abs(r["prof"][0] - (614.0 * 2 + 98.0)) < 0.05
    assert r["passed"][0] and r["pass_t"][0] == 2 and not r["failed"][0]


def test_eval_consistency_blocks_pass():
    # Without the day cap a single $1,400 day is more than 50% of the profit: target reached but NOT passed.
    rules = L.Rules(phase="eval", day_cap=0, sprint_days=0, gd_on=False)
    r = _sim([[(700.0, 100.0, 10.0, 750.0)]], rules)          # 2 micros (normal size) x $700
    assert r["prof"][0] == 1400.0 and not r["passed"][0]


def test_floor_breach_and_soft_dll():
    # Sprint 3 micros at $100 risk; the trade runs $400 against: the low (-$1,200) passes the soft DLL line (-$600)
    # first, so Lucid liquidates at -$600 and the floor (-$1,000) is NOT breached.
    bad = (-100.0, 100.0, 400.0, 0.0)
    r = _sim([[bad]])
    assert r["prof"][0] == -600.0 and not r["failed"][0] and r["dll_hit"][0] == 1
    # With a hard DLL the same trade fails the account.
    r = _sim([[bad]], L.Rules(phase="eval", dll_hard=True))
    assert r["failed"][0]
    # Without a DLL the floor is the limit: liquidated at -$1,000, account failed.
    r = _sim([[bad]], L.Rules(phase="eval", dll=0))
    assert r["failed"][0] and r["prof"][0] == -1000.0


def test_green_day_guard_and_streak():
    # Funded, cushion sizing off, 2 micros. Win $100 x 2 = +$200 (guard armed, lock $100, cushion $100):
    # the next trade risks $100 + $6 per micro -> cap floor(100 / 106) = 0 micros: not taken.
    rules = L.Rules(phase="funded", cush_on=False, pay_on=False)
    w = (100.0, 100.0, 10.0, 120.0)
    r = _sim([[w, (-100.0, 100.0, 100.0, 0.0)]], rules)
    assert r["prof"][0] == 200.0
    # Guard off: two losses in a row stop the day, the third trade (a winner) is skipped. The 2nd loss is 1 micro:
    # below the start balance the script uses "Contracts In A Drawdown" (1). -$50 x 2 - $50 x 1 = -$150.
    rules = L.Rules(phase="funded", cush_on=False, pay_on=False, gd_on=False)
    ls = (-50.0, 100.0, 50.0, 0.0)
    r = _sim([[ls, ls, w]], rules)
    assert r["prof"][0] == -150.0


def test_funded_payout_and_floor_lock():
    # Funded room sizing: 15% of the $1,000 room / $100 risk = 1 micro, raised to the 2-micro minimum: +$200 a day.
    rules = L.Rules(phase="funded", gd_on=False)
    w = (100.0, 100.0, 10.0, 120.0)
    r = _sim([[w]] * 5, rules)
    # 2 micros a day (min micros) = +$200 x 5 = $1,000; 5 days of $100+ -> payout min(50% x 1,000, 1,000) = $500
    assert r["paid"][0] == 500.0 and r["prof"][0] == 500.0 and r["pay_cnt"][0] == 1


def test_bootstrap_properties():
    rng = np.random.default_rng(3)
    idx = L.stationary_bootstrap(50, 200, 2000, 5.0, rng)
    assert idx.shape == (2000, 200) and idx.min() >= 0 and idx.max() < 50
    cont = (idx[:, 1:] == (idx[:, :-1] + 1) % 50).mean()
    assert 0.75 < cont < 0.85                                  # P(continue the block) = 1 - 1/5 (+ random repeats)


def test_cli_end_to_end():
    d = tempfile.mkdtemp()
    py, tool = sys.executable, os.path.join(HERE, "lucid_mc.py")
    a, b = os.path.join(d, "a.csv"), os.path.join(d, "b.csv")
    for out, seed in ((a, "1"), (b, "2")):
        assert subprocess.run([py, tool, "synth", out, "--seed", seed], capture_output=True).returncode == 0
    r = subprocess.run([py, tool, "report", a], capture_output=True, text=True)
    assert r.returncode == 0 and "SYNTHETIC" in r.stdout and "Green days" in r.stdout
    r = subprocess.run([py, tool, "mc", a, "--paths", "2000", "--json", os.path.join(d, "m.json")],
                       capture_output=True, text=True)
    assert r.returncode in (0, 2) and "VERDICT" in r.stdout, r.stderr
    r = subprocess.run([py, tool, "compare", a, b, "--paths", "2000"], capture_output=True, text=True)
    assert r.returncode == 0 and "P(B better)" in r.stdout, r.stderr
    r = subprocess.run([py, tool, "wfo", a, b, "--names", "x", "y"], capture_output=True, text=True)
    assert r.returncode == 0 and "PBO" in r.stdout, r.stderr


if __name__ == "__main__":
    fails = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"ok    {name}")
            except Exception as e:  # noqa: BLE001
                fails += 1
                print(f"FAIL  {name}: {type(e).__name__}: {e}")
    sys.exit(1 if fails else 0)
