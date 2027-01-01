# `neuroboy-verifiers` (`PyPI` & `@neuroboy-ai/verifiers` on `npm`)

Zero-dependency, deterministic math and parser verifiers for **Python** and **Node.js**, built so AI coding, finance, quant, and clinical agents **never hallucinate arithmetic**.

> **Live interactive browser calculators & hosted 32-tool MCP server (zero API key):**
> - [All Interactive Calculators](https://neuroboy.ai/tools) · [H100 Benchmarks](https://neuroboy.ai/benchmarks) · [3D CAD & Vertical MCP Guide](https://neuroboy.ai/cad-mcp)
> - [SEC XBRL DCF Sensitivity Calculator](https://neuroboy.ai/tools/dcf-sensitivity)
> - [Hyperliquid Isolated Liquidation & L2 Slippage Simulator](https://neuroboy.ai/tools/hyperliquid-liquidation)
> - [XRPL XLS-30 AMM vs CLOB Hybrid Execution Simulator](https://neuroboy.ai/tools/xrpl-amm-simulator)
> - [Rust `Cargo.lock` OSV CVE Scanner](https://neuroboy.ai/tools/rust-cve-scanner)
> - [2020 IDSA Vancomycin AUC24/MIC PK Calculator](https://neuroboy.ai/tools/vancomycin-pk)

---

## Included Deterministic Verifiers

| Python / JS Function | Vertical | What It Verifies |
| :--- | :--- | :--- |
| `compute_dcf_math` / `computeDcfMath` | **SEC XBRL Finance** | 2-stage DCF, Gordon Growth terminal value, EV/Equity bridge (EV-only if net debt unknown), optional unlevered FCFF interest adjustment, 3x3 WACC x terminal-growth sensitivity |
| `compute_hyperliquid_trade_math` / `computeHyperliquidTradeMath` | **Hyperliquid / HIP-3 Quant** | L2 orderbook VWAP fill & slippage bps, exact isolated liquidation price (`/(1 -/+ MMR)`), base-tier margin checks (`<= $1M`), oracle-priced funding carry |
| `compute_xrpl_execution_math` / `computeXrplExecutionMath` | **XRPL Protocol / DeFi** | XLS-30 constant-product AMM vs native CLOB DEX execution quote + exact optimal `HYBRID_SPLIT` solver across book breakpoints & AMM marginal-price intersections |
| `parse_cargo_lock` / `parseCargoLock` | **Rust Security** | Line-based, ReDoS-free `Cargo.lock` parser that filters strictly to public `crates.io` sources (never leaking private/workspace/git crate names) |
| `compute_vancomycin_pk` / `computeVancomycinPk` | **Clinical PK** | Cockcroft-Gault CrCl (actual/ideal/adjusted body weight), Matzke elimination rate (`Ke`), half-life, steady-state peak/trough, and 24-hour AUC24/MIC target check (`400-600 mg*h/L`) |

## Install & Quickstart

### Python (`PyPI`, zero dependencies)
```bash
pip install neuroboy-verifiers
```
```python
from neuroboy_verifiers import compute_hyperliquid_trade_math

hl = compute_hyperliquid_trade_math(
    mark_px=100,
    oracle_px=100,
    max_leverage=20,
    funding_1h=0.0001,
    side="long",
    notional_usd=10000,
    leverage=10,
    hold_hours=24,
    book_levels=[{"px": 100, "sz": 200}],
)
print(hl["isolated_liquidation_px"])  # 92.30769
```

### Node.js (`npm`, zero dependencies)
```bash
npm install @neuroboy-ai/verifiers
```
```js
import { computeHyperliquidTradeMath } from "@neuroboy-ai/verifiers";
```

## Run Tests
```bash
PYTHONPATH=python python3 -m unittest discover -s tests -v
npm test
```

## Disclaimer
Deterministic calculation library for analytical, engineering, and educational use only, not financial, trading, or medical advice.

## License
MIT © [NEUROBOY](https://neuroboy.ai)
