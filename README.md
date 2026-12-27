# Gold-quant-engine-

A gold futures (MGC) strategy for TradingView, automated to Tradovate through CrossTrade, for a Lucid 25K Flex prop
account.

| Path | What it is |
|---|---|
| `pine/Gold_V12_0_Lucid.pine` | **V12.0** (Pine v6): regime engine, profit-lock ladder, Green-Day Guard, red-day protocol, account-anchored gates, Modules A/B/C (off until validated), V11.0r Parity Mode |
| `pine/Gold_V11_0r_Lucid.pine` | The V11.0r baseline, unchanged |
| `docs/V12_ARCHITECTURE.md` | Audit, architecture, quant rationale, recommended settings, acceptance criteria and validation protocol |
| `backtest/` | V11.0r's rules, the OTE setup and gold's own patterns on 22 years of real gold prices. Start with `backtest/PATTERNS.md`; how to rerun is in `backtest/README.md` |
| `validation/lucid_mc.py` | Trade-list report, Monte Carlo (30k paths, baseline/stress/severe), Lucid eval/funded simulation, A/B tests, walk-forward + PBO |

**V12.0 is not backtested yet.** Validate it with `docs/V12_ARCHITECTURE.md` section 6 before using it with real money.
