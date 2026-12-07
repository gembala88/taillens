# TailLens demo video — script (target 2:00–2:30, max 3:00)

Narration is English (hackathon judges). All terminal footage is real
`taillens` output against live data; no mocked screens.

## Scene 1 — Title (0:00–0:08)
Visual: title card. "TailLens — due-diligence for Solana's long tail."
Narration: "TailLens. Due diligence for Solana's long tail."

## Scene 2 — The problem (0:08–0:30)
Visual: terminal, `taillens dd <BONK mint>`.
Narration: "Every day, hundreds of new tokens launch on Solana. Most are
noise. Some are traps. TailLens tells you which is which — in ten seconds."

## Scene 3 — The memo (0:30–1:20)
Visual: memo scrolling — verdict, key figures, score breakdown, pools.
Narration: "Give it any Solana token. It pulls live market and onchain
data from the CoinGecko API — price, liquidity, pools — and checks the
mint on Solana itself. Is the mint authority renounced? Can the supply
be frozen? Who holds the tokens? Every number is scored and explained.
Eighty-five out of a hundred — a pass. And every figure links to the
data behind it, so you can verify each one."

## Scene 4 — Watch mode (1:20–1:55)
Visual: terminal, `taillens watch` + "Why did it move?" explainer.
Narration: "TailLens also watches. When a token moves sharply, it
explains why — from live volume, liquidity, and new pools. No invented
causes: if the data shows nothing, it says so."

## Scene 5 — How it works (1:55–2:20)
Visual: architecture card (CoinGecko API + Solana RPC -> score -> memo).
Narration: "CoinGecko API drives the market data. Solana RPC drives the
onchain checks. The score is transparent — every point has a reason.
Open source, command line, one API key."

## Scene 6 — Close (2:20–2:35)
Visual: closing card with repo URL.
Narration: "Built for the CoinGecko API times Superteam hackathon.
TailLens — know the token before you touch it."

## Narration text (single TTS input, scene breaks marked [pause])
TailLens. Due diligence for Solana's long tail. [pause]
Every day, hundreds of new tokens launch on Solana. Most are noise.
Some are traps. TailLens tells you which is which — in ten seconds.
[pause]
Give it any Solana token. It pulls live market and onchain data from the
CoinGecko API — price, liquidity, pools — and checks the mint on Solana
itself. Is the mint authority renounced? Can the supply be frozen? Who
holds the tokens? Every number is scored and explained. Eighty-five out
of a hundred — a pass. And every figure links to the data behind it, so
you can verify each one. [pause]
TailLens also watches. When a token moves sharply, it explains why —
from live volume, liquidity, and new pools. No invented causes: if the
data shows nothing, it says so. [pause]
CoinGecko API drives the market data. Solana RPC drives the onchain
checks. The score is transparent — every point has a reason. Open
source, command line, one API key. [pause]
Built for the CoinGecko API times Superteam hackathon. TailLens — know
the token before you touch it.
