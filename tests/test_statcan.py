"""Data handling. No network: the raw rows below are made up in the shape of
the Statistics Canada CSV, and the last tests read the committed CSV files."""

import pandas as pd
import pytest

from student_cpi import statcan
from student_cpi.basket import COMPONENTS, DEFAULT_WEIGHTS, GEOGRAPHIES, HEADLINE, SHORT_NAMES


def raw_cpi_rows(rows):
    """Build rows shaped like table 18-10-0004-01 (everything is text)."""
    columns = ["REF_DATE", "GEO", statcan.PRODUCT_COLUMN, "UOM", "VALUE"]
    return pd.DataFrame(rows, columns=columns, dtype=str)


def test_tidy_prices_keeps_recent_rows_and_converts_types():
    rows = raw_cpi_rows(
        [
            ("1989-12", "Canada", "All-items", "2002=100", "76.0"),  # too early
            ("1990-02", "Canada", "All-items", "2002=100", "77.2"),
            ("1990-01", "Canada", "All-items", "2002=100", "76.7"),
            ("1990-01", "Canada", "Tuition fees", "2002=100", None),  # no value
        ]
    )
    tidy = statcan.tidy_prices(rows, "1990-01")
    assert list(tidy.columns) == ["date", "geo", "component", "value"]
    assert list(tidy["value"]) == [76.7, 77.2]  # sorted by date
    assert tidy["date"].iloc[0] == pd.Timestamp("1990-01-01")


def test_tidy_prices_refuses_to_mix_index_bases():
    # "Cellular services (2017=100)" is on a different base from All-items.
    rows = raw_cpi_rows(
        [
            ("2020-01", "Canada", "All-items", "2002=100", "136.8"),
            ("2020-01", "Canada", "Cellular services (2017=100)", "2017=100", "90.0"),
        ]
    )
    with pytest.raises(ValueError):
        statcan.tidy_prices(rows, "1990-01")


def test_tidy_weights_keeps_the_latest_basket_and_the_right_measure():
    link, reference = "Weight at basket link month prices", "Weight at basket reference period prices"
    own, canada = "Distribution to selected geographies", "Distribution to Canada"
    columns = [
        "REF_DATE", "GEO", statcan.PRODUCT_COLUMN,
        "Price period of weight", "Geographic distribution of weight", "VALUE",
    ]
    rows = pd.DataFrame(
        [
            ("2024", "Ontario", "Tuition fees", link, own, "2.01"),  # older basket
            ("2025", "Ontario", "Tuition fees", link, own, "2.00"),
            ("2025", "Ontario", "Tuition fees", reference, own, "2.03"),  # other measure
            ("2025", "Ontario", "All-items", link, canada, "39.76"),  # share of Canada
        ],
        columns=columns,
        dtype=str,
    )
    tidy = statcan.tidy_weights(rows)
    assert len(tidy) == 1
    assert tidy.iloc[0].to_dict() == {
        "geo": "Ontario", "component": "Tuition fees", "basket_year": 2025, "weight_pct": 2.00,
    }


def test_default_basket_is_consistent():
    assert sum(DEFAULT_WEIGHTS.values()) == pytest.approx(100.0)
    assert set(SHORT_NAMES) == set(COMPONENTS)
    assert 6 <= len(COMPONENTS) <= 8


@pytest.mark.parametrize("geo", GEOGRAPHIES)
def test_committed_prices_are_complete(geo):
    prices = statcan.load_prices(geo)
    assert set(prices.columns) == set(COMPONENTS) | {HEADLINE}
    assert not prices.isna().any().any()
    # Monthly with no missing months.
    expected = pd.date_range(prices.index.min(), prices.index.max(), freq="MS")
    assert list(prices.index) == list(expected)
    assert len(prices) > 120  # at least ten years


def test_committed_prices_match_published_values():
    # All-items CPI, Canada, 2002=100. The 2002 average is 100 by definition
    # of the base. Statistics Canada reported annual averages of 141.6 for
    # 2021 and 151.2 for 2022, which is the 6.8% inflation quoted for 2022.
    headline = statcan.load_prices("Canada")[HEADLINE]
    assert headline.loc["2002"].mean() == pytest.approx(100.0, abs=0.05)
    assert headline.loc["2021"].mean() == pytest.approx(141.6, abs=0.05)
    assert headline.loc["2022"].mean() == pytest.approx(151.2, abs=0.05)
    annual_inflation = headline.loc["2022"].mean() / headline.loc["2021"].mean() - 1
    assert round(annual_inflation * 100, 1) == 6.8


@pytest.mark.parametrize("geo", GEOGRAPHIES)
def test_committed_official_weights_cover_the_basket(geo):
    weights = statcan.load_official_weights(geo).set_index("component")["weight_pct"]
    assert weights[HEADLINE] == 100.0
    assert set(COMPONENTS) <= set(weights.index)
    assert 0 < weights[COMPONENTS].sum() < 100
