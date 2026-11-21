import argparse

from .collect import collect
from .history import EXPECTED_SECONDS


def main():
    parser = argparse.ArgumentParser(description="Public Polymarket liquidity research")
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--data-dir", default="data")
    c.add_argument("--top", type=int, default=50)
    c.add_argument("--trade-limit", type=int, default=100)
    c.add_argument("--interval", type=float, default=0.15)
    c.add_argument("--expected-seconds", type=float, default=EXPECTED_SECONDS)
    a = sub.add_parser("analyze")
    a.add_argument("--data-dir", default="data")
    a.add_argument("--output", default="reports/first_read.md")
    a.add_argument("--horizon-minutes", type=float, default=2)
    args = parser.parse_args()
    if args.command == "collect":
        if (
            not 1 <= args.top <= 500
            or not 1 <= args.trade_limit <= 500
            or args.interval < 0
            or args.expected_seconds <= 0
        ):
            parser.error(
                "top/trade-limit must be 1..500, interval nonnegative, expected-seconds positive"
            )
        collect(
            args.data_dir,
            args.top,
            args.trade_limit,
            args.interval,
            args.expected_seconds,
        )
    else:
        from .analyze import analyze

        if args.horizon_minutes <= 0:
            parser.error("horizon must be positive")
        analyze(args.data_dir, args.output, args.horizon_minutes)


if __name__ == "__main__":
    main()
