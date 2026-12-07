"""Solana JSON-RPC client (read-only).

Used for the onchain checks the CoinGecko API does not answer:
whether a token's mint authority and freeze authority are still live,
the total supply, and the largest token accounts (holder concentration).

Default endpoint is the public Solana mainnet RPC
(https://api.mainnet-beta.solana.com). All calls are reads; the agent
never signs a transaction and never moves funds.
"""

import requests

from .config import Config


class SolanaRpcError(Exception):
    pass


class SolanaRpcClient:
    def __init__(self, config=None, url=None):
        self.config = config or Config()
        self.url = url or self.config.solana_rpc_url
        self.session = requests.Session()
        self.session.headers.update({
            "Content-Type": "application/json",
            "User-Agent": self.config.user_agent,
        })

    def _call(self, method, params, retries=3):
        import time
        last_error = None
        for attempt in range(retries):
            try:
                resp = self.session.post(
                    self.url,
                    json={"jsonrpc": "2.0", "id": 1,
                          "method": method, "params": params},
                    timeout=30)
            except requests.RequestException as exc:
                last_error = SolanaRpcError("Solana RPC network error: %s" % exc)
                time.sleep(2 ** attempt)
                continue
            if resp.status_code == 429:
                last_error = SolanaRpcError(
                    "Solana RPC rate limited (HTTP 429) on %s" % method)
                time.sleep(2 ** attempt * 5)
                continue
            if resp.status_code != 200:
                raise SolanaRpcError("Solana RPC HTTP %s: %s"
                                     % (resp.status_code, resp.text[:200]))
            body = resp.json()
            if body.get("error"):
                raise SolanaRpcError("Solana RPC error: %s"
                                     % body["error"].get("message"))
            return body.get("result")
        raise last_error

    def get_mint_info(self, mint_address):
        """Mint + freeze authority and supply for a token mint.

        Returns a dict: mint_authority (address or None), freeze_authority
        (address or None), decimals, supply (raw string), supply_ui (float).
        """
        result = self._call("getAccountInfo",
                            [mint_address, {"encoding": "jsonParsed"}])
        value = (result or {}).get("value") or {}
        info = (value.get("data") or {}).get("parsed", {}).get("info", {})
        supply = self._call("getTokenSupply", [mint_address])
        supply_value = (supply or {}).get("value", {})
        return {
            "mint_authority": info.get("mintAuthority"),
            "freeze_authority": info.get("freezeAuthority"),
            "decimals": info.get("decimals"),
            "supply": supply_value.get("amount"),
            "supply_ui": supply_value.get("uiAmount"),
            "is_initialized": info.get("isInitialized"),
        }

    def get_largest_accounts(self, mint_address, limit=20):
        """Largest token accounts with their share of supply."""
        result = self._call("getTokenLargestAccounts",
                            [mint_address, {"commitment": "confirmed"}])
        value = (result or {}).get("value", [])
        accounts = []
        for item in value[:limit]:
            accounts.append({
                "address": item.get("address"),
                "amount": item.get("uiAmount"),
                "decimals": item.get("decimals"),
            })
        return accounts
