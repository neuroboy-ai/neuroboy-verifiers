"""Zero-dependency deterministic math & parser verifiers for AI agents.

MIT License - https://neuroboy.ai/benchmarks
"""

from __future__ import annotations

import bisect
import math
import re
from typing import Any

__all__ = [
    "strict_num",
    "round_price",
    "parse_cargo_lock",
    "compute_dcf_math",
    "compute_hyperliquid_trade_math",
    "compute_xrpl_execution_math",
    "compute_vancomycin_pk",
]
__version__ = "1.0.0"

DECIMAL_STR_RE = re.compile(r"^[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,4})?\Z", re.ASCII)
CRATE_NAME_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}\Z", re.ASCII)
CRATE_VER_RE = re.compile(r"^[0-9A-Za-z._+-]{1,40}\Z", re.ASCII)
CRATES_IO_SOURCE = "registry+https://github.com/rust-lang/crates.io-index"
MAX_BOOK_LEVELS = 512


def _round_dec(v: float, scale: int) -> float | None:
    if not math.isfinite(v) or abs(v) > 1e290:
        return None
    try:
        mult = 10.0**scale
        scaled = v * mult
    except OverflowError:
        return None
    if not math.isfinite(scaled):
        return None
    sign = -1.0 if scaled < 0.0 else 1.0
    return (sign * math.floor(abs(scaled) + 0.5)) / mult


def round_price(v: float) -> float | None:
    if not math.isfinite(v) or abs(v) > 1e290:
        return None
    av = abs(v)
    if av == 0.0:
        return 0.0
    if av >= 1.0:
        return _round_dec(v, 5)
    exp = math.floor(math.log10(av))
    decimals = 5 - exp
    if decimals < 0 or decimals > 280:
        return float(f"{v:.6g}")
    return _round_dec(v, decimals)


def strict_num(v: Any) -> float:
    if isinstance(v, bool):
        return math.nan
    if isinstance(v, (int, float)):
        try:
            f = float(v)
        except OverflowError:
            return math.nan
        return f if math.isfinite(f) else math.nan
    if isinstance(v, str):
        if len(v) > 128:
            return math.nan
        s = v.strip(" \t\r\n")
        if not s or len(s) > 64 or not DECIMAL_STR_RE.fullmatch(s):
            return math.nan
        try:
            f = float(s)
        except (ValueError, OverflowError):
            return math.nan
        return f if math.isfinite(f) else math.nan
    return math.nan


def _is_strict_int(v: float) -> bool:
    return math.isfinite(v) and v == math.trunc(v)


def parse_cargo_lock(raw_text: str, max_packages: int = 200) -> dict[str, Any]:
    if not isinstance(raw_text, str):
        raise TypeError("raw_text must be a string")
    if not raw_text.strip():
        return {"packages": [], "truncated": False, "skippedNonCratesIo": 0, "skippedInvalid": 0}
    bounded = raw_text[:131072]
    lines = re.split(r"\r?\n", bounded)
    seen: set[str] = set()
    packages: list[dict[str, str]] = []
    truncated = len(raw_text) > 131072
    skipped_non_crates_io = 0
    skipped_invalid = 0
    in_pkg = False
    cur_name = ""
    cur_ver = ""
    cur_source = ""

    def flush() -> None:
        nonlocal cur_name, cur_ver, cur_source, truncated, skipped_non_crates_io, skipped_invalid
        if cur_name or cur_ver:
            if cur_source != CRATES_IO_SOURCE:
                skipped_non_crates_io += 1
            elif not CRATE_NAME_RE.fullmatch(cur_name) or not CRATE_VER_RE.fullmatch(cur_ver):
                skipped_invalid += 1
            else:
                key = f"{cur_name}@{cur_ver}"
                if key not in seen:
                    if len(packages) >= max_packages:
                        truncated = True
                    else:
                        seen.add(key)
                        packages.append({"name": cur_name, "version": cur_ver})
        cur_name = ""
        cur_ver = ""
        cur_source = ""

    for raw_line in lines:
        line = raw_line.strip()
        if line == "[[package]]":
            if in_pkg:
                flush()
            in_pkg = True
            continue
        if not in_pkg:
            continue
        if line.startswith("["):
            flush()
            in_pkg = False
            continue
        if line.startswith("name = "):
            v = line[7:].strip()
            if v.startswith('"') and v.endswith('"') and len(v) >= 2:
                cur_name = v[1:-1]
        elif line.startswith("version = "):
            v = line[10:].strip()
            if v.startswith('"') and v.endswith('"') and len(v) >= 2:
                cur_ver = v[1:-1]
        elif line.startswith("source = "):
            v = line[9:].strip()
            if v.startswith('"') and v.endswith('"') and len(v) >= 2:
                cur_source = v[1:-1]
    if in_pkg:
        flush()
    return {
        "packages": packages,
        "truncated": truncated,
        "skippedNonCratesIo": skipped_non_crates_io,
        "skippedInvalid": skipped_invalid,
    }


def compute_dcf_math(
    *,
    fcf_m: Any,
    shares_m: Any,
    net_debt_m: Any = None,
    spot_price: Any = None,
    wacc_pct: Any = 9.5,
    growth_pct: Any = 12.0,
    terminal_growth_pct: Any = 3.0,
    years: Any = 5,
    interest_expense_m: Any = None,
    tax_rate_pct: Any = 21.0,
) -> dict[str, Any]:
    fcf = strict_num(fcf_m)
    has_net_debt = False
    nd: float | None = None
    if net_debt_m is not None:
        nd_val = strict_num(net_debt_m)
        if not math.isfinite(nd_val) or abs(nd_val) > 1e15:
            return {"ok": False, "error": "net_debt_m must be None or a finite number within +/- 1e15"}
        has_net_debt = True
        nd = nd_val

    sh = strict_num(shares_m)
    wacc = strict_num(wacc_pct)
    g = strict_num(growth_pct)
    tg = strict_num(terminal_growth_pct)
    n_f = strict_num(years)
    if not math.isfinite(fcf) or fcf <= 0 or fcf > 1e12:
        return {"ok": False, "error": "Positive finite base FCF (<= 1e12) is required"}
    if not math.isfinite(sh) or sh <= 0 or sh > 1e12:
        return {"ok": False, "error": "Positive finite share count is required"}
    if not math.isfinite(wacc) or wacc < 3 or wacc > 25:
        return {"ok": False, "error": "wacc_pct must be between 3 and 25"}
    if not math.isfinite(g) or g < -30 or g > 50:
        return {"ok": False, "error": "fcf_growth_pct must be between -30 and 50"}
    if not math.isfinite(tg) or tg < -2 or tg > 8:
        return {"ok": False, "error": "terminal_growth_pct must be between -2 and 8"}
    if wacc - tg < 0.5:
        return {"ok": False, "error": "wacc_pct must exceed terminal_growth_pct by at least 0.5%"}
    if not _is_strict_int(n_f) or int(n_f) < 3 or int(n_f) > 10:
        return {"ok": False, "error": "years must be an integer between 3 and 10"}
    n = int(n_f)

    base_cf = fcf
    basis = "levered_fcf_proxy_ocf_minus_capex"
    if interest_expense_m is not None:
        int_exp = strict_num(interest_expense_m)
        tax = strict_num(tax_rate_pct)
        if not math.isfinite(int_exp) or int_exp < 0 or int_exp > 1e12 or not math.isfinite(tax) or tax < 0 or tax > 60:
            return {"ok": False, "error": "interest_expense_m must be 0..1e12 and tax_rate_pct must be 0..60"}
        base_cf = fcf + int_exp * (1.0 - tax / 100.0)
        basis = "unlevered_fcff_adjusted"

    def eval_case(w_pct: float, g_pct: float, tg_pct: float) -> dict[str, Any]:
        w = w_pct / 100.0
        gr = g_pct / 100.0
        tgr = tg_pct / 100.0
        pv_fcf = 0.0
        proj_fcf = base_cf
        schedule = []
        for yr in range(1, n + 1):
            proj_fcf *= 1.0 + gr
            pv = proj_fcf / ((1.0 + w) ** yr)
            pv_fcf += pv
            schedule.append({"year": yr, "fcf_m": _round_dec(proj_fcf, 1), "pv_m": _round_dec(pv, 1)})
        tv = (proj_fcf * (1.0 + tgr)) / (w - tgr)
        pv_tv = tv / ((1.0 + w) ** n)
        ev_m = pv_fcf + pv_tv
        eq_m = (ev_m - nd) if (has_net_debt and nd is not None) else None
        implied_px = (eq_m / sh) if eq_m is not None else None
        return {"pvFcf": pv_fcf, "terminalValue": tv, "pvTerminal": pv_tv, "evM": ev_m, "eqM": eq_m, "impliedPx": implied_px, "schedule": schedule}

    try:
        base = eval_case(wacc, g, tg)
    except OverflowError:
        return {"ok": False, "error": "Valuation overflowed finite numeric bounds"}
    if (
        _round_dec(base["evM"], 1) is None
        or _round_dec(base["terminalValue"], 1) is None
        or (has_net_debt and (base["eqM"] is None or base["impliedPx"] is None or _round_dec(base["eqM"], 1) is None or _round_dec(base["impliedPx"], 2) is None))
    ):
        return {"ok": False, "error": "Valuation overflowed finite numeric bounds"}

    spot: float | None = None
    if spot_price is not None:
        spot_raw = strict_num(spot_price)
        if not math.isfinite(spot_raw) or spot_raw <= 0 or spot_raw > 1e12:
            return {"ok": False, "error": "spot_price must be None or a positive finite number <= 1e12"}
        spot = spot_raw

    upside = (
        _round_dec(((base["impliedPx"] - spot) / spot) * 100.0, 2)
        if (spot is not None and base["impliedPx"] is not None and math.isfinite(base["impliedPx"]))
        else None
    )

    wacc_steps = [x for x in (wacc - 1.0, wacc, wacc + 1.0) if 3.0 <= x <= 25.0]
    tg_steps = [x for x in (tg - 0.5, tg, tg + 0.5) if -2.0 <= x <= 8.0]
    sensitivity = []
    for w_val in wacc_steps:
        cases = []
        for t_val in tg_steps:
            if w_val - t_val < 0.5:
                cases.append({"terminal_growth_pct": _round_dec(t_val, 2), "enterprise_value_m": None, "implied_share_price": None})
            else:
                c = eval_case(w_val, g, t_val)
                cases.append({
                    "terminal_growth_pct": _round_dec(t_val, 2),
                    "enterprise_value_m": _round_dec(c["evM"], 1),
                    "implied_share_price": _round_dec(c["impliedPx"], 2) if c["impliedPx"] is not None else None,
                })
        sensitivity.append({"wacc_pct": _round_dec(w_val, 2), "cases": cases})

    return {
        "ok": True,
        "cash_flow_basis": basis,
        "assumptions": {"wacc_pct": wacc, "fcf_growth_pct": g, "terminal_growth_pct": tg, "years": n},
        "valuation": {
            "base_fcf_m": _round_dec(base_cf, 1),
            "net_debt_m": _round_dec(nd, 1) if (has_net_debt and nd is not None) else None,
            "shares_m": _round_dec(sh, 1),
            "pv_of_fcfs_m": _round_dec(base["pvFcf"], 1),
            "terminal_value_m": _round_dec(base["terminalValue"], 1),
            "pv_of_terminal_value_m": _round_dec(base["pvTerminal"], 1),
            "enterprise_value_m": _round_dec(base["evM"], 1),
            "equity_value_m": _round_dec(base["eqM"], 1) if base["eqM"] is not None else None,
            "implied_share_price": _round_dec(base["impliedPx"], 2) if base["impliedPx"] is not None else None,
            "spot_price": _round_dec(spot, 2) if spot is not None else None,
            "upside_downside_pct": upside,
        },
        "projected_fcfs": base["schedule"],
        "sensitivity_grid": sensitivity,
    }


def compute_hyperliquid_trade_math(
    *,
    mark_px: Any,
    max_leverage: Any,
    side: str,
    notional_usd: Any,
    leverage: Any,
    oracle_px: Any = None,
    funding_1h: Any = 0,
    hold_hours: Any = 24,
    book_levels: list[dict[str, Any]] | None = None,
    mid_px: Any = None,
    l2_unavailable: bool = False,
) -> dict[str, Any]:
    s = side.strip().lower() if isinstance(side, str) else ""
    if s not in ("long", "short"):
        return {"ok": False, "error": "side must be 'long' or 'short'"}
    mark = strict_num(mark_px)
    oracle = mark
    if oracle_px is not None:
        ora_cand = strict_num(oracle_px)
        if not math.isfinite(ora_cand) or ora_cand <= 0 or ora_cand > 1e12:
            return {"ok": False, "error": "Invalid oracle price"}
        oracle = ora_cand
    max_lev = strict_num(max_leverage)
    ntl = strict_num(notional_usd)
    lev = strict_num(leverage)
    hrs = strict_num(hold_hours)
    f1h = strict_num(funding_1h)
    if not math.isfinite(mark) or mark <= 0 or mark > 1e12:
        return {"ok": False, "error": "Invalid mark price"}
    if not math.isfinite(max_lev) or max_lev < 1 or max_lev > 200:
        return {"ok": False, "error": "maxLeverage must be between 1 and 200"}
    if not math.isfinite(ntl) or ntl <= 0 or ntl > 1e6:
        return {"ok": False, "error": "notional_usd must be between 0 and 1,000,000 (base tier)"}
    if not math.isfinite(lev) or lev < 1 or lev > max_lev:
        return {"ok": False, "error": f"leverage must be between 1 and {max_lev}"}
    if not math.isfinite(hrs) or hrs <= 0 or hrs > 8760:
        return {"ok": False, "error": "hold_hours must be between 1 and 8760"}
    if not math.isfinite(f1h) or abs(f1h) > 1.0:
        return {"ok": False, "error": "funding_1h must be a finite rate within +/- 1.0"}

    if isinstance(book_levels, list) and len(book_levels) > MAX_BOOK_LEVELS:
        return {"ok": False, "error": f"book_levels exceeds maximum {MAX_BOOK_LEVELS} levels"}
    raw_levels = book_levels if isinstance(book_levels, list) else []
    clean_levels = []
    for lvl in raw_levels:
        if not isinstance(lvl, dict):
            continue
        px = strict_num(lvl.get("px"))
        sz = strict_num(lvl.get("sz"))
        if math.isfinite(px) and 0 < px <= 1e12 and math.isfinite(sz) and 0 < sz <= 1e12:
            clean_levels.append({"px": px, "sz": sz})
    clean_levels.sort(key=lambda x: x["px"], reverse=(s == "short"))

    book_missing = l2_unavailable or len(clean_levels) == 0
    rem_usd = ntl
    filled_usd = 0.0
    filled_coins = 0.0
    if not book_missing:
        for lvl in clean_levels:
            take_usd = min(rem_usd, lvl["px"] * lvl["sz"])
            filled_usd += take_usd
            filled_coins += take_usd / lvl["px"]
            rem_usd -= take_usd
            if rem_usd <= 1e-6:
                break

    has_any_fill = (not book_missing) and filled_coins > 0
    is_full_fill = has_any_fill and rem_usd <= 1e-6
    fill_cov_pct = _round_dec((filled_usd / ntl) * 100.0, 2) if has_any_fill else 0.0
    vwap_px = (filled_usd / filled_coins) if has_any_fill else None
    ref_px = mark
    if mid_px is not None:
        mid_cand = strict_num(mid_px)
        if not math.isfinite(mid_cand) or mid_cand <= 0 or mid_cand > 1e12:
            return {"ok": False, "error": "Invalid mid_px"}
        ref_px = mid_cand
    slip_bps = (
        _round_dec((((vwap_px - ref_px) if s == "long" else (ref_px - vwap_px)) / ref_px) * 10000.0, 2)
        if (has_any_fill and vwap_px is not None)
        else None
    )

    entry_ref = vwap_px if (has_any_fill and vwap_px is not None) else mark
    direction = 1.0 if s == "long" else -1.0
    mmr = 1.0 / (2.0 * max_lev)
    liq_dist_frac = (1.0 / lev - mmr) / (1.0 - direction * mmr)
    liq_px = max(0.0, entry_ref * (1.0 - direction * liq_dist_frac))
    liq_buf_pct = _round_dec((abs(liq_px - entry_ref) / entry_ref) * 100.0, 2)
    est_funding_usd = f1h * (ntl / entry_ref) * oracle * hrs * direction

    return {
        "ok": True,
        "side": s,
        "notional_usd": _round_dec(ntl, 2),
        "leverage": lev,
        "max_leverage": max_lev,
        "mark_px": round_price(mark),
        "oracle_px": round_price(oracle),
        "l2_unavailable": book_missing,
        "vwap_fill_px": round_price(vwap_px) if vwap_px is not None else None,
        "slippage_bps": slip_bps,
        "l2_fill_coverage_pct": fill_cov_pct,
        "full_fill": is_full_fill,
        "initial_margin_usd": _round_dec(ntl / lev, 2),
        "maintenance_margin_rate_pct": _round_dec(mmr * 100.0, 2),
        "maintenance_margin_usd": _round_dec(ntl * mmr, 2),
        "isolated_liquidation_px": round_price(liq_px),
        "liquidation_buffer_pct": liq_buf_pct,
        "est_funding_cost_usd": _round_dec(est_funding_usd, 2),
    }


def compute_xrpl_execution_math(
    *,
    amount_in: Any,
    amm_pool: dict[str, Any] | None = None,
    clob_bids: list[dict[str, Any]] | None = None,
    pair: str = "",
) -> dict[str, Any]:
    amt_in = strict_num(amount_in)
    if not math.isfinite(amt_in) or amt_in <= 0 or amt_in > 1e12:
        return {"ok": False, "error": "amount_in must be a positive finite number <= 1e12"}
    r_base = strict_num(amm_pool.get("reserveBase")) if isinstance(amm_pool, dict) else math.nan
    r_quote = strict_num(amm_pool.get("reserveQuote")) if isinstance(amm_pool, dict) else math.nan
    has_pool = math.isfinite(r_base) and 0 < r_base <= 1e15 and math.isfinite(r_quote) and 0 < r_quote <= 1e15
    fee_bps = 0.0
    if isinstance(amm_pool, dict) and amm_pool.get("feeBps") is not None:
        fee_bps = strict_num(amm_pool.get("feeBps"))
        if not math.isfinite(fee_bps) or fee_bps < 0 or fee_bps > 1000:
            return {"ok": False, "error": "amm_pool.feeBps must be between 0 and 1000"}
    fee_mult = max(0.0, 1.0 - fee_bps / 10000.0)

    def amm_output_for(x_in: float) -> float:
        if not has_pool or x_in <= 0:
            return 0.0
        eff_in = x_in * fee_mult
        return (r_quote * eff_in) / (r_base + eff_in)

    amm_quote = None
    amm_out_raw = 0.0
    if has_pool:
        spot_px = r_quote / r_base
        amm_out_raw = amm_output_for(amt_in)
        eff_px = amm_out_raw / amt_in
        amm_quote = {
            "amount_out": round_price(amm_out_raw),
            "effective_price": round_price(eff_px),
            "spot_price": round_price(spot_px),
            "trading_fee_bps": fee_bps,
            "total_price_impact_bps": _round_dec(((spot_px - eff_px) / spot_px) * 10000.0, 2) if spot_px > 0 else None,
        }

    if isinstance(clob_bids, list) and len(clob_bids) > MAX_BOOK_LEVELS:
        return {"ok": False, "error": f"clob_bids exceeds maximum {MAX_BOOK_LEVELS} levels"}
    clean_bids = []
    for l in (clob_bids if isinstance(clob_bids, list) else []):
        if not isinstance(l, dict):
            continue
        px = strict_num(l.get("px"))
        sz = strict_num(l.get("sz"))
        if math.isfinite(px) and 0 < px <= 1e12 and math.isfinite(sz) and 0 < sz <= 1e15:
            clean_bids.append({"px": px, "sz": sz})
    clean_bids.sort(key=lambda b: b["px"], reverse=True)

    pref_sz = [0.0]
    pref_out = [0.0]
    for lvl in clean_bids:
        pref_sz.append(pref_sz[-1] + lvl["sz"])
        pref_out.append(pref_out[-1] + lvl["sz"] * lvl["px"])

    def clob_out_at(x_clob: float) -> float:
        if x_clob <= 0.0 or not clean_bids:
            return 0.0
        if x_clob >= pref_sz[-1]:
            return pref_out[-1]
        idx = max(0, bisect.bisect_left(pref_sz, x_clob) - 1)
        return pref_out[idx] + (x_clob - pref_sz[idx]) * clean_bids[idx]["px"]

    clob_quote = None
    clob_out_raw = 0.0
    clob_full_fill = False
    if clean_bids:
        filled_in = min(amt_in, pref_sz[-1])
        if filled_in > 0:
            clob_out_raw = clob_out_at(filled_in)
            clob_full_fill = (amt_in - filled_in) <= 1e-9
            clob_quote = {
                "amount_out": round_price(clob_out_raw),
                "effective_price": round_price(clob_out_raw / filled_in),
                "best_bid_price": round_price(clean_bids[0]["px"]),
                "fill_coverage_pct": _round_dec((filled_in / amt_in) * 100.0, 2),
                "full_fill": clob_full_fill,
            }

    if amm_quote is None and clob_quote is None:
        return {"ok": False, "error": "No AMM or CLOB liquidity available"}

    hybrid_quote = None
    hybrid_out_raw = 0.0
    if amm_quote is not None and clob_quote is not None:
        candidates = [0.0]
        cum_sz = 0.0
        for lvl in clean_bids:
            prev_sz = cum_sz
            cum_sz = min(amt_in, cum_sz + lvl["sz"])
            candidates.append(cum_sz)
            if fee_mult > 0 and lvl["px"] > 0:
                x_amm_opt = (math.sqrt((r_quote * r_base * fee_mult) / lvl["px"]) - r_base) / fee_mult
                x_clob_opt = amt_in - x_amm_opt
                if prev_sz < x_clob_opt < cum_sz:
                    candidates.append(x_clob_opt)
            if cum_sz >= amt_in - 1e-9:
                break

        best_clob_in = 0.0
        best_total = amm_out_raw
        for c_in in candidates:
            if c_in < 0 or c_in > amt_in:
                continue
            tot = clob_out_at(c_in) + amm_output_for(amt_in - c_in)
            if tot > best_total:
                best_total = tot
                best_clob_in = c_in
        if 1e-9 < best_clob_in < amt_in - 1e-9 and best_total > amm_out_raw and ((not clob_full_fill) or best_total > clob_out_raw):
            hybrid_out_raw = best_total
            hybrid_quote = {
                "clob_amount_in": round_price(best_clob_in),
                "amm_amount_in": round_price(amt_in - best_clob_in),
                "total_amount_out": round_price(best_total),
                "effective_price": round_price(best_total / amt_in),
            }

    verdict = "AMM_ONLY"
    advantage_bps = None
    if amm_quote is not None and clob_quote is not None:
        if hybrid_quote is not None:
            verdict = "HYBRID_SPLIT"
            best_single = max(amm_out_raw, clob_out_raw) if clob_full_fill else amm_out_raw
            advantage_bps = _round_dec(((hybrid_out_raw - best_single) / best_single) * 10000.0, 2) if best_single > 0 else 0.0
        elif (not clob_full_fill) or amm_out_raw >= clob_out_raw:
            verdict = "AMM_BETTER"
            advantage_bps = _round_dec(((amm_out_raw - clob_out_raw) / clob_out_raw) * 10000.0, 2) if (clob_full_fill and clob_out_raw > 0) else None
        else:
            verdict = "CLOB_BETTER"
            advantage_bps = _round_dec(((clob_out_raw - amm_out_raw) / amm_out_raw) * 10000.0, 2) if amm_out_raw > 0 else 0.0
    elif clob_quote is not None:
        verdict = "CLOB_ONLY"

    res: dict[str, Any] = {
        "ok": True,
        "pair": pair,
        "amount_in": amt_in,
        "verdict": verdict,
        "advantage_bps": advantage_bps,
        "amm_xls30": amm_quote,
        "clob_dex": clob_quote,
    }
    if hybrid_quote is not None:
        res["hybrid_split"] = hybrid_quote
    return res


def compute_vancomycin_pk(
    *,
    age_years: Any,
    sex: str,
    weight_kg: Any,
    height_cm: Any,
    scr_mg_dl: Any,
    dose_mg: Any,
    interval_hours: Any,
    infusion_hours: Any = 1.0,
    mic_mg_l: Any = 1.0,
) -> dict[str, Any]:
    age = strict_num(age_years)
    wt = strict_num(weight_kg)
    ht = strict_num(height_cm)
    scr = strict_num(scr_mg_dl)
    dose = strict_num(dose_mg)
    tau = strict_num(interval_hours)
    t_inf = strict_num(infusion_hours)
    mic = strict_num(mic_mg_l)
    s = sex.strip().lower() if isinstance(sex, str) else ""
    if s not in ("m", "f", "male", "female"):
        return {"ok": False, "error": "sex must be 'male'/'m' or 'female'/'f'"}
    if not math.isfinite(age) or age < 18 or age > 120:
        return {"ok": False, "error": "ageYears must be between 18 and 120"}
    if not math.isfinite(wt) or wt < 30 or wt > 300:
        return {"ok": False, "error": "weightKg must be between 30 and 300"}
    if not math.isfinite(ht) or ht < 120 or ht > 230:
        return {"ok": False, "error": "heightCm must be between 120 and 230"}
    if not math.isfinite(scr) or scr < 0.2 or scr > 15:
        return {"ok": False, "error": "scrMgDl must be between 0.2 and 15"}
    if not math.isfinite(dose) or dose < 250 or dose > 4000:
        return {"ok": False, "error": "doseMg must be between 250 and 4000"}
    if not math.isfinite(tau) or tau < 4 or tau > 72:
        return {"ok": False, "error": "intervalHours must be between 4 and 72"}
    if not math.isfinite(t_inf) or t_inf < 0.25 or t_inf >= tau:
        return {"ok": False, "error": "infusionHours must be >= 0.25 and < intervalHours"}
    if not math.isfinite(mic) or mic <= 0 or mic > 16:
        return {"ok": False, "error": "micMgL must be between 0 and 16"}

    is_female = s in ("f", "female")
    inches_over_5ft = max(0.0, (ht / 2.54) - 60.0)
    ibw_kg = (45.5 if is_female else 50.0) + 2.3 * inches_over_5ft
    dosing_wt_kg = (ibw_kg + 0.4 * (wt - ibw_kg)) if wt > ibw_kg * 1.2 else min(wt, ibw_kg)
    crcl_ml_min = (((140.0 - age) * dosing_wt_kg) / (72.0 * scr)) * (0.85 if is_female else 1.0)
    ke = 0.00083 * crcl_ml_min + 0.0044
    vd_l = 0.7 * wt
    cl_l_h = ke * vd_l
    half_life_h = math.log(2.0) / ke
    cmax_ss = (dose / (t_inf * cl_l_h)) * ((1.0 - math.exp(-ke * t_inf)) / (1.0 - math.exp(-ke * tau)))
    cmin_ss = cmax_ss * math.exp(-ke * (tau - t_inf))
    auc24 = (dose * (24.0 / tau)) / cl_l_h
    auc_mic_ratio = auc24 / mic
    if (
        _round_dec(cmax_ss, 1) is None
        or _round_dec(cmin_ss, 1) is None
        or _round_dec(auc24, 1) is None
        or _round_dec(auc_mic_ratio, 1) is None
    ):
        return {"ok": False, "error": "Pharmacokinetic model overflowed finite numeric bounds"}
    if auc24 > 600.0:
        status = "SUPRATHERAPEUTIC_NEPHROTOXIC_RISK"
    elif auc24 < 400.0 or auc_mic_ratio < 400.0:
        status = "SUBTHERAPEUTIC"
    else:
        status = "IN_TARGET_400_600"

    return {
        "ok": True,
        "crcl_ml_min": _round_dec(crcl_ml_min, 1),
        "dosing_weight_kg": _round_dec(dosing_wt_kg, 1),
        "vd_l": _round_dec(vd_l, 1),
        "ke_per_h": _round_dec(ke, 4),
        "half_life_h": _round_dec(half_life_h, 1),
        "clearance_l_h": _round_dec(cl_l_h, 2),
        "steady_state_peak_mg_l": _round_dec(cmax_ss, 1),
        "steady_state_trough_mg_l": _round_dec(cmin_ss, 1),
        "auc24_mg_h_l": _round_dec(auc24, 1),
        "auc24_mic_ratio": _round_dec(auc_mic_ratio, 1),
        "target_status": status,
    }
