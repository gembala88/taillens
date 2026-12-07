"""Tests for the API clients and the analysis pipeline (mocked I/O)."""

import unittest
from unittest.mock import MagicMock

from taillens.analysis import analyze
from taillens.coingecko import (
    ApiKeyError,
    CoinGeckoClient,
    GeckoTerminalClient,
    build_client,
)
from taillens.config import Config


def _config_with_key():
    return Config(env={"COINGECKO_API_KEY": "test-key-123"})


def _config_without_key():
    return Config(env={})


class TestBuildClient(unittest.TestCase):
    def test_key_picks_coingecko(self):
        client = build_client(_config_with_key())
        self.assertIsInstance(client, CoinGeckoClient)

    def test_no_key_picks_fallback(self):
        client = build_client(_config_without_key())
        self.assertIsInstance(client, GeckoTerminalClient)


class TestCoinGeckoParsing(unittest.TestCase):
    def _client_with_payload(self, payload):
        client = CoinGeckoClient(_config_with_key())
        client._get = MagicMock(return_value=payload)
        return client

    def test_token_parsing(self):
        payload = {"data": {"attributes": {
            "name": "Bonk", "symbol": "BONK",
            "price_usd": "0.0000019", "fdv_usd": "169000000",
            "market_cap_usd": "169000000",
            "total_reserve_in_usd": "2500000",
            "volume_usd": {"h24": "12000000"},
            "price_change_percentage": {"h24": "8.5"},
        }}}
        token = self._client_with_payload(payload).get_token("MintX")
        self.assertEqual(token.name, "Bonk")
        self.assertEqual(token.symbol, "BONK")
        self.assertAlmostEqual(token.price_usd, 0.0000019)
        self.assertEqual(token.fdv_usd, 169_000_000.0)
        self.assertEqual(token.volume_24h_usd, 12_000_000.0)
        self.assertEqual(token.price_change_24h_pct, 8.5)

    def test_pool_parsing(self):
        payload = {"data": [{"id": "PoolX", "attributes": {
            "name": "BONK / SOL", "dex_id": "raydium",
            "base_token_price_usd": "0.0000019",
            "reserve_in_usd": "2000000",
            "volume_usd": {"h24": "9000000"},
            "price_change_percentage": {"h24": "8.5"},
            "transactions": {"h24": {"buys": 20000, "sells": 22000}},
            "pool_created_at": "2023-01-01T00:00:00Z",
        }}]}
        pools = self._client_with_payload(payload).get_token_pools("MintX")
        self.assertEqual(len(pools), 1)
        self.assertEqual(pools[0].dex, "raydium")
        self.assertEqual(pools[0].txns_24h, 42000)

    def test_ohlcv_parsing(self):
        payload = {"data": {"attributes": {"ohlcv_list": [
            [1700000000, "1.0", "1.2", "0.9", "1.1", "5000"],
            [1700086400, "1.1", "1.3", "1.0", "1.25", "6000"],
        ]}}}
        candles = self._client_with_payload(payload).get_pool_ohlcv("PoolX")
        self.assertEqual(len(candles), 2)
        self.assertEqual(candles[0]["open"], 1.0)
        self.assertEqual(candles[1]["close"], 1.25)

    def test_401_becomes_api_key_error(self):
        client = CoinGeckoClient(_config_with_key())
        resp = MagicMock()
        resp.status_code = 401
        resp.text = "unauthorized"
        client.session.get = MagicMock(return_value=resp)
        with self.assertRaises(ApiKeyError):
            client.get_token("MintX")


class TestAnalysisPipeline(unittest.TestCase):
    def test_end_to_end_with_fakes(self):
        from taillens.coingecko import PoolData, TokenData
        client = MagicMock()
        client.source_name = "CoinGecko API"
        client.get_token.return_value = TokenData(
            address="MintX", name="Bonk", symbol="BONK",
            price_usd=0.0000019, fdv_usd=169_000_000,
            market_cap_usd=169_000_000, total_reserve_usd=2_500_000,
            volume_24h_usd=12_000_000, price_change_24h_pct=8.5,
            source_url="https://example.invalid/token")
        client.get_token_pools.return_value = [PoolData(
            address="PoolX", name="BONK / SOL", dex="raydium",
            price_usd=0.0000019, reserve_usd=2_000_000,
            volume_24h_usd=9_000_000, price_change_24h_pct=8.5,
            txns_24h=42000, created_at="2023-01-01T00:00:00Z",
            source_url="https://example.invalid/pool")]
        client.get_top_holders.return_value = None
        client.get_token_info.return_value = {
            "description": "Bonk is a community coin.",
            "links": ["https://bonkcoin.com"],
        }
        rpc = MagicMock()
        rpc.get_mint_info.return_value = {
            "mint_authority": None, "freeze_authority": None,
            "decimals": 5, "supply": "8799426222903005092",
            "supply_ui": 87_994_262_229_030.05, "is_initialized": True}
        rpc.get_largest_accounts.return_value = [
            {"address": "A1", "amount": 1_000_000_000_000.0, "decimals": 5},
            {"address": "A2", "amount": 500_000_000_000.0, "decimals": 5},
        ]
        result = analyze(client, rpc, "MintX")
        self.assertEqual(result["score"]["verdict"], "PASS")
        self.assertIn("Verdict: PASS", result["memo"])
        self.assertIn("Bonk", result["memo"])
        self.assertAlmostEqual(result["top10_share_pct"], 1.7, places=1)


if __name__ == "__main__":
    unittest.main()
