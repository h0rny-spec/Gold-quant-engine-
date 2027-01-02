# Gold-quant-engine-

A gold futures (MGC) strategy for TradingView, automated to Tradovate through CrossTrade, for a Lucid 25K Flex prop
account.

**New here? Read `docs/HANDOFF.md` first.**

| Path | What it is |
|---|---|
| `pine/Gold_V11_0r_Live.pine` | **The script in use since Dec 21 2026**: V11.0r, sized from the real account balance (`Gold_V11_0r_Live.txt` is the same file) |
| `docs/HANDOFF.md`, `docs/LIVE_ALERT_CHECKLIST.md` | Where things stand, and how to set up the alert without mistakes |
| `pine/Gold_V12_0_Lucid.pine` | V12.0, not in use (Pine v6): regime engine, profit-lock ladder, Green-Day Guard, red-day protocol, account-anchored gates, Modules A/B/C (off until validated), V11.0r Parity Mode |
| `pine/Gold_V11_0r_Lucid.pine` | The V11.0r baseline, unchanged |
| `docs/V12_ARCHITECTURE.md` | Audit, architecture, quant rationale, recommended settings, acceptance criteria and validation protocol |
| `backtest/` | V11.0r's rules, the OTE setup and gold's own patterns on 22 years of real gold prices. Start with `backtest/PATTERNS.md`; how to rerun is in `backtest/README.md` |
| `validation/lucid_mc.py` | Trade-list report, Monte Carlo (30k paths, baseline/stress/severe), Lucid eval/funded simulation, A/B tests, walk-forward + PBO |

**Backtest result:** V11.0r, and V11.1 and V12.0 with the same rules, loses on 22 years of gold prices. See `backtest/PATTERNS.md`.
