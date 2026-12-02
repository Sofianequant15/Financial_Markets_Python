"""Measure daily net performance against a preselected benchmark."""

from dataclasses import dataclass
from math import fsum, isfinite
from statistics import mean


@dataclass(frozen=True)
class Performance:
    strategy_return: float
    benchmark_return: float
    beta: float
    annualized_alpha: float


def evaluate(strategy, benchmark, risk_free):
    """Use aligned daily excess returns to estimate a single-factor alpha.

    Inputs are mappings keyed by session date. Strategy returns must already
    include transaction and financing costs. Returns are expressed as decimals.
    """
    dates = sorted(strategy)
    if len(dates) < 3 or strategy.keys() != benchmark.keys() or strategy.keys() != risk_free.keys():
        raise ValueError("Provide at least three identical sessions for all series")

    series = [[source[date] for date in dates] for source in (strategy, benchmark, risk_free)]
    if any(not isfinite(value) or value < -1 for values in series for value in values):
        raise ValueError("Each return must be finite and at least -100%")

    strategy_daily, benchmark_daily, cash_daily = series
    x = [market - cash for market, cash in zip(benchmark_daily, cash_daily)]
    y = [net - cash for net, cash in zip(strategy_daily, cash_daily)]
    market_mean, strategy_mean = mean(x), mean(y)
    variance = fsum((value - market_mean) ** 2 for value in x)
    if variance == 0:
        raise ValueError("The benchmark excess return must vary")

    beta = fsum(
        (market - market_mean) * (net - strategy_mean)
        for market, net in zip(x, y)
    ) / variance
    return Performance(
        strategy_return=compound(strategy_daily),
        benchmark_return=compound(benchmark_daily),
        beta=beta,
        annualized_alpha=252 * (strategy_mean - beta * market_mean),
    )


def compound(returns):
    wealth = 1.0
    for daily_return in returns:
        wealth *= 1 + daily_return
    return wealth - 1
