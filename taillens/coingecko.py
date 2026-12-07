"""CoinGecko API client (primary) and GeckoTerminal client (dev fallback).

The product path is the CoinGecko API: every onchain read below goes to
``api.coingecko.com/api/v3`` with the key from ``COINGECKO_API_KEY``.
When no key is configured, the same calls run against the free
GeckoTerminal API so the agent can still be developed and demoed
end to end; the output always names which source was used.

Normalized records keep the two sources interchangeable:

- TokenData: price, FDV, market cap, reserves, 24h volume/change.
- PoolData: dex, liquidity (reserve in USD), 24h volume/change, txns.
- Candle: OHLCV rows for price history.
- HolderData: top-holder balances (CoinGecko only; GeckoTerminal has no
  holders endpoint, so the fallback reports it as unavailable).
"""

import time

import requests

from .config import Config


class ApiError(Exception):
    """An API call failed; ``status`` is the HTTP status when known."""


class ApiKeyError(ApiError):
    """The call needs a CoinGecko API key (HTTP 401/403 on a keyed endpoint)."""


class RateLimitError(ApiError):
    """The API rate-limited the call (HTTP 429)."""


class TokenData:
    def __init__(self, address, name, symbol, price_usd, fdv_usd,
                 market_cap_usd, total_reserve_usd, volume_24h_usd,
                 price_change_24h_pct, source_url):
        self.address = address
        self.name = name
        self.symbol = symbol
        self.price_usd = price_usd
        self.fdv_usd = fdv_usd
        self.market_cap_usd = market_cap_usd
        self.total_reserve_usd = total_reserve_usd
        self.volume_24h_usd = volume_24h_usd
        self.price_change_24h_pct = price_change_24h_pct
        self.source_url = source_url

    def as_dict(self):
        return {
            "address": self.address,
            "name": self.name,
            "symbol": self.symbol,
            "price_usd": self.price_usd,
            "fdv_usd": self.fdv_usd,
            "market_cap_usd": self.market_cap_usd,
            "total_reserve_usd": self.total_reserve_usd,
            "volume_24h_usd": self.volume_24h_usd,
            "price_change_24h_pct": self.price_change_24h_pct,
            "source_url": self.source_url,
        }


class PoolData:
    def __init__(self, address, name, dex, price_usd, reserve_usd,
                 volume_24h_usd, price_change_24h_pct, txns_24h,
                 created_at, source_url):
        self.address = address
        self.name = name
        self.dex = dex
        self.price_usd = price_usd
        self.reserve_usd = reserve_usd
        self.volume_24h_usd = volume_24h_usd
        self.price_change_24h_pct = price_change_24h_pct
        self.txns_24h = txns_24h
        self.created_at = created_at
        self.source_url = source_url

    def as_dict(self):
        return {
            "address": self.address,
            "name": self.name,
            "dex": self.dex,
            "price_usd": self.price_usd,
            "reserve_usd": self.reserve_usd,
            "volume_24h_usd": self.volume_24h_usd,
            "price_change_24h_pct": self.price_change_24h_pct,
            "txns_24h": self.txns_24h,
            "created_at": self.created_at,
            "source_url": self.source_url,
        }


class _BaseClient:
    def __init__(self, config):
        self.config = config
        self.session = requests.Session()
        self.session.headers.update({
            "accept": "application/json",
            "User-Agent": config.user_agent,
        })

    def _get(self, url, params=None, headers=None, retries=3):
        last_error = None
        for attempt in range(retries):
            try:
                resp = self.session.get(url, params=params,
                                        headers=headers, timeout=30)
            except requests.RequestException as exc:
                last_error = ApiError("network error calling %s: %s" % (url, exc))
                time.sleep(2 ** attempt)
                continue
            if resp.status_code == 429:
                last_error = RateLimitError(
                    "rate limited by %s (HTTP 429)" % url)
                time.sleep(2 ** attempt * 5)
                continue
            if resp.status_code in (401, 403):
                raise ApiKeyError(
                    "HTTP %s from %s: this endpoint needs a CoinGecko API "
                    "key. Set COINGECKO_API_KEY." % (resp.status_code, url))
            if resp.status_code != 200:
                raise ApiError("HTTP %s from %s: %s"
                               % (resp.status_code, url, resp.text[:200]))
            return resp.json()
        raise last_error

    @staticmethod
    def _f(value):
        try:
            return float(value) if value is not None else None
        except (TypeError, ValueError):
            return None


class CoinGeckoClient(_BaseClient):
    """Primary data source: the CoinGecko API (needs an API key)."""

    source_name = "CoinGecko API"

    def __init__(self, config):
        super().__init__(config)
        self.base = config.coingecko_base.rstrip("/")
        self.key_headers = {"x-cg-pro-api-key": config.coingecko_api_key} \
            if config.coingecko_api_key else {}

    def _cg(self, path, params=None):
        return self._get(self.base + path, params=params,
                         headers=self.key_headers or None)

    def get_token(self, address):
        data = self._cg("/onchain/networks/solana/tokens/%s" % address)
        attr = data["data"]["attributes"]
        return TokenData(
            address=address,
            name=attr.get("name"),
            symbol=attr.get("symbol"),
            price_usd=self._f(attr.get("price_usd")),
            fdv_usd=self._f(attr.get("fdv_usd")),
            market_cap_usd=self._f(attr.get("market_cap_usd")),
            total_reserve_usd=self._f(attr.get("total_reserve_in_usd")),
            volume_24h_usd=self._f(attr.get("volume_usd", {}).get("h24")),
            price_change_24h_pct=self._f(
                attr.get("price_change_percentage", {}).get("h24")),
            source_url="https://www.geckoterminal.com/solana/tokens/%s" % address,
        )

    def get_token_pools(self, address, limit=10):
        data = self._cg("/onchain/networks/solana/tokens/%s/pools" % address)
        pools = []
        for item in data.get("data", [])[:limit]:
            attr = item["attributes"]
            dex = ((item.get("relationships") or {}).get("dex") or {}).get(
                "data", {}).get("id")
            # attributes.address is the raw pool address; item id carries
            # a network prefix (solana_...) that OHLCV endpoints reject.
            pools.append(self._pool_from_attributes(
                attr.get("address") or item["id"], attr, dex))
        return pools

    def _pool_from_attributes(self, address, attr, dex=None):
        vol = attr.get("volume_usd") or {}
        change = attr.get("price_change_percentage") or {}
        txns = attr.get("transactions") or {}
        h24 = txns.get("h24") or {}
        return PoolData(
            address=address,
            name=attr.get("name"),
            dex=dex or attr.get("dex_id") or attr.get("dex"),
            price_usd=self._f(attr.get("base_token_price_usd")),
            reserve_usd=self._f(attr.get("reserve_in_usd")),
            volume_24h_usd=self._f(vol.get("h24")),
            price_change_24h_pct=self._f(change.get("h24")),
            txns_24h=(h24.get("buys") or 0) + (h24.get("sells") or 0),
            created_at=attr.get("pool_created_at"),
            source_url="https://www.geckoterminal.com/solana/pools/%s" % address,
        )

    def get_pool_ohlcv(self, pool_address, timeframe="day", aggregate=1,
                       limit=30):
        data = self._cg(
            "/onchain/networks/solana/pools/%s/ohlcv/%s"
            % (pool_address, timeframe),
            params={"aggregate": aggregate, "limit": limit})
        candles = []
        for row in data.get("data", {}).get("attributes", {}).get("ohlcv_list", []):
            candles.append({
                "timestamp": row[0],
                "open": self._f(row[1]),
                "high": self._f(row[2]),
                "low": self._f(row[3]),
                "close": self._f(row[4]),
                "volume": self._f(row[5]),
            })
        return candles

    def get_token_info(self, address):
        data = self._cg("/onchain/networks/solana/tokens/%s/info" % address)
        return data.get("data", {}).get("attributes", {}) or {}

    def get_top_holders(self, address, limit=10):
        """Top holders. Returns None when the plan/endpoint has no data."""
        try:
            data = self._cg(
                "/onchain/networks/solana/tokens/%s/holders" % address)
        except ApiError:
            return None
        holders = []
        for item in (data.get("data") or [])[:limit]:
            attr = item.get("attributes", {})
            holders.append({
                "address": attr.get("address"),
                "balance": self._f(attr.get("balance")),
                "percentage": self._f(attr.get("percentage")),
            })
        return holders or None

    def get_trending_pools(self, network="solana", limit=10):
        data = self._cg("/onchain/networks/%s/trending_pools" % network)
        pools = []
        for item in data.get("data", [])[:limit]:
            dex = ((item.get("relationships") or {}).get("dex") or {}).get(
                "data", {}).get("id")
            pools.append(self._pool_from_attributes(
                item["attributes"].get("address") or item["id"],
                item["attributes"], dex))
        return pools

    def get_top_gainers_losers(self, duration="24h", top_coins=100):
        data = self._cg("/coins/top_gainers_losers",
                        params={"vs_currency": "usd",
                                "duration": duration,
                                "top_coins": top_coins})
        return data

    def search(self, query):
        """Onchain search: resolves a ticker/name to token mint addresses."""
        data = self._cg("/onchain/search", params={"query": query})
        tokens = []
        for item in data.get("data", []):
            if item.get("type") != "token":
                continue
            attr = item.get("attributes", {})
            tokens.append({
                "address": attr.get("address"),
                "name": attr.get("name"),
                "symbol": attr.get("symbol"),
            })
        return tokens

    def get_simple_price(self, coin_id, vs_currency="usd"):
        return self._cg("/simple/price",
                        params={"ids": coin_id,
                                "vs_currencies": vs_currency})


class GeckoTerminalClient(CoinGeckoClient):
    """Development fallback: the free GeckoTerminal API (no key).

    Same onchain data shape as the CoinGecko onchain endpoints, minus
    top holders. Used only when no CoinGecko API key is configured.
    """

    source_name = "GeckoTerminal API (dev fallback)"

    def __init__(self, config):
        _BaseClient.__init__(self, config)
        self.base = config.geckoterminal_base.rstrip("/")
        self.key_headers = {}

    def _cg(self, path, params=None):
        # GeckoTerminal paths have no /onchain prefix:
        # /onchain/networks/... (CoinGecko) -> /networks/... (GeckoTerminal)
        if path.startswith("/onchain/"):
            path = path[len("/onchain"):]
        return self._get(self.base + path, params=params)

    def get_top_holders(self, address, limit=10):
        return None

    def get_top_gainers_losers(self, duration="24h", top_coins=100):
        raise ApiError("top gainers/losers is not available in the "
                       "GeckoTerminal fallback; set COINGECKO_API_KEY.")

    def search(self, query):
        raise ApiError("token search is not available in the "
                       "GeckoTerminal fallback (no search endpoint); set "
                       "COINGECKO_API_KEY or pass a mint address directly.")


def build_client(config=None):
    """Return the CoinGecko client when a key exists, else the fallback."""
    config = config or Config()
    if config.has_coingecko_key:
        return CoinGeckoClient(config)
    return GeckoTerminalClient(config)
