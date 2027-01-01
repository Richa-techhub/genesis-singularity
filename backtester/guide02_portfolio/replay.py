"""Week 2 Guide 01 multi-stock daily portfolio backtester.

Implements shared-cash, whole-share, close-to-next-open execution with
proportional fees, configurable adverse slippage, sells-before-buys A-Z
ordering, non-negative buy capping, and strict rectangular input validation.
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import date
import math
from pathlib import Path
import re
import sys

DEFAULT_FEE: float = 0.001
DEFAULT_SLIPPAGE: float = 0.0
DEFAULT_CASH: float = 1000.0
ROUND_EPS: float = 1e-10
WEIGHT_SUM_TOL: float = 1e-10
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


@dataclass(frozen=True)
class PricePoint:
    """Validated open and close prices for one ticker on one date."""

    open_price: float
    close_price: float


def parse_iso_date(value: str) -> str:
    """Validate and return a strict YYYY-MM-DD calendar date string."""
    cleaned = value.strip()
    if not ISO_DATE_RE.match(cleaned):
        raise ValueError(f"Invalid date '{value}'; expected YYYY-MM-DD")
    try:
        date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValueError(f"Invalid calendar date '{value}'") from exc
    return cleaned


def _parse_finite_float(raw: str | None, label: str) -> float:
    """Parse a required non-empty finite float."""
    if raw is None or not raw.strip():
        raise ValueError(f"Missing numeric value for {label}")
    try:
        val = float(raw.strip())
    except ValueError as exc:
        raise ValueError(f"Invalid numeric value {raw!r} for {label}") from exc
    if not math.isfinite(val):
        raise ValueError(f"Non-finite numeric value {raw!r} for {label}")
    return val


def _load_grouped_csv(
    path: Path,
    required_columns: tuple[str, ...],
) -> dict[str, dict[str, dict[str, str]]]:
    """Read a BOM-safe CSV into {date: {ticker: mapped_row}}, refusing duplicates."""
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")

    grouped: dict[str, dict[str, dict[str, str]]] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError(f"CSV file has no header: {path}")

        field_map = {name.strip(): name for name in reader.fieldnames if name is not None}
        missing_cols = [col for col in required_columns if col not in field_map]
        if missing_cols:
            raise ValueError(f"{path} missing required columns {missing_cols}")

        for row in reader:
            raw_date = row.get(field_map["date"], "")
            trade_date = parse_iso_date(raw_date)
            ticker = (row.get(field_map["ticker"]) or "").strip()
            if not ticker:
                raise ValueError(f"Empty ticker on {trade_date} in {path}")

            day_rows = grouped.setdefault(trade_date, {})
            if ticker in day_rows:
                raise ValueError(f"duplicate row in {path}: {trade_date} {ticker}")

            day_rows[ticker] = {col: (row.get(field_map[col]) or "") for col in required_columns}

    return grouped


def load_prices(path: Path) -> tuple[list[str], dict[str, dict[str, PricePoint]]]:
    """Load and validate rectangular positive daily price bars."""
    raw_days = _load_grouped_csv(path, ("date", "ticker", "open", "close"))
    if not raw_days:
        raise ValueError(f"no rows in {path}")

    sorted_dates = sorted(raw_days.keys())
    names = sorted(raw_days[sorted_dates[0]].keys())
    prices: dict[str, dict[str, PricePoint]] = {}

    for day in sorted_dates:
        rows = raw_days[day]
        if sorted(rows.keys()) != names:
            raise ValueError(f"{day} must have exactly one price row for each of {', '.join(names)}")

        day_prices: dict[str, PricePoint] = {}
        for name in names:
            row = rows[name]
            open_px = _parse_finite_float(row["open"], f"{day} {name} open")
            close_px = _parse_finite_float(row["close"], f"{day} {name} close")
            if open_px <= 0.0 or close_px <= 0.0:
                raise ValueError(f"bad price on {day} for {name}")
            day_prices[name] = PricePoint(open_price=open_px, close_price=close_px)
        prices[day] = day_prices

    return names, prices


def load_weights(
    path: Path,
    valid_dates: set[str],
    names: list[str],
    weight_col: str = "target_weight",
) -> dict[str, dict[str, float]]:
    """Load and strictly validate daily portfolio target weights."""
    raw_weights = _load_grouped_csv(path, ("date", "ticker", weight_col))
    weights: dict[str, dict[str, float]] = {}

    for day in sorted(raw_weights.keys()):
        if day not in valid_dates:
            raise ValueError(f"{path.name} has a date with no prices: {day}")

        day_rows = raw_weights[day]
        if sorted(day_rows.keys()) != names:
            raise ValueError(f"weights on {day} must list every ticker exactly once")

        day_targets: dict[str, float] = {}
        for name in names:
            val = _parse_finite_float(day_rows[name][weight_col], f"{day} {name} {weight_col}")
            if val < 0.0:
                raise ValueError(f"negative weight on {day} for {name}: {val}")
            day_targets[name] = val

        total = sum(day_targets.values())
        if total > 1.0 + WEIGHT_SUM_TOL:
            raise ValueError(f"weights on {day} add up to more than 1: {total}")
        weights[day] = day_targets

    return weights


def _validate_params(fee: float, slippage: float, initial_cash: float) -> None:
    """Enforce valid numeric bounds on fee, slippage, and starting cash."""
    if not math.isfinite(fee) or not (0.0 <= fee < 1.0):
        raise ValueError(f"fee must satisfy 0 <= fee < 1, got {fee}")
    if not math.isfinite(slippage) or not (0.0 <= slippage < 1.0):
        raise ValueError(f"slippage must satisfy 0 <= slippage < 1, got {slippage}")
    if not math.isfinite(initial_cash) or initial_cash <= 0.0:
        raise ValueError(f"cash must be finite and > 0, got {initial_cash}")


def simulate_portfolio(
    names: list[str],
    prices: dict[str, dict[str, PricePoint]],
    weights: dict[str, dict[str, float]],
    fee: float = DEFAULT_FEE,
    slippage: float = DEFAULT_SLIPPAGE,
    initial_cash: float = DEFAULT_CASH,
) -> list[str]:
    """Replay causal multi-stock whole-share portfolio trades and return FILL/DAY lines."""
    _validate_params(fee, slippage, initial_cash)

    cash = float(initial_cash)
    held: dict[str, int] = dict.fromkeys(names, 0)
    pending: dict[str, int] = {}
    lines: list[str] = []

    for day in sorted(prices.keys()):
        day_bars = prices[day]

        # Execute all sells (-1) before all buys (+1) in alphabetical ticker order.
        for sign in (-1, 1):
            for name in names:
                if name not in pending:
                    continue
                q = pending[name] - held[name]
                if sign * q <= 0:
                    continue

                fill = day_bars[name].open_price * (1.0 + sign * slippage)
                if sign > 0:
                    affordable = math.floor(cash / (fill * (1.0 + fee)) + ROUND_EPS)
                    q = min(q, affordable)
                if q == 0:
                    continue

                cost = abs(q) * fill * fee
                cash -= q * fill + cost
                held[name] += q
                lines.append(f"FILL {day} {name} {q} {fill:.4f} {cost:.4f}")

        equity = cash + sum(held[k] * day_bars[k].close_price for k in names)
        lines.append(f"DAY {day} {cash:.4f} {equity:.4f}")

        pending = {}
        if day in weights:
            day_targets = weights[day]
            for name in names:
                pending[name] = math.floor(
                    equity * day_targets[name] / day_bars[name].close_price + ROUND_EPS
                )

    return lines


def run_replay(
    prices_path: Path,
    weights_path: Path,
    fee: float = DEFAULT_FEE,
    slippage: float = DEFAULT_SLIPPAGE,
    initial_cash: float = DEFAULT_CASH,
) -> list[str]:
    """Load validated CSV inputs and run the multi-stock replay."""
    _validate_params(fee, slippage, initial_cash)

    names, prices = load_prices(prices_path)
    weights = load_weights(weights_path, set(prices.keys()), names)
    return simulate_portfolio(
        names=names,
        prices=prices,
        weights=weights,
        fee=fee,
        slippage=slippage,
        initial_cash=initial_cash,
    )


def build_parser() -> argparse.ArgumentParser:
    """Build positional + optional CLI parser compatible with W2Guide01/verify.py."""
    parser = argparse.ArgumentParser(
        description="Week 2 Guide 01 multi-stock daily portfolio replay engine."
    )
    parser.add_argument("prices", help="Path to prices.csv")
    parser.add_argument("weights", help="Path to weights.csv")
    parser.add_argument("fee", nargs="?", type=float, default=DEFAULT_FEE, help="Fee rate (default 0.001)")
    parser.add_argument(
        "slippage",
        nargs="?",
        type=float,
        default=DEFAULT_SLIPPAGE,
        help="Slippage rate (default 0.0)",
    )
    parser.add_argument(
        "--cash",
        type=float,
        default=DEFAULT_CASH,
        help="Starting cash balance (default 1000.0)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint printing FILL/DAY lines to stdout or concise Error to stderr."""
    args = build_parser().parse_args(argv)
    try:
        output_lines = run_replay(
            prices_path=Path(args.prices),
            weights_path=Path(args.weights),
            fee=args.fee,
            slippage=args.slippage,
            initial_cash=args.cash,
        )
    except (FileNotFoundError, OSError, ValueError, csv.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    for line in output_lines:
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
