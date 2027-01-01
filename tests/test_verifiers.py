import math
import unittest
from neuroboy_verifiers import (
    compute_dcf_math,
    compute_hyperliquid_trade_math,
    compute_vancomycin_pk,
    compute_xrpl_execution_math,
    parse_cargo_lock,
    round_price,
    strict_num,
)


class TestNeuroboyVerifiers(unittest.TestCase):
    def test_parse_cargo_lock_filters_crates_io_and_rejects_bytes(self) -> None:
        lock = """
[[package]]
name = "tokio"
version = "1.38.0"
source = "registry+https://github.com/rust-lang/crates.io-index"

[[package]]
name = "internal-app"
version = "0.1.0"
"""
        res = parse_cargo_lock(lock)
        self.assertEqual(res["packages"], [{"name": "tokio", "version": "1.38.0"}])
        self.assertEqual(res["skippedNonCratesIo"], 1)
        with self.assertRaises(TypeError):
            parse_cargo_lock(b"[[package]]")  # type: ignore[arg-type]

    def test_round_price_and_strict_num_overflow_bounds(self) -> None:
        self.assertEqual(round_price(0.1015625), 0.101563)
        self.assertEqual(round_price(92.3076923), 92.30769)
        self.assertTrue(math.isnan(strict_num(10**400)))
        self.assertTrue(math.isnan(strict_num("9" * 100)))
        self.assertTrue(math.isnan(strict_num("\uff11")))  # Unicode digit rejected

    def test_dcf_math_ev_only_and_rejects_overflow_and_hex(self) -> None:
        ev_only = compute_dcf_math(fcf_m=1000, net_debt_m=None, shares_m=100)
        self.assertTrue(ev_only["ok"])
        self.assertIsNone(ev_only["valuation"]["implied_share_price"])
        self.assertFalse(compute_dcf_math(fcf_m=1000, shares_m=100, years="0x5")["ok"])
        self.assertFalse(compute_dcf_math(fcf_m=1000, shares_m=100, years=True)["ok"])
        self.assertFalse(compute_dcf_math(fcf_m=1000, shares_m=100, net_debt_m=1e308)["ok"])
        self.assertFalse(compute_dcf_math(fcf_m=1000, shares_m=100, net_debt_m="bad")["ok"])

    def test_hyperliquid_sorts_book_and_isolated_liquidation(self) -> None:
        long10 = compute_hyperliquid_trade_math(
            mark_px=100,
            oracle_px=100,
            max_leverage=20,
            funding_1h=0.0001,
            side="long",
            notional_usd=10000,
            leverage=10,
            hold_hours=24,
            book_levels=[{"px": 105, "sz": 200}, {"px": 100, "sz": 200}],
        )
        self.assertEqual(long10["vwap_fill_px"], 100)
        self.assertEqual(long10["isolated_liquidation_px"], 92.30769)
        self.assertEqual(long10["est_funding_cost_usd"], 24)
        self.assertFalse(
            compute_hyperliquid_trade_math(
                mark_px=1e304, max_leverage=20, side="long", notional_usd=1000, leverage=5
            )["ok"]
        )

    def test_xrpl_hybrid_split(self) -> None:
        res = compute_xrpl_execution_math(
            amount_in=100,
            pair="XRP/USD",
            amm_pool={"base": "XRP", "quote": "USD", "reserveBase": "1000", "reserveQuote": "1000", "feeBps": 0},
            clob_bids=[{"px": 0.90, "sz": 20}],
        )
        self.assertEqual(res["verdict"], "HYBRID_SPLIT")
        self.assertAlmostEqual(res["amm_xls30"]["amount_out"], 90.90909, places=2)
        self.assertGreater(res["hybrid_split"]["total_amount_out"], 92.0)

    def test_vancomycin_pk_toxicity_and_low_mic_subtherapeutic(self) -> None:
        pk = compute_vancomycin_pk(
            age_years=55,
            sex="male",
            weight_kg=80,
            height_cm=178,
            scr_mg_dl=1.0,
            dose_mg=1250,
            interval_hours=12,
            infusion_hours=1.5,
            mic_mg_l=1.0,
        )
        self.assertTrue(pk["ok"])
        self.assertEqual(pk["target_status"], "IN_TARGET_400_600")

        toxic = compute_vancomycin_pk(
            age_years=55,
            sex="male",
            weight_kg=80,
            height_cm=178,
            scr_mg_dl=1.0,
            dose_mg=2000,
            interval_hours=12,
            infusion_hours=1.5,
            mic_mg_l=2.0,
        )
        self.assertEqual(toxic["target_status"], "SUPRATHERAPEUTIC_NEPHROTOXIC_RISK")

        low_abs = compute_vancomycin_pk(
            age_years=30,
            sex="male",
            weight_kg=80,
            height_cm=180,
            scr_mg_dl=0.8,
            dose_mg=1000,
            interval_hours=24,
            infusion_hours=1.0,
            mic_mg_l=0.25,
        )
        self.assertLess(low_abs["auc24_mg_h_l"], 400)
        self.assertGreater(low_abs["auc24_mic_ratio"], 400)
        self.assertEqual(low_abs["target_status"], "SUBTHERAPEUTIC")

        mic_half = compute_vancomycin_pk(
            age_years=55,
            sex="male",
            weight_kg=80,
            height_cm=178,
            scr_mg_dl=1.0,
            dose_mg=1250,
            interval_hours=12,
            infusion_hours=1.5,
            mic_mg_l=0.5,
        )
        self.assertEqual(mic_half["target_status"], "IN_TARGET_400_600")
        self.assertFalse(
            compute_hyperliquid_trade_math(
                mark_px=100,
                max_leverage=20,
                side="long",
                notional_usd=1000,
                leverage=5,
                book_levels=[{"px": 100, "sz": 1}] * 513,
            )["ok"]
        )


if __name__ == "__main__":
    unittest.main()
