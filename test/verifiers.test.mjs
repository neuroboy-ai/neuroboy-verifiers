import test from "node:test";
import assert from "node:assert/strict";
import {
  parseCargoLock,
  roundPrice,
  computeDcfMath,
  computeHyperliquidTradeMath,
  computeXrplExecutionMath,
  computeVancomycinPk,
} from "../src/index.js";

test("parseCargoLock filters to crates.io sources only and rejects non-string", () => {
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
  assert.throws(() => parseCargoLock(Buffer.from("x")), TypeError);
});

test("roundPrice matches Python half-up significant-digit golden vector", () => {
  assert.equal(roundPrice(0.1015625), 0.101563);
  assert.equal(roundPrice(92.3076923), 92.30769);
});

test("computeDcfMath returns EV-only when net debt is null and rejects overflow/hex", () => {
  const evOnly = computeDcfMath({ fcfM: 1000, netDebtM: null, sharesM: 100 });
  assert.equal(evOnly.ok, true);
  assert.equal(evOnly.valuation.implied_share_price, null);
  assert.equal(computeDcfMath({ fcfM: 1000, sharesM: 100, years: "0x5" }).ok, false);
  assert.equal(computeDcfMath({ fcfM: 1000, sharesM: 100, netDebtM: 1e308 }).ok, false);
  assert.equal(computeDcfMath({ fcfM: 1000, sharesM: 100, netDebtM: "bad" }).ok, false);
});

test("computeHyperliquidTradeMath sorts L2 book and matches exact isolated liquidation formula", () => {
  const long10 = computeHyperliquidTradeMath({
    markPx: 100, oraclePx: 100, maxLeverage: 20, funding1h: 0.0001,
    side: "long", notionalUsd: 10000, leverage: 10, holdHours: 24,
    bookLevels: [{ px: 105, sz: 200 }, { px: 100, sz: 200 }],
  });
  assert.equal(long10.vwap_fill_px, 100);
  assert.equal(long10.isolated_liquidation_px, 92.30769);
  assert.equal(long10.est_funding_cost_usd, 24);
});

test("computeXrplExecutionMath solves optimal HYBRID_SPLIT in O(N log N)", () => {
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

test("computeVancomycinPk checks toxicity first and rejects low absolute AUC24 at low MIC", () => {
  const pk = computeVancomycinPk({
    ageYears: 55, sex: "male", weightKg: 80, heightCm: 178,
    scrMgDl: 1.0, doseMg: 1250, intervalHours: 12, infusionHours: 1.5, micMgL: 1.0,
  });
  assert.equal(pk.ok, true);
  assert.equal(pk.target_status, "IN_TARGET_400_600");

  const toxic = computeVancomycinPk({
    ageYears: 55, sex: "male", weightKg: 80, heightCm: 178,
    scrMgDl: 1.0, doseMg: 2000, intervalHours: 12, infusionHours: 1.5, micMgL: 2.0,
  });
  assert.equal(toxic.target_status, "SUPRATHERAPEUTIC_NEPHROTOXIC_RISK");

  // Dose=1000 q24h with MIC=0.25 gives AUC24/MIC > 400 (~580) but absolute AUC24 < 400 (~145) -> SUBTHERAPEUTIC
  const lowAbs = computeVancomycinPk({
    ageYears: 30, sex: "male", weightKg: 80, heightCm: 180,
    scrMgDl: 0.8, doseMg: 1000, intervalHours: 24, infusionHours: 1.0, micMgL: 0.25,
  });
  assert.ok(lowAbs.auc24_mg_h_l < 400);
  assert.ok(lowAbs.auc24_mic_ratio > 400);
  assert.equal(lowAbs.target_status, "SUBTHERAPEUTIC");

  // Susceptible MIC=0.5 with therapeutic AUC24 in [400, 600] stays IN_TARGET_400_600
  const micHalf = computeVancomycinPk({
    ageYears: 55, sex: "male", weightKg: 80, heightCm: 178,
    scrMgDl: 1.0, doseMg: 1250, intervalHours: 12, infusionHours: 1.5, micMgL: 0.5,
  });
  assert.equal(micHalf.target_status, "IN_TARGET_400_600");
  assert.equal(
    computeHyperliquidTradeMath({
      markPx: 100, maxLeverage: 20, side: "long", notionalUsd: 1000, leverage: 5,
      bookLevels: Array.from({ length: 513 }, () => ({ px: 100, sz: 1 })),
    }).ok,
    false,
  );
});
