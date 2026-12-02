"""Out-of-sample test of a fixed SPY trend rule on adjusted daily closes."""

import argparse
import csv
from collections import deque
from datetime import date
from pathlib import Path
import tomllib

from quantlab.performance import evaluate

CONFIG = Path(__file__).with_name("config") / "benchmark.toml"


def run(rows, start, exposure, trading_cost, cash_rate, funding_spread):
    closes = deque(maxlen=200)
    previous_close = None
    target = held = queued = 0.0
    net, benchmark, cash = {}, {}, {}
    daily_cash = (1 + cash_rate) ** (1 / 252) - 1
    daily_funding = (1 + cash_rate + funding_spread) ** (1 / 252) - 1
    for session, close in rows:
        if previous_close is not None and session >= start:
            if len(closes) < closes.maxlen:
                raise ValueError("Supply at least 200 closes before the evaluation start")
            market_return = close / previous_close - 1
            benchmark[session] = market_return
            cash[session] = daily_cash
            net[session] = (
                target * market_return
                + max(1 - target, 0) * daily_cash
                - max(target - 1, 0) * daily_funding
                - abs(target - held) * trading_cost
            )
            held = target
        # The close signal is queued for the following close. Its return
        # first accrues over the session after that modeled execution.
        closes.append(close)
        previous_target = exposure if len(closes) == closes.maxlen and close > sum(closes) / len(closes) else 0.0
        target, queued = queued, previous_target
        previous_close = close
    return evaluate(net, benchmark, cash)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prices", type=Path, help="SPY CSV with date and adjusted_close")
    parser.add_argument("--start", required=True, type=date.fromisoformat)
    parser.add_argument("--cash-rate", required=True, type=float, help="Annual rate as decimal")
    parser.add_argument("--cost-bps", required=True, type=float)
    parser.add_argument("--funding-spread-bps", required=True, type=float)
    args = parser.parse_args()
    with args.prices.open(newline="", encoding="utf-8-sig") as file:
        rows = [(date.fromisoformat(row["date"]), float(row["adjusted_close"])) for row in csv.DictReader(file)]
    if not rows or any(close <= 0 for _, close in rows) or any(
        current[0] <= previous[0] for previous, current in zip(rows, rows[1:])
    ):
        parser.error("Provide positive closes in strictly ascending session order")
    config = tomllib.loads(CONFIG.read_text(encoding="utf-8"))
    for exposure in config["evaluation"]["exposure_multipliers"]:
        result = run(rows, args.start, exposure, args.cost_bps / 10_000, args.cash_rate, args.funding_spread_bps / 10_000)
        print(f"{exposure:g}x | net {result.strategy_return:.2%} | SPY {result.benchmark_return:.2%} | beta {result.beta:.2f} | annualized alpha {result.annualized_alpha:.2%}")


if __name__ == "__main__":
    main()
