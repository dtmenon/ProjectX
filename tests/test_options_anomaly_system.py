import unittest

from src.options_anomaly_system import OptionSnapshot, OptionsAnomalyScorer


class OptionsAnomalySystemTests(unittest.TestCase):
    def setUp(self):
        self.scorer = OptionsAnomalyScorer(threshold=72.0)

    def test_strong_buy_case(self):
        snapshot = OptionSnapshot(
            symbol="ABC",
            spot_price=101.0,
            call_volume=50000,
            put_volume=8000,
            call_oi=230000,
            put_oi=70000,
            net_delta_notional=145_000_000,
            iv_rank=61,
            iv_change_1d=5.8,
            options_premium_notional=4_900_000,
            dark_pool_buy_ratio=0.76,
            short_interest_ratio=0.21,
            days_to_expiry_focus=14,
        )

        result = self.scorer.evaluate(snapshot)
        self.assertTrue(result.is_strong_buy)
        self.assertGreaterEqual(result.total_score_0_to_100, 72.0)

    def test_non_strong_buy_case(self):
        snapshot = OptionSnapshot(
            symbol="DEF",
            spot_price=47.5,
            call_volume=9000,
            put_volume=11000,
            call_oi=45000,
            put_oi=59000,
            net_delta_notional=8_000_000,
            iv_rank=18,
            iv_change_1d=-2.0,
            options_premium_notional=220_000,
            dark_pool_buy_ratio=0.48,
            short_interest_ratio=0.04,
            days_to_expiry_focus=35,
        )

        result = self.scorer.evaluate(snapshot)
        self.assertFalse(result.is_strong_buy)
        self.assertLess(result.total_score_0_to_100, 72.0)


if __name__ == "__main__":
    unittest.main()
