// Copy of the trading rules in pine/Gold_V11_0r_Live.pine, plus an OTE engine (ote.h, off by default).
// Every decision is made on a bar's close with data up to that close; stops and targets are checked on the
// 1-minute bars (tvPath=0) or with TradingView's own fill rule (tvPath=1). Parameter defaults = V11.0r Live.
// Built and called by lab.py. research=1: always 1 contract, no account limits (measures the rules themselves).
#include <bits/stdc++.h>
using namespace std;
static const double NA = numeric_limits<double>::quiet_NaN();
static inline bool na(double x) { return std::isnan(x); }

#define PARAMS(X)                                                                                                    \
  X(useNY, 1)                                                                                                        \
  X(useLondon, 0) X(useAsia, 1) X(nyA, 570) X(nyB, 900) X(loA, 180) X(loB, 570) X(asA, 1140) X(asB, 180) X(pbOn, 1)  \
      X(vwapOn, 1) X(zoneOn, 1) X(useSweep, 1) X(allowLong, 1) X(allowShort, 1) X(adxMin, 14) X(adxAsia, 17)         \
          X(adxLondon, 18) X(capAsia, 3) X(capLondon, 4) X(capDay, 5) X(strongAdx, 25) X(bonus, 2) X(riskAsia, 0.5)  \
              X(riskLondon, 0.75) X(riskNY, 1.0) X(pbBars, 5) X(touchBuf, 0.25) X(maxExt, 1.1) X(minBody, 0.05)      \
                  X(cooldown, 1) X(zoneLen, 5) X(maxZones, 3) X(zoneProx, 0.30) X(riskPct, 0.75) X(stopAtr, 1.5)     \
                      X(minStopPct, 0.15) X(rr, 2.0) X(useBE, 1) X(beR, 2.0) X(beExtra, 0.4) X(beLock, 0.3)          \
                          X(ddGuard, 1.5) X(ddMult, 0.5) X(skipSunday, 1) X(useTrail, 1) X(trailAct, 3.0) X(         \
                              trailAtr, 3.0) X(maxDayLoss, 1.5) X(maxStreak, 2) X(flatMin, 975) X(flatUntil, 1080)   \
                              X(skipMixed, 1) X(pbSkipAsia, 1) X(eveSkip, 1) X(swDisp, 0.5) X(swNeedPD, 1) X(        \
                                  swWait5, 24) X(swWait1, 20) X(swExt79, 0.79) X(swSLsweep, 0) X(swBuf, 0.10)        \
                                  X(swMinStop, 0.5) X(swRR, 3.5) X(swTpDraw, 1) X(swBias, 1) X(swDraw, 1)            \
                                      X(swRoom, 2.0) X(swDelta, 1) X(swRisk, 1.0) X(swKz3, 0) X(swNeedOTE, 0) X(     \
                                          swFVGonly, 0) X(research, 0)                                               \
                                          X(tvPath, 1) X(slip, 0.2) X(comm, 1.0) X(startBar, 0) X(endBar, 1e18) X(   \
                                              lucid, 1) X(lucBase, 1)                                                \
                                              X(lucMax, 2) X(lucLoss, 1000) X(lucDLL, 600)                           \
                                                  X(lucDLLbuf, 50) X(lucDown, 300) X(lucLock, 100) X(lucBuffer, 250) \
                                                      X(lucDayCap, 620) X(lucTarget, 1250) X(lucCons, 50) X(         \
                                                          lucStartBar, 1e18) X(syncProfit,                           \
                                                                               0) X(syncPeak, 0)                     \
                                                          X(syncBest, 0) X(syncDays, 0) X(stopPass, 1) X(goalCap, 1) \
                                                              X(sprintDays, 5) X(sprintPct, 30) X(sprintMax, 4) X(   \
                                                                  sprintAbort,                                       \
                                                                  400) X(evalStop, 0)                                \
                                                                  X(filt, 0) X(filtZoneLo, 0.5) X(filtZoneHi, 1.0)   \
                                                                      X(ote, 0) X(oteLen, 2) X(oteLo, 0.618) X(      \
                                                                          oteHi, 0.79) X(oteProve, 1)                \
                                                                          X(oteProveMin, 0.618) X(oteFVG, 1) X(      \
                                                                              oteEntry,                              \
                                                                              0) X(oteStop,                          \
                                                                                   0) X(oteStopBuf, 0.10)            \
                                                                              X(oteMinStopPct, 0.15) X(oteTP, 0) X(  \
                                                                                  oteRR, 2.0) X(oteMinRR, 2.0)       \
                                                                                  X(oteMaxRR, 8.0) X(oteTrend, 1) X( \
                                                                                      oteBias,                       \
                                                                                      0) X(oteWait,                  \
                                                                                           24) X(oteMinLeg, 2.0)     \
                                                                                      X(oteDisp, 0) X(oteWin, 0) X(  \
                                                                                          oteRiskUsd,                \
                                                                                          187.5) X(oteBE, 0)         \
                                                                                          X(oteTick,                 \
                                                                                            0.1) X(oteExcl, 0)       \
                                                                                              X(oteOnlyFirst, 1) X(  \
                                                                                                  oteHH,             \
                                                                                                  1) X(oteCloseBrk,  \
                                                                                                       1)            \
                                                                                                  X(oteMaxStop,      \
                                                                                                    1e9) X(oteLook,  \
                                                                                                           288)      \
                                                                                                      X(oteTrail, 0) X(gate, 0) X(xStop, 0) X(xTarget, 0) X(maxBars, 0) X(costRef, 0) X(dump, 0)
struct P {
#define X(n, d) double n = d;
  PARAMS(X)
#undef X
  bool set(const string &k, double v) {
#define X(n, d)                                                                                                      \
  if (k == #n) {                                                                                                     \
    n = v;                                                                                                           \
    return true;                                                                                                     \
  }
    PARAMS(X)
#undef X
    return false;
  }
};
struct Trade {
  double eBar, xBar, dir, qty, ePx, xPx, pnl, stop, tp, eng, why, mfe, mae, extra;
};
struct Bars {
  int n;
  const double *o, *h, *l, *c, *v;
  const int *bm, *dow, *day, *week, *hol, *news, *m0, *m1;
  int n1;
  const double *o1, *h1, *l1, *c1, *v1;
};

struct Ind {
  vector<double> ef, es, atr, pdi, mdi, adx, cF, cS, ph5, pl5, pivH, pivL, htfSH, htfSL, pdh, pdl, pwh, pwl;
  vector<int> bias;
};
static vector<double> ema(const vector<double> &x, int L) {
  vector<double> r(x.size(), NA);
  double a = 2.0 / (L + 1), s = 0;
  for (size_t i = 0; i < x.size(); i++) {
    if ((int)i < L - 1) {
      s += x[i];
    } else if ((int)i == L - 1) {
      s += x[i];
      r[i] = s / L;
    } else
      r[i] = a * x[i] + (1 - a) * r[i - 1];
  }
  return r;
}
static vector<double> rma(const vector<double> &x, int L, int st = 0) {
  vector<double> r(x.size(), NA);
  double a = 1.0 / L, s = 0;
  for (int i = st; i < (int)x.size(); i++) {
    int k = i - st;
    if (k < L - 1)
      s += x[i];
    else if (k == L - 1) {
      s += x[i];
      r[i] = s / L;
    } else
      r[i] = a * x[i] + (1 - a) * r[i - 1];
  }
  return r;
}
static void pivots(const double *h, const double *l, int n, int L, vector<double> &ph, vector<double> &pl) {
  ph.assign(n, NA);
  pl.assign(n, NA);
  for (int i = 2 * L; i < n; i++) {
    int p = i - L;
    bool H = true, Lw = true;
    for (int k = 1; k <= L; k++) {
      if (h[p - k] > h[p] || h[p + k] >= h[p]) H = false;
      if (l[p - k] < l[p] || l[p + k] <= l[p]) Lw = false;
    }
    if (H) ph[i] = h[p];
    if (Lw) pl[i] = l[p];
  }
}
static Ind indicators(const Bars &b, const P &p) {
  Ind I;
  int n = b.n;
  vector<double> c(b.c, b.c + n);
  I.ef = ema(c, 20);
  I.es = ema(c, 50);
  vector<double> tr(n), pd(n, 0), md(n, 0);
  for (int i = 0; i < n; i++) {
    if (!i) {
      tr[i] = b.h[i] - b.l[i];
    } else {
      tr[i] = max(b.h[i] - b.l[i], max(fabs(b.h[i] - b.c[i - 1]), fabs(b.l[i] - b.c[i - 1])));
      double u = b.h[i] - b.h[i - 1], d = b.l[i - 1] - b.l[i];
      pd[i] = (u > d && u > 0) ? u : 0;
      md[i] = (d > u && d > 0) ? d : 0;
    }
  }
  I.atr = rma(tr, 14);
  auto rp = rma(pd, 14, 1), rm = rma(md, 14, 1), rt = rma(tr, 14, 1);
  I.pdi.assign(n, NA);
  I.mdi = I.pdi;
  vector<double> dx(n, 0);
  int st = -1;
  for (int i = 0; i < n; i++)
    if (!na(rt[i])) {
      if (st < 0) st = i;
      I.pdi[i] = 100 * rp[i] / rt[i];
      I.mdi[i] = 100 * rm[i] / rt[i];
      double s = I.pdi[i] + I.mdi[i];
      dx[i] = fabs(I.pdi[i] - I.mdi[i]) / (s == 0 ? 1 : s);
    }
  I.adx = rma(dx, 14, max(st, 0));
  for (auto &x : I.adx) x *= 100;
  // 60m EMAs of the last COMPLETED hour bar
  {
    vector<double> hc;
    vector<int> hid(n);
    int prev = -1;
    for (int i = 0; i < n; i++) {
      int key = b.day[i] * 100 + b.bm[i] / 60;
      if (key != prev) {
        hc.push_back(b.c[i]);
        prev = key;
      } else
        hc.back() = b.c[i];
      hid[i] = hc.size() - 1;
    }
    auto f = ema(hc, 20), s = ema(hc, 50);
    I.cF.assign(n, NA);
    I.cS = I.cF;
    for (int i = 0; i < n; i++)
      if (hid[i] > 0) {
        I.cF[i] = f[hid[i] - 1];
        I.cS[i] = s[hid[i] - 1];
      }
  }
  pivots(b.h, b.l, n, (int)p.zoneLen, I.pivH, I.pivL);
  {
    vector<double> a, d;
    pivots(b.h, b.l, n, 2, a, d);
    I.ph5.assign(n, NA);
    I.pl5 = I.ph5;
    double x = NA, y = NA;
    for (int i = 0; i < n; i++) {
      if (!na(a[i])) x = a[i];
      if (!na(d[i])) y = d[i];
      I.ph5[i] = x;
      I.pl5[i] = y;
    }
  }
  // daily / weekly
  auto agg = [&](const int *id, vector<double> &H, vector<double> &L, vector<double> &C, vector<int> &idx) {
    int prev = INT_MIN;
    idx.resize(n);
    for (int i = 0; i < n; i++) {
      if (id[i] != prev) {
        H.push_back(b.h[i]);
        L.push_back(b.l[i]);
        C.push_back(b.c[i]);
        prev = id[i];
      } else {
        H.back() = max(H.back(), b.h[i]);
        L.back() = min(L.back(), b.l[i]);
        C.back() = b.c[i];
      }
      idx[i] = H.size() - 1;
    }
  };
  vector<double> H, L, C, H2, L2, C2;
  vector<int> di, wi;
  agg(b.day, H, L, C, di);
  agg(b.week, H2, L2, C2, wi);
  int D = H.size();
  vector<double> a, d;
  pivots(H.data(), L.data(), D, 3, a, d);
  vector<double> lh(D, NA), ll(D, NA);
  vector<int> bi(D, 0);
  double x = NA, y = NA;
  int bb = 0;
  for (int k = 0; k < D; k++) {
    if (!na(a[k])) x = a[k];
    if (!na(d[k])) y = d[k];
    lh[k] = x;
    ll[k] = y;
    if (!na(x) && C[k] > x)
      bb = 1;
    else if (!na(y) && C[k] < y)
      bb = -1;
    bi[k] = bb;
  }
  I.htfSH.assign(n, NA);
  I.htfSL = I.pdh = I.pdl = I.pwh = I.pwl = I.htfSH;
  I.bias.assign(n, 0);
  for (int i = 0; i < n; i++) {
    int k = di[i];
    if (k > 0) {
      I.htfSH[i] = lh[k - 1];
      I.htfSL[i] = ll[k - 1];
      I.bias[i] = bi[k - 1];
      I.pdh[i] = H[k - 1];
      I.pdl[i] = L[k - 1];
    }
    int w = wi[i];
    if (w > 0) {
      I.pwh[i] = H2[w - 1];
      I.pwl[i] = L2[w - 1];
    }
  }
  return I;
}

static inline bool inS(int m, double A, double B) {
  int a = (int)A, b = (int)B;
  return a < b ? (m >= a && m < b) : (m >= a || m < b);
}
struct Sess {
  double rh = NA, rl = NA, hi = NA, lo = NA;
  bool hs = true, ls = true, act = false;
  void track(bool in, double h, double l) {
    if (in) {
      if (!act) {
        act = true;
        rh = h;
        rl = l;
      } else {
        rh = max(rh, h);
        rl = min(rl, l);
      }
    } else if (act) {
      act = false;
      hi = rh;
      lo = rl;
      hs = ls = false;
    }
  }
  int sweep(double h, double l) {
    int d = 0;
    if (!na(hi) && !hs && h > hi) {
      hs = true;
      d = -1;
    }
    if (!na(lo) && !ls && l < lo) {
      ls = true;
      d = (d == -1) ? 0 : 1;
    }
    return d;
  }
};
static int mergeD(int c, int d) { return d == 0 ? c : ((c == 0 || c == d) ? d : 2); }

#include "ote.h"

struct Pos {
  int dir = 0;
  double qty = 0, px = 0;
  int bar = -1;
  double stopD = 0, tpD = 0;
  int eng = 0;
  double mfe = 0, mae = 0, extra = 0;
  double st = NA, lim = NA;
};

// Optional arrays from Python, one value per bar: may a buy / sell open here, and stop / target distances (NaN = the script's own)
static const unsigned char *gateL = nullptr, *gateS = nullptr;
static vector<int> sigBits;     // dump=1: every raw signal, before any session, day-limit or position rule
static vector<double> sigStop;  // 1/2/4 = pullback/VWAP/zone buy, 8/16/32 = the same for sells, 64/128 = sweep buy/sell
static const double *xsL = nullptr, *xsS = nullptr, *xtL = nullptr, *xtS = nullptr;

static void run(const Bars &b, const Ind &I, const P &p0, vector<Trade> &out, vector<double> &eq) {
  P p = p0;
  const double slip0 = p.slip, comm0 = p.comm;
  int n = b.n;
  double cap = 25000, net = 0;
  Pos q;
  if (p.dump) sigBits.assign(n, 0), sigStop.assign(n, NA);
  eq.assign(n, cap);
  eq[0] = 0;
  eq[1] = n;
  double cumPV = 0, cumV = 0;
  int tradesToday = 0, lossStreak = 0;
  double dayStartEq = NA;
  double vwapPrev = NA;
  vector<double> dLo, dHi, sLo, sHi;
  Sess A, Lo, N;
  OTE ote;
  ote.init(p);
  // sweep state
  int st = 0, sd = 0, sb5 = 0, bosBar = -1, tapN = 0;
  double ext = NA, bos = NA, leg = NA, fT = NA, fB = NA, oT = NA, oB = NA, bT = NA, bB = NA, iT = NA, iB = NA,
         bos1 = NA, tapExt = NA, cvd = 0;
  double luH = NA, luL = NA, ldH = NA, ldL = NA;
  double p1h = NA, p1l = NA, p1o = NA, p1c = NA, p2h = NA, p2l = NA, mPH = NA, mPL = NA;
  deque<double> rH, rL;
  // trade state (as the script keeps it)
  int sdir = 0;
  double entryPx = NA, aStop = NA, aTp = NA, mfe = 0, hiS = NA, loS = NA;
  int signalBar = -1, entryBar = -1;
  int lastExitBar = -100000;
  bool lastLoss = false;
  bool closedNew = false;
  double closedPnl = 0;
  int closedBar = -1;
  double eqPeak = cap;
  double liveBase = NA;
  double lInit = cap, lEod = cap, lDay = cap, lBest = 0, lPeak = cap;
  bool lStarted = false;
  int lTD = 0;
  bool sprintOff = false, passed = false;
  int s0 = (int)max(60.0, p.startBar), sE = (int)min((double)n, p.endBar);
  auto closePos = [&](int i, double px, int why) {
    double pnl = (px - q.px) * q.dir * 10 * q.qty - 2 * p.comm * q.qty;
    net += pnl;
    out.push_back({(double)q.bar, (double)i, (double)q.dir, q.qty, q.px, px, pnl, q.stopD, q.tpD, (double)q.eng,
                   (double)why, q.mfe, q.mae, q.extra});
    closedNew = true;
    closedPnl = pnl;
    closedBar = i;
    q = Pos();
  };
  // walk one OHLC candle for the open position; returns true when it closed
  auto walk = [&](int i, double o, double h, double l, double) -> bool {
    auto mm = [&](double x) {
      double f = (x - q.px) * q.dir;
      q.mfe = max(q.mfe, f);
      q.mae = min(q.mae, f);
    };
    if (q.dir == 1) {
      if (o <= q.st) {
        mm(o);
        closePos(i, o - p.slip, 1);
        return true;
      }
      if (o >= q.lim) {
        mm(o);
        closePos(i, o, 2);
        return true;
      }
    } else {
      if (o >= q.st) {
        mm(o);
        closePos(i, o + p.slip, 1);
        return true;
      }
      if (o <= q.lim) {
        mm(o);
        closePos(i, o, 2);
        return true;
      }
    }
    bool upFirst = (h - o) < (o - l);
    double pts[2] = {upFirst ? h : l, upFirst ? l : h};
    for (double x : pts) {
      if (q.dir == 1) {
        if (x <= q.st && x == l) {
          mm(q.st);
          closePos(i, q.st - p.slip, 1);
          return true;
        }
        if (x >= q.lim && x == h) {
          mm(q.lim);
          closePos(i, q.lim, 2);
          return true;
        }
      } else {
        if (x >= q.st && x == h) {
          mm(q.st);
          closePos(i, q.st + p.slip, 1);
          return true;
        }
        if (x <= q.lim && x == l) {
          mm(q.lim);
          closePos(i, q.lim, 2);
          return true;
        }
      }
      mm(x);
    }
    return false;
  };
  for (int i = 0; i < n; i++) {
    double o = b.o[i], h = b.h[i], l = b.l[i], c = b.c[i], atr = I.atr[i];
    int bm = b.bm[i];
    closedNew = false;
    if (p.costRef > 0) { // the same share of the price as at costRef dollars an ounce
      p.slip = slip0 * c / p.costRef;
      p.comm = comm0 * c / p.costRef;
    }
    // ---- broker: resting stop / target of the open position, and the OTE limit order
    if (q.dir && !na(q.st)) {
      if (p.tvPath)
        walk(i, o, h, l, c);
      else
        for (int k = b.m0[i]; k < b.m1[i]; k++)
          if (walk(i, b.o1[k], b.h1[k], b.l1[k], b.c1[k])) break;
    }
    if (!q.dir && !closedNew && ote.ordOn) { // limit entry: must trade THROUGH the price by one tick; then the rest
                                             // of the bar counts for the stop
      int dirO = ote.ordDir;
      for (int k = b.m0[i]; k < b.m1[i]; k++) {
        if (!q.dir) {
          bool hit = dirO == 1 ? b.l1[k] <= ote.ordPx - p.oteTick : b.h1[k] >= ote.ordPx + p.oteTick;
          if (hit) {
            double fp = dirO == 1 ? min(ote.ordPx, b.o1[k]) : max(ote.ordPx, b.o1[k]);
            q.dir = dirO;
            q.qty = ote.ordQty;
            q.px = fp;
            q.bar = i;
            q.eng = 5;
            q.stopD = ote.ordStop;
            q.tpD = ote.ordTp;
            q.extra = ote.ordExtra;
            q.st = ote.ordPx - dirO * ote.ordStop;
            q.lim = ote.ordPx + dirO * ote.ordTp;
            signalBar = i;
            aStop = ote.ordStop;
            aTp = ote.ordTp;
            tradesToday++;
            ote.ordOn = false;
            ote.used = true;
            // same minute: if this minute also reaches the stop, count it as stopped (worst case)
            bool sl = dirO == 1 ? b.l1[k] <= q.st : b.h1[k] >= q.st;
            if (sl) {
              q.mae = -q.stopD;
              closePos(i, q.st - dirO * p.slip, 1);
              break;
            }
          }
        } else if (walk(i, b.o1[k], b.h1[k], b.l1[k], b.c1[k]))
          break;
      }
    }
    double openPnl = q.dir ? (c - q.px) * q.dir * 10 * q.qty - p.comm * q.qty : 0;
    double equity = cap + net + openPnl;
    if (!p.evalStop)
      eq[i] = equity;
    else
      eq[2] = equity;
    if (i >= sE && !q.dir) break;
    // ---- 9 session state
    bool inNY = p.useNY && inS(bm, p.nyA, p.nyB), inLon = p.useLondon && inS(bm, p.loA, p.loB),
         inAs = p.useAsia && inS(bm, p.asA, p.asB);
    int cur = inNY ? 3 : inLon ? 2 : inAs ? 1 : 0;
    bool sessOK = cur > 0;
    int pb = i ? b.bm[i - 1] : 0;
    auto anch = [&](int m) {
      return (m >= 570 && m < 600) ? 1 : (m >= 180 && m < 210) ? 2 : (m >= 1140 && m < 1170) ? 3 : 0;
    };
    bool newSess = i == 0 || (anch(bm) && anch(bm) != anch(pb));
    bool dayRoll = i == 0 || (bm >= 1080 && pb < 1080);
    bool flatZone = bm >= p.flatMin && bm < p.flatUntil;
    bool holT = b.hol[i];
    bool holBlock = holT && bm >= 660 && bm < p.flatUntil, holFlat = holT && bm >= 750 && bm < p.flatUntil;
    int nw = b.news[i];
    bool nNo = (nw == 1 && bm >= 810 && bm < 900) || (nw == 2 && bm >= 495 && bm < 540),
         nFlat = (nw == 1 && bm >= 825 && bm < 900) || (nw == 2 && bm >= 495 && bm < 540);
    if (newSess) {
      cumPV = cumV = 0;
      tradesToday = 0;
    }
    if (dayRoll) {
      dayStartEq = equity;
      lossStreak = 0;
    }
    double vv = b.v[i] > 0 ? b.v[i] : 1;
    cumPV += (h + l + c) / 3 * vv;
    cumV += vv;
    double vwap = cumPV / cumV;
    bool enough = !na(I.es[i]) && !na(atr) && !na(I.adx[i]) && !na(I.cF[i]) && !na(I.cS[i]) && i > 30;
    if (!enough) {
      vwapPrev = vwap;
      if (c > o) {
        luH = h;
        luL = l;
      } else if (c < o) {
        ldH = h;
        ldL = l;
      }
      continue;
    }
    // ---- 10 trend
    double ef = I.ef[i], es = I.es[i];
    bool gB = I.cF[i] > I.cS[i], gS = I.cF[i] < I.cS[i];
    double fl = cur == 1 ? p.adxAsia : cur == 2 ? p.adxLondon : 0;
    double am = max(p.adxMin, fl);
    bool tL = ef > es && gB && I.adx[i] >= am && I.pdi[i] > I.mdi[i] && c > vwap,
         tS = ef < es && gS && I.adx[i] >= am && I.mdi[i] > I.pdi[i] && c < vwap;
    // ---- 11 zones
    int zl = (int)p.zoneLen;
    if (!na(I.pivL[i])) {
      double z = I.pivL[i], zh = max(max(b.o[i - zl], b.c[i - zl]), z + atr * 0.15);
      dLo.insert(dLo.begin(), z);
      dHi.insert(dHi.begin(), zh);
      if (dLo.size() > p.maxZones) {
        dLo.pop_back();
        dHi.pop_back();
      }
    }
    if (!na(I.pivH[i])) {
      double z = I.pivH[i], zz = min(min(b.o[i - zl], b.c[i - zl]), z - atr * 0.15);
      sLo.insert(sLo.begin(), zz);
      sHi.insert(sHi.begin(), z);
      if (sLo.size() > p.maxZones) {
        sLo.pop_back();
        sHi.pop_back();
      }
    }
    for (int k = (int)dLo.size() - 1; k >= 0; k--)
      if (c < dLo[k]) {
        dLo.erase(dLo.begin() + k);
        dHi.erase(dHi.begin() + k);
      }
    for (int k = (int)sLo.size() - 1; k >= 0; k--)
      if (c > sHi[k]) {
        sLo.erase(sLo.begin() + k);
        sHi.erase(sHi.begin() + k);
      }
    int pbn = (int)p.pbBars;
    double lr = l, hr = h;
    for (int k = 1; k < pbn; k++) {
      lr = min(lr, b.l[i - k]);
      hr = max(hr, b.h[i - k]);
    }
    double prox = atr * p.zoneProx;
    double zHL = NA, zLS = NA;
    for (size_t k = 0; k < dLo.size(); k++)
      if (lr <= dHi[k] + prox && lr >= dLo[k] - prox) {
        zHL = dHi[k];
        break;
      }
    for (size_t k = 0; k < sLo.size(); k++)
      if (hr <= sHi[k] + prox && hr >= sLo[k] - prox) {
        zLS = sLo[k];
        break;
      }
    // ---- 13 engines
    double body = fabs(c - o);
    double l5 = 1e18, h5 = -1e18;
    for (int k = 1; k <= pbn; k++) {
      l5 = min(l5, b.l[i - k]);
      h5 = max(h5, b.h[i - k]);
    }
    double atr1 = I.atr[i - 1];
    bool tchL = l5 <= I.ef[i - 1] + atr1 * p.touchBuf, tchS = h5 >= I.ef[i - 1] - atr1 * p.touchBuf;
    bool bOK = body >= atr * p.minBody;
    bool pL = p.pbOn && !(p.pbSkipAsia && cur == 1) && tL && tchL && c > ef && c > o && c > b.h[i - 1] && bOK &&
              c - ef <= atr * p.maxExt,
         pS = p.pbOn && !(p.pbSkipAsia && cur == 1) && tS && tchS && c < ef && c < o && c < b.l[i - 1] && bOK &&
              ef - c <= atr * p.maxExt;
    bool xU = c > vwap && !na(vwapPrev) && b.c[i - 1] <= vwapPrev,
         xD = c < vwap && !na(vwapPrev) && b.c[i - 1] >= vwapPrev;
    bool eve = p.eveSkip && bm >= 1140;
    bool vL = p.vwapOn && !eve && tL && xU && c > o && bOK, vS = p.vwapOn && !eve && tS && xD && c < o && bOK;
    bool zL = p.zoneOn && !eve && tL && !na(zHL) && c > o && c > zHL && bOK,
         zS = p.zoneOn && !eve && tS && !na(zLS) && c < o && c < zLS && bOK;
    bool baseL = pL || vL || zL, baseS = pS || vS || zS;
    vwapPrev = vwap;
    // ---- 13b sweep engine
    double dU = NA, dD = NA;
    for (double x : {I.pdh[i], I.pwh[i], I.htfSH[i]})
      if (!na(x) && x > c) dU = na(dU) ? x : min(dU, x);
    for (double x : {I.pdl[i], I.pwl[i], I.htfSL[i]})
      if (!na(x) && x < c) dD = na(dD) ? x : max(dD, x);
    A.track(bm >= 1140, h, l);
    Lo.track(bm >= 120 && bm < 300, h, l);
    N.track(bm >= 510 && bm < 720, h, l);
    int sw = 0;
    sw = mergeD(sw, A.sweep(h, l));
    sw = mergeD(sw, Lo.sweep(h, l));
    sw = mergeD(sw, N.sweep(h, l));
    if (sw == 2) sw = 0;
    double ph5 = I.ph5[i], pl5 = I.pl5[i];
    bool phC = !na(ph5) && (na(I.ph5[i - 1]) || ph5 != I.ph5[i - 1]),
         plC = !na(pl5) && (na(I.pl5[i - 1]) || pl5 != I.pl5[i - 1]);
    bool gBu = l > b.h[i - 2], gBe = h < b.l[i - 2];
    bool swL = false, swS = false;
    double swDist = NA;
    double swRet = NA;
    if (p.useSweep) {
      if (st == 1) {
        if ((sd == 1 && l < ext) || (sd == -1 && h > ext)) {
          ext = sd == 1 ? l : h;
          leg = sd == 1 ? h : l;
        }
        leg = sd == 1 ? max(leg, h) : min(leg, l);
        sb5++;
        if (sd == 1 && phC) bos = ph5;
        if (sd == -1 && plC) bos = pl5;
        if (sd == 1 && gBu) {
          fT = l;
          fB = b.h[i - 2];
        }
        if (sd == -1 && gBe) {
          fT = b.l[i - 2];
          fB = h;
        }
        bool hit = !na(bos) && (sd == 1 ? c > bos : c < bos);
        double bd = sd == 1 ? c - o : o - c;
        if (hit && (p.swDisp == 0 || bd >= p.swDisp * atr)) {
          st = 2;
          sb5 = 0;
          bosBar = i;
          oT = sd == 1 ? ldH : luH;
          oB = sd == 1 ? ldL : luL;
          iT = iB = NA;
          if (sd == 1 && !na(bT) && c <= bT) bT = bB = NA;
          if (sd == -1 && !na(bB) && c >= bB) bT = bB = NA;
        } else if (sb5 > p.swWait5 * 2)
          st = 0;
      }
      bool fired = false;
      for (int k = b.m0[i]; k < b.m1[i]; k++) {
        double o1 = b.o1[k], h1 = b.h1[k], l1 = b.l1[k], c1 = b.c1[k], v1 = b.v1[k];
        double d1 = v1 * ((c1 - l1) - (h1 - c1)) / max(h1 - l1, 0.1);
        rH.push_back(h1);
        rL.push_back(l1);
        if (rH.size() > 5) {
          rH.pop_front();
          rL.pop_front();
        }
        bool nPH = false, nPL = false;
        if (rH.size() == 5) {
          if (rH[2] == *max_element(rH.begin(), rH.end())) {
            mPH = rH[2];
            nPH = true;
          }
          if (rL[2] == *min_element(rL.begin(), rL.end())) {
            mPL = rL[2];
            nPL = true;
          }
        }
        bool beG = !na(p2l) && h1 < p2l, buG = !na(p2h) && l1 > p2h;
        if (st >= 2 && !fired && i > bosBar) {
          if ((sd == 1 && l1 < ext) || (sd == -1 && h1 > ext))
            st = 0;
          else {
            if (sd == 1 && beG) {
              iT = p2l;
              iB = h1;
            }
            if (sd == -1 && buG) {
              iT = l1;
              iB = p2h;
            }
            bool tapNow = false;
            if (st == 2) {
              leg = sd == 1 ? max(leg, h1) : min(leg, l1);
              if (!na(iT) && ((sd == 1 && c1 > iT) || (sd == -1 && c1 < iB))) iT = iB = NA;
              double eqv = (ext + leg) / 2;
              double lim = p.swNeedOTE ? leg - (leg - ext) * 0.618 : eqv;
              auto ovl = [&](double t, double q2) {
                return !na(t) && !na(q2) && h1 >= min(t, q2) && l1 <= max(t, q2);
              };
              auto pdk = [&](double t, double q2) {
                double m = (t + q2) / 2;
                return !p.swNeedPD || (sd == 1 ? m <= eqv : m >= eqv);
              };
              bool deep = !p.swNeedOTE || (sd == 1 ? l1 <= lim : h1 >= lim);
              int nm = 0;
              if (ovl(fT, fB) && pdk(fT, fB)) nm |= 1;
              if (!p.swFVGonly) {
                if (ovl(oT, oB) && pdk(oT, oB)) nm |= 2;
                if (ovl(bT, bB) && pdk(bT, bB)) nm |= 4;
                if (sd == 1 ? l1 <= eqv : h1 >= eqv) nm |= 8;
              }
              if (nm && deep) {
                st = 3;
                tapN = 0;
                tapExt = sd == 1 ? l1 : h1;
                cvd = d1;
                bos1 = sd == 1 ? mPH : mPL;
                tapNow = true;
              }
            }
            if (st == 3 && !tapNow) {
              tapN++;
              tapExt = sd == 1 ? min(tapExt, l1) : max(tapExt, h1);
              cvd += d1;
              if (sd == 1 && nPH) bos1 = mPH;
              if (sd == -1 && nPL) bos1 = mPL;
              double r1 = na(p1h) ? 0 : p1h - p1l;
              bool cIF = !na(iT) && (sd == 1 ? c1 > iT : c1 < iB);
              bool cB = !na(bos1) && !na(p1c) && (sd == 1 ? (c1 > bos1 && p1c <= bos1) : (c1 < bos1 && p1c >= bos1));
              bool c79 = r1 > 0 && (sd == 1 ? (c1 > o1 && p1c < p1o && c1 >= p1l + p.swExt79 * r1)
                                            : (c1 < o1 && p1c > p1o && c1 <= p1h - p.swExt79 * r1));
              if (cIF || cB || c79) {
                bool fo = !p.swDelta || v1 <= 0 || (sd == 1 ? (cvd > 0 && d1 > 0) : (cvd < 0 && d1 < 0));
                if (fo) { fired = true; }
              }
              if (!fired && tapN > p.swWait1) st = 2;
            }
          }
        }
        p2h = p1h;
        p2l = p1l;
        p1h = h1;
        p1l = l1;
        p1o = o1;
        p1c = c1;
      }
      if (fired && st == 3) {
        double sl = (p.swSLsweep ? ext : tapExt) - sd * p.swBuf * atr;
        double ds = sd == 1 ? c - sl : sl - c;
        if (ds > 0) {
          ds = max(ds, p.swMinStop * atr);
          double dr = sd == 1 ? dU : dD;
          bool rm = !p.swDraw || (!na(dr) && fabs(dr - c) >= ds * p.swRoom);
          if (rm) {
            swL = sd == 1;
            swS = sd == -1;
            swDist = ds;
            swRet = (leg - tapExt) / (leg - ext);
          } else
            st = 0;
        } else
          st = 0;
      }
      if (st == 2 && i > bosBar) {
        if (sd == 1 && gBu) {
          fT = l;
          fB = b.h[i - 2];
        }
        if (sd == -1 && gBe) {
          fT = b.l[i - 2];
          fB = h;
        }
      }
      if ((st == 2 || st == 3) && i > bosBar) {
        sb5++;
        if (sb5 > p.swWait5) st = 0;
      }
      if (sw != 0 && q.dir == 0) {
        bool bi = !p.swBias || I.bias[i] == sw;
        if (bi && (st == 0 || sw != sd)) {
          st = 1;
          sd = sw;
          ext = sd == 1 ? l : h;
          leg = sd == 1 ? h : l;
          bos = sd == 1 ? ph5 : pl5;
          bT = sd == 1 ? luH : ldH;
          bB = sd == 1 ? luL : ldL;
          fT = fB = oT = oB = iT = iB = NA;
          sb5 = 0;
        }
      }
    }
    if (c > o) {
      luH = h;
      luL = l;
    } else if (c < o) {
      ldH = h;
      ldL = l;
    }
    bool isL = swL && !baseL, isS = swS && !baseS;
    bool sigL = baseL || isL, sigS = baseS || isS;
    // ---- 14 stops, targets, size
    double as = atr * p.stopAtr, ms = c * p.minStopPct / 100;
    double sDL = isL ? max(swDist, ms) : max(as, ms), sDS = isS ? max(swDist, ms) : max(as, ms);
    double tDL = sDL * (isL ? p.swRR : p.rr), tDS = sDS * (isS ? p.swRR : p.rr);
    if (isL && p.swTpDraw && !na(dU) && dU - c - atr * 0.1 > tDL) tDL = dU - c - atr * 0.1;
    if (isS && p.swTpDraw && !na(dD) && c - dD - atr * 0.1 > tDS) tDS = c - dD - atr * 0.1;
    if (p.xStop && xsL) {
      if (!na(xsL[i])) tDL *= max(xsL[i], ms) / sDL, sDL = max(xsL[i], ms);
      if (!na(xsS[i])) tDS *= max(xsS[i], ms) / sDS, sDS = max(xsS[i], ms);
    }
    if (p.xTarget && xtL) {
      if (!na(xtL[i])) tDL = xtL[i];
      if (!na(xtS[i])) tDS = xtS[i];
    }
    double minT = p.costRef > 0 ? 3.2 * c / p.costRef : 3.2;
    bool cOL = tDL >= minT, cOS = tDS >= minT;
    if (p.lucid && na(liveBase) && i >= p.lucStartBar) liveBase = equity - p.syncProfit;
    bool live = !na(liveBase);
    double szEq = p.research ? cap : live ? cap + (equity - liveBase) : equity;
    eqPeak = max(eqPeak, equity);
    double ddp = (eqPeak - equity) / eqPeak * 100;
    double ddm = (p.research || live) ? 1 : (p.ddGuard > 0 && ddp >= p.ddGuard) ? p.ddMult : 1;
    double sr = cur == 1 ? p.riskAsia : cur == 2 ? p.riskLondon : p.riskNY;
    double rc = szEq * p.riskPct / 100 * ddm * sr;
    double mq = szEq * 3 / (c * 10);
    auto qf = [&](double sdx, bool isw) { return floor(min(rc * (isw ? p.swRisk : 1) / (sdx * 10 + 4), mq)); };
    double qL = qf(sDL, isL), qS = qf(sDS, isS);
    double dc = (cur == 1 ? p.capAsia : cur == 2 ? p.capLondon : p.capDay) + (I.adx[i] >= p.strongAdx ? p.bonus : 0);
    bool dlh =
        !p.research && !na(dayStartEq) &&
        (live ? equity - dayStartEq <= -cap * p.maxDayLoss / 100 : equity <= dayStartEq * (1 - p.maxDayLoss / 100));
    if (p.dump) {
      sigBits[i] = pL + 2 * vL + 4 * zL + 8 * pS + 16 * vS + 32 * zS + 64 * swL + 128 * swS;
      sigStop[i] = swL || swS ? max(swDist, ms) : max(as, ms);
      if (swL || swS) st = 0;
      continue;
    }
    // ---- 15 trade state
    if (q.dir && sdir == 0) {
      sdir = q.dir;
      entryPx = q.px;
      entryBar = signalBar < 0 ? i : signalBar;
      mfe = 0;
      hiS = loS = entryPx;
    }
    if (q.dir && sdir && i > entryBar) {
      if (sdir == 1) {
        hiS = max(hiS, h);
        mfe = max(mfe, hiS - entryPx);
      } else {
        loS = min(loS, l);
        mfe = max(mfe, entryPx - loS);
      }
    }
    if (!q.dir && sdir) {
      sdir = 0;
      entryPx = aStop = aTp = NA;
      mfe = 0;
    }
    if (closedNew) {
      lastExitBar = closedBar;
      lastLoss = closedPnl < 0;
      lossStreak = closedPnl < 0 ? lossStreak + 1 : 0;
    }
    // ---- 17 exits
    bool closeNow = false;
    if (q.dir && (flatZone || holFlat || nFlat || (p.maxBars > 0 && i - q.bar >= p.maxBars)))
      closeNow = true;
    else if (q.dir && !na(aStop)) {
      int d = q.dir;
      double s = entryPx - d * aStop;
      if ((q.eng == 5 ? p.oteBE > 0 : p.useBE) && mfe >= aStop * (q.eng == 5 ? p.oteBE : p.beR)) {
        double z = entryPx + d * max(p.beExtra, aStop * p.beLock);
        s = d == 1 ? max(s, z) : min(s, z);
      }
      if ((q.eng != 5 || p.oteTrail > 0) && p.useTrail && mfe >= aStop * p.trailAct) {
        double z = d == 1 ? hiS - atr * p.trailAtr : loS + atr * p.trailAtr;
        s = d == 1 ? max(s, z) : min(s, z);
      }
      q.st = s;
      q.lim = entryPx + d * aTp;
    }
    // ---- 18 Lucid + entries
    bool cool = i - lastExitBar >= (lastLoss ? p.cooldown : 1);
    if (!lStarted && i >= p.lucStartBar) {
      lStarted = true;
      lInit = equity - p.syncProfit;
      lEod = max(equity, lInit + p.syncPeak);
      lPeak = lEod;
      lDay = equity;
      lBest = p.syncBest;
      lTD = (int)p.syncDays;
      sprintOff = false;
      passed = false;
    } else if (dayRoll && i) {
      double cd = equity - lDay;
      lBest = max(lBest, cd);
      lEod = max(lEod, equity);
      if (lStarted) lTD++;
      lDay = equity;
    }
    lPeak = max(lPeak, equity);
    double floorv = (lEod - p.lucLoss >= lInit + p.lucLock) ? lInit + p.lucLock : lEod - p.lucLoss;
    bool lStop = p.lucid && equity - floorv <= p.lucBuffer;
    double room = equity - floorv;
    double lc = (equity - lInit >= 0 && lPeak - equity < p.lucDown) ? p.lucMax : p.lucBase;
    bool blkL = false, blkS = false;
    if (p.research) {
      qL = qL > 0 ? 1 : 0;
      qS = qS > 0 ? 1 : 0;
      lStop = false;
    } else if (p.lucid) {
      qL = qL > 0 ? lc : 0;
      qS = qS > 0 ? lc : 0;
      if (lStarted && lPeak - equity >= p.sprintAbort) sprintOff = true;
      bool spr = lStarted && lTD < p.sprintDays && !sprintOff;
      if (spr) {
        qL = qL > 0 ? min(p.sprintMax, max(1.0, floor(room * p.sprintPct / 100 / (sDL * 10)))) : 0;
        qS = qS > 0 ? min(p.sprintMax, max(1.0, floor(room * p.sprintPct / 100 / (sDS * 10)))) : 0;
      }
      double dr = p.lucDLL - p.lucDLLbuf + (equity - lDay);
      qL = min(qL, max(0.0, floor(dr / (sDL * 10))));
      qS = min(qS, max(0.0, floor(dr / (sDS * 10))));
      if (p.lucDayCap > 0) {
        double dn = equity - lDay, need = p.lucTarget - (equity - lInit), rem = p.lucDayCap - dn;
        bool go = p.goalCap && lStarted;
        double rL = go ? min(rem, max(need + 15, sDL * 10)) : rem, rS = go ? min(rem, max(need + 15, sDS * 10)) : rem;
        if (qL > 0 && rL > 0 && rL / (qL * 10) < sDL) qL = floor(rL / (sDL * 10));
        if (qS > 0 && rS > 0 && rS / (qS * 10) < sDS) qS = floor(rS / (sDS * 10));
        if (qL > 0) tDL = min(tDL, rL / (qL * 10));
        if (qS > 0) tDS = min(tDS, rS / (qS * 10));
        blkL = rL <= 0 || tDL < sDL;
        blkS = rS <= 0 || tDS < sDS;
      }
      double pr = equity - lInit;
      if (lStarted && p.stopPass && pr >= p.lucTarget && max(lBest, equity - lDay) <= pr * p.lucCons / 100)
        passed = true;
    }
    bool sun = p.skipSunday && b.dow[i] == 0;
    bool core = lossStreak < p.maxStreak && !holBlock && !lStop && !passed && !sun && q.dir == 0 && !flatZone &&
                cool && tradesToday < dc && !dlh && !nNo && i >= s0 && i < sE;
    if (p.maxStreak <= 0)
      core = !holBlock && !lStop && !passed && !sun && q.dir == 0 && !flatZone && cool && tradesToday < dc && !dlh &&
             !nNo && i >= s0 && i < sE;
    bool kz = (bm >= 120 && bm < 300) || (bm >= 510 && bm < 690) || (p.swKz3 && bm >= 810 && bm < 900);
    int mixL = pL + vL + zL, mixS = pS + vS + zS;
    bool okL = !p.skipMixed || mixL < 2, okS = !p.skipMixed || mixS < 2;
    // OTE as a filter on the old signals: how deep the pullback went inside the last leg
    ote.update(b, I, p, i, cur, dU, dD, vwap, A, Lo, N);
    if (p.filt > 0 && !isL && baseL) {
      double r = ote.depth(1, lr);
      if (na(r) || r < p.filtZoneLo || r > p.filtZoneHi) okL = false;
    }
    if (p.filt > 0 && !isS && baseS) {
      double r = ote.depth(-1, hr);
      if (na(r) || r < p.filtZoneLo || r > p.filtZoneHi) okS = false;
    }
    bool tkL =
             p.allowLong && !blkL && cOL && qL > 0 && sigL && !sigS && (isL ? (core && kz) : (core && sessOK && okL)),
         tkS = p.allowShort && !blkS && cOS && qS > 0 && sigS && !sigL &&
               (isS ? (core && kz) : (core && sessOK && okS));
    if (p.oteExcl) tkL = tkS = false;
    if (p.gate && gateL) tkL = tkL && gateL[i], tkS = tkS && gateS[i];
    if (closeNow) {
      closePos(i, c - q.dir * p.slip, flatZone ? 3 : (holFlat || nFlat) ? 4 : 5);
      closedNew = false;
      lastExitBar = i;
      lastLoss = closedPnl < 0;
      lossStreak = closedPnl < 0 ? lossStreak + 1 : 0;
      sdir = 0;
      entryPx = aStop = aTp = NA;
      mfe = 0;
      ote.ordOn = false;
    } else if (tkL || tkS) {
      int d = tkL ? 1 : -1;
      double sdx = tkL ? sDL : sDS, td = tkL ? tDL : tDS;
      aStop = sdx;
      aTp = td;
      signalBar = i;
      tradesToday++;
      q.dir = d;
      q.qty = tkL ? qL : qS;
      q.px = c + d * p.slip;
      q.bar = i;
      q.stopD = sdx;
      q.tpD = td;
      q.st = c - d * sdx;
      q.lim = c + d * td;
      bool sws = tkL ? isL : isS;
      q.eng = sws ? 4 : (d == 1 ? (pL ? 1 : vL ? 2 : 3) : (pS ? 1 : vS ? 2 : 3));
      q.extra = sws ? swRet : ote.depth(d, d == 1 ? lr : hr);
      if (sws) st = 0;
      ote.ordOn = false;
    } else if (p.ote) { // OTE order for the next bars (or a market entry on this close)
      bool can = core && !q.dir;
      auto sizer = [&](double ds, double &td) -> double {
        if (p.research) return 1;
        double q2 = qf(ds, false);
        if (!p.lucid) return q2;
        q2 = q2 > 0 ? lc : 0;
        if (lStarted && lTD < p.sprintDays && !sprintOff && q2 > 0)
          q2 = min(p.sprintMax, max(1.0, floor(room * p.sprintPct / 100 / (ds * 10))));
        q2 = min(q2, max(0.0, floor((p.lucDLL - p.lucDLLbuf + equity - lDay) / (ds * 10))));
        double need = p.lucTarget - (equity - lInit), rem = p.lucDayCap - (equity - lDay);
        double r2 = (p.goalCap && lStarted) ? min(rem, max(need + 15, ds * 10)) : rem;
        if (q2 > 0 && r2 > 0 && r2 / (q2 * 10) < ds) q2 = floor(r2 / (ds * 10));
        if (q2 <= 0 || r2 <= 0) return 0;
        td = min(td, r2 / (q2 * 10));
        return td < ds ? 0 : q2;
      };
      ote.place(b, I, p, i, can, kz, sessOK, sizer);
      if (ote.mkt) {
        int d = ote.ordDir;
        aStop = ote.ordStop;
        aTp = ote.ordTp;
        signalBar = i;
        tradesToday++;
        q.dir = d;
        q.qty = ote.ordQty;
        q.px = c + d * p.slip;
        q.bar = i;
        q.stopD = aStop;
        q.tpD = aTp;
        q.st = c - d * aStop;
        q.lim = c + d * aTp;
        q.eng = 5;
        q.extra = ote.ordExtra;
        ote.mkt = false;
        ote.ordOn = false;
        ote.used = true;
      }
    }
    if (p.evalStop && lStarted && !q.dir && !closeNow) {
      int oc = passed ? 1 : equity <= floorv ? 2 : lStop ? 3 : 0;
      if (oc) {
        eq[0] = oc;
        eq[1] = i;
        eq[2] = equity;
        break;
      }
    }
  }
}
static Ind gI;
static Bars gB;
extern "C" int setup(int n, const double *o, const double *h, const double *l, const double *c, const double *v,
                     const int *bm, const int *dow, const int *day, const int *week, const int *hol, const int *news,
                     const int *m0, const int *m1, int n1, const double *o1, const double *h1, const double *l1,
                     const double *c1, const double *v1) {
  gB = {n, o, h, l, c, v, bm, dow, day, week, hol, news, m0, m1, n1, o1, h1, l1, c1, v1};
  P p;
  gI = indicators(gB, p);
  return n;
}
extern "C" void gates(const unsigned char *l, const unsigned char *s, const double *sl, const double *ss, const double *tl,
                      const double *ts) {
  gateL = l, gateS = s, xsL = sl, xsS = ss, xtL = tl, xtS = ts;
}
extern "C" void signals(int *bits, double *stop) {
  copy(sigBits.begin(), sigBits.end(), bits);
  copy(sigStop.begin(), sigStop.end(), stop);
}
extern "C" int simulate(const char *args, double *out, int maxT, double *eqOut) {
  P p;
  stringstream ss(args);
  string kv;
  while (ss >> kv) {
    size_t e = kv.find('=');
    if (e == string::npos || !p.set(kv.substr(0, e), stod(kv.substr(e + 1)))) {
      fprintf(stderr, "bad param %s\n", kv.c_str());
      return -1;
    }
  }
  vector<Trade> t;
  vector<double> eq;
  run(gB, gI, p, t, eq);
  int k = min((int)t.size(), maxT);
  memcpy(out, t.data(), k * sizeof(Trade));
  if (eqOut) memcpy(eqOut, eq.data(), eq.size() * sizeof(double));
  return k;
}
