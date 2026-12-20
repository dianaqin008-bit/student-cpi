"""Runs the Streamlit page without a browser and checks it against the math."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from student_cpi import statcan
from student_cpi.basket import DEFAULT_WEIGHTS, HEADLINE
from student_cpi.index import change_between, fixed_weight_index

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def run_app():
    return AppTest.from_file(APP, default_timeout=30).run()


def test_app_runs_and_tiles_match_the_index_math():
    app = run_app()
    assert not app.exception

    # Recompute the default view (Canada, last five years) directly.
    prices = statcan.load_prices("Canada")
    start, end = prices.index[-61], prices.index[-1]
    student = change_between(fixed_weight_index(prices, DEFAULT_WEIGHTS, start), start, end)
    headline = change_between(prices[HEADLINE], start, end)

    tiles = {metric.label: metric.value for metric in app.metric}
    assert tiles["Student basket"] == f"{student:+.1f}%"
    assert tiles["Headline CPI (All-items)"] == f"{headline:+.1f}%"
    assert tiles["Gap"] == f"{student - headline:+.1f} pts"


def test_doubling_every_weight_changes_nothing():
    before = run_app()
    after = run_app()
    for name, weight in DEFAULT_WEIGHTS.items():
        after.number_input(key=f"weight_{name}").set_value(weight * 2)
    after.run()
    assert not after.exception
    assert [m.value for m in after.metric] == [m.value for m in before.metric]


def test_ontario_view_runs():
    app = run_app()
    app.selectbox[0].set_value("Ontario").run()
    assert not app.exception
    assert len(app.metric) == 3


def test_longer_period_matches_the_index_math():
    prices = statcan.load_prices("Ontario")
    start, end = prices.index[0], prices.index[-1]

    app = run_app()
    app.selectbox[0].set_value("Ontario")
    app.select_slider[0].set_range(start, end).run()
    assert not app.exception

    student = change_between(fixed_weight_index(prices, DEFAULT_WEIGHTS, start), start, end)
    tiles = {metric.label: metric.value for metric in app.metric}
    assert tiles["Student basket"] == f"{student:+.1f}%"


def test_all_zero_weights_show_an_error_not_a_crash():
    app = run_app()
    for name in DEFAULT_WEIGHTS:
        app.number_input(key=f"weight_{name}").set_value(0.0)
    app.run()
    assert not app.exception
    assert len(app.error) == 1
    assert len(app.metric) == 0


def test_period_in_the_first_year_of_data_has_no_yearly_rate_but_still_runs():
    months = statcan.load_prices("Canada").index
    app = run_app()
    app.select_slider[0].set_range(months[0], months[6]).run()
    assert not app.exception
    assert len(app.metric) == 3
    assert len(app.info) == 1


def test_single_month_period_shows_an_error():
    app = run_app()
    last = statcan.load_prices("Canada").index[-1]
    app.select_slider[0].set_range(last, last).run()
    assert not app.exception
    assert len(app.error) == 1
