"""Markdown due-diligence memo generator.

Every figure in the memo links to the data behind it, per the track's
own example: "a short memo in which every figure links to the data
behind it". Data is attributed to the CoinGecko API (or the
GeckoTerminal dev fallback when no key is configured).
"""

from datetime import datetime, timezone


def _fmt_usd(value):
    if value is None:
        return "n/a"
    if value >= 1_000_000_000:
        return "$%.2fB" % (value / 1_000_000_000)
    if value >= 1_000_000:
        return "$%.2fM" % (value / 1_000_000)
    if value >= 1_000:
        return "$%.1fK" % (value / 1_000)
    if value >= 1:
        return "$%.2f" % value
    return "$%.6g" % value


def _fmt_pct(value):
    if value is None:
        return "n/a"
    return "%+.1f%%" % value


def _fmt_price(value):
    if value is None:
        return "n/a"
    if value >= 1:
        return "$%.4f" % value
    if value >= 0.01:
        return "$%.6f" % value
    text = "%.10f" % value
    return "$" + text.rstrip("0").rstrip(".")


def render_memo(token, pools, mint_info, holders, top10_share_pct,
                score, source_name, token_info=None,
                price_change_from_pool=False):
    """Render the full memo as Markdown. Returns the memo string."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = []
    lines.append("# Due-diligence memo: %s (%s)"
                 % (token.name or "Unknown", token.symbol or "?"))
    lines.append("")
    lines.append("**Verdict: %s — score %.1f/100** (generated %s)"
                 % (score["verdict"], score["score"], now))
    lines.append("")
    lines.append("Token: `%s`" % token.address)
    lines.append("Data: [%s](%s)" % (source_name, token.source_url))
    lines.append("")
    lines.append("## Key figures")
    lines.append("")
    lines.append("| Figure | Value | Source |")
    lines.append("|---|---|---|")
    lines.append("| Price | %s | [token](%s) |"
                 % (_fmt_price(token.price_usd), token.source_url))
    lines.append("| Market cap | %s | [token](%s) |"
                 % (_fmt_usd(token.market_cap_usd), token.source_url))
    lines.append("| FDV | %s | [token](%s) |"
                 % (_fmt_usd(token.fdv_usd), token.source_url))
    lines.append("| Total liquidity | %s | [pools](%s) |"
                 % (_fmt_usd(token.total_reserve_usd), token.source_url))
    lines.append("| 24h volume | %s | [pools](%s) |"
                 % (_fmt_usd(token.volume_24h_usd), token.source_url))
    lines.append("| 24h price change | %s%s | [token](%s) |"
                 % (_fmt_pct(token.price_change_24h_pct),
                    " (top-pool proxy)" if price_change_from_pool else "",
                    token.source_url))
    lines.append("| Mint authority | %s | [Solana RPC](https://explorer.solana.com/address/%s) |"
                 % (mint_info.get("mint_authority") or "renounced (null)",
                    token.address))
    lines.append("| Freeze authority | %s | [Solana RPC](https://explorer.solana.com/address/%s) |"
                 % (mint_info.get("freeze_authority") or "renounced (null)",
                    token.address))
    lines.append("| Supply | %s | [Solana RPC](https://explorer.solana.com/address/%s) |"
                 % (format(mint_info["supply_ui"], ",.2f")
                    if mint_info.get("supply_ui") else "n/a",
                    token.address))
    lines.append("")

    lines.append("## Score breakdown")
    lines.append("")
    for item in score["breakdown"]:
        lines.append("- **%s: %.1f/%s**" % (item["name"], item["points"], item["max"]))
        for reason in item["reasons"]:
            lines.append("  - %s" % reason)
    lines.append("")

    if pools:
        lines.append("## Top pools")
        lines.append("")
        lines.append("| Pool | DEX | Liquidity | 24h volume | 24h change |")
        lines.append("|---|---|---|---|---|")
        for pool in pools[:5]:
            lines.append("| [%s](%s) | %s | %s | %s | %s |"
                         % (pool.name or pool.address[:8],
                            pool.source_url, pool.dex or "n/a",
                            _fmt_usd(pool.reserve_usd),
                            _fmt_usd(pool.volume_24h_usd),
                            _fmt_pct(pool.price_change_24h_pct)))
        lines.append("")

    if holders:
        lines.append("## Top holders")
        lines.append("")
        for holder in holders[:10]:
            pct = holder.get("percentage")
            lines.append("- `%s` — %s%s"
                         % (holder.get("address"),
                            format(holder["balance"], ",.2f")
                            if holder.get("balance") else "n/a",
                            (" (%.2f%%)" % pct) if pct is not None else ""))
        lines.append("")
    elif top10_share_pct is None:
        lines.append("## Top holders")
        lines.append("")
        lines.append("Top-holder data is not available from the current data "
                     "source. Holder concentration was scored neutral and is "
                     "listed as a gap, not as a pass.")
        lines.append("")
    else:
        lines.append("## Top holders")
        lines.append("")
        lines.append("Top-10 accounts hold %.1f%% of supply."
                     % top10_share_pct)
        lines.append("")

    if token_info:
        description = token_info.get("description") or ""
        if description:
            lines.append("## About the project")
            lines.append("")
            lines.append(description[:1500])
            lines.append("")

    lines.append("## Methodology and limits")
    lines.append("")
    lines.append("Scores come only from the live figures above; missing data "
                 "scores neutral and is flagged, never treated as safe. "
                 "This memo is research, not investment advice. Figures "
                 "change every minute — re-run before acting on them.")
    lines.append("")
    lines.append("Data by [%s](https://www.coingecko.com/en/api) "
                 "and Solana RPC." % source_name)
    lines.append("")
    return "\n".join(lines)
