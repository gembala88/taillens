"""Tests for the memo renderer and the move explainer (no network)."""

import unittest

from taillens.coingecko import PoolData, TokenData
from taillens.memo import render_memo
from taillens.watcher import explain_move


def _token(**overrides):
    base = dict(
        address="Mint111111111111111111111111111111111111111",
        name="Bonk", symbol="BONK", price_usd=0.0000019,
        fdv_usd=169_000_000, market_cap_usd=169_000_000,
        total_reserve_usd=2_500_000, volume_24h_usd=12_000_000,
        price_change_24h_pct=8.5,
        source_url="https://www.geckoterminal.com/solana/tokens/Mint111",
    )
    base.update(overrides)
    return TokenData(**base)


def _pool(**overrides):
    base = dict(
        address="Pool111111111111111111111111111111111111111",
        name="BONK / SOL", dex="raydium", price_usd=0.0000019,
        reserve_usd=2_000_000, volume_24h_usd=9_000_000,
        price_change_24h_pct=8.5, txns_24h=42000,
        created_at="2023-01-01T00:00:00Z",
        source_url="https://www.geckoterminal.com/solana/pools/Pool111",
    )
    base.update(overrides)
    return PoolData(**base)


_SCORE = {
    "score": 82.0,
    "verdict": "PASS",
    "breakdown": [
        {"name": "Liquidity", "points": 20.0, "max": 25,
         "reasons": ["total reserve $2.50M"]},
        {"name": "Mint / freeze authority", "points": 20, "max": 20,
         "reasons": ["mint authority renounced (+12)"]},
    ],
}


class TestMemo(unittest.TestCase):
    def test_contains_verdict_and_figures(self):
        memo = render_memo(
            _token(), [_pool()],
            {"mint_authority": None, "freeze_authority": None,
             "supply_ui": 87_994_262_229_030.05},
            holders=[{"address": "Holder1", "balance": 1000.0,
                      "percentage": 1.5}],
            top10_share_pct=18.0, score=_SCORE,
            source_name="CoinGecko API")
        self.assertIn("Verdict: PASS", memo)
        self.assertIn("82.0/100", memo)
        self.assertIn("renounced (null)", memo)
        self.assertIn("geckoterminal.com", memo)
        self.assertIn("CoinGecko API", memo)
        self.assertIn("BONK / SOL", memo)

    def test_missing_holders_flagged_not_hidden(self):
        memo = render_memo(
            _token(), [_pool()],
            {"mint_authority": None, "freeze_authority": None},
            holders=None, top10_share_pct=None, score=_SCORE,
            source_name="CoinGecko API")
        self.assertIn("not available", memo)
        self.assertIn("scored neutral", memo)


class TestExplainer(unittest.TestCase):
    def test_move_with_volume_surge(self):
        text = explain_move(
            _token(price_usd=0.0000010, volume_24h_usd=1_000_000,
                   total_reserve_usd=2_500_000),
            _token(price_usd=0.0000015, volume_24h_usd=3_000_000,
                   total_reserve_usd=2_400_000),
            [_pool()], [_pool(), _pool(address="Pool222", name="BONK / USDC")])
        self.assertIn("Why did Bonk (BONK) move?", text)
        self.assertIn("+50.0%", text)
        self.assertIn("volume surge", text)
        self.assertIn("New pools", text)

    def test_no_visible_cause_says_so(self):
        text = explain_move(
            _token(price_usd=0.0000010, volume_24h_usd=1_000_000),
            _token(price_usd=0.0000013, volume_24h_usd=1_050_000),
            [_pool()], [_pool()])
        self.assertIn("No single cause is visible", text)


if __name__ == "__main__":
    unittest.main()
