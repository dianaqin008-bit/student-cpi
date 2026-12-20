"""The index math, checked against a tiny example worked out by hand.

The numbers are made up for the test (they are not CPI data) so that every
expected value can be checked with a calculator:

    month      rent   food   headline
    2020-01    100    200    100
    2020-02    110    200    104
    2020-03    121    220    110

    budget: rent 30, food 10  ->  shares 0.75 and 0.25
"""

import pandas as pd
import pytest

from student_cpi.index import (
    change_between,
    fixed_weight_index,
    gap_contributions,
    normalize_weights,
    rebase,
    year_over_year,
)

MONTHS = pd.to_datetime(["2020-01-01", "2020-02-01", "2020-03-01"])
PRICES = pd.DataFrame(
    {"rent": [100.0, 110.0, 121.0], "food": [200.0, 200.0, 220.0]}, index=MONTHS
)
HEADLINE = pd.Series([100.0, 104.0, 110.0], index=MONTHS)
WEIGHTS = {"rent": 30, "food": 10}


def test_weights_are_renormalized_to_sum_to_one():
    shares = normalize_weights(WEIGHTS)
    assert shares == {"rent": 0.75, "food": 0.25}
    assert sum(shares.values()) == pytest.approx(1.0)


def test_weights_that_already_sum_to_one_are_unchanged():
    assert normalize_weights({"a": 0.2, "b": 0.8}) == pytest.approx({"a": 0.2, "b": 0.8})


@pytest.mark.parametrize("bad", [{"a": -1, "b": 2}, {"a": 0, "b": 0}, {}])
def test_bad_weights_raise(bad):
    with pytest.raises(ValueError):
        normalize_weights(bad)


def test_rebase_sets_the_base_month_to_100():
    # food: 200, 200, 220 with January as base -> 100, 100, 110
    rebased = rebase(PRICES, "2020-01-01")
    assert list(rebased["food"]) == pytest.approx([100.0, 100.0, 110.0])
    assert list(rebased.loc["2020-01-01"]) == [100.0, 100.0]


def test_rebase_to_a_later_month():
    # rent: 100, 110, 121 with February as base -> 90.909..., 100, 110
    rebased = rebase(PRICES["rent"], "2020-02-01")
    assert list(rebased) == pytest.approx([100 / 110 * 100, 100.0, 110.0])


def test_rebase_does_not_change_growth_rates():
    original = PRICES["rent"].pct_change().dropna()
    rebased = rebase(PRICES["rent"], "2020-03-01").pct_change().dropna()
    assert list(rebased) == pytest.approx(list(original))


def test_rebase_rejects_a_month_that_is_not_in_the_data():
    with pytest.raises(ValueError):
        rebase(PRICES, "2019-01-01")


def test_fixed_weight_index_matches_hand_calculation():
    # January base. Rebased rent 100, 110, 121; rebased food 100, 100, 110.
    #   Feb: 0.75 * 110 + 0.25 * 100 = 107.5
    #   Mar: 0.75 * 121 + 0.25 * 110 = 118.25
    index = fixed_weight_index(PRICES, WEIGHTS, "2020-01-01")
    assert list(index) == pytest.approx([100.0, 107.5, 118.25])


def test_fixed_weight_index_with_a_later_base_month():
    # February base. Rebased rent 90.909, 100, 110; rebased food 100, 100, 110.
    #   Jan: 0.75 * 90.909 + 0.25 * 100 = 93.1818...
    #   Mar: 0.75 * 110    + 0.25 * 110 = 110
    index = fixed_weight_index(PRICES, WEIGHTS, "2020-02-01")
    assert list(index) == pytest.approx([0.75 * 100 / 1.1 + 25, 100.0, 110.0])


def test_index_is_the_cost_of_a_fixed_basket_of_goods():
    # Spending $75 on rent and $25 on food in January buys 0.75 units of rent
    # (at 100) and 0.125 units of food (at 200). Price that same basket later.
    quantities = {"rent": 75 / 100, "food": 25 / 200}
    cost = sum(PRICES[name] * q for name, q in quantities.items())
    index = fixed_weight_index(PRICES, WEIGHTS, "2020-01-01")
    assert list(index) == pytest.approx(list(cost))  # January cost is $100


def test_only_weight_proportions_matter():
    a = fixed_weight_index(PRICES, {"rent": 30, "food": 10}, "2020-01-01")
    b = fixed_weight_index(PRICES, {"rent": 0.75, "food": 0.25}, "2020-01-01")
    assert list(a) == pytest.approx(list(b))


def test_all_weight_on_one_component_returns_that_component():
    index = fixed_weight_index(PRICES, {"rent": 5, "food": 0}, "2020-01-01")
    assert list(index) == pytest.approx([100.0, 110.0, 121.0])


def test_index_rejects_a_component_with_no_prices():
    with pytest.raises(ValueError):
        fixed_weight_index(PRICES, {"rent": 1, "tuition": 1}, "2020-01-01")


def test_year_over_year_compares_with_twelve_months_earlier():
    months = pd.date_range("2020-01-01", periods=13, freq="MS")
    index = pd.Series([100.0] * 12 + [103.0], index=months)
    yoy = year_over_year(index)
    assert yoy.iloc[:12].isna().all()  # no earlier year to compare with
    assert yoy.iloc[12] == pytest.approx(3.0)


def test_change_between_two_months():
    assert change_between(HEADLINE, "2020-01-01", "2020-03-01") == pytest.approx(10.0)
    assert change_between(PRICES["rent"], "2020-02-01", "2020-03-01") == pytest.approx(10.0)


def test_gap_contributions_match_hand_calculation():
    # January to March: rent +21%, food +10%, headline +10%.
    #   rent: 0.75 * (21 - 10) = 8.25 points
    #   food: 0.25 * (10 - 10) = 0 points
    table = gap_contributions(PRICES, WEIGHTS, HEADLINE, "2020-01-01", "2020-03-01")
    table = table.set_index("component")
    assert table.loc["rent", "change_pct"] == pytest.approx(21.0)
    assert table.loc["rent", "contribution"] == pytest.approx(8.25)
    assert table.loc["food", "contribution"] == pytest.approx(0.0, abs=1e-9)
    assert list(table["share"]) == [0.75, 0.25]


def test_contributions_add_up_to_the_gap():
    # Student index rose 18.25% and the headline 10%, so the gap is 8.25 points.
    table = gap_contributions(PRICES, WEIGHTS, HEADLINE, "2020-01-01", "2020-03-01")
    student = fixed_weight_index(PRICES, WEIGHTS, "2020-01-01")
    gap = change_between(student, "2020-01-01", "2020-03-01") - 10.0
    assert gap == pytest.approx(8.25)
    assert table["contribution"].sum() == pytest.approx(gap)
