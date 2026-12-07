"""The due-diligence pipeline: fetch everything, score it, memo it.

One ``analyze`` call drives the whole ``taillens dd`` command:
CoinGecko API (or the GeckoTerminal dev fallback) for market and
onchain data, Solana RPC for mint/freeze authority and supply, then
the scoring engine and the memo renderer.
"""

from . import scoring
from .memo import render_memo


def analyze(client, rpc, address, top_pools=5):
    """Run a full due-diligence pass on a Solana token mint address.

    Returns a dict with token, pools, mint_info, holders,
    top10_share_pct, score and memo.
    """
    token = client.get_token(address)
    pools = client.get_token_pools(address, limit=top_pools)
    price_change_from_pool = False
    if token.price_change_24h_pct is None and pools:
        # Some feeds (GeckoTerminal) carry no token-level 24h change;
        # use the top pool's change instead and say so in the memo.
        token.price_change_24h_pct = pools[0].price_change_24h_pct
        price_change_from_pool = True
    mint_info = rpc.get_mint_info(address)

    holders = None
    top10_share_pct = None
    try:
        holders = client.get_top_holders(address, limit=10)
    except Exception:
        holders = None
    if holders:
        total = sum(h.get("percentage") or 0 for h in holders)
        if total > 0:
            top10_share_pct = total
    if top10_share_pct is None:
        try:
            largest = rpc.get_largest_accounts(address, limit=10)
            supply_ui = mint_info.get("supply_ui")
            if largest and supply_ui:
                held = sum(a.get("amount") or 0 for a in largest)
                top10_share_pct = round(held / supply_ui * 100, 2)
        except Exception:
            top10_share_pct = None

    token_info = {}
    try:
        token_info = client.get_token_info(address) or {}
    except Exception:
        token_info = {}
    description = (token_info.get("description") or "").strip()
    links = token_info.get("links") or token_info.get("websites") or []
    has_links = bool(links)

    score = scoring.score_token(
        token, mint_info, top10_share_pct=top10_share_pct,
        has_description=bool(description), has_links=has_links)
    memo = render_memo(token, pools, mint_info, holders, top10_share_pct,
                       score, client.source_name, token_info,
                       price_change_from_pool=price_change_from_pool)
    return {
        "token": token.as_dict(),
        "pools": [p.as_dict() for p in pools],
        "mint_info": mint_info,
        "holders": holders,
        "top10_share_pct": top10_share_pct,
        "score": score,
        "memo": memo,
        "source": client.source_name,
    }


def resolve_ticker(client, query):
    """Resolve a ticker or name to a Solana token mint address.

    Returns (address, name, symbol) or None. Prefers exact symbol
    matches on the Solana network.
    """
    results = client.search(query)
    query_lower = query.strip().lower()
    best = None
    for item in results:
        symbol = (item.get("symbol") or "").lower()
        name = (item.get("name") or "").lower()
        if symbol == query_lower or name == query_lower:
            best = item
            break
        if best is None and (query_lower in symbol or query_lower in name):
            best = item
    if best is None:
        return None
    address = best.get("address")
    return (address, best.get("name"), best.get("symbol"))
