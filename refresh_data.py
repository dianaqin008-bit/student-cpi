"""Rebuild the two small CSVs in data/processed/ from Statistics Canada tables.

Run with:

    python refresh_data.py            # uses the zips already in data/raw/
    python refresh_data.py --force    # downloads fresh copies first

Statistics Canada releases a new month of CPI around the third week of each
month. Run this with --force after a release, then commit the changed CSVs.
"""

import argparse
import time

from student_cpi import statcan
from student_cpi.basket import COMPONENTS, GEOGRAPHIES, HEADLINE

# First month kept in the processed file. Every series used here goes back to
# at least 1978, so this is a choice about file size, not about availability.
START_MONTH = "1990-01"


def main(force: bool = False) -> None:
    products = [HEADLINE] + COMPONENTS

    cpi_zip = statcan.download_table(statcan.CPI_TABLE, force=force)
    rows = statcan.read_table_rows(cpi_zip, GEOGRAPHIES, products)
    prices = statcan.tidy_prices(rows, START_MONTH)

    # Stop here if a series is missing or has gaps: a silent hole would make
    # the weighted average wrong without any error.
    months = prices.groupby(["geo", "component"])["date"].nunique()
    expected = len(GEOGRAPHIES) * len(products)
    if len(months) != expected or months.nunique() != 1:
        raise SystemExit(f"series are missing or uneven:\n{months}")

    statcan.PRICES_CSV.parent.mkdir(parents=True, exist_ok=True)
    prices.to_csv(statcan.PRICES_CSV, index=False, date_format="%Y-%m-%d")
    print(
        f"{statcan.PRICES_CSV.name}: {len(prices):,} rows, "
        f"{prices['date'].min():%Y-%m} to {prices['date'].max():%Y-%m}"
    )

    time.sleep(1)  # be polite between downloads
    weights_zip = statcan.download_table(statcan.WEIGHTS_TABLE, force=force)
    rows = statcan.read_table_rows(weights_zip, GEOGRAPHIES, products)
    weights = statcan.tidy_weights(rows)
    weights.to_csv(statcan.WEIGHTS_CSV, index=False)
    print(
        f"{statcan.WEIGHTS_CSV.name}: {len(weights)} rows, "
        f"{weights['basket_year'].iloc[0]} basket"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--force", action="store_true", help="download again even if cached"
    )
    main(force=parser.parse_args().force)
