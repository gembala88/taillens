"""Configuration for TailLens.

All secrets come from the environment, never from code. Copy
``.env.example`` to ``.env`` and fill it in, or export the variables.

- COINGECKO_API_KEY: CoinGecko API key (Analyst plan from the
  CoinGecko x Superteam hackathon access form, or any free Demo key).
  When it is set, TailLens talks to the CoinGecko API. When it is
  absent, TailLens uses the free GeckoTerminal API as a development
  fallback for onchain reads only, and says so in its output.
- COINGECKO_API_BASE: override the CoinGecko base URL
  (default https://api.coingecko.com/api/v3).
- SOLANA_RPC_URL: Solana JSON-RPC endpoint
  (default https://api.mainnet-beta.solana.com).
"""

import os

DEFAULT_COINGECKO_BASE = "https://api.coingecko.com/api/v3"
DEFAULT_GECKOTERMINAL_BASE = "https://api.geckoterminal.com/api/v2"
DEFAULT_SOLANA_RPC = "https://api.mainnet-beta.solana.com"


def _env(name, default=None):
    value = os.environ.get(name)
    if value is None or value == "":
        return default
    return value


class Config:
    def __init__(self, env=None):
        get = (env or os.environ).get
        self.coingecko_api_key = get("COINGECKO_API_KEY") or None
        self.coingecko_base = get("COINGECKO_API_BASE") or DEFAULT_COINGECKO_BASE
        self.geckoterminal_base = (
            get("GECKOTERMINAL_API_BASE") or DEFAULT_GECKOTERMINAL_BASE
        )
        self.solana_rpc_url = get("SOLANA_RPC_URL") or DEFAULT_SOLANA_RPC
        self.user_agent = "TailLens/0.1 (Superteam x CoinGecko hackathon)"

    @property
    def has_coingecko_key(self):
        return bool(self.coingecko_api_key)

    @property
    def data_source_name(self):
        return "CoinGecko API" if self.has_coingecko_key else "GeckoTerminal API (dev fallback)"


def load_dotenv(path=".env"):
    """Minimal .env loader (KEY=VALUE lines, no external dependency)."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                os.environ.setdefault(key, value)
    except FileNotFoundError:
        pass
