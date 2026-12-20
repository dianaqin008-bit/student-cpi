"""Price index math: rebasing, a fixed-weight index, inflation rates.

Everything here works on a "wide" table of price indexes: one row per month,
one column per CPI component, values as published by Statistics Canada
(2002=100). Weights are plain dictionaries: component name -> weight.

The index built here is a fixed-weight (Laspeyres-style) index. The weights
are the shares of the budget spent on each item in the base month. That pins
down a fixed basket of goods, and the index is the cost of that same basket in
every other month, with the base month set to 100.
"""

from __future__ import annotations

import pandas as pd


def normalize_weights(weights: dict[str, float]) -> dict[str, float]:
    """Scale weights so they add up to 1, keeping their proportions.

    Example: {"rent": 30, "food": 10} becomes {"rent": 0.75, "food": 0.25}.
    This is why the sidebar accepts any numbers: only the proportions matter.
    """
    if any(w < 0 for w in weights.values()):
        raise ValueError("weights cannot be negative")
    total = sum(weights.values())
    if total <= 0:
        raise ValueError("at least one weight must be greater than zero")
    return {name: w / total for name, w in weights.items()}


def rebase(prices: pd.DataFrame | pd.Series, base_month) -> pd.DataFrame | pd.Series:
    """Rescale every series so it equals 100 in the base month.

    An index level has no meaning on its own (the published CPI is 100 in
    2002). Rebasing puts every series on the same starting line so the levels
    can be compared and averaged. It does not change any growth rate.
    """
    base_month = pd.Timestamp(base_month)
    if base_month not in prices.index:
        raise ValueError(f"base month {base_month:%Y-%m} is not in the data")
    return prices / prices.loc[base_month] * 100


def fixed_weight_index(
    prices: pd.DataFrame, weights: dict[str, float], base_month
) -> pd.Series:
    """Weighted average of the rebased component indexes (100 in the base month).

    index(t) = sum over components of  weight_i * price_i(t) / price_i(base) * 100

    The weights are renormalized first, so they do not need to add up to 1.
    """
    shares = normalize_weights(weights)
    missing = [name for name in shares if name not in prices.columns]
    if missing:
        raise ValueError(f"no price series for: {missing}")

    rebased = rebase(prices[list(shares)], base_month)
    index = sum(rebased[name] * share for name, share in shares.items())
    return index.rename("Student basket")


def year_over_year(index: pd.Series, months_per_year: int = 12) -> pd.Series:
    """Percent change from the same month a year earlier (5.0 means 5%).

    This is the "inflation rate" in the news. Comparing with the same month
    last year also cancels out seasonal patterns, which matters because this
    data is not seasonally adjusted.
    """
    return (index / index.shift(months_per_year) - 1) * 100


def change_between(index: pd.Series, start_month, end_month) -> float:
    """Total percent change in an index from one month to another."""
    start = index.loc[pd.Timestamp(start_month)]
    end = index.loc[pd.Timestamp(end_month)]
    return float((end / start - 1) * 100)


def gap_contributions(
    prices: pd.DataFrame,
    weights: dict[str, float],
    headline: pd.Series,
    start_month,
    end_month,
) -> pd.DataFrame:
    """Split the student-versus-headline gap into one piece per component.

    Over the period, with the start month as the base:

        student change  = sum of  share_i * change_i
        gap             = student change - headline change
                        = sum of  share_i * (change_i - headline change)

    The second line works because the shares add up to 1. So a component adds
    to the gap when its price rose faster than the headline CPI, and the size
    of its piece depends on how big it is in the student's budget.

    Returns one row per component: share (0 to 1), change_pct, and
    contribution in percentage points. The contributions sum to the gap.
    """
    shares = normalize_weights(weights)
    headline_change = change_between(headline, start_month, end_month)

    rows = []
    for name, share in shares.items():
        change = change_between(prices[name], start_month, end_month)
        rows.append(
            {
                "component": name,
                "share": share,
                "change_pct": change,
                "contribution": share * (change - headline_change),
            }
        )
    return pd.DataFrame(rows)
