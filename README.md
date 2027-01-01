# `@neuroboy-ai/verifiers`

Zero-dependency, deterministic math & parser verifiers built so AI coding, finance, quant, and clinical agents **never hallucinate arithmetic**.

> **Want these verifiers wired directly to live SEC EDGAR XBRL, Hyperliquid L2, XRPL Mainnet, OSV.dev/RustSec & OpenFDA in any AI harness (Codex, Claude Code, Cursor, VS Code, Windsurf, Gemini CLI)?**
> Connect the free hosted MCP server (32 live tools, zero API key):
> ```bash
> claude mcp add --transport http neuroboy https://neuroboy.ai/mcp
> ```
> Docs: https://neuroboy.ai/mcp-guide · Interactive tools: https://neuroboy.ai/tools

---

## Included Deterministic Verifiers

| Function | Vertical | What It Verifies |
| :--- | :--- | :--- |
| `computeDcfMath` | **SEC XBRL Finance** | 2-stage DCF, Gordon Growth terminal value, EV/Equity bridge (EV-only if net debt unknown), optional unlevered FCFF interest adjustment, 3×3 WACC × terminal-growth sensitivity |
| `computeHyperliquidTradeMath` | **Hyperliquid / HIP-3 Quant** | L2 orderbook VWAP fill & slippage bps, exact isolated liquidation price (`/(1 ∓ MMR)`), base-tier margin checks (`≤ $1M`), oracle-priced funding carry |
| `computeXrplExecutionMath` | **XRPL Protocol / DeFi** | XLS-30 constant-product AMM vs native CLOB DEX execution quote + exact optimal `HYBRID_SPLIT` solver across book breakpoints & AMM marginal-price intersections |
| `parseCargoLock` | **Rust Security** | Line-based, ReDoS-free `Cargo.lock` parser that filters strictly to public `crates.io` sources (never leaking private/workspace/git crate names) |
| `computeVancomycinPk` | **Clinical PK** | Cockcroft-Gault CrCl (actual/ideal/adjusted body weight), Matzke elimination rate (`Ke`), half-life, steady-state peak/trough, and 24-hour AUC24/MIC target check (`400–600 mg·h/L`) |

## Quickstart

```js
import {
  computeDcfMath,
  computeHyperliquidTradeMath,
  computeXrplExecutionMath,
  parseCargoLock,
  computeVancomycinPk,
} from "@neuroboy-ai/verifiers";

const hl = computeHyperliquidTradeMath({
  markPx: 100,
  oraclePx: 100,
  maxLeverage: 20,
  funding1h: 0.0001,
  side: "long",
  notionalUsd: 10000,
  leverage: 10,
  holdHours: 24,
  bookLevels: [{ px: 100, sz: 200 }],
});
console.log(hl.isolated_liquidation_px); // 92.30769
```

## Run Tests

```bash
npm test
```

## Disclaimer
Deterministic calculation library for analytical, engineering, and educational use only — not financial, trading, or medical advice.

## License
MIT © [NEUROBOY](https://neuroboy.ai)
