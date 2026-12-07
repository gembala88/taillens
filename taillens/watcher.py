"""Watch mode and the "Why did it move?" explainer.

The watch loop polls a token on a fixed interval, keeps the last
snapshot, and fires an explanation whenever the price moves beyond
the threshold. The explanation is built only from live numbers:
price action, volume change, new-pool activity and the wider Solana
movers context. Nothing is invented; when a cause cannot be seen in
the data, the explainer says so.
"""

import time
from datetime import datetime, timezone


def _pct_change(old, new):
    if old in (None, 0) or new is None:
        return None
    return (new - old) / old * 100


def explain_move(token_before, token_after, pools_before, pools_after,
                 movers_context=None, source_name="CoinGecko API"):
    """Explain a sharp move from two snapshots. Returns markdown text."""
    price_change = _pct_change(token_before.price_usd, token_after.price_usd)
    vol_change = _pct_change(token_before.volume_24h_usd,
                             token_after.volume_24h_usd)
    liq_change = _pct_change(token_before.total_reserve_usd,
                             token_after.total_reserve_usd)
    lines = []
    lines.append("## Why did %s (%s) move?"
                 % (token_after.name, token_after.symbol))
    lines.append("")
    lines.append("- Price: %s -> %s (%s)"
                 % (_price(token_before.price_usd),
                    _price(token_after.price_usd),
                    _pct(price_change)))
    lines.append("- 24h volume: %s -> %s (%s)"
                 % (_usd(token_before.volume_24h_usd),
                    _usd(token_after.volume_24h_usd),
                    _pct(vol_change)))
    lines.append("- Liquidity: %s -> %s (%s)"
                 % (_usd(token_before.total_reserve_usd),
                    _usd(token_after.total_reserve_usd),
                    _pct(liq_change)))
    lines.append("")
    before_ids = {p.address for p in pools_before}
    new_pools = [p for p in pools_after if p.address not in before_ids]
    if new_pools:
        lines.append("New pools since the last check:")
        for pool in new_pools:
            lines.append("- %s on %s, liquidity %s ([pool](%s))"
                         % (pool.name, pool.dex, _usd(pool.reserve_usd),
                            pool.source_url))
        lines.append("")
    causes = []
    if price_change is not None and abs(price_change) >= 5:
        if vol_change is not None and vol_change > 50:
            causes.append("a volume surge (+%.0f%% 24h volume) came with "
                          "the move" % vol_change)
        if liq_change is not None and liq_change <= -5:
            causes.append("liquidity fell %.0f%%, which amplifies price "
                          "swings" % abs(liq_change))
        if new_pools:
            causes.append("%d new pool(s) appeared, adding trading venues"
                          % len(new_pools))
    if movers_context:
        causes.append("Solana-wide context: %s" % movers_context)
    if causes:
        lines.append("What the data shows:")
        for cause in causes:
            lines.append("- %s." % cause)
    else:
        lines.append("No single cause is visible in the fetched data: the "
                     "move is not matched by a volume surge, a liquidity "
                     "shift or new pools in this window.")
    lines.append("")
    lines.append("Sources: [%s](%s), Solana pools via the same feed."
                 % (source_name, token_after.source_url))
    return "\n".join(lines)


def _price(value):
    if value is None:
        return "n/a"
    if value >= 1:
        return "$%.4f" % value
    if value >= 0.01:
        return "$%.6f" % value
    return "$" + ("%.10f" % value).rstrip("0").rstrip(".")


def _usd(value):
    if value is None:
        return "n/a"
    if value >= 1_000_000:
        return "$%.2fM" % (value / 1_000_000)
    if value >= 1_000:
        return "$%.1fK" % (value / 1_000)
    return "$%.2f" % value


def _pct(value):
    if value is None:
        return "n/a"
    return "%+.1f%%" % value


class Watcher:
    """Poll a token and explain sharp moves until stopped."""

    def __init__(self, client, address, interval=300, threshold=15.0,
                 on_event=None, sleep=time.sleep):
        self.client = client
        self.address = address
        self.interval = interval
        self.threshold = threshold
        self.on_event = on_event or (lambda text: print(text))
        self._sleep = sleep

    def snapshot(self):
        token = self.client.get_token(self.address)
        pools = self.client.get_token_pools(self.address, limit=10)
        return token, pools

    def run(self, rounds=None):
        """Poll forever (rounds=None) or for a fixed number of rounds."""
        token_before, pools_before = self.snapshot()
        stamp = datetime.now(timezone.utc).strftime("%H:%M:%S UTC")
        self.on_event("[%s] Watching %s (%s) at %s — threshold +/-%s%%, "
                      "every %ss."
                      % (stamp, token_before.name, token_before.symbol,
                         _price(token_before.price_usd), self.threshold,
                         self.interval))
        count = 0
        while rounds is None or count < rounds:
            self._sleep(self.interval)
            count += 1
            token_after, pools_after = self.snapshot()
            change = _pct_change(token_before.price_usd,
                                 token_after.price_usd)
            if change is not None and abs(change) >= self.threshold:
                self.on_event(explain_move(
                    token_before, token_after, pools_before, pools_after,
                    source_name=self.client.source_name))
            token_before, pools_before = token_after, pools_after
        return count
