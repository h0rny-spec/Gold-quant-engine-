"""Runs on made-up prices, so it needs no download: python -m pytest backtest -q"""
import sys
from pathlib import Path
import numpy as np, pandas as pd, pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lab import Gold
from run import OTE15, RULES, SLIDES
from spot import to_utc

CASES = {"v11": (5, {}), "slides": (5, dict(SLIDES, oteExcl=1)), "both": (5, SLIDES), "ote15": (15, OTE15)}


@pytest.fixture(scope="module")
def prices():
    rng = np.random.default_rng(4)
    t = np.arange(pd.Timestamp("2026-02-01", tz="UTC").timestamp(), pd.Timestamp("2026-06-01", tz="UTC").timestamp(), 60).astype("int64")
    c = 4000 * np.exp(np.cumsum(rng.standard_t(4, len(t)) * 0.00022))
    o = np.r_[c[0], c[:-1]]
    h, l = np.maximum(o, c) + rng.exponential(.5, len(t)), np.minimum(o, c) - rng.exponential(.5, len(t))
    return dict(t=t, o=o, h=h, l=l, c=c, v=rng.exponential(50, len(t)))


@pytest.mark.parametrize("case", CASES)
def test_no_look_ahead(prices, case):
    """Cutting the prices off right after a trade opens must not change any trade that was already closed."""
    tf, kw = CASES[case]
    full = Gold(prices, tf=tf).run(**RULES, **kw)
    assert len(full) > 10
    for k in full.index[3::max(1, len(full) // 6)]:
        cut = prices["t"] < int(full.et[k].timestamp()) + tf * 60
        part = Gold({a: b[cut] for a, b in prices.items()}, tf=tf).run(**RULES, **kw)
        n = int((full.xBar < full.eBar[k]).sum())
        np.testing.assert_allclose(part[["eBar", "xBar", "pnl"]][:n], full[["eBar", "xBar", "pnl"]][:n])


@pytest.mark.parametrize("case", CASES)
def test_trade_math(prices, case):
    tf, kw = CASES[case]
    g = Gold(prices, tf=tf)
    t = g.run(**RULES, **kw)
    np.testing.assert_allclose(t.pnl, (t.xPx - t.ePx) * t.dir * 10 * t.qty - 2 * t.qty)  # 10 oz, $1 per side
    assert (t.qty == 1).all() and (t.xBar >= t.eBar).all() and (t.eBar[1:].to_numpy() >= t.xBar[:-1].to_numpy()).all()
    entry, leave = t.et.dt.hour * 60 + t.et.dt.minute, t.xt.dt.hour * 60 + t.xt.dt.minute
    assert not ((entry >= 975) & (entry < 1080)).any() and not ((leave >= 975 + 3 * tf) & (leave < 1080)).any()
    lost = t[t.exit == "stop"]
    assert (lost.pnl >= -(lost.stop + 0.61) * 10 - 2 - 1e-6).mean() > .9  # a stop costs its distance plus slippage, gaps aside


def test_unknown_setting_is_refused(prices):
    with pytest.raises(ValueError):
        Gold(prices).run(oteTypo=1)


@pytest.mark.parametrize("week", ["2023-01-08", "2023-03-12", "2023-03-26", "2023-07-09", "2023-10-29", "2023-11-05"])
@pytest.mark.parametrize("clock", ["UTC", "Europe/Athens"])
def test_archive_clock_repair(week, clock):
    """A normal week written on either clock must come back as true UTC, also when the US and Europe change clocks on different days."""
    ny = pd.date_range(f"{week} 18:00", periods=5 * 1440 - 60, freq="min", tz="America/New_York")
    ny = ny[ny.hour != 17]  # the daily break
    seconds = lambda t: ((t - pd.Timestamp(0)) // pd.Timedelta(seconds=1)).to_numpy()
    true = seconds(ny.tz_convert("UTC").tz_localize(None))
    written = seconds(ny.tz_convert(clock).tz_localize(None))
    fixed, is_utc = to_utc(written)
    assert (is_utc == (clock == "UTC")).all()
    assert (fixed == true).all()
