
from pathlib import Path
import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[1]
REFERENCE_DIR = DATA_DIR / "reference"

AMFI_FILE = REFERENCE_DIR / "AverageMarketCapitalization30Jun2026.xlsx"
NIFTY_FILE = REFERENCE_DIR / "ind_nifty500list.csv"
OUTPUT_FILE = REFERENCE_DIR / "selected_universe.csv"

# Read reference files
amfi = pd.read_excel(AMFI_FILE, header=1)
nifty = pd.read_csv(NIFTY_FILE)

category_col = (
    "Categorization as per SEBI Circular dated Oct 6, 2017"
)

# Match AMFI classifications with NIFTY 500 stocks
matched = amfi.merge(
    nifty,
    left_on="NSE Symbol",
    right_on="Symbol",
    how="inner"
)

# Keep the fields needed to document our selection
matched = matched[
    [
        "Company name",
        "NSE Symbol",
        "Average of All Exchanges (Rs. Cr.)",
        category_col
    ]
].drop_duplicates(subset="NSE Symbol")

# Select a reproducible sample from each category
selection = []

for category, count in [
    ("Large Cap", 20),
    ("Mid Cap", 15),
    ("Small Cap", 15)
]:
    group = matched[matched[category_col] == category]

    chosen = group.sample(
        n=count,
        random_state=42
    )

    selection.append(chosen)

universe = pd.concat(selection, ignore_index=True)

# Rename columns to make the output clear
universe.columns = [
    "company",
    "ticker",
    "avg_market_cap_crore",
    "category"
]

universe = universe.sort_values(
    ["category", "ticker"]
).reset_index(drop=True)

universe.to_csv(OUTPUT_FILE, index=False)

print("Selected stocks:", len(universe))
print("\nCategory distribution:")
print(universe["category"].value_counts())

print("\nSelected universe:")
print(universe.to_string(index=False))

print("\nSaved to:", OUTPUT_FILE)
