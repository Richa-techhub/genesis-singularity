"""Week 2 Guide 01 baseline portfolio strategies (Buy-and-Hold and MA Crossover).

Implements the Contract 1 starter strategy interface:
    python strategy.py --data <prices.csv> --out <weights.csv> --mode hold|cross

Outputs causal `date,ticker,target_weight` CSV using only historical and
current-day closing prices on rectangular daily panels.
"""

from __future__ import annotations

import argparse
import csv
from datetime import date
import math
from pathlib import Path
import re
import sys

TOTAL_ALLOCATION: float = 0.8
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse_iso_date(value: str) -> str:
    """Validate and return a strict YYYY-MM-DD calendar date string."""
    cleaned = value.strip()
    if not ISO_DATE_RE.match(cleaned):
        raise ValueError(f"Invalid date '{value}'; expected YYYY-MM-DD")
    try:
        date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValueError(f"Invalid calendar date '{value}'") from exc
    return cleaned


def load_closes(path: Path) -> tuple[list[str], dict[str, dict[str, float]]]:
    """Load rectangular daily close prices grouped by sorted date -> ticker."""
    if not path.is_file():
        raise FileNotFoundError(f"Prices file not found: {path}")

    days: dict[str, dict[str, float]] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError(f"CSV file has no header: {path}")

        field_map = {name.strip(): name for name in reader.fieldnames if name is not None}
        for col in ("date", "ticker", "close"):
            if col not in field_map:
                raise ValueError(f"{path} missing required column '{col}'")

        for row in reader:
            trade_date = _parse_iso_date(row.get(field_map["date"], ""))
            ticker = (row.get(field_map["ticker"]) or "").strip()
            if not ticker:
                raise ValueError(f"Empty ticker on {trade_date} in {path}")

            today = days.setdefault(trade_date, {})
            if ticker in today:
                raise ValueError(f"Duplicate row in {path}: {trade_date} {ticker}")

            raw_close = (row.get(field_map["close"]) or "").strip()
            try:
                close_px = float(raw_close)
            except ValueError as exc:
                raise ValueError(f"Invalid close price {raw_close!r} on {trade_date} {ticker}") from exc
            if not math.isfinite(close_px) or close_px <= 0.0:
                raise ValueError(f"Close price must be finite and > 0 on {trade_date} {ticker}")
            today[ticker] = close_px

    if not days:
        raise ValueError(f"No rows in {path}")

    sorted_dates = sorted(days.keys())
    names = sorted(days[sorted_dates[0]].keys())
    for day in sorted_dates:
        if sorted(days[day].keys()) != names:
            raise ValueError(f"{day} must list every ticker in {names}")

    return names, days


def generate_target_weights(
    names: list[str],
    days: dict[str, dict[str, float]],
    mode: str,
) -> list[tuple[str, str, float | int]]:
    """Compute causal target weights emitted only when portfolio targets change."""
    if mode not in ("hold", "cross"):
        raise ValueError(f"Unsupported strategy mode: {mode!r}")

    slot_weight = TOTAL_ALLOCATION / len(names)
    history: dict[str, list[float]] = {name: [] for name in names}
    previous: dict[str, float | int] = {name: 0 for name in names}
    rows: list[tuple[str, str, float | int]] = []

    for day in sorted(days.keys()):
        day_closes = days[day]
        active: list[str] = []
        for name in names:
            closes = history[name]
            closes.append(day_closes[name])
            if mode == "hold":
                active.append(name)
            elif len(closes) >= 3 and (sum(closes[-2:]) / 2.0) > (sum(closes[-3:]) / 3.0):
                active.append(name)

        # Keep fixed equal slot per ticker; inactive slots remain unallocated cash.
        target: dict[str, float | int] = {
            name: (slot_weight if name in active else 0) for name in names
        }
        if target != previous:
            for name in names:
                rows.append((day, name, target[name]))
            previous = target

    return rows


def write_weights_csv(out_path: Path, rows: list[tuple[str, str, float | int]]) -> None:
    """Write starter-compatible `date,ticker,target_weight` CSV with LF line endings."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["date", "ticker", "target_weight"])
        writer.writerows(rows)


def build_parser() -> argparse.ArgumentParser:
    """Build starter-compatible strategy CLI parser."""
    parser = argparse.ArgumentParser(
        description="Week 2 Guide 01 baseline Hold / MA Crossover strategy."
    )
    parser.add_argument("--data", required=True, help="Path to prices.csv")
    parser.add_argument("--out", required=True, help="Path to output weights.csv")
    parser.add_argument(
        "--mode",
        choices=("hold", "cross"),
        default="hold",
        help="Strategy mode: hold or cross (default: hold)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint returning 0 on success or 1 on invalid inputs."""
    args = build_parser().parse_args(argv)
    try:
        names, days = load_closes(Path(args.data))
        rows = generate_target_weights(names=names, days=days, mode=args.mode)
        write_weights_csv(Path(args.out), rows)
    except (FileNotFoundError, OSError, ValueError, csv.Error) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
