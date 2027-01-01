/**
 * @neuroboy-ai/verifiers — Zero-dependency deterministic verifiers for AI agents.
 * MIT License — https://neuroboy.ai/mcp-guide
 */

const DECIMAL_STR_RE = /^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/;
const CRATE_NAME_RE = /^[A-Za-z0-9_-]{1,64}$/;
const CRATE_VER_RE = /^[0-9A-Za-z._+-]{1,40}$/;
const CRATES_IO_SOURCE = "registry+https://github.com/rust-lang/crates.io-index";

export function strictNum(v) {
  if (typeof v === "number") return Number.isFinite(v) ? v : NaN;
  if (typeof v === "string") {
    const s = v.trim();
    if (!DECIMAL_STR_RE.test(s)) return NaN;
    const n = Number(s);
    return Number.isFinite(n) ? n : NaN;
  }
  return NaN;
}

function roundPrice(v) {
  if (!Number.isFinite(v)) return null;
  const abs = Math.abs(v);
  if (abs === 0) return 0;
  if (abs >= 1) return Math.round(v * 1e5) / 1e5;
  return Number(v.toPrecision(6));
}

export function parseCargoLock(rawText, maxPackages = 200) {
  const txt = String(rawText || "");
  if (!txt.trim()) return { packages: [], truncated: false, skippedNonCratesIo: 0, skippedInvalid: 0 };
  const bounded = txt.slice(0, 131072);
  const lines = bounded.split(/\r?\n/);
  const seen = new Set();
  const packages = [];
  let truncated = txt.length > 131072;
  let skippedNonCratesIo = 0;
  let skippedInvalid = 0;
  let inPkg = false;
  let curName = "";
  let curVer = "";
  let curSource = "";
  const flush = () => {
    if (curName || curVer) {
      if (curSource !== CRATES_IO_SOURCE) {
        skippedNonCratesIo++;
      } else if (!CRATE_NAME_RE.test(curName) || !CRATE_VER_RE.test(curVer)) {
        skippedInvalid++;
      } else {
        const key = `${curName}@${curVer}`;
        if (!seen.has(key)) {
          if (packages.length >= maxPackages) {
            truncated = true;
          } else {
            seen.add(key);
            packages.push({ name: curName, version: curVer });
          }
        }
      }
    }
    curName = "";
    curVer = "";
    curSource = "";
  };
  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (line === "[[package]]") {
      if (inPkg) flush();
      inPkg = true;
      continue;
    }
    if (!inPkg) continue;
    if (line.startsWith("[")) {
      flush();
      inPkg = false;
      continue;
    }
    if (line.startsWith("name = ")) {
      const v = line.slice(7).trim();
      if (v.startsWith('"') && v.endsWith('"') && v.length >= 2) curName = v.slice(1, -1);
    } else if (line.startsWith("version = ")) {
      const v = line.slice(10).trim();
      if (v.startsWith('"') && v.endsWith('"') && v.length >= 2) curVer = v.slice(1, -1);
    } else if (line.startsWith("source = ")) {
      const v = line.slice(9).trim();
      if (v.startsWith('"') && v.endsWith('"') && v.length >= 2) curSource = v.slice(1, -1);
    }
  }
  if (inPkg) flush();
  return { packages, truncated, skippedNonCratesIo, skippedInvalid };
}

export function computeDcfMath({ fcfM, netDebtM = null, sharesM, spotPrice = null, waccPct = 9.5, growthPct = 12.0, terminalGrowthPct = 3.0, years = 5, interestExpenseM = null, taxRatePct = 21.0 }) {
  const fcf = strictNum(fcfM);
  const hasNetDebt = netDebtM !== null && netDebtM !== undefined && Number.isFinite(strictNum(netDebtM));
  const nd = hasNetDebt ? strictNum(netDebtM) : null;
  const sh = strictNum(sharesM);
  const wacc = strictNum(waccPct);
  const g = strictNum(growthPct);
  const tg = strictNum(terminalGrowthPct);
  const n = strictNum(years);
  if (!Number.isFinite(fcf) || fcf <= 0 || fcf > 1e12) return { ok: false, error: "Positive finite base FCF (<= 1e12) is required" };
  if (!Number.isFinite(sh) || sh <= 0 || sh > 1e12) return { ok: false, error: "Positive finite share count is required" };
  if (!Number.isFinite(wacc) || wacc < 3 || wacc > 25) return { ok: false, error: "wacc_pct must be between 3 and 25" };
  if (!Number.isFinite(g) || g < -30 || g > 50) return { ok: false, error: "fcf_growth_pct must be between -30 and 50" };
  if (!Number.isFinite(tg) || tg < -2 || tg > 8) return { ok: false, error: "terminal_growth_pct must be between -2 and 8" };
  if (wacc - tg < 0.5) return { ok: false, error: "wacc_pct must exceed terminal_growth_pct by at least 0.5%" };
  if (!Number.isInteger(n) || n < 3 || n > 10) return { ok: false, error: "years must be an integer between 3 and 10" };

  let baseCashFlow = fcf;
  let cashFlowBasis = "levered_fcf_proxy_ocf_minus_capex";
  if (interestExpenseM !== null && interestExpenseM !== undefined) {
    const intExp = strictNum(interestExpenseM);
    const tax = strictNum(taxRatePct);
    if (!Number.isFinite(intExp) || intExp < 0 || !Number.isFinite(tax) || tax < 0 || tax > 60) {
      return { ok: false, error: "interest_expense_m must be >= 0 and tax_rate_pct must be 0..60" };
    }
    baseCashFlow = fcf + intExp * (1 - tax / 100);
    cashFlowBasis = "unlevered_fcff_adjusted";
  }

  const evalCase = (wPct, gPct, tgPct) => {
    const w = wPct / 100;
    const gr = gPct / 100;
    const tgr = tgPct / 100;
    let pvFcf = 0;
    let projFcf = baseCashFlow;
    const schedule = [];
    for (let yr = 1; yr <= n; yr++) {
      projFcf *= (1 + gr);
      const pv = projFcf / Math.pow(1 + w, yr);
      pvFcf += pv;
      schedule.push({ year: yr, fcf_m: Math.round(projFcf * 10) / 10, pv_m: Math.round(pv * 10) / 10 });
    }
    const terminalValue = (projFcf * (1 + tgr)) / (w - tgr);
    const pvTerminal = terminalValue / Math.pow(1 + w, n);
    const evM = pvFcf + pvTerminal;
    const eqM = hasNetDebt ? (evM - nd) : null;
    const impliedPx = hasNetDebt ? (eqM / sh) : null;
    return { pvFcf, terminalValue, pvTerminal, evM, eqM, impliedPx, schedule };
  };

  const base = evalCase(wacc, g, tg);
  if (!Number.isFinite(base.evM) || !Number.isFinite(base.terminalValue) || (hasNetDebt && !Number.isFinite(base.impliedPx))) {
    return { ok: false, error: "Valuation overflowed finite numeric bounds" };
  }
  const spotRaw = spotPrice !== null && spotPrice !== undefined ? strictNum(spotPrice) : NaN;
  const spot = Number.isFinite(spotRaw) && spotRaw > 0 ? spotRaw : null;
  const upsidePct = (spot && hasNetDebt && Number.isFinite(base.impliedPx))
    ? Math.round(((base.impliedPx - spot) / spot) * 10000) / 100
    : null;

  const waccSteps = [wacc - 1, wacc, wacc + 1].filter((x) => x >= 3 && x <= 25);
  const tgSteps = [tg - 0.5, tg, tg + 0.5].filter((x) => x >= -2 && x <= 8);
  const sensitivity = waccSteps.map((wVal) => ({
    wacc_pct: Math.round(wVal * 100) / 100,
    cases: tgSteps.map((tVal) => {
      if (wVal - tVal < 0.5) return { terminal_growth_pct: Math.round(tVal * 100) / 100, enterprise_value_m: null, implied_share_price: null };
      const c = evalCase(wVal, g, tVal);
      return {
        terminal_growth_pct: Math.round(tVal * 100) / 100,
        enterprise_value_m: Number.isFinite(c.evM) ? Math.round(c.evM * 10) / 10 : null,
        implied_share_price: hasNetDebt && Number.isFinite(c.impliedPx) ? Math.round(c.impliedPx * 100) / 100 : null,
      };
    }),
  }));

  return {
    ok: true,
    cash_flow_basis: cashFlowBasis,
    assumptions: { wacc_pct: wacc, fcf_growth_pct: g, terminal_growth_pct: tg, years: n },
    valuation: {
      base_fcf_m: Math.round(baseCashFlow * 10) / 10,
      net_debt_m: hasNetDebt ? Math.round(nd * 10) / 10 : null,
      shares_m: Math.round(sh * 10) / 10,
      pv_of_fcfs_m: Math.round(base.pvFcf * 10) / 10,
      terminal_value_m: Math.round(base.terminalValue * 10) / 10,
      pv_of_terminal_value_m: Math.round(base.pvTerminal * 10) / 10,
      enterprise_value_m: Math.round(base.evM * 10) / 10,
      equity_value_m: hasNetDebt ? Math.round(base.eqM * 10) / 10 : null,
      implied_share_price: hasNetDebt ? Math.round(base.impliedPx * 100) / 100 : null,
      spot_price: spot ? Math.round(spot * 100) / 100 : null,
      upside_downside_pct: upsidePct,
    },
    projected_fcfs: base.schedule,
    sensitivity_grid: sensitivity,
  };
}

export function computeHyperliquidTradeMath({ markPx, oraclePx = null, maxLeverage, funding1h = 0, side, notionalUsd, leverage, holdHours = 24, bookLevels = [], midPx = null, l2Unavailable = false }) {
  const s = typeof side === "string" ? side.trim().toLowerCase() : "";
  if (s !== "long" && s !== "short") return { ok: false, error: "side must be 'long' or 'short'" };
  const mark = strictNum(markPx);
  const oracle = oraclePx !== null && oraclePx !== undefined && Number.isFinite(strictNum(oraclePx)) && strictNum(oraclePx) > 0
    ? strictNum(oraclePx)
    : mark;
  const maxLev = strictNum(maxLeverage);
  const ntl = strictNum(notionalUsd);
  const lev = strictNum(leverage);
  const hrs = strictNum(holdHours);
  if (!Number.isFinite(mark) || mark <= 0) return { ok: false, error: "Invalid mark price" };
  if (!Number.isFinite(maxLev) || maxLev < 1) return { ok: false, error: "maxLeverage must be >= 1" };
  if (!Number.isFinite(ntl) || ntl <= 0 || ntl > 1e6) return { ok: false, error: "notional_usd must be between 0 and 1,000,000 (base tier)" };
  if (!Number.isFinite(lev) || lev < 1 || lev > maxLev) return { ok: false, error: `leverage must be between 1 and ${maxLev}` };
  if (!Number.isFinite(hrs) || hrs <= 0 || hrs > 8760) return { ok: false, error: "hold_hours must be between 1 and 8760" };

  const levels = Array.isArray(bookLevels) ? bookLevels : [];
  const bookMissing = l2Unavailable || levels.length === 0;
  let remUsd = ntl;
  let filledUsd = 0;
  let filledCoins = 0;
  if (!bookMissing) {
    for (const lvl of levels) {
      const px = strictNum(lvl?.px);
      const sz = strictNum(lvl?.sz);
      if (!Number.isFinite(px) || px <= 0 || !Number.isFinite(sz) || sz <= 0) continue;
      const takeUsd = Math.min(remUsd, px * sz);
      filledUsd += takeUsd;
      filledCoins += takeUsd / px;
      remUsd -= takeUsd;
      if (remUsd <= 1e-6) break;
    }
  }
  const hasAnyFill = !bookMissing && filledCoins > 0;
  const isFullFill = hasAnyFill && remUsd <= 1e-6;
  const fillCoveragePct = hasAnyFill ? Math.round((filledUsd / ntl) * 10000) / 100 : 0;
  const vwapFillPx = hasAnyFill ? (filledUsd / filledCoins) : null;
  const refPx = Number.isFinite(strictNum(midPx)) && strictNum(midPx) > 0 ? strictNum(midPx) : mark;
  const slippageBps = hasAnyFill
    ? Math.round(((s === "long" ? (vwapFillPx - refPx) : (refPx - vwapFillPx)) / refPx) * 1000000) / 100
    : null;

  const entryRef = hasAnyFill ? vwapFillPx : mark;
  const dir = s === "long" ? 1 : -1;
  const mmr = 1 / (2 * maxLev);
  const liqDistanceFrac = (1 / lev - mmr) / (1 - dir * mmr);
  const liquidationPx = Math.max(0, entryRef * (1 - dir * liqDistanceFrac));
  const liqBufferPct = Math.round((Math.abs(liquidationPx - entryRef) / entryRef) * 10000) / 100;
  const f1h = Number.isFinite(strictNum(funding1h)) ? strictNum(funding1h) : 0;
  const estFundingCostUsd = f1h * (ntl / entryRef) * oracle * hrs * dir;

  return {
    ok: true,
    side: s,
    notional_usd: Math.round(ntl * 100) / 100,
    leverage: lev,
    max_leverage: maxLev,
    mark_px: roundPrice(mark),
    oracle_px: roundPrice(oracle),
    l2_unavailable: bookMissing,
    vwap_fill_px: vwapFillPx !== null ? roundPrice(vwapFillPx) : null,
    slippage_bps: slippageBps,
    l2_fill_coverage_pct: fillCoveragePct,
    full_fill: isFullFill,
    initial_margin_usd: Math.round((ntl / lev) * 100) / 100,
    maintenance_margin_rate_pct: Math.round(mmr * 10000) / 100,
    maintenance_margin_usd: Math.round((ntl * mmr) * 100) / 100,
    isolated_liquidation_px: roundPrice(liquidationPx),
    liquidation_buffer_pct: liqBufferPct,
    est_funding_cost_usd: Math.round(estFundingCostUsd * 100) / 100,
  };
}

export function computeXrplExecutionMath({ amountIn, ammPool = null, clobBids = [], pair = "" }) {
  const amtIn = strictNum(amountIn);
  if (!Number.isFinite(amtIn) || amtIn <= 0 || amtIn > 1e12) {
    return { ok: false, error: "amount_in must be a positive finite number <= 1e12" };
  }
  const rBase = ammPool ? strictNum(ammPool.reserveBase) : NaN;
  const rQuote = ammPool ? strictNum(ammPool.reserveQuote) : NaN;
  const hasPool = Number.isFinite(rBase) && rBase > 0 && Number.isFinite(rQuote) && rQuote > 0;
  const feeBps = ammPool && Number.isFinite(strictNum(ammPool.feeBps)) && strictNum(ammPool.feeBps) >= 0
    ? strictNum(ammPool.feeBps)
    : 0;
  const feeMult = Math.max(0, 1 - feeBps / 10000);

  const ammOutputFor = (xIn) => {
    if (!hasPool || xIn <= 0) return 0;
    const effIn = xIn * feeMult;
    return (rQuote * effIn) / (rBase + effIn);
  };

  let ammQuote = null;
  let ammOutRaw = 0;
  if (hasPool) {
    const spotPx = rQuote / rBase;
    ammOutRaw = ammOutputFor(amtIn);
    const effPx = ammOutRaw / amtIn;
    ammQuote = {
      amount_out: roundPrice(ammOutRaw),
      effective_price: roundPrice(effPx),
      spot_price: roundPrice(spotPx),
      trading_fee_bps: feeBps,
      total_price_impact_bps: spotPx > 0 ? Math.round(((spotPx - effPx) / spotPx) * 1000000) / 100 : null,
    };
  }

  const cleanBids = (Array.isArray(clobBids) ? clobBids : [])
    .map((l) => ({ px: strictNum(l?.px), sz: strictNum(l?.sz) }))
    .filter((l) => Number.isFinite(l.px) && l.px > 0 && Number.isFinite(l.sz) && l.sz > 0)
    .sort((a, b) => b.px - a.px);

  let clobQuote = null;
  let clobOutRaw = 0;
  let clobFullFill = false;
  if (cleanBids.length > 0) {
    let rem = amtIn;
    let filledIn = 0;
    for (const lvl of cleanBids) {
      const take = Math.min(rem, lvl.sz);
      filledIn += take;
      clobOutRaw += take * lvl.px;
      rem -= take;
      if (rem <= 1e-9) break;
    }
    if (filledIn > 0) {
      clobFullFill = rem <= 1e-9;
      clobQuote = {
        amount_out: roundPrice(clobOutRaw),
        effective_price: roundPrice(clobOutRaw / filledIn),
        best_bid_price: roundPrice(cleanBids[0].px),
        fill_coverage_pct: Math.round((filledIn / amtIn) * 10000) / 100,
        full_fill: clobFullFill,
      };
    }
  }
  if (!ammQuote && !clobQuote) return { ok: false, error: "No AMM or CLOB liquidity available" };

  let hybridQuote = null;
  let hybridOutRaw = 0;
  if (ammQuote && clobQuote) {
    const candidates = [0];
    let cumSz = 0;
    for (const lvl of cleanBids) {
      const prevSz = cumSz;
      cumSz = Math.min(amtIn, cumSz + lvl.sz);
      candidates.push(cumSz);
      if (feeMult > 0 && lvl.px > 0) {
        const xAmmOpt = (Math.sqrt((rQuote * rBase * feeMult) / lvl.px) - rBase) / feeMult;
        const xClobOpt = amtIn - xAmmOpt;
        if (xClobOpt > prevSz && xClobOpt < cumSz) candidates.push(xClobOpt);
      }
      if (cumSz >= amtIn - 1e-9) break;
    }
    const clobOutAt = (xClob) => {
      let rem = xClob;
      let out = 0;
      for (const lvl of cleanBids) {
        const take = Math.min(rem, lvl.sz);
        out += take * lvl.px;
        rem -= take;
        if (rem <= 1e-9) break;
      }
      return out;
    };
    let bestClobIn = 0;
    let bestTotal = ammOutRaw;
    for (const cIn of candidates) {
      if (cIn < 0 || cIn > amtIn) continue;
      const tot = clobOutAt(cIn) + ammOutputFor(amtIn - cIn);
      if (tot > bestTotal) {
        bestTotal = tot;
        bestClobIn = cIn;
      }
    }
    if (bestClobIn > 1e-9 && bestClobIn < amtIn - 1e-9 && bestTotal > ammOutRaw && (!clobFullFill || bestTotal > clobOutRaw)) {
      hybridOutRaw = bestTotal;
      hybridQuote = {
        clob_amount_in: roundPrice(bestClobIn),
        amm_amount_in: roundPrice(amtIn - bestClobIn),
        total_amount_out: roundPrice(bestTotal),
        effective_price: roundPrice(bestTotal / amtIn),
      };
    }
  }

  let verdict = "AMM_ONLY";
  let advantageBps = null;
  if (ammQuote && clobQuote) {
    if (hybridQuote) {
      verdict = "HYBRID_SPLIT";
      const bestSingle = clobFullFill ? Math.max(ammOutRaw, clobOutRaw) : ammOutRaw;
      advantageBps = bestSingle > 0 ? Math.round(((hybridOutRaw - bestSingle) / bestSingle) * 1000000) / 100 : 0;
    } else if (!clobFullFill || ammOutRaw >= clobOutRaw) {
      verdict = "AMM_BETTER";
      advantageBps = clobFullFill && clobOutRaw > 0 ? Math.round(((ammOutRaw - clobOutRaw) / clobOutRaw) * 1000000) / 100 : null;
    } else {
      verdict = "CLOB_BETTER";
      advantageBps = ammOutRaw > 0 ? Math.round(((clobOutRaw - ammOutRaw) / ammOutRaw) * 1000000) / 100 : 0;
    }
  } else if (clobQuote) {
    verdict = "CLOB_ONLY";
  }
  return { ok: true, pair, amount_in: amtIn, verdict, advantage_bps: advantageBps, amm_xls30: ammQuote, clob_dex: clobQuote, ...(hybridQuote ? { hybrid_split: hybridQuote } : {}) };
}

export function computeVancomycinPk({ ageYears, sex, weightKg, heightCm, scrMgDl, doseMg, intervalHours, infusionHours = 1.0, micMgL = 1.0 }) {
  const age = strictNum(ageYears);
  const wt = strictNum(weightKg);
  const ht = strictNum(heightCm);
  const scr = strictNum(scrMgDl);
  const dose = strictNum(doseMg);
  const tau = strictNum(intervalHours);
  const tInf = strictNum(infusionHours);
  const mic = strictNum(micMgL);
  const s = typeof sex === "string" ? sex.trim().toLowerCase() : "";
  if (s !== "m" && s !== "f" && s !== "male" && s !== "female") return { ok: false, error: "sex must be 'male'/'m' or 'female'/'f'" };
  if (!Number.isFinite(age) || age < 18 || age > 120) return { ok: false, error: "ageYears must be between 18 and 120" };
  if (!Number.isFinite(wt) || wt < 30 || wt > 300) return { ok: false, error: "weightKg must be between 30 and 300" };
  if (!Number.isFinite(ht) || ht < 120 || ht > 230) return { ok: false, error: "heightCm must be between 120 and 230" };
  if (!Number.isFinite(scr) || scr < 0.2 || scr > 15) return { ok: false, error: "scrMgDl must be between 0.2 and 15" };
  if (!Number.isFinite(dose) || dose < 250 || dose > 4000) return { ok: false, error: "doseMg must be between 250 and 4000" };
  if (!Number.isFinite(tau) || tau < 4 || tau > 72) return { ok: false, error: "intervalHours must be between 4 and 72" };
  if (!Number.isFinite(tInf) || tInf <= 0 || tInf >= tau) return { ok: false, error: "infusionHours must be > 0 and < intervalHours" };
  if (!Number.isFinite(mic) || mic <= 0 || mic > 16) return { ok: false, error: "micMgL must be between 0 and 16" };

  const isFemale = s === "f" || s === "female";
  const inchesOver5Ft = Math.max(0, (ht / 2.54) - 60);
  const ibwKg = (isFemale ? 45.5 : 50.0) + 2.3 * inchesOver5Ft;
  const dosingWtKg = wt > ibwKg * 1.2 ? ibwKg + 0.4 * (wt - ibwKg) : Math.min(wt, ibwKg);
  const crclMlMin = (((140 - age) * dosingWtKg) / (72 * scr)) * (isFemale ? 0.85 : 1.0);
  // Matzke population PK: Ke (h^-1) = 0.00083 * CrCl + 0.0044; Vd = 0.7 L/kg actual body weight
  const ke = 0.00083 * crclMlMin + 0.0044;
  const vdL = 0.7 * wt;
  const clLh = ke * vdL;
  const halfLifeH = Math.LN2 / ke;
  const cmaxSs = (dose / (tInf * clLh)) * ((1 - Math.exp(-ke * tInf)) / (1 - Math.exp(-ke * tau)));
  const cminSs = cmaxSs * Math.exp(-ke * (tau - tInf));
  const auc24 = (dose * (24 / tau)) / clLh;
  const aucMicRatio = auc24 / mic;
  // Nephrotoxicity risk depends on absolute AUC24 (> 600 mg*h/L), evaluated before efficacy (AUC24/MIC >= 400).
  const targetStatus = auc24 > 600
    ? "SUPRATHERAPEUTIC_NEPHROTOXIC_RISK"
    : (aucMicRatio < 400 ? "SUBTHERAPEUTIC" : "IN_TARGET_400_600");

  return {
    ok: true,
    crcl_ml_min: Math.round(crclMlMin * 10) / 10,
    dosing_weight_kg: Math.round(dosingWtKg * 10) / 10,
    vd_l: Math.round(vdL * 10) / 10,
    ke_per_h: Math.round(ke * 10000) / 10000,
    half_life_h: Math.round(halfLifeH * 10) / 10,
    clearance_l_h: Math.round(clLh * 100) / 100,
    steady_state_peak_mg_l: Math.round(cmaxSs * 10) / 10,
    steady_state_trough_mg_l: Math.round(cminSs * 10) / 10,
    auc24_mg_h_l: Math.round(auc24 * 10) / 10,
    auc24_mic_ratio: Math.round(aucMicRatio * 10) / 10,
    target_status: targetStatus,
  };
}
