
"""Select a reproducible 50-stock universe across Large, Mid, and Small Caps."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[1]
REFERENCE_DIR = DATA_DIR / "reference"

AMFI_FILE = REFERENCE_DIR / "AverageMarketCapitalization30Jun2026.xlsx"
NIFTY_FILE = REFERENCE_DIR / "ind_nifty500list.csv"
OUTPUT_FILE = REFERENCE_DIR / "selected_universe.csv"

CATEGORY_COL = "Categorization as per SEBI Circular dated Oct 6, 2017"
OUTPUT_COLUMNS = ["company", "ticker", "avg_market_cap_crore", "category"]
CATEGORY_COUNTS = [
    ("Large Cap", 20),
    ("Mid Cap", 15),
    ("Small Cap", 15),
]


def select_universe(
    amfi_file: Path | str = AMFI_FILE,
    nifty_file: Path | str = NIFTY_FILE,
    output_file: Path | str = OUTPUT_FILE,
    force: bool = False,
) -> pd.DataFrame:
    """Build and write the stratified 50-stock universe CSV.

    Refuses to overwrite an existing output file unless force=True.
    """
    amfi_path = Path(amfi_file)
    nifty_path = Path(nifty_file)
    output_path = Path(output_file)

    if output_path.exists() and not force:
        raise FileExistsError(
            f"Refusing to overwrite existing output file '{output_path}'. "
            "Pass --force or force=True to overwrite."
        )
    if not amfi_path.is_file():
        raise FileNotFoundError(f"AMFI workbook not found: {amfi_path}")
    if not nifty_path.is_file():
        raise FileNotFoundError(f"NIFTY 500 file not found: {nifty_path}")

    # Read reference files
    amfi = pd.read_excel(amfi_path, header=1)
    nifty = pd.read_csv(nifty_path)

    # Match AMFI classifications with NIFTY 500 stocks
    matched = amfi.merge(
        nifty,
        left_on="NSE Symbol",
        right_on="Symbol",
        how="inner",
    )

    # Keep the fields needed to document our selection
    matched = matched[
        [
            "Company name",
            "NSE Symbol",
            "Average of All Exchanges (Rs. Cr.)",
            CATEGORY_COL,
        ]
    ].drop_duplicates(subset="NSE Symbol")

    # Select a reproducible sample from each category after deterministic symbol sorting
    selection: list[pd.DataFrame] = []
    for category, count in CATEGORY_COUNTS:
        group = matched[matched[CATEGORY_COL] == category].sort_values(
            "NSE Symbol",
            kind="mergesort",
        )
        chosen = group.sample(
            n=count,
            random_state=42,
        )
        selection.append(chosen)

    universe = pd.concat(selection, ignore_index=True)

    # Rename columns to make the output clear
    universe.columns = OUTPUT_COLUMNS
    universe = universe.sort_values(
        ["category", "ticker"],
        kind="mergesort",
    ).reset_index(drop=True)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    universe.to_csv(output_path, index=False)
    return universe


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Select a reproducible 50-stock universe from AMFI and NIFTY 500 inputs."
    )
    parser.add_argument(
        "--amfi",
        type=Path,
        default=None,
        help="Path to AMFI average market-capitalization workbook (.xlsx).",
    )
    parser.add_argument(
        "--nifty",
        type=Path,
        default=None,
        help="Path to NIFTY 500 constituents CSV.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output CSV path (defaults to data/reference/selected_universe.csv).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow overwriting an existing output file.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    args = parse_args(argv)
    amfi_path = args.amfi if args.amfi is not None else AMFI_FILE
    nifty_path = args.nifty if args.nifty is not None else NIFTY_FILE
    output_path = args.output if args.output is not None else OUTPUT_FILE

    try:
        universe = select_universe(
            amfi_file=amfi_path,
            nifty_file=nifty_path,
            output_file=output_path,
            force=args.force,
        )
    except (FileExistsError, FileNotFoundError, ValueError, KeyError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print("Selected stocks:", len(universe))
    print("\nCategory distribution:")
    print(universe["category"].value_counts())

    print("\nSelected universe:")
    print(universe.to_string(index=False))

    print("\nSaved to:", output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
