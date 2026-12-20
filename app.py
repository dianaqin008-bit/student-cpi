"""Student CPI: Streamlit app.

Run with:  streamlit run app.py
"""

import pandas as pd
import streamlit as st

from student_cpi import charts, statcan
from student_cpi.basket import (
    COMPONENTS,
    DEFAULT_WEIGHTS,
    GEOGRAPHIES,
    HEADLINE,
    SHORT_NAMES,
)
from student_cpi.index import (
    change_between,
    fixed_weight_index,
    gap_contributions,
    normalize_weights,
    rebase,
    year_over_year,
)

st.set_page_config(page_title="Student CPI", page_icon="🎓", layout="wide")

DEFAULT_PERIOD_MONTHS = 60  # the sidebar starts on the last five years


@st.cache_data
def load_prices(geo):
    return statcan.load_prices(geo)


@st.cache_data
def load_official_weights(geo):
    return statcan.load_official_weights(geo)


def month_label(month):
    return f"{month:%b %Y}"


# ---- Inputs -----------------------------------------------------------------
with st.sidebar:
    st.header("Where and when")
    geo = st.selectbox("Geography", GEOGRAPHIES)
    prices = load_prices(geo)
    months = list(prices.index)

    start_month, end_month = st.select_slider(
        "Period",
        options=months,
        value=(months[-1 - DEFAULT_PERIOD_MONTHS], months[-1]),
        format_func=month_label,
        help="The first month is the base month: both indexes are set to 100 there.",
    )

    st.header("Your basket")
    st.caption(
        "Share of spending on each item. The defaults are an assumed budget "
        "for an Ontario undergraduate living off campus, not survey data."
    )
    entered = {}
    for name in COMPONENTS:
        entered[name] = st.number_input(
            SHORT_NAMES[name],
            min_value=0.0,
            max_value=100.0,
            value=DEFAULT_WEIGHTS[name],
            step=1.0,
            format="%.0f",
            help=f'Statistics Canada series: "{name}"',
            key=f"weight_{name}",
        )
    total_entered = sum(entered.values())
    st.caption(
        f"Your entries add up to {total_entered:g}. Each one is divided by that "
        "total, so the shares used always add up to 100%."
    )

    # TODO(you): stretch goal 1. Save or share a basket. Read the starting
    # weights from st.query_params and write them back when they change, so
    # the page address carries the basket. See the note in basket.py.

# ---- Checks -----------------------------------------------------------------
st.title("Student CPI")
st.caption(
    "Has inflation been higher for a student than the headline Consumer Price "
    "Index says? A price index built from a student's own spending."
)

if total_entered <= 0:
    st.error("Give at least one item a weight above zero.")
    st.stop()
if start_month >= end_month:
    st.error("Pick a period that covers at least two months.")
    st.stop()

# ---- The index --------------------------------------------------------------
shares = normalize_weights(entered)

# Both indexes are calculated over all the months on file and set to 100 in
# the start month. Using all months means the year-over-year rate is available
# from the first month of the chosen period, not twelve months into it.
student_all = fixed_weight_index(prices, shares, start_month)
headline_all = rebase(prices[HEADLINE], start_month)

in_period = (prices.index >= start_month) & (prices.index <= end_month)
student = student_all[in_period]
headline = headline_all[in_period]
student_yoy = year_over_year(student_all)[in_period]
headline_yoy = year_over_year(headline_all)[in_period]

student_change = change_between(student, start_month, end_month)
headline_change = change_between(headline, start_month, end_month)
gap = student_change - headline_change

# ---- Headline ---------------------------------------------------------------
col1, col2, col3 = st.columns(3)
col1.metric("Student basket", f"{student_change:+.1f}%")
col2.metric("Headline CPI (All-items)", f"{headline_change:+.1f}%")
col3.metric("Gap", f"{gap:+.1f} pts")

summary = f"Total price change from {month_label(start_month)} to {month_label(end_month)}, {geo}."
if pd.notna(student_yoy.iloc[-1]):
    summary += (
        f" Over the last 12 months of the period: student basket "
        f"{student_yoy.iloc[-1]:+.1f}%, headline CPI {headline_yoy.iloc[-1]:+.1f}%."
    )
st.caption(summary)

# ---- Charts -----------------------------------------------------------------
left, right = st.columns(2)
with left:
    st.subheader("Price level")
    st.plotly_chart(charts.index_lines(student, headline, start_month), width="stretch")
with right:
    st.subheader("Inflation rate")
    if student_yoy.notna().any():
        st.plotly_chart(charts.yoy_lines(student_yoy, headline_yoy), width="stretch")
    else:
        # Only happens in the first year on file: there is no earlier year to compare with.
        st.info("No year-over-year rate for this period: the data starts less than a year before it ends.")

contributions = gap_contributions(prices, shares, prices[HEADLINE], start_month, end_month)

st.subheader("Where the gap comes from")
st.plotly_chart(charts.contribution_bars(contributions, SHORT_NAMES), width="stretch")
st.caption(
    f"Each bar is budget share × (the item's price change minus the headline "
    f"change), {month_label(start_month)} to {month_label(end_month)}. The bars "
    f"add up to the gap of {gap:+.1f} points. A bar is negative when the item's "
    "price rose more slowly than the headline CPI."
)

# TODO(you): stretch goal 2. Compare Ontario cities (Toronto, Ottawa, Thunder
# Bay). Only rent and All-items are published for cities, so see the note at
# the bottom of statcan.py before adding them to the Geography list.

# ---- Table view -------------------------------------------------------------
official = load_official_weights(geo).set_index("component")["weight_pct"]
basket_year = int(load_official_weights(geo)["basket_year"].iloc[0])

with st.expander("Table view"):
    st.markdown("**Components**")
    component_table = pd.DataFrame(
        {
            "Item": contributions["component"],
            "Your share": contributions["share"] * 100,
            "Official weight": contributions["component"].map(official),
            "Price change": contributions["change_pct"],
            "Contribution": contributions["contribution"],
        }
    )
    st.dataframe(
        component_table,
        column_config={
            "Your share": st.column_config.NumberColumn("Your share", format="%.1f%%"),
            "Official weight": st.column_config.NumberColumn(
                f"Official CPI weight ({basket_year} basket)", format="%.2f%%"
            ),
            "Price change": st.column_config.NumberColumn("Price change", format="%.1f%%"),
            "Contribution": st.column_config.NumberColumn("Contribution (points)", format="%.2f"),
        },
        hide_index=True,
    )
    st.caption(
        f"In the official {geo} CPI basket these items add up to "
        f"{official[COMPONENTS].sum():.1f}% of spending. The rest of the official "
        "basket (owned homes, cars, gasoline and so on) is left out of the student basket."
    )

    st.markdown("**Monthly values**")
    monthly_table = pd.DataFrame(
        {
            "Month": [month_label(m) for m in student.index],
            "Student index": student.values,
            "Headline index": headline.values,
            "Student, year over year": student_yoy.values,
            "Headline, year over year": headline_yoy.values,
        }
    )
    st.dataframe(
        monthly_table,
        column_config={
            "Student index": st.column_config.NumberColumn(format="%.1f"),
            "Headline index": st.column_config.NumberColumn(format="%.1f"),
            "Student, year over year": st.column_config.NumberColumn(format="%.1f%%"),
            "Headline, year over year": st.column_config.NumberColumn(format="%.1f%%"),
        },
        hide_index=True,
    )

# ---- Context ----------------------------------------------------------------
with st.expander("How the math works"):
    st.markdown(
        """
**Rebase.** Each component's price index is divided by its value in the base
month and multiplied by 100, so every series starts at 100.

**Weight.** The student index is the weighted average of those rebased series:

`index(t) = sum of  share_i × price_i(t) / price_i(base) × 100`

The shares are your spending shares in the base month. Holding them fixed
means the index prices the same basket of goods every month. This is a
fixed-weight (Laspeyres-style) index.

**Inflation rate.** The year-over-year rate is the index divided by its value
twelve months earlier, minus one.

**What it is not.** Statistics Canada updates the official basket weights
every year and chains the pieces together. This index never updates its
weights, so it will drift from an official-style index over long periods.
"""
    )

st.caption(
    "Source: Statistics Canada, Table 18-10-0004-01 (Consumer Price Index, "
    "monthly, not seasonally adjusted) and Table 18-10-0007-01 (basket weights). "
    f"Data to {month_label(months[-1])}. This is not a Statistics Canada product."
)
