"""TailLens command-line interface.

Commands:
  taillens dd <mint-or-ticker> [--out FILE] [--json FILE]
      Full due-diligence pass: market + onchain data, Solana RPC checks,
      risk score, and a Markdown memo with a source link per figure.
  taillens watch <mint> [--interval SECONDS] [--threshold PCT]
      [--rounds N]
      Poll a token and explain every sharp move from live data.
  taillens movers [--duration 24h]
      Solana's top gainers and losers with a one-line read each.
"""

import argparse
import json
import sys

from .analysis import analyze, resolve_ticker
from .coingecko import ApiError, build_client
from .config import Config, load_dotenv
from .solana_rpc import SolanaRpcClient
from .watcher import Watcher


def _is_mint(value):
    return len(value) >= 32 and len(value) <= 44 and " " not in value


def _build_stack():
    load_dotenv()
    config = Config()
    client = build_client(config)
    rpc = SolanaRpcClient(config)
    return config, client, rpc


def cmd_dd(args):
    config, client, rpc = _build_stack()
    address = args.target
    if not _is_mint(address):
        resolved = resolve_ticker(client, address)
        if not resolved or not resolved[0]:
            print("Could not resolve %r to a Solana token." % address,
                  file=sys.stderr)
            return 2
        address, name, symbol = resolved
        print("Resolved %r to %s (%s) at %s"
              % (args.target, name, symbol, address))
    print("Data source: %s" % client.source_name)
    if not config.has_coingecko_key:
        print("Note: no COINGECKO_API_KEY set — using the free "
              "GeckoTerminal API as a development fallback. Set the key "
              "to use the CoinGecko API.")
    result = analyze(client, rpc, address)
    print(result["memo"])
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(result["memo"])
        print("Memo written to %s" % args.out)
    if args.json:
        payload = {k: v for k, v in result.items() if k != "memo"}
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
        print("JSON written to %s" % args.json)
    return 0


def cmd_watch(args):
    _config, client, _rpc = _build_stack()
    watcher = Watcher(client, args.mint, interval=args.interval,
                      threshold=args.threshold)
    try:
        watcher.run(rounds=args.rounds)
    except KeyboardInterrupt:
        print("\nStopped.")
    return 0


def cmd_movers(args):
    _config, client, _rpc = _build_stack()
    try:
        data = client.get_top_gainers_losers(duration=args.duration)
    except ApiError as exc:
        print("Movers need the CoinGecko API: %s" % exc, file=sys.stderr)
        return 2
    print("Top gainers (%s):" % args.duration)
    for coin in (data.get("top_gainers") or [])[:10]:
        print("  +%-8s %-12s %s (%s)"
              % ("%s%%" % coin.get("usd_24h_change", "?"),
                 coin.get("symbol", "?"), coin.get("name", "?"),
                 coin.get("id", "?")))
    print("Top losers (%s):" % args.duration)
    for coin in (data.get("top_losers") or [])[:10]:
        print("  %-9s %-12s %s (%s)"
              % ("%s%%" % coin.get("usd_24h_change", "?"),
                 coin.get("symbol", "?"), coin.get("name", "?"),
                 coin.get("id", "?")))
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="taillens",
        description="Solana long-tail due-diligence agent "
                    "(CoinGecko API x Superteam hackathon).")
    sub = parser.add_subparsers(dest="command", required=True)

    dd = sub.add_parser("dd", help="due-diligence memo for a token")
    dd.add_argument("target", help="Solana mint address, ticker or name")
    dd.add_argument("--out", help="write the Markdown memo to this file")
    dd.add_argument("--json", help="write the raw report JSON to this file")
    dd.set_defaults(func=cmd_dd)

    watch = sub.add_parser("watch", help="watch a token, explain sharp moves")
    watch.add_argument("mint", help="Solana mint address")
    watch.add_argument("--interval", type=int, default=300,
                       help="seconds between polls (default 300)")
    watch.add_argument("--threshold", type=float, default=15.0,
                       help="price move %% that triggers an explanation "
                            "(default 15)")
    watch.add_argument("--rounds", type=int, default=None,
                       help="stop after N polls (default: run forever)")
    watch.set_defaults(func=cmd_watch)

    movers = sub.add_parser("movers", help="Solana top gainers and losers")
    movers.add_argument("--duration", default="24h",
                        choices=["1h", "24h", "7d", "14d", "30d", "1y"])
    movers.set_defaults(func=cmd_movers)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except ApiError as exc:
        print("API error: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
