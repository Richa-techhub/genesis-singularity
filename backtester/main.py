"""Horizon CLI backtester implementing Backtester Spec v1 (R1-R12 + Clarified)."""

from __future__ import annotations

import argparse
from bisect import bisect_right
import csv
from dataclasses import dataclass
import importlib.util
import math
from pathlib import Path
import sys

GUIDE01_REPLAY_PATH = Path(__file__).resolve().parent / "guide01_own_stock" / "replay.py"
MISSING_TOKENS = {"", "na", "n/a", "nan", "none", "null"}
WEIGHT_SUM_TOL = 1e-9


def _load_parse_iso_date():
    """Reuse strict YYYY-MM-DD validator from tested Guide 01 replay module."""
    spec = importlib.util.spec_from_file_location("guide01_own_stock_replay", GUIDE01_REPLAY_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load Guide 01 replay helper: {GUIDE01_REPLAY_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("guide01_own_stock_replay", module)
    spec.loader.exec_module(module)
    return module.parse_iso_date


parse_iso_date = _load_parse_iso_date()


@dataclass(frozen=True)
class PriceBar:
    """Single ticker-day OHLC price bar loaded from prices.csv."""

    date: str
    ticker: str
    open_price: float | None
    close_price: float | None


def _parse_optional_positive_price(raw_value: str | None, context: str) -> float | None:
    """Return finite positive float, or None when blank/NaN; reject non-positive values."""
    if raw_value is None:
        return None
    cleaned = raw_value.strip()
    if cleaned.lower() in MISSING_TOKENS:
        return None
    try:
        value = float(cleaned)
    except ValueError as exc:
        raise ValueError(f"Invalid price {raw_value!r} at {context}") from exc
    if not math.isfinite(value) or value <= 0.0:
        raise ValueError(f"Non-positive or non-finite price {raw_value!r} at {context}")
    return value


def _parse_non_negative_weight(raw_value: str | None, context: str) -> float:
    """Parse finite weight >= 0."""
    if raw_value is None or not raw_value.strip():
        raise ValueError(f"Missing weight at {context}")
    try:
        value = float(raw_value.strip())
    except ValueError as exc:
        raise ValueError(f"Invalid weight {raw_value!r} at {context}") from exc
    if not math.isfinite(value) or value < 0.0:
        raise ValueError(f"Weight must be finite and >= 0 at {context}, got {raw_value!r}")
    return value


def load_prices(prices_path: Path) -> tuple[list[str], dict[str, dict[str, PriceBar]]]:
    """Load prices.csv (handling BOM and arbitrary row order) grouped by date -> ticker."""
    if not prices_path.is_file():
        raise FileNotFoundError(f"Prices file not found: {prices_path}")

    by_date: dict[str, dict[str, PriceBar]] = {}
    with prices_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError(f"Prices file has no CSV header: {prices_path}")

        field_map = {name.strip(): name for name in reader.fieldnames if name is not None}
        required = {"date", "ticker", "open", "close"}
        missing = sorted(required - set(field_map))
        if missing:
            raise ValueError(f"Prices file missing required columns {missing}: {prices_path}")

        for row in reader:
            raw_date = (row.get(field_map["date"]) or "").strip()
            raw_ticker = (row.get(field_map["ticker"]) or "").strip()
            if not raw_date:
                raise ValueError("Prices row has empty date")
            if not raw_ticker:
                raise ValueError(f"Prices row has empty ticker on {raw_date}")

            iso_date = parse_iso_date(raw_date).isoformat()
            day_map = by_date.setdefault(iso_date, {})
            if raw_ticker in day_map:
                raise ValueError(f"Duplicate price row for ({iso_date}, {raw_ticker})")

            open_price = _parse_optional_positive_price(
                row.get(field_map["open"]), f"prices({iso_date}, {raw_ticker}).open"
            )
            close_price = _parse_optional_positive_price(
                row.get(field_map["close"]), f"prices({iso_date}, {raw_ticker}).close"
            )
            day_map[raw_ticker] = PriceBar(
                date=iso_date,
                ticker=raw_ticker,
                open_price=open_price,
                close_price=close_price,
            )

    sorted_dates = sorted(by_date.keys())
    return sorted_dates, by_date


def load_weights(weights_path: Path) -> dict[str, dict[str, float]]:
    """Load weights.csv (BOM-safe, arbitrary order) and enforce R12 per-date bounds."""
    if not weights_path.is_file():
        raise FileNotFoundError(f"Weights file not found: {weights_path}")

    weights_by_date: dict[str, dict[str, float]] = {}
    with weights_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError(f"Weights file has no CSV header: {weights_path}")

        field_map = {name.strip(): name for name in reader.fieldnames if name is not None}
        required = {"date", "ticker", "weight"}
        missing = sorted(required - set(field_map))
        if missing:
            raise ValueError(f"Weights file missing required columns {missing}: {weights_path}")

        for row in reader:
            raw_date = (row.get(field_map["date"]) or "").strip()
            raw_ticker = (row.get(field_map["ticker"]) or "").strip()
            if not raw_date:
                raise ValueError("Weights row has empty date")
            if not raw_ticker:
                raise ValueError(f"Weights row has empty ticker on {raw_date}")

            iso_date = parse_iso_date(raw_date).isoformat()
            day_targets = weights_by_date.setdefault(iso_date, {})
            if raw_ticker in day_targets:
                raise ValueError(f"Duplicate weight row for ({iso_date}, {raw_ticker})")

            weight_val = _parse_non_negative_weight(
                row.get(field_map["weight"]), f"weights({iso_date}, {raw_ticker})"
            )
            day_targets[raw_ticker] = weight_val

    for w_date, ticker_weights in weights_by_date.items():
        total_weight = sum(ticker_weights.values())
        if total_weight > 1.0 + WEIGHT_SUM_TOL:
            raise ValueError(
                f"Daily weights sum exceeds 1.0 on {w_date}: {total_weight:.12g}"
            )

    return weights_by_date


def map_rebalance_targets(
    trading_dates: list[str],
    weights_by_date: dict[str, dict[str, float]],
) -> dict[str, dict[str, float]]:
    """Map weight decision dates to execution trading dates per R1, R8, R9, and Clarified."""
    exec_targets: dict[str, dict[str, float]] = {}
    num_dates = len(trading_dates)
    if num_dates == 0:
        return exec_targets

    for w_date in sorted(weights_by_date.keys()):
        exec_idx = bisect_right(trading_dates, w_date)
        if exec_idx >= num_dates:
            # R8: weights dated on or after the last price date never execute.
            continue
        # R1/R9 + Clarified: latest weights date before the same execution open wins.
        exec_date = trading_dates[exec_idx]
        exec_targets[exec_date] = weights_by_date[w_date]

    return exec_targets


def simulate_backtest(
    trading_dates: list[str],
    prices_by_date: dict[str, dict[str, PriceBar]],
    weights_by_date: dict[str, dict[str, float]],
    initial_cash: float,
    cost_rate: float,
) -> list[tuple[str, float]]:
    """Run causal daily mark-to-close backtest according to Backtester Spec v1."""
    if not math.isfinite(initial_cash) or initial_cash < 0.0:
        raise ValueError(f"Initial cash must be finite and >= 0, got {initial_cash}")
    if not math.isfinite(cost_rate) or cost_rate < 0.0:
        raise ValueError(f"Transaction cost rate must be finite and >= 0, got {cost_rate}")

    exec_targets = map_rebalance_targets(trading_dates, weights_by_date)
    cash = float(initial_cash)
    shares: dict[str, float] = {}
    last_close: dict[str, float] = {}
    equity_curve: list[tuple[str, float]] = []

    for current_date in trading_dates:
        day_bars = prices_by_date[current_date]
        target_weights = exec_targets.get(current_date)

        if target_weights is not None:
            tradable_opens = {
                ticker: bar.open_price
                for ticker, bar in day_bars.items()
                if bar.open_price is not None
            }
            # R4 + Clarified(R4 with R7): exclude held tickers absent/untradable at open from V.
            tradable_value = cash + sum(
                qty * tradable_opens[ticker]
                for ticker, qty in shares.items()
                if qty != 0.0 and ticker in tradable_opens
            )

            candidate_tickers = sorted(set(shares.keys()) | set(target_weights.keys()))
            for ticker in candidate_tickers:
                open_price = tradable_opens.get(ticker)
                if open_price is None:
                    # R7: absent/halted/not-listed ticker keeps shares and target lapses.
                    continue
                current_qty = shares.get(ticker, 0.0)
                target_weight = target_weights.get(ticker, 0.0)
                target_qty = (target_weight * tradable_value) / open_price
                trade_qty = target_qty - current_qty
                if trade_qty == 0.0:
                    continue

                trade_notional = trade_qty * open_price
                fee = cost_rate * abs(trade_notional)
                cash -= trade_notional + fee
                if target_qty == 0.0:
                    shares.pop(ticker, None)
                else:
                    shares[ticker] = target_qty

        for ticker, bar in sorted(day_bars.items()):
            if bar.close_price is not None:
                last_close[ticker] = bar.close_price
            elif ticker not in last_close and bar.open_price is not None and ticker in shares:
                last_close[ticker] = bar.open_price

        holdings_value = 0.0
        for ticker, qty in shares.items():
            if qty == 0.0:
                continue
            mark_price = last_close.get(ticker)
            if mark_price is None:
                raise ValueError(f"No close price available for held ticker '{ticker}' on {current_date}")
            holdings_value += qty * mark_price

        equity_curve.append((current_date, cash + holdings_value))

    return equity_curve


def write_equity_csv(out_path: Path, equity_curve: list[tuple[str, float]]) -> None:
    """Write date,equity CSV with full IEEE-754 float precision."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["date", "equity"])
        for row_date, equity_val in equity_curve:
            writer.writerow([row_date, repr(float(equity_val))])


def run_backtest(
    prices_path: Path,
    weights_path: Path,
    cash: float,
    cost: float,
    out_path: Path,
) -> list[tuple[str, float]]:
    """Execute full backtest pipeline from input CSV paths to equity CSV."""
    trading_dates, prices_by_date = load_prices(prices_path)
    weights_by_date = load_weights(weights_path)
    equity_curve = simulate_backtest(
        trading_dates=trading_dates,
        prices_by_date=prices_by_date,
        weights_by_date=weights_by_date,
        initial_cash=cash,
        cost_rate=cost,
    )
    write_equity_csv(out_path, equity_curve)
    return equity_curve


def build_parser() -> argparse.ArgumentParser:
    """Build Horizon-required CLI parser."""
    parser = argparse.ArgumentParser(
        description="Run causal Contract 1 backtester and write daily date,equity CSV."
    )
    parser.add_argument("--prices", required=True, help="Path to prices.csv (Contract 1).")
    parser.add_argument("--weights", required=True, help="Path to weights.csv.")
    parser.add_argument("--cash", required=True, type=float, help="Starting cash.")
    parser.add_argument("--cost", required=True, type=float, help="One-way transaction cost rate.")
    parser.add_argument("--out", required=True, help="Path to output equity.csv.")
    return parser


def main(argv: list[str] | None = None) -> int:
    """CLI entry point returning 0 on success or 1 with stderr error message."""
    args = build_parser().parse_args(argv)
    try:
        run_backtest(
            prices_path=Path(args.prices),
            weights_path=Path(args.weights),
            cash=args.cash,
            cost=args.cost,
            out_path=Path(args.out),
        )
    except (FileNotFoundError, OSError, ValueError, csv.Error) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
