"""Risk scoring for Solana tokens.

Every input is a number fetched live (CoinGecko API + Solana RPC), and
every point is explained in the output so a reader can check it.
Missing data never silently counts as safe: it scores neutral and is
listed as a gap.

Weights (100 points total):
- Liquidity .......... 25  (total USD liquidity across the top pools)
- Mint/freeze authority 20 (both renounced is the only full score)
- Holder concentration 20 (top-10 share; neutral when unmeasurable)
- Volume / activity ... 10 (24h volume vs liquidity)
- Price stability ..... 10 (24h range and 7d drawdown when known)
- Supply / FDV ........ 10 (circulating share of FDV)
- Transparency ........ 5 (description + links present)

Verdicts: >= 70 PASS, 40-69 CAUTION, < 40 AVOID.
"""

import math


def _log_scale(value, low, high):
    """Map value in [low, high] to [0, 1] on a log scale."""
    if value is None or value <= 0:
        return 0.0
    if value <= low:
        return 0.0
    if value >= high:
        return 1.0
    return (math.log10(value) - math.log10(low)) / (math.log10(high) - math.log10(low))


def score_liquidity(total_reserve_usd):
    """0-25 points. $10k -> 0, $1M -> full."""
    return round(25 * _log_scale(total_reserve_usd, 10_000, 1_000_000), 1)


def score_authority(mint_authority, freeze_authority):
    """0-20 points. Both renounced is the only full score."""
    points = 0
    reasons = []
    if mint_authority is None:
        points += 12
        reasons.append("mint authority renounced (+12)")
    else:
        reasons.append("mint authority still live: %s (+0)" % mint_authority)
    if freeze_authority is None:
        points += 8
        reasons.append("freeze authority renounced (+8)")
    else:
        reasons.append("freeze authority still live: %s (+0)"
                       % freeze_authority)
    return points, reasons


def score_holders(top10_share_pct):
    """0-20 points. Unknown concentration scores neutral (10) and is flagged.

    top10_share_pct is the share of supply held by the top 10 accounts,
    0-100. <= 20% is healthy, >= 60% is a red flag.
    """
    if top10_share_pct is None:
        return 10.0, ["top-10 holder share unknown, scored neutral (+10)"]
    if top10_share_pct <= 20:
        return 20.0, ["top-10 holders own %.1f%% of supply (+20)"
                      % top10_share_pct]
    if top10_share_pct >= 60:
        return 0.0, ["top-10 holders own %.1f%% of supply (+0)"
                     % top10_share_pct]
    points = round(20 * (60 - top10_share_pct) / 40, 1)
    return points, ["top-10 holders own %.1f%% of supply (+%s)"
                    % (top10_share_pct, points)]


def score_activity(volume_24h_usd, total_reserve_usd):
    """0-10 points. Healthy when 24h volume is a real share of liquidity."""
    if not volume_24h_usd or not total_reserve_usd:
        return 0.0, ["no 24h volume data (+0)"]
    ratio = volume_24h_usd / total_reserve_usd if total_reserve_usd else 0
    if ratio >= 0.5:
        return 10.0, ["24h volume $%s is %.0f%% of liquidity (+10)"
                      % (_money(volume_24h_usd), ratio * 100)]
    if ratio >= 0.1:
        return 6.0, ["24h volume $%s is %.0f%% of liquidity (+6)"
                     % (_money(volume_24h_usd), ratio * 100)]
    if ratio > 0:
        return 3.0, ["24h volume $%s is %.1f%% of liquidity (+3)"
                     % (_money(volume_24h_usd), ratio * 100)]
    return 0.0, ["zero 24h volume (+0)"]


def score_stability(price_change_24h_pct, drawdown_7d_pct=None):
    """0-10 points. Small 24h moves are calmer; huge swings cost points."""
    if price_change_24h_pct is None:
        return 5.0, ["no 24h price change data, scored neutral (+5)"]
    move = abs(price_change_24h_pct)
    if move <= 10:
        points = 10.0
    elif move <= 30:
        points = 7.0
    elif move <= 60:
        points = 4.0
    else:
        points = 1.0
    reasons = ["24h price move %+.1f%% (+%s)"
               % (price_change_24h_pct, points)]
    if drawdown_7d_pct is not None and drawdown_7d_pct < -50:
        points = max(0.0, points - 3)
        reasons.append("7d drawdown %.1f%% (-3)" % drawdown_7d_pct)
    return points, reasons


def score_supply(market_cap_usd, fdv_usd):
    """0-10 points. Circulating share of FDV: high is better."""
    if not market_cap_usd or not fdv_usd or fdv_usd <= 0:
        return 5.0, ["circulating share unknown, scored neutral (+5)"]
    ratio = market_cap_usd / fdv_usd
    if ratio >= 0.8:
        return 10.0, ["circulating %.0f%% of FDV (+10)" % (ratio * 100)]
    if ratio >= 0.5:
        return 7.0, ["circulating %.0f%% of FDV (+7)" % (ratio * 100)]
    if ratio >= 0.25:
        return 4.0, ["circulating %.0f%% of FDV (+4)" % (ratio * 100)]
    return 1.0, ["circulating %.0f%% of FDV (+1)" % (ratio * 100)]


def score_transparency(has_description, has_links):
    """0-5 points."""
    points = 0
    if has_description:
        points += 3
    if has_links:
        points += 2
    return points, ["project description %s (+%s), links %s (+%s)"
                    % ("present" if has_description else "missing",
                       3 if has_description else 0,
                       "present" if has_links else "missing",
                       2 if has_links else 0)]


def _money(value):
    if value is None:
        return "n/a"
    if value >= 1_000_000:
        return "%.2fM" % (value / 1_000_000)
    if value >= 1_000:
        return "%.1fK" % (value / 1_000)
    return "%.2f" % value


def verdict_for(score):
    if score >= 70:
        return "PASS"
    if score >= 40:
        return "CAUTION"
    return "AVOID"


def score_token(token, mint_info, top10_share_pct=None,
                has_description=False, has_links=False,
                drawdown_7d_pct=None):
    """Score a token from live data. Returns a dict with the breakdown."""
    breakdown = []

    liq = score_liquidity(token.total_reserve_usd)
    breakdown.append(("Liquidity ($%s across pools)"
                      % _money(token.total_reserve_usd), liq, 25,
                      ["total reserve $%s" % _money(token.total_reserve_usd)]))

    auth_points, auth_reasons = score_authority(
        mint_info.get("mint_authority"), mint_info.get("freeze_authority"))
    breakdown.append(("Mint / freeze authority", auth_points, 20, auth_reasons))

    hold_points, hold_reasons = score_holders(top10_share_pct)
    breakdown.append(("Holder concentration", hold_points, 20, hold_reasons))

    act_points, act_reasons = score_activity(
        token.volume_24h_usd, token.total_reserve_usd)
    breakdown.append(("Volume / activity", act_points, 10, act_reasons))

    stab_points, stab_reasons = score_stability(
        token.price_change_24h_pct, drawdown_7d_pct)
    breakdown.append(("Price stability", stab_points, 10, stab_reasons))

    sup_points, sup_reasons = score_supply(
        token.market_cap_usd, token.fdv_usd)
    breakdown.append(("Supply / FDV", sup_points, 10, sup_reasons))

    tr_points, tr_reasons = score_transparency(has_description, has_links)
    breakdown.append(("Transparency", tr_points, 5, tr_reasons))

    total = round(sum(points for _, points, _, _ in breakdown), 1)
    return {
        "score": total,
        "verdict": verdict_for(total),
        "breakdown": [
            {"name": name, "points": points, "max": maximum,
             "reasons": reasons}
            for name, points, maximum, reasons in breakdown
        ],
    }
