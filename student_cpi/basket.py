"""What is in the student basket, and how much of the budget each item takes.

The names are the exact "Products and product groups" labels in Statistics
Canada table 18-10-0004-01, so they can be looked up in the table as written.
"""

from __future__ import annotations

HEADLINE = "All-items"  # the official CPI everyone quotes

GEOGRAPHIES = ["Canada", "Ontario"]

# ASSUMPTION: these default weights are an illustrative budget, not survey data.
# They come from a rough 12-month budget for an Ontario undergraduate living
# off campus: about $9,600 rent, $8,400 tuition, $3,600 groceries, $1,900
# eating out, $1,400 recreation, $1,100 transit, $850 phone, $850 clothing.
# The app lets the user change them. They are shares of spending, in percent.
DEFAULT_WEIGHTS = {
    "Rented accommodation": 35.0,
    "Tuition fees": 30.0,
    "Food purchased from stores": 13.0,
    "Food purchased from restaurants": 7.0,
    "Recreation": 5.0,
    "Local and commuter transportation": 4.0,
    "Telephone services": 3.0,
    "Clothing and footwear": 3.0,
}

COMPONENTS = list(DEFAULT_WEIGHTS)

# Shorter labels for chart axes and sidebar inputs.
SHORT_NAMES = {
    "Rented accommodation": "Rent",
    "Tuition fees": "Tuition",
    "Food purchased from stores": "Groceries",
    "Food purchased from restaurants": "Restaurants",
    "Recreation": "Recreation",
    "Local and commuter transportation": "Local transit",
    "Telephone services": "Phone",
    "Clothing and footwear": "Clothing",
}

# TODO(you): stretch goal 1. Let users save or share their own basket. One way:
# write the weights into the page address with st.query_params (for example
# ?rent=40&tuition=25) and read them back as the sidebar defaults, so a link
# reproduces someone's basket. A second way: a few named presets here, such as
# "lives at home" (no rent) or "international student" (higher tuition share).
