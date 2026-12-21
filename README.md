# Student CPI

A small web app that builds an inflation index weighted to a student's spending and compares it with the headline Consumer Price Index.

<!-- TODO(you): add a screenshot or GIF of the app here, and the live link once deployed. -->

## The question

The headline CPI prices the average Canadian household's basket: owned homes, cars, gasoline, furniture. A student's money goes mostly to rent, tuition and food. Has inflation been higher for a student than the headline number says, and which items explain the difference? Building the answer means building a price index by hand: choosing components, weighting them, rebasing them. Analysts at banks, insurers and asset managers do the same thing whenever they build a custom benchmark or deflate a series.

## Findings

- With the default student basket, prices in Canada rose 19.3% from November 2021 to November 2026, against 17.4% for the headline CPI. A student's inflation was 1.9 points higher over those five years.
- Rent explains the gap. Rent rose 29.3% and is 35% of the student basket, which adds 4.2 points to the gap on its own. Tuition (up 11.2%) and phone plans (down 16.4%) pull it back by 1.9 and 1.0 points.
- The answer flips with the start date. Measured from January 2019, the student basket rose less than the headline: 2.9 points less in Canada and 7.2 points less in Ontario. The Ontario tuition index fell by 8.9% in September 2019, when the province cut domestic tuition fees by 10%, and in November 2026 it is still 1.9% below its January 2019 level.
- The basket weights are an assumption, not survey data, so these numbers describe one plausible student and not all students.

## Results from the first run (2026-12-20)

Data to November 2026. All figures use the default basket below, which is an assumed budget, not survey data. Change the weights and these numbers change.

| Period | Geography | Student basket | Headline CPI | Gap |
|---|---|---|---|---|
| Nov 2021 to Nov 2026 | Canada | +19.3% | +17.4% | +1.9 points |
| Nov 2021 to Nov 2026 | Ontario | +16.4% | +16.2% | +0.2 points |
| Jan 2019 to Nov 2026 | Canada | +23.8% | +26.7% | -2.9 points |
| Jan 2019 to Nov 2026 | Ontario | +18.4% | +25.5% | -7.2 points |

- Canada, Nov 2021 to Nov 2026, contribution of each item to the +1.9 point gap: rent +4.2, groceries +1.2, restaurants +0.5, local transit -0.3, recreation -0.3, clothing -0.5, phone -1.0, tuition -1.9.
- Price changes behind those contributions (Canada, same period): rent +29.3%, groceries +27.0%, restaurants +24.8%, tuition +11.2%, recreation +11.0%, local transit +10.0%, clothing +0.7%, phone -16.4%.
- Year over year to November 2026: student basket +1.7% against headline +2.4% in Canada, and +1.0% against +1.9% in Ontario.
- The sign of the gap depends on the start month. From Jan 2019 the student basket rose less than the headline in both geographies. In Ontario the tuition index fell from 193.8 to 176.5 in September 2019 and is 1.9% lower in November 2026 than in January 2019.
- From Jan 1990 the Ontario student basket rose 220.0% against 119.8% for the headline, almost all of it from tuition (+464.1%). Read this one with care: see the first limitation.
- The eight items make up 40.3% of the official Canada basket and 39.7% of the Ontario basket (2025 basket weights). Tuition is 30% of the default student basket and 1.57% of the official Canada basket.

## Run it

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

The app reads two small CSV files that are part of this repository, so it works offline.

Run the tests:

```bash
pytest
```

Refresh the data after Statistics Canada releases a new month (around the third week of each month):

```bash
python refresh_data.py --force   # downloads about 17 MB into data/raw/, then rebuilds data/processed/
```

## How it works

| File | What it does |
|---|---|
| `student_cpi/basket.py` | The eight components and the default weights |
| `student_cpi/index.py` | Rebasing, the fixed-weight index, inflation rates, contributions to the gap |
| `student_cpi/statcan.py` | Downloads the Statistics Canada tables and keeps the rows we need |
| `student_cpi/charts.py` | Builds the Plotly charts |
| `refresh_data.py` | Rebuilds `data/processed/` from the full tables |
| `app.py` | The Streamlit page that ties it together |
| `tests/` | Checks the math against an example worked out by hand, the data against published annual averages, and the page against the math |

**The basket.** Eight CPI components stand in for a student's budget. The weights are spending shares in percent and can be changed in the sidebar. Only their proportions matter: every entry is divided by the total, so the shares used always add up to 100%.

| Component (exact Statistics Canada name) | Default weight |
|---|---|
| Rented accommodation | 35 |
| Tuition fees | 30 |
| Food purchased from stores | 13 |
| Food purchased from restaurants | 7 |
| Recreation | 5 |
| Local and commuter transportation | 4 |
| Telephone services | 3 |
| Clothing and footwear | 3 |

**The index.** Each component's published index is rebased so it equals 100 in the base month, which is the first month of the period chosen in the sidebar. The student index is the weighted average of the rebased components:

`index(t) = sum of  share_i × price_i(t) / price_i(base) × 100`

The shares are spending shares in the base month. Holding them fixed is the same as pricing one fixed basket of goods in every month, which is what a Laspeyres-style index does. The headline All-items CPI is rebased to the same month so the two lines start together.

**Inflation.** The year-over-year rate is the index divided by its value twelve months earlier, minus one.

**The gap.** Because the shares add up to 1, the gap between the student index and the headline splits exactly into one piece per component: `share_i × (component's price change − headline's price change)`. A component adds to the gap when its price rose faster than the headline, in proportion to its share of the budget.

## Data

All from Statistics Canada. Free, no key, no login.

| Table | What | Frequency |
|---|---|---|
| [18-10-0004-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810000401) | Consumer Price Index, monthly, not seasonally adjusted, 2002=100 | Monthly |
| [18-10-0007-01](https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810000701) | Basket weights of the Consumer Price Index (2025 basket used) | Occasional |

Series used from table 18-10-0004-01 (vector IDs):

| Component | Canada | Ontario |
|---|---|---|
| All-items | v41690973 | v41691919 |
| Rented accommodation | v41691051 | v41691953 |
| Tuition fees | v41691199 | v41692025 |
| Food purchased from stores | v41690975 | v41691921 |
| Food purchased from restaurants | v41691046 | v41691951 |
| Recreation | v41691171 | v41692015 |
| Local and commuter transportation | v41691147 | v41692000 |
| Telephone services | v41691070 | v41691968 |
| Clothing and footwear | v41691108 | v41691980 |

- `data/processed/cpi_selected.csv`: these 18 series from January 1990 to November 2026, with no missing months (about 360 KB).
- `data/processed/official_weights.csv`: the official 2025 basket weight of each component, as a share of each geography's own basket at link-month prices.
- `data/raw/` holds the full downloaded tables and is not committed. The full CPI table is 15 MB zipped and 160 MB unzipped, which is why the app does not read it directly.
- The refresh script uses the full-table CSV download. Statistics Canada's Web Data Service can return single series, but it was answering with 503 errors on the day this was built.

Licence: [Statistics Canada Open Licence](https://www.statcan.gc.ca/en/reference/licence). Adapted from Statistics Canada, Tables 18-10-0004-01 and 18-10-0007-01, data to November 2026. This does not constitute an endorsement by Statistics Canada of this product.

## Limitations

- **Fixed weights, not the official method.** This index keeps one set of weights for the whole period. Statistics Canada does not. It replaces the basket weights regularly (every year in recent years) using what households actually spent, and links each new basket onto the old index at a link month, so the official CPI is a chain of fixed-basket pieces. Chaining keeps the weights close to current spending. A fixed-weight index drifts: an item whose price rises fastest takes a growing share of the cost of the basket, and nothing adjusts for people buying less of it. That is why the 1990 start gives such a large number. A 30% tuition share in 1990, with tuition rising 464%, implies a student today spending most of the budget on tuition, which is not what the default weights are meant to describe. Short periods are much less affected.
- **The base month matters.** The weights are shares in the base month, so moving the start of the period changes the basket being priced, and with it the result and (slightly) the year-over-year rate.
- **The default weights are an assumption.** They come from a rough budget for an Ontario undergraduate living off campus, not from a survey of students.
- **Eight items are not a whole budget.** Utilities, internet, textbooks, health and travel home are left out.
- **These are average prices, not student prices.** The rent index covers all tenants, including people who have not moved in years, so it moves more slowly than advertised rents for a new lease. The tuition index is updated once a year, in September. Clothing and recreation are the indexes for all consumers.
- **Not seasonally adjusted.** Month-to-month moves include seasonal patterns. Year-over-year rates avoid most of this.
- **Not a cost-of-living index.** Statistics Canada says the same about the CPI itself: it measures the price of a fixed basket, not what it costs to keep a constant standard of living.
- **Pandemic imputation.** Statistics Canada notes that some sub-indexes were imputed in certain months from April 2020 to February 2022.

## Roadmap

- [x] Fixed-weight index math with tests
- [x] Statistics Canada data for Canada and Ontario, cached as a small CSV
- [x] Tiles, index and inflation charts, contribution chart, table view
- [ ] Review the default weights against your own budget
- [x] Write the Findings section
- [ ] Deploy on Streamlit Community Cloud and link it above
- [ ] Save or share a basket through the page address
- [ ] Compare Ontario cities (only rent and All-items are published for cities)
