import test from "node:test";
import assert from "node:assert/strict";
import {
  parseCargoLock,
  computeDcfMath,
  computeHyperliquidTradeMath,
  computeXrplExecutionMath,
  computeVancomycinPk,
} from "../src/index.js";

test("parseCargoLock filters to crates.io sources only", () => {
  const lock = `
[[package]]
name = "tokio"
version = "1.38.0"
source = "registry+https://github.com/rust-lang/crates.io-index"

[[package]]
name = "internal-app"
version = "0.1.0"
`;
  const res = parseCargoLock(lock);
  assert.deepEqual(res.packages, [{ name: "tokio", version: "1.38.0" }]);
  assert.equal(res.skippedNonCratesIo, 1);
});

test("computeDcfMath returns EV-only when net debt is null and rejects hex years", () => {
  const evOnly = computeDcfMath({ fcfM: 1000, netDebtM: null, sharesM: 100 });
  assert.equal(evOnly.ok, true);
  assert.equal(evOnly.valuation.implied_share_price, null);
  assert.equal(computeDcfMath({ fcfM: 1000, sharesM: 100, years: "0x5" }).ok, false);
});

test("computeHyperliquidTradeMath matches exact isolated liquidation formula", () => {
  const long10 = computeHyperliquidTradeMath({
    markPx: 100, oraclePx: 100, maxLeverage: 20, funding1h: 0.0001,
    side: "long", notionalUsd: 10000, leverage: 10, holdHours: 24,
    bookLevels: [{ px: 100, sz: 200 }],
  });
  assert.equal(long10.isolated_liquidation_px, 92.30769);
  assert.equal(long10.est_funding_cost_usd, 24);
});

test("computeXrplExecutionMath solves optimal HYBRID_SPLIT and handles string reserves safely", () => {
  const res = computeXrplExecutionMath({
    amountIn: 100,
    pair: "XRP/USD",
    ammPool: { base: "XRP", quote: "USD", reserveBase: "1000", reserveQuote: "1000", feeBps: 0 },
    clobBids: [{ px: 0.90, sz: 20 }],
  });
  assert.equal(res.verdict, "HYBRID_SPLIT");
  assert.ok(Math.abs(res.amm_xls30.amount_out - 90.90909) < 0.01);
  assert.ok(res.hybrid_split.total_amount_out > 92.0);
});

test("computeVancomycinPk checks absolute AUC24 > 600 toxicity before AUC24/MIC efficacy", () => {
  const pk = computeVancomycinPk({
    ageYears: 55, sex: "male", weightKg: 80, heightCm: 178,
    scrMgDl: 1.0, doseMg: 1250, intervalHours: 12, infusionHours: 1.5, micMgL: 1.0,
  });
  assert.equal(pk.ok, true);
  assert.ok(pk.auc24_mic_ratio >= 400 && pk.auc24_mic_ratio <= 600);
  assert.equal(pk.target_status, "IN_TARGET_400_600");

  // High AUC24 (> 600) with MIC=2 gives AUC/MIC ~469, but MUST be flagged nephrotoxic
  const toxic = computeVancomycinPk({
    ageYears: 55, sex: "male", weightKg: 80, heightCm: 178,
    scrMgDl: 1.0, doseMg: 2000, intervalHours: 12, infusionHours: 1.5, micMgL: 2.0,
  });
  assert.equal(toxic.ok, true);
  assert.ok(toxic.auc24_mg_h_l > 600);
  assert.equal(toxic.target_status, "SUPRATHERAPEUTIC_NEPHROTOXIC_RISK");
});
