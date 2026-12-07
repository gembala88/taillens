"""Tests for the scoring engine (pure functions, no network)."""

import unittest

from taillens.scoring import (
    score_activity,
    score_authority,
    score_holders,
    score_liquidity,
    score_stability,
    score_supply,
    score_token,
    score_transparency,
    verdict_for,
)
from taillens.coingecko import TokenData


def _token(**overrides):
    base = dict(
        address="Mint111111111111111111111111111111111111111",
        name="Test", symbol="TEST", price_usd=0.001,
        fdv_usd=1_000_000, market_cap_usd=900_000,
        total_reserve_usd=500_000, volume_24h_usd=200_000,
        price_change_24h_pct=5.0, source_url="https://example.invalid",
    )
    base.update(overrides)
    return TokenData(**base)


class TestVerdict(unittest.TestCase):
    def test_thresholds(self):
        self.assertEqual(verdict_for(70), "PASS")
        self.assertEqual(verdict_for(99), "PASS")
        self.assertEqual(verdict_for(69.9), "CAUTION")
        self.assertEqual(verdict_for(40), "CAUTION")
        self.assertEqual(verdict_for(39.9), "AVOID")


class TestLiquidity(unittest.TestCase):
    def test_full_at_1m(self):
        self.assertEqual(score_liquidity(1_000_000), 25.0)

    def test_zero_at_10k(self):
        self.assertEqual(score_liquidity(10_000), 0.0)

    def test_none_is_zero(self):
        self.assertEqual(score_liquidity(None), 0.0)


class TestAuthority(unittest.TestCase):
    def test_both_renounced(self):
        points, _ = score_authority(None, None)
        self.assertEqual(points, 20)

    def test_mint_live(self):
        points, reasons = score_authority("SomeAuthority111", None)
        self.assertEqual(points, 8)
        self.assertTrue(any("mint authority still live" in r for r in reasons))

    def test_both_live(self):
        points, _ = score_authority("MintAuth", "FreezeAuth")
        self.assertEqual(points, 0)


class TestHolders(unittest.TestCase):
    def test_dispersed(self):
        points, _ = score_holders(15.0)
        self.assertEqual(points, 20.0)

    def test_concentrated(self):
        points, _ = score_holders(80.0)
        self.assertEqual(points, 0.0)

    def test_unknown_is_neutral(self):
        points, reasons = score_holders(None)
        self.assertEqual(points, 10.0)
        self.assertTrue(any("unknown" in r for r in reasons))


class TestActivity(unittest.TestCase):
    def test_healthy_ratio(self):
        points, _ = score_activity(300_000, 500_000)
        self.assertEqual(points, 10.0)

    def test_no_volume(self):
        points, _ = score_activity(0, 500_000)
        self.assertEqual(points, 0.0)


class TestStability(unittest.TestCase):
    def test_calm(self):
        points, _ = score_stability(5.0)
        self.assertEqual(points, 10.0)

    def test_wild(self):
        points, _ = score_stability(-80.0)
        self.assertEqual(points, 1.0)


class TestSupply(unittest.TestCase):
    def test_mostly_circulating(self):
        points, _ = score_supply(900_000, 1_000_000)
        self.assertEqual(points, 10.0)

    def test_tiny_float(self):
        points, _ = score_supply(50_000, 1_000_000)
        self.assertEqual(points, 1.0)


class TestTransparency(unittest.TestCase):
    def test_full(self):
        points, _ = score_transparency(True, True)
        self.assertEqual(points, 5)

    def test_empty(self):
        points, _ = score_transparency(False, False)
        self.assertEqual(points, 0)


class TestScoreToken(unittest.TestCase):
    def test_healthy_token_passes(self):
        result = score_token(
            _token(), {"mint_authority": None, "freeze_authority": None},
            top10_share_pct=15.0, has_description=True, has_links=True)
        self.assertEqual(result["verdict"], "PASS")
        self.assertGreaterEqual(result["score"], 70)
        self.assertEqual(len(result["breakdown"]), 7)

    def test_ruggy_token_fails(self):
        result = score_token(
            _token(total_reserve_usd=5_000, volume_24h_usd=100,
                   price_change_24h_pct=-70.0,
                   market_cap_usd=10_000, fdv_usd=1_000_000),
            {"mint_authority": "MintAuth", "freeze_authority": "FreezeAuth"},
            top10_share_pct=85.0, has_description=False, has_links=False)
        self.assertEqual(result["verdict"], "AVOID")
        self.assertLess(result["score"], 40)

    def test_breakdown_sums_to_total(self):
        result = score_token(
            _token(), {"mint_authority": None, "freeze_authority": None},
            top10_share_pct=None)
        total = round(sum(b["points"] for b in result["breakdown"]), 1)
        self.assertEqual(total, result["score"])


if __name__ == "__main__":
    unittest.main()
