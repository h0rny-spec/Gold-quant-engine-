"""Runs on made-up prices, so it needs no download: python -m pytest backtest -q"""
import sys
from pathlib import Path
import numpy as np, pandas as pd, pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lab import Gold
from run import OTE15, RULES, SLIDES
from spot import to_utc

pytest.importorskip("numba")
import breaks
from asia import ASIA
from lucid import evals
from payouts import life

CASES = {"v11": (5, {}), "asia": (5, dict(ASIA, riskPct=100)), "slides": (5, dict(SLIDES, oteExcl=1)), "both": (5, SLIDES), "ote15": (15, OTE15)}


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


def eval_of(*days, **kw):
    """Outcome of an eval that starts on day 0. Every day is a list of (risk, result, worst point, best point) in dollars."""
    day = [d for d, trades in enumerate(days) for _ in trades]
    return evals((np.array(day), *np.array([x for trades in days for x in trades], float).T), 0, 1 + len(days), days=len(days), **kw)[0]


def test_eval_rules():
    win, loss = (200, 420, -50, 430), (200, -204, -200, 10)
    assert eval_of([win], [win], [win]) == 1  # $1,260
    assert eval_of([win], [win]) == 3
    assert eval_of([loss], [loss], [loss], [loss], [loss]) == 2  # -$1,020
    assert eval_of([win, win], [win], [win]) == 1  # the $620 day cap trims the second win, so no day is above half of the profit
    assert eval_of([win, win], [win], cap=5000) == 3  # the target is reached but the best day is two thirds of it
    assert eval_of([win, win], *[[win]] * 4, cap=5000) == 1  # more green days bring it down to half
    assert eval_of([win], [win], [loss], [loss], [loss], [loss]) == 3  # floor at -$160 after $840 of profit, money at $24
    assert eval_of([win], [win], [loss], [loss], [loss], [loss], [loss]) == 2
    assert eval_of([(200, 100, -150, 120)], so_far=(-900, 0, 0)) == 2  # it closed green but went through the floor on the way
    assert eval_of([(200, 100, -150, 120)], so_far=(-900, 0, 0), touch=False) == 3
    assert eval_of([(700, 900, -10, 950)] * 3) == 3  # more risk than the daily limit and the day cap allow: never taken


def test_eval_player_agrees_with_the_script(prices):
    """The exact copy of the script and the trade-by-trade player must end the same evals the same way."""
    g = Gold(prices)
    base = dict(tvPath=0, slip=0, comm=0)
    t = g.run(research=1, riskPct=100, **base, **ASIA)
    i = t.eBar.to_numpy()
    trades = (g.day[i], t.stop.to_numpy() * 10, t.pnl.to_numpy(), t.mae.to_numpy() * 10, t.mfe.to_numpy() * 10)
    days, first = 30, np.r_[np.flatnonzero(np.diff(g.day, prepend=-1)), g.n]
    script = []
    for s in range(len(first) - 1 - days):
        g.run(evalStop=1, lucBuffer=0, lucBase=1, lucMax=1, sprintDays=0, riskPct=3, riskAsia=1, startBar=first[s], lucStartBar=first[s],
              endBar=first[s + days], **base, **ASIA)
        script.append({0: 3, 1: 1}.get(int(g.eq[0]), 2))
    mine = evals(trades, 0, len(script) + days, days=days, touch=False)
    assert len(set(script)) > 1 and (mine == script).mean() > .9


def test_breaks_do_not_look_ahead(prices):
    """Prices that end earlier must give the same trades up to that day."""
    g = Gold(prices)
    full = breaks.trades(g, 0, g.n)
    assert len(full) > 10 and set(full.kind) == {"week", "month"}
    for share in (.4, .6, .8):
        day = int(len(g.days) * share)
        cut = prices["t"] < int(pd.Timestamp(f"{g.days[day]} 17:00", tz="America/New_York").timestamp())
        h = Gold({k: v[cut] for k, v in prices.items()})
        pd.testing.assert_frame_equal(breaks.trades(h, 0, h.n), full[full.day <= day].reset_index(drop=True))


def test_payouts():
    """One trade a day: (risk, result, worst, best)."""
    win, loss = (200, 420, -50, 430), (200, -204, -200, 10)

    def account(*days):
        n = len(days)
        return life(np.arange(n), np.arange(n), np.arange(1, n + 1), *np.array(days, float).T, 0., 0., 0.)

    assert account(*[win] * 3) == (1, 0, 0)  # passed, nothing funded yet
    assert account(*[win] * 8) == (1, 1, 900)  # five good days, $2,100: $1,000 goes out, 90% of it is yours
    assert account(*[win] * 40) == (1, 5, 4500)  # five payouts at most
    assert account(*[win] * 3, *[loss] * 9) == (1, 0, 0)
    assert account(*[loss] * 9) == (0, 0, 0)
    small = (100, 90, -20, 95)
    assert account(*[win] * 3, *[small] * 30) == (1, 0, 0)  # $2,700 up, but no day of $100
