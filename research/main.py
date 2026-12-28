"""Horizon-compatible Strategy CLI entrypoint (`research/main.py`).

Contract:
    python research/main.py --data {prices} --out {weights}

Produces a deterministic, offline, causal `date,ticker,weight` CSV where `date`
is the decision date t (NOT shifted to execution date t + 1).
"""

from __future__ import annotations

import argparse
import csv
from decimal import Decimal
import math
import os
from pathlib import Path
import sys
import tempfile

import pandas as pd

try:
    from .loader import load_prices, parse_iso_date
    from .portfolio import MAX_TOTAL_WEIGHT, MAX_WEIGHT, WEIGHT_COLUMNS, build_target_weights
except ImportError:
    _THIS_DIR = str(Path(__file__).resolve().parent)
    if _THIS_DIR not in sys.path:
        sys.path.insert(0, _THIS_DIR)
    from loader import load_prices, parse_iso_date
    from portfolio import MAX_TOTAL_WEIGHT, MAX_WEIGHT, WEIGHT_COLUMNS, build_target_weights


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse strictly the two required CLI options: --data and --out."""
    parser = argparse.ArgumentParser(
        description="Generate causal daily target portfolio weights from a prices CSV.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "--data",
        required=True,
        type=Path,
        help="Path to input prices CSV (Contract 1 or slim date,ticker,close CSV).",
    )
    parser.add_argument(
        "--out",
        required=True,
        type=Path,
        help="Path to output weights CSV (columns: date,ticker,weight).",
    )
    return parser.parse_args(argv)


def validate_weights_output(
    weights_df: pd.DataFrame,
    known_tickers: set[str],
    max_weight: float = MAX_WEIGHT,
    max_total_weight: float = MAX_TOTAL_WEIGHT,
) -> None:
    """Validate all output schema, domain, and portfolio constraints strictly."""
    for col in WEIGHT_COLUMNS:
        if col not in weights_df.columns:
            raise ValueError(f"Output weights missing required column '{col}'.")

    if weights_df.empty:
        return

    seen_pairs: set[tuple[str, str]] = set()
    daily_totals: dict[str, Decimal] = {}
    max_w_dec = Decimal(str(max_weight))
    max_total_dec = Decimal(str(max_total_weight))
    has_weight_str = "weight_str" in weights_df.columns

    for _, row in weights_df.iterrows():
        dt = parse_iso_date(str(row["date"]))
        ticker = str(row["ticker"]).strip()
        if not ticker or ticker not in known_tickers:
            raise ValueError(f"Output contains unknown or empty ticker '{ticker}' on {dt}.")

        pair = (dt, ticker)
        if pair in seen_pairs:
            raise ValueError(f"Duplicate output row for ({dt}, {ticker}).")
        seen_pairs.add(pair)

        w_float = float(row["weight"])
        if not math.isfinite(w_float) or w_float < 0.0:
            raise ValueError(f"Invalid weight {w_float} for ({dt}, {ticker}).")

        w_dec = Decimal(str(row["weight_str"])) if has_weight_str else Decimal(str(w_float))
        if not w_dec.is_finite() or w_dec < Decimal("0"):
            raise ValueError(f"Invalid decimal weight {w_dec} for ({dt}, {ticker}).")
        if w_dec > max_w_dec:
            raise ValueError(
                f"Weight {w_dec} for ({dt}, {ticker}) exceeds max single-stock cap {max_w_dec}."
            )
        daily_totals[dt] = daily_totals.get(dt, Decimal("0")) + w_dec

    for dt, total in sorted(daily_totals.items()):
        if total > max_total_dec:
            raise ValueError(
                f"Total weight {total} on {dt} exceeds budget cap {max_total_dec}."
            )


def write_weights_csv(weights_df: pd.DataFrame, out_path: Path | str) -> None:
    """Atomically write sorted `date,ticker,weight` CSV with UTF-8 and LF endings."""
    target = Path(out_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    has_weight_str = "weight_str" in weights_df.columns

    fd, tmp_name = tempfile.mkstemp(prefix=".weights_", suffix=".tmp", dir=str(target.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(WEIGHT_COLUMNS)
            for _, row in weights_df.iterrows():
                w_text = str(row["weight_str"]) if has_weight_str else repr(float(row["weight"]))
                writer.writerow([str(row["date"]), str(row["ticker"]), w_text])
        os.replace(tmp_path, target)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink()
        raise


def run_strategy(data_path: Path | str, out_path: Path | str) -> pd.DataFrame:
    """Load prices, compute causal target weights, validate, and write CSV."""
    prices_df = load_prices(data_path)
    known_tickers = set(prices_df["ticker"].astype(str).unique())
    weights_df = build_target_weights(prices_df)
    validate_weights_output(weights_df, known_tickers=known_tickers)
    write_weights_csv(weights_df, out_path)
    return weights_df.loc[:, list(WEIGHT_COLUMNS)].copy()


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint returning 0 on success and 1 on input/validation errors."""
    args = parse_args(argv)
    try:
        run_strategy(args.data, args.out)
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
