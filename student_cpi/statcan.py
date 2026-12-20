"""Get Consumer Price Index data from Statistics Canada and keep the part we need.

Two tables, both free and with no key or login:

- 18-10-0004-01  Consumer Price Index, monthly, not seasonally adjusted
- 18-10-0007-01  Basket weights of the Consumer Price Index

Statistics Canada publishes each whole table as a zipped CSV. The CPI table is
about 15 MB zipped and 160 MB unzipped, far too big to load every time the app
starts. So the work is split in two:

1. `refresh_data.py` downloads the zips once into data/raw/ (not committed),
   keeps only the rows for our components, and writes two small CSVs into
   data/processed/ (committed).
2. The app only ever reads the small CSVs, so it starts fast and works offline.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

import pandas as pd
import requests

CPI_TABLE = "18100004"
WEIGHTS_TABLE = "18100007"
ZIP_URL = "https://www150.statcan.gc.ca/n1/tbl/csv/{table}-eng.zip"
USER_AGENT = "portfolio-research-client"

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
RAW_DIR = DATA_DIR / "raw"
PRICES_CSV = DATA_DIR / "processed" / "cpi_selected.csv"
WEIGHTS_CSV = DATA_DIR / "processed" / "official_weights.csv"

PRODUCT_COLUMN = "Products and product groups"


def download_table(table: str, raw_dir: Path = RAW_DIR, force: bool = False) -> Path:
    """Download one full table as a zip into raw_dir, unless it is already there.

    Pass force=True to replace the cached copy, for example after a new month
    of CPI is released.
    """
    raw_dir.mkdir(parents=True, exist_ok=True)
    path = raw_dir / f"{table}-eng.zip"
    if path.exists() and not force:
        return path

    response = requests.get(
        ZIP_URL.format(table=table), headers={"User-Agent": USER_AGENT}, timeout=120
    )
    response.raise_for_status()
    path.write_bytes(response.content)
    return path


def read_table_rows(
    zip_path: Path, geographies: list[str], products: list[str]
) -> pd.DataFrame:
    """Read the big CSV inside a table zip, keeping only the rows we want.

    The file is read in chunks so the whole 160 MB never sits in memory.
    Everything is read as text; the filter functions below convert the types.
    """
    table = zip_path.name.split("-")[0]
    kept = []
    with zipfile.ZipFile(zip_path) as archive:
        with archive.open(f"{table}.csv") as file:
            chunks = pd.read_csv(file, dtype=str, encoding="utf-8-sig", chunksize=200_000)
            for chunk in chunks:
                wanted = chunk["GEO"].isin(geographies) & chunk[PRODUCT_COLUMN].isin(products)
                kept.append(chunk[wanted])
    return pd.concat(kept, ignore_index=True)


def tidy_prices(rows: pd.DataFrame, start_month: str) -> pd.DataFrame:
    """Raw CPI rows -> a small long table: date, geo, component, value.

    Rows before start_month and rows with no value are dropped. The check on
    the unit guards against mixing index bases: every series used here must be
    on the same 2002=100 scale that the All-items CPI is published on.
    """
    rows = rows[rows["REF_DATE"] >= start_month[:7]]
    rows = rows[rows["VALUE"].notna() & (rows["VALUE"] != "")]

    units = set(rows["UOM"])
    if units != {"2002=100"}:
        raise ValueError(f"expected every series on a 2002=100 base, found {units}")

    tidy = pd.DataFrame(
        {
            "date": pd.to_datetime(rows["REF_DATE"] + "-01"),
            "geo": rows["GEO"],
            "component": rows[PRODUCT_COLUMN],
            "value": rows["VALUE"].astype(float),
        }
    )
    return tidy.sort_values(["geo", "component", "date"]).reset_index(drop=True)


def tidy_weights(rows: pd.DataFrame) -> pd.DataFrame:
    """Raw basket-weight rows -> geo, component, basket_year, weight_pct.

    Keeps the most recent basket only. The table gives each weight several
    ways; we take the share of that geography's own basket ("Distribution to
    selected geographies"), valued at the prices of the month the basket was
    introduced ("Weight at basket link month prices").
    """
    rows = rows[
        (rows["Price period of weight"] == "Weight at basket link month prices")
        & (rows["Geographic distribution of weight"] == "Distribution to selected geographies")
    ]
    latest_year = rows["REF_DATE"].max()
    rows = rows[rows["REF_DATE"] == latest_year]
    tidy = pd.DataFrame(
        {
            "geo": rows["GEO"],
            "component": rows[PRODUCT_COLUMN],
            "basket_year": rows["REF_DATE"].astype(int),
            "weight_pct": rows["VALUE"].astype(float),
        }
    )
    return tidy.sort_values(["geo", "component"]).reset_index(drop=True)


def load_prices(geo: str, path: Path = PRICES_CSV) -> pd.DataFrame:
    """The committed CPI file as a wide table for one geography.

    One row per month, one column per component, values on a 2002=100 base.
    """
    prices = pd.read_csv(path, parse_dates=["date"])
    prices = prices[prices["geo"] == geo]
    if prices.empty:
        raise ValueError(f"no data for geography {geo!r}")
    wide = prices.pivot(index="date", columns="component", values="value")
    wide.columns.name = None
    return wide.sort_index()


def load_official_weights(geo: str, path: Path = WEIGHTS_CSV) -> pd.DataFrame:
    """Official CPI basket weights (percent of the whole basket) for one geography."""
    weights = pd.read_csv(path)
    return weights[weights["geo"] == geo].reset_index(drop=True)


# TODO(you): stretch goal 2. Compare Ontario cities. Table 18-10-0004-01 has
# Toronto, Ottawa-Gatineau (Ontario part) and Thunder Bay, but for cities it
# only publishes All-items, Shelter, Rented accommodation, Owned accommodation
# and Water, fuel and electricity. So a city version can swap in the city's
# rent and All-items and has to keep the provincial series for everything
# else. Add the cities to the geographies in refresh_data.py and decide how to
# show that mix honestly.
