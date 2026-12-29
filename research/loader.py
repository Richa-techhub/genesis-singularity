"""Contract 1 price CSV loader and strict validator for the research CLI."""

from __future__ import annotations

import csv
from datetime import date
import math
from pathlib import Path
import re

import pandas as pd

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MISSING_TOKENS = frozenset({"", "na", "n/a", "nan", "none", "null"})
REQUIRED_COLUMNS = ("date", "ticker", "close")
OPTIONAL_PRICE_COLUMNS = ("open", "high", "low")
CANONICAL_COLUMNS = ("date", "ticker", "open", "high", "low", "close", "volume")


def parse_iso_date(value: str) -> str:
    """Validate and return a strict YYYY-MM-DD calendar date string."""
    cleaned = value.strip()
    if not ISO_DATE_RE.fullmatch(cleaned):
        raise ValueError(f"Invalid date '{value}'; expected ISO YYYY-MM-DD.")
    try:
        date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValueError(f"Invalid calendar date '{value}'; expected ISO YYYY-MM-DD.") from exc
    return cleaned


def _parse_optional_price(raw_value: object, column: str, date_str: str, ticker: str) -> float | None:
    """Parse a positive finite price or return None for recognized missing tokens."""
    if raw_value is None:
        return None
    text = str(raw_value).strip()
    if text.lower() in MISSING_TOKENS:
        return None
    try:
        val = float(text)
    except ValueError as exc:
        raise ValueError(
            f"Invalid numeric {column} '{text}' for {ticker} on {date_str}."
        ) from exc
    if not math.isfinite(val) or val <= 0.0:
        raise ValueError(
            f"Non-positive or non-finite {column} '{text}' for {ticker} on {date_str}."
        )
    return val


def _parse_optional_volume(raw_value: object, date_str: str, ticker: str) -> float | None:
    """Parse a non-negative finite volume or return None for recognized missing tokens."""
    if raw_value is None:
        return None
    text = str(raw_value).strip()
    if text.lower() in MISSING_TOKENS:
        return None
    try:
        val = float(text)
    except ValueError as exc:
        raise ValueError(
            f"Invalid numeric volume '{text}' for {ticker} on {date_str}."
        ) from exc
    if not math.isfinite(val) or val < 0.0:
        raise ValueError(
            f"Negative or non-finite volume '{text}' for {ticker} on {date_str}."
        )
    return val


def load_prices(csv_path: Path | str) -> pd.DataFrame:
    """Load and validate a prices CSV strictly from csv_path.

    Accepts the full 7-column Contract 1 schema
    (date,ticker,open,high,low,close,volume) as well as slim CSVs containing at
    least (date,ticker,close). Rejects malformed dates, empty tickers, duplicate
    (date, ticker) pairs, non-positive/non-finite prices, negative volumes, OHLC
    bound violations, and datasets with zero valid close observations.
    """
    path = Path(csv_path)
    if not path.is_file():
        raise FileNotFoundError(f"Prices file not found: {path}")

    records: list[dict[str, object]] = []
    seen_keys: set[tuple[str, str]] = set()

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError(f"Prices CSV has no header row: {path}")

        field_map: dict[str, str] = {}
        for raw_name in reader.fieldnames:
            if raw_name is None:
                continue
            norm = raw_name.strip()
            if norm in field_map:
                raise ValueError(f"Duplicate column header '{norm}' in prices CSV: {path}")
            field_map[norm] = raw_name

        missing = [col for col in REQUIRED_COLUMNS if col not in field_map]
        if missing:
            raise ValueError(
                f"Prices CSV missing required columns {missing}; found {sorted(field_map)}."
            )

        has_open = "open" in field_map
        has_high = "high" in field_map
        has_low = "low" in field_map
        has_volume = "volume" in field_map

        for line_num, raw_row in enumerate(reader, start=2):
            if raw_row is None or all(
                v is None or str(v).strip() == "" for v in raw_row.values()
            ):
                continue

            raw_date = raw_row.get(field_map["date"])
            if raw_date is None or str(raw_date).strip() == "":
                raise ValueError(f"Missing date at line {line_num} of {path}.")
            date_str = parse_iso_date(str(raw_date))

            raw_ticker = raw_row.get(field_map["ticker"])
            ticker = "" if raw_ticker is None else str(raw_ticker).strip()
            if not ticker:
                raise ValueError(f"Missing ticker at line {line_num} ({date_str}) of {path}.")

            key = (date_str, ticker)
            if key in seen_keys:
                raise ValueError(f"Duplicate (date, ticker) row ({date_str}, {ticker}) in {path}.")
            seen_keys.add(key)

            close_val = _parse_optional_price(raw_row.get(field_map["close"]), "close", date_str, ticker)
            open_val = (
                _parse_optional_price(raw_row.get(field_map["open"]), "open", date_str, ticker)
                if has_open
                else None
            )
            high_val = (
                _parse_optional_price(raw_row.get(field_map["high"]), "high", date_str, ticker)
                if has_high
                else None
            )
            low_val = (
                _parse_optional_price(raw_row.get(field_map["low"]), "low", date_str, ticker)
                if has_low
                else None
            )
            vol_val = (
                _parse_optional_volume(raw_row.get(field_map["volume"]), date_str, ticker)
                if has_volume
                else None
            )

            # Enforce OHLC ordering whenever both compared values are present.
            if high_val is not None:
                if low_val is not None and high_val < low_val:
                    raise ValueError(f"OHLC violation (high < low) for {ticker} on {date_str}.")
                if open_val is not None and high_val < open_val:
                    raise ValueError(f"OHLC violation (high < open) for {ticker} on {date_str}.")
                if close_val is not None and high_val < close_val:
                    raise ValueError(f"OHLC violation (high < close) for {ticker} on {date_str}.")
            if low_val is not None:
                if open_val is not None and low_val > open_val:
                    raise ValueError(f"OHLC violation (low > open) for {ticker} on {date_str}.")
                if close_val is not None and low_val > close_val:
                    raise ValueError(f"OHLC violation (low > close) for {ticker} on {date_str}.")

            records.append(
                {
                    "date": date_str,
                    "ticker": ticker,
                    "open": math.nan if open_val is None else open_val,
                    "high": math.nan if high_val is None else high_val,
                    "low": math.nan if low_val is None else low_val,
                    "close": math.nan if close_val is None else close_val,
                    "volume": math.nan if vol_val is None else vol_val,
                }
            )

    if not records:
        raise ValueError(f"Prices CSV contains no data rows: {path}")

    df = pd.DataFrame.from_records(records, columns=CANONICAL_COLUMNS)
    df = df.sort_values(["date", "ticker"], kind="mergesort").reset_index(drop=True)
    if df["close"].notna().sum() == 0:
        raise ValueError(f"Prices CSV contains no valid close prices: {path}")
    return df


def build_close_matrix(prices_df: pd.DataFrame) -> pd.DataFrame:
    """Pivot validated prices into a sorted wide (date x ticker) close matrix.

    Missing trading days remain NaN — never forward-filled or back-filled.
    """
    if prices_df.empty:
        return pd.DataFrame()
    wide = prices_df.pivot(index="date", columns="ticker", values="close")
    wide = wide.sort_index(axis=0).sort_index(axis=1).astype("float64")
    return wide
