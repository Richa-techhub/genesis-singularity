"""Week 1 Guide 01 Section 8 five-day personal account replay (TATAPOWER)."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import date
import math
from pathlib import Path
import re
import sys

INITIAL_CASH: float = 2000.0
DEFAULT_FEE_RATE: float = 0.001
EXPECTED_DAY_COUNT: int = 5
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# Fixed in advance before Day 1 (open-to-open convention per Guide 01 Sections 5 & 8):
# Day 1 buys 5 shares at open (Rs 327.00); Day 5 sells 5 shares at open (Rs 328.70).
PLANNED_TRADES: dict[int, int] = {1: 5, 5: -5}


@dataclass(frozen=True)
class PriceBar:
    """Single daily open/close price observation."""

    date: str
    open_price: float
    close_price: float


@dataclass(frozen=True)
class DailySnapshot:
    """End-of-day account state and stock return metrics."""

    date: str
    trade: int
    shares: int
    fee: float
    cash: float
    equity: float
    simple_return_pct: float | None
    log_return_pct: float | None

    def format_line(self) -> str:
        """Format snapshot to match Guide 01 output layout."""
        if self.simple_return_pct is None or self.log_return_pct is None:
            returns_text = "NA NA"
        else:
            returns_text = f"{self.simple_return_pct:.2f} {self.log_return_pct:.2f}"
        return (
            f"{self.date} {self.trade} {self.shares} "
            f"{self.fee:.2f} {self.cash:.2f} {self.equity:.2f} {returns_text}"
        )


def parse_iso_date(date_str: str) -> date:
    """Parse a strict YYYY-MM-DD calendar date."""
    if not ISO_DATE_RE.match(date_str):
        raise ValueError(f"Invalid date format '{date_str}'; expected YYYY-MM-DD")
    try:
        return date.fromisoformat(date_str)
    except ValueError as exc:
        raise ValueError(f"Invalid calendar date '{date_str}'") from exc


def validate_bars(bars: list[PriceBar]) -> None:
    """Enforce exactly 5 distinct YYYY-MM-DD dates in strictly oldest-first order."""
    seen_dates: set[date] = set()
    previous_date: date | None = None

    for bar in bars:
        parsed_date = parse_iso_date(bar.date)
        if parsed_date in seen_dates:
            raise ValueError(f"Duplicate date: {bar.date}")
        if previous_date is not None and parsed_date <= previous_date:
            raise ValueError(
                f"Dates must be oldest first: {bar.date} is not after {previous_date.isoformat()}"
            )
        seen_dates.add(parsed_date)
        previous_date = parsed_date

    if len(bars) != EXPECTED_DAY_COUNT:
        raise ValueError(f"Expected exactly {EXPECTED_DAY_COUNT} rows, got {len(bars)}")


def load_price_bars(csv_path: Path) -> list[PriceBar]:
    """Read daily open/close rows from CSV and validate dates, count, and prices."""
    if not csv_path.is_file():
        raise FileNotFoundError(f"Missing price file: {csv_path}")

    bars: list[PriceBar] = []
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"date", "open", "close"}
        if reader.fieldnames is None or not required.issubset(set(reader.fieldnames)):
            raise ValueError(f"CSV must contain columns {sorted(required)}, got {reader.fieldnames}")

        for row in reader:
            date_str = (row.get("date") or "").strip()
            parse_iso_date(date_str)
            try:
                open_price = float(row["open"])
                close_price = float(row["close"])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Bad price on {date_str}") from exc

            if not (
                math.isfinite(open_price)
                and open_price > 0.0
                and math.isfinite(close_price)
                and close_price > 0.0
            ):
                raise ValueError(f"Bad price on {date_str}")

            bars.append(PriceBar(date=date_str, open_price=open_price, close_price=close_price))

    validate_bars(bars)
    return bars


def calculator_final_equity(
    initial_cash: float,
    quantity: int,
    buy_price: float,
    sell_price: float,
    fee_rate: float = DEFAULT_FEE_RATE,
) -> float:
    """Compute Guide 01 Section 8 closed-form final equity: C + n(S - B) - r*n(B + S)."""
    return (
        initial_cash
        + quantity * (sell_price - buy_price)
        - fee_rate * quantity * (buy_price + sell_price)
    )


def simulate_five_days(
    bars: list[PriceBar],
    initial_cash: float = INITIAL_CASH,
    fee_rate: float = DEFAULT_FEE_RATE,
    planned_trades: dict[int, int] | None = None,
) -> list[DailySnapshot]:
    """Replay a fixed-schedule 5-day open-fill strategy with non-negative cash enforcement."""
    validate_bars(bars)
    schedule = PLANNED_TRADES if planned_trades is None else planned_trades
    cash = float(initial_cash)
    shares = 0
    previous_close: float | None = None
    snapshots: list[DailySnapshot] = []

    for day_index, bar in enumerate(bars, start=1):
        trade = schedule.get(day_index, 0)
        fee = abs(trade) * bar.open_price * fee_rate
        total_outflow = trade * bar.open_price + fee
        if trade > 0 and cash - total_outflow < 0.0:
            raise ValueError(
                f"Insufficient cash on {bar.date}: need {total_outflow:.2f}, have {cash:.2f}"
            )
        if trade < 0 and shares + trade < 0:
            raise ValueError(
                f"Insufficient shares on {bar.date}: selling {-trade}, holding {shares}"
            )

        cash -= total_outflow
        shares += trade
        equity = cash + shares * bar.close_price

        if previous_close is None:
            simple_pct = None
            log_pct = None
        else:
            ratio = bar.close_price / previous_close
            simple_pct = 100.0 * (ratio - 1.0)
            log_pct = 100.0 * math.log(ratio)

        snapshots.append(
            DailySnapshot(
                date=bar.date,
                trade=trade,
                shares=shares,
                fee=fee,
                cash=cash,
                equity=equity,
                simple_return_pct=simple_pct,
                log_return_pct=log_pct,
            )
        )
        previous_close = bar.close_price

    return snapshots


def resolve_input_path() -> Path:
    """Use lab_prices.csv in CWD if present, else alongside this script."""
    cwd_file = Path.cwd() / "lab_prices.csv"
    if cwd_file.is_file():
        return cwd_file
    return Path(__file__).resolve().parent / "lab_prices.csv"


def main() -> int:
    """Run the Section 8 personal 5-day replay and print daily snapshots to stdout."""
    try:
        bars = load_price_bars(resolve_input_path())
        snapshots = simulate_five_days(bars)
    except (FileNotFoundError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1

    for snapshot in snapshots:
        print(snapshot.format_line())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
