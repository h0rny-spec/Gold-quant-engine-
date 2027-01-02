// OTE engine: the 5 slides as rules. Works in "side" prices: for shorts every price is flipped, so one code serves
// both.
struct OTE {
  bool ordOn = false, used = false, mkt = false;
  int ordDir = 0;
  double ordPx = 0, ordStop = 0, ordTp = 0, ordQty = 0, ordExtra = 0;
  struct Side {
    int s = 1;
    vector<int> ih, il;
    vector<double> ph, pl;
    bool act = false, prov = false, hl = false, used = false;
    int a = -1, b = -1, brk = -1, lastH = -1;
    double A = NA, B = NA, r0 = NA;
    double tapLo = NA;
  } S[2];
  int L = 2;
  const Bars *bp = nullptr;
  double H(int s, int i) const { return s > 0 ? bp->h[i] : -bp->l[i]; }
  double Lw(int s, int i) const { return s > 0 ? bp->l[i] : -bp->h[i]; }
  double C(int s, int i) const { return s * bp->c[i]; }
  double O(int s, int i) const { return s * bp->o[i]; }
  void init(const P &p) {
    S[0] = Side();
    S[1] = Side();
    S[0].s = 1;
    S[1].s = -1;
    L = (int)p.oteLen;
    ordOn = used = mkt = false;
  }
  double depth(int dir, double px) const {
    const Side &z = S[dir > 0 ? 0 : 1];
    if (!z.act || z.B <= z.A) return NA;
    return (z.B - px * z.s) / (z.B - z.A);
  }
  template <class SS>
  void update(const Bars &b, const Ind &, const P &p, int i, int, double, double, double, SS &, SS &, SS &) {
    bp = &b;
    if (used) {
      S[ordDir > 0 ? 0 : 1].used = true;
      used = false;
    }
    for (auto &z : S) {
      int s = z.s;
      int q = i - L;
      if (q - L < 0) continue;
      bool ph = true, pl = true;
      for (int k = 1; k <= L; k++) {
        if (H(s, q - k) > H(s, q) || H(s, q + k) >= H(s, q)) ph = false;
        if (Lw(s, q - k) < Lw(s, q) || Lw(s, q + k) <= Lw(s, q)) pl = false;
      }
      if (ph) {
        z.ih.push_back(q);
        z.ph.push_back(H(s, q));
      }
      if (pl) {
        z.il.push_back(q);
        z.pl.push_back(Lw(s, q));
      }
      if (z.act) {
        if (Lw(s, i) < z.A)
          z.act = false;
        else if (H(s, i) > z.B) {
          z.B = H(s, i);
          z.b = i;
        }
      }
      // a new higher high: the last confirmed swing high is broken (slide 2 and 3)
      if (!z.ih.empty() && z.ih.back() != z.lastH) {
        int h0 = z.ih.back();
        double H0 = z.ph.back();
        double x = p.oteCloseBrk ? C(s, i) : H(s, i);
        if (x > H0) {
          z.lastH = h0;
          int a = h0 + 1;
          for (int k = h0 + 1; k <= i; k++)
            if (Lw(s, k) < Lw(s, a)) a = k;
          double A = Lw(s, a), B = -1e18;
          int bb = i;
          for (int k = a; k <= i; k++)
            if (H(s, k) > B) {
              B = H(s, k);
              bb = k;
            }
          double L0 = NA;
          for (int k = (int)z.il.size() - 1; k >= 0; k--)
            if (z.il[k] < h0) {
              L0 = z.pl[k];
              break;
            }
          z.act = true;
          z.a = a;
          z.A = A;
          z.B = B;
          z.b = bb;
          z.brk = i;
          z.used = false;
          z.hl = !na(L0) && A > L0;
          z.r0 = na(L0) || H0 <= L0 ? NA : (H0 - A) / (H0 - L0);
          z.prov = z.hl && !na(z.r0) && z.r0 >= p.oteProveMin;
        }
      }
    }
  }
  template <class F>
  void place(const Bars &b, const Ind &I, const P &p, int i, bool can, bool kz, bool sessOK, F &sizer) {
    ordOn = false;
    mkt = false;
    if (!can) return;
    int w = (int)p.oteWin;
    int bm = b.bm[i];
    bool win = w == 0 ? sessOK : w == 1 ? kz : w == 2 ? (sessOK || kz) : w == 3 ? true : (bm >= 510 && bm < 660);
    if (!win) return;
    double atr = I.atr[i];
    double best = 1e18;
    for (auto &z : S) {
      int s = z.s;
      if (!z.act || z.used || (s > 0 && !p.allowLong) || (s < 0 && !p.allowShort)) continue;
      if (p.oteHH && !z.hl) continue;
      if (p.oteProve && !z.prov) continue;
      if (i - z.b > p.oteWait) continue;
      double R = z.B - z.A;
      if (R < p.oteMinLeg * atr) continue;
      bool gate = s > 0 ? I.cF[i] > I.cS[i] : I.cF[i] < I.cS[i];
      bool e5 = s > 0 ? I.ef[i] > I.es[i] : I.ef[i] < I.es[i];
      if (p.oteTrend == 1 && !gate) continue;
      if (p.oteTrend == 2 && !(gate && e5)) continue;
      if (p.oteTrend == -1 && gate) continue;
      if (p.oteBias && I.bias[i] != s) continue;
      double zt = z.B - p.oteLo * R, zb = z.B - p.oteHi * R;
      double ent = NA, gb = NA;
      double mn = 1e18;
      double disp = 0;
      if (p.oteFVG) {
        for (int j = i; j >= z.a + 2 && j >= 2; j--) {
          double g1 = Lw(s, j), g0 = H(s, j - 2);
          if (g1 > g0 && g1 - g0 >= 0.1 * atr) {
            double e = min(g1, zt);
            if (g1 >= zb && g0 <= zt && (p.oteEntry == 1 || mn > e)) {
              if (na(ent) || e > ent) {
                ent = e;
                gb = g0;
                disp = (C(s, j - 1) - O(s, j - 1)) / atr;
              }
            }
          }
          mn = min(mn, Lw(s, j));
        }
        if (na(ent)) continue;
        if (p.oteDisp > 0 && disp < p.oteDisp) continue;
      } else {
        ent = p.oteEntry == 2 ? z.B - 0.705 * R : zt;
        gb = zb;
        double m2 = 1e18;
        for (int k = z.b; k <= i; k++) m2 = min(m2, Lw(s, k));
        if (p.oteEntry != 1 && m2 <= ent) continue;
      }
      double cl = C(s, i), e2 = ent, sl;
      double low = 1e18;
      for (int k = z.b; k <= i; k++) low = min(low, Lw(s, k));
      if (p.oteEntry == 1) { // confirmation: the pullback tapped the zone and a candle closes back up through the
                             // last candle's high
        if (low > ent || !(cl > O(s, i) && cl > H(s, i - 1))) continue;
        e2 = cl;
        sl = p.oteStop == 2 ? z.A : low;
      } else {
        if (ent >= cl) continue;
        sl = p.oteStop == 0 ? min(gb, ent) : p.oteStop == 1 ? min(zb, gb) : z.A;
      }
      sl -= p.oteStopBuf * atr;
      double ds = max(e2 - sl, fabs(e2) * p.oteMinStopPct / 100);
      if (ds <= 0 || ds * 10 + 4 > p.oteRiskUsd || ds > p.oteMaxStop) continue;
      double maj = -1e18;
      for (int k = max(0, i - (int)p.oteLook); k < z.a; k++) maj = max(maj, H(s, k));
      double td = NA;
      if (p.oteTP == 1)
        td = ds * p.oteRR;
      else if (p.oteTP == 2)
        td = z.B - e2;
      else if (p.oteTP == 3) {
        if (maj > z.B) td = maj - e2;
      } else {
        auto tr = [&](double lv) {
          if (!na(lv) && lv > z.B) {
            double t = lv - e2;
            if (t >= ds * p.oteMinRR && (na(td) || t < td)) td = t;
          }
        };
        tr(maj);
        tr(s > 0 ? I.pdh[i] : -I.pdl[i]);
        tr(s > 0 ? I.pwh[i] : -I.pwl[i]);
        tr(s > 0 ? I.htfSH[i] : -I.htfSL[i]);
      }
      if (na(td) || td < ds * p.oteMinRR || td < 3.2) continue;
      td = min(td, ds * p.oteMaxRR);
      double qn = sizer(ds, td);
      if (qn <= 0) continue;
      double dist = cl - e2;
      if (dist < best) {
        best = dist;
        ordDir = s;
        ordPx = e2 * s;
        ordStop = ds;
        ordTp = td;
        ordQty = qn;
        ordExtra = z.r0;
        if (p.oteEntry == 1) {
          mkt = true;
          ordOn = false;
        } else {
          ordOn = true;
          mkt = false;
        }
      }
    }
  }
};
