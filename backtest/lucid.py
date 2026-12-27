"""Lucid Flex 25K eval played trade by trade, started on every trading day. Needs numba.

Follows the live script: it takes a trade even when the risk is bigger than the room left, skips it when the daily loss
limit or the day cap leaves no room for it, aims at most for the day cap or for what is left to pass, and stops once it
has passed. The account fails the moment price touches the floor. `run.py evals` plays the exact copy of the script
instead and knows only closed trades; seen that way (touch=False) both agree, see test_backtest.py and README.md.
"""
import numpy as np
from numba import njit, prange

FLEX25 = dict(loss=1000, target=1250, daily=600, best_day=.5, lock=100)


@njit(cache=True)
def _one(day, risk, result, worst, best, start, days, size, cap, buffer, touch, loss, target, daily, share, lock, money, high, top):
    """1 passed, 2 failed, 3 still open. money: profit so far, high: best end-of-day profit, top: best day."""
    floor, i, n = min(high - loss, lock), np.searchsorted(day, start), len(day)
    for d in range(start, start + days):
        morning = money
        while i < n and day[i] == d:
            today, need = money - morning, size * risk[i]
            goal = min(cap - today, max(target - money + 15, need))
            if need <= daily - 50 + today and goal >= need and money - floor > buffer:
                if touch and money + size * worst[i] <= floor: return 2
                money += goal - 4 * size if size * best[i] >= goal else size * result[i]
                if money <= floor: return 2
                if money >= target and max(top, money - morning) <= share * money: return 1
            i += 1
        top, high = max(top, money - morning), max(high, money)
        floor = max(floor, min(high - loss, lock))
        if money - floor <= buffer: return 2
    return 3


@njit(parallel=True, cache=True)
def _all(day, risk, result, worst, best, starts, *rest):
    out = np.zeros(len(starts), np.int64)
    for k in prange(len(starts)):
        out[k] = _one(day, risk, result, worst, best, starts[k], *rest)
    return out


def evals(trades, first, last, days=126, size=1, cap=620, buffer=0, touch=True, rules=FLEX25, so_far=(0, 0, 0)):
    """trades: (session number, risk, result, worst point, best point), dollars per contract. One outcome per start day."""
    day, *money = trades
    starts = np.arange(first, last - days)
    rest = [float(x) for x in (size, cap, buffer)] + [touch] + [float(rules[k]) for k in ("loss", "target", "daily", "best_day", "lock")]
    return _all(day.astype(np.int64), *(np.asarray(x, float) for x in money), starts, days, *rest, *map(float, so_far))


def pass_odds(*args, **kw):
    """Passed, failed and still open, in % of all start days."""
    r = evals(*args, **kw)
    return tuple(100 * float((r == k).mean()) for k in (1, 2, 3))
