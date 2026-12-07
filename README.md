# TailLens — Solana Long-Tail Due-Diligence Agent

> **Built for the CoinGecko API × Superteam Solana Hackathon**
> ("Long Tail: AI Agents with Coingecko Data", 1–15 Dec 2026)

Give TailLens a Solana token mint address (or ticker) and it writes a
due-diligence memo in which **every figure links to the data behind
it**: price, liquidity, volume, holder concentration, mint/freeze
authority, and a 0–100 risk score with a PASS / CAUTION / AVOID
verdict. It can also **watch** a token and explain sharp moves from
live data only — no invented causes.

## Why TailLens is different

- **It works on its own.** `taillens watch` polls a token on a
  schedule and explains sharp moves as they happen — the agent keeps
  working without being asked again. That is the track's lens:
  an agent that acts reliably on its own, with answers grounded
  in data.
- **A decision memo, not raw data.** Every memo ends in a
  PASS / CAUTION / AVOID verdict with a visible scoring breakdown,
  and every figure in it links to the data behind it. A reader gets
  the call in 30 seconds and can check every number.
- **Holder and security depth.** Mint and freeze authority are
  checked live over Solana RPC, top-10 holder share is measured,
  and pool age and transparency feed one explainable 0–100 score —
  instead of a generic "DYOR" dump.

```bash
python -m taillens dd DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263
python -m taillens watch DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263 --interval 300
python -m taillens movers
```

## Quick start

```bash
git clone https://github.com/gembala88/taillens.git
cd taillens
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then put your key in .env
python -m taillens dd <solana-mint-address>
```

Requirements: Python 3.10+, `requests`. No other dependencies.

### API key

TailLens reads `COINGECKO_API_KEY` from the environment (or `.env`).
With a key it talks to the **CoinGecko API** (Analyst plan from the
hackathon access form, or any free Demo key). Without a key it uses
the free **GeckoTerminal API** as a development fallback for onchain
reads and says so in its output — the scored checks still run, but
top-holder data is unavailable and the memo flags that as a gap
instead of a pass.

```bash
# .env
COINGECKO_API_KEY=your-key-here
# SOLANA_RPC_URL=https://api.mainnet-beta.solana.com   # optional override
```

Never commit a real key. `.env` is git-ignored; only `.env.example`
ships in this repo.

## How CoinGecko API is used

CoinGecko API data is the core of every answer. The agent calls:

| Endpoint | Used for |
|---|---|
| `GET /onchain/networks/solana/tokens/{address}` | Price, FDV, market cap, reserves, 24h volume |
| `GET /onchain/networks/solana/tokens/{address}/pools` | Top pools: DEX, liquidity, volume, 24h change |
| `GET /onchain/networks/solana/pools/{pool}/ohlcv/{timeframe}` | Price history for the move explainer |
| `GET /onchain/networks/solana/tokens/{address}/info` | Project description and links (transparency score) |
| `GET /onchain/networks/solana/tokens/{address}/holders` | Top-holder concentration (when the plan includes it) |
| `GET /onchain/networks/{network}/trending_pools` | New-pool activity for the move explainer |
| `GET /coins/top_gainers_losers` | Solana-wide context for `taillens movers` |
| `GET /search` | Resolving a ticker/name to a mint address |

Every figure in the memo links back to its source. When a feed has no
token-level 24h change (the free fallback), the top pool's change is
used and labelled "(top-pool proxy)". Missing data scores neutral and
is listed as a gap — never silently treated as safe.

## How Solana is used

- **Solana onchain data** is the other half of every verdict: the
  agent reads the token mint account over Solana JSON-RPC
  (`getAccountInfo`, `getTokenSupply`, `getTokenLargestAccounts`) to
  check whether the **mint authority** and **freeze authority** are
  still live, the total supply, and the top-10 holder share.
- All reads are against Solana mainnet (`api.mainnet-beta.solana.com`
  by default). The agent never signs a transaction, never holds keys,
  and never moves funds — it is a research and monitoring agent.

## Commands

```
taillens dd <mint-or-ticker> [--out memo.md] [--json report.json]
    Full due-diligence pass + Markdown memo.

taillens watch <mint> [--interval 300] [--threshold 15] [--rounds N]
    Poll a token; on a move >= threshold %, print a "Why did it
    move?" explanation built from live price, volume, liquidity and
    new-pool data.

taillens movers [--duration 24h]
    Top Solana gainers and losers (CoinGecko API).
```

## Scoring

| Area | Max | What it measures |
|---|---|---|
| Liquidity | 25 | Total USD liquidity across top pools (log scale $10K–$1M) |
| Mint / freeze authority | 20 | Both renounced is the only full score |
| Holder concentration | 20 | Top-10 share of supply (neutral when unmeasurable) |
| Volume / activity | 10 | 24h volume as a share of liquidity |
| Price stability | 10 | 24h move size, 7d drawdown when known |
| Supply / FDV | 10 | Circulating share of fully diluted value |
| Transparency | 5 | Project description + links present |

**Verdicts:** ≥ 70 PASS · 40–69 CAUTION · < 40 AVOID.

## Screenshots

![Due-diligence memo for BONK](demo/screenshot-dd.svg)
![Watch mode explaining a move](demo/screenshot-watch.svg)

## Tests

```bash
python -m unittest discover -s tests
```

32 tests, no network needed (API responses are mocked). A live smoke
run is in [`examples/sample-memo-BONK.md`](examples/sample-memo-BONK.md),
generated with real data on 2026-12-07.

## Demo video

[Watch the 3-minute demo](https://www.youtube.com/watch?v=REPLACE_WITH_VIDEO_ID)
— due-diligence on BONK, then watch mode explaining a move.
(The script is in [`demo/demo-script.md`](demo/demo-script.md).)

## What was built during the hackathon

TailLens is a new project, started 7 Dec 2026 for this hackathon.
Everything in this repo was built 7–15 Dec 2026.

## Attribution

Market and onchain data by [CoinGecko API](https://www.coingecko.com/en/api).
Solana data via Solana JSON-RPC. This project is not affiliated with
CoinGecko, Superteam, or Solana.

## License

MIT. See [LICENSE](LICENSE).
