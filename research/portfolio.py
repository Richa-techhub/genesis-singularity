"""Causal portfolio construction, iterative 0.20 cap, and volatility targeting.

Baseline assumptions (NOT specified by the Submission Guide):
- Rebalance every 5 trading days starting after the 20-day momentum warm-up.
- Long-only (non-positive combined alpha scores receive weight 0.0).
- Maximum single-stock weight: 0.20 via iterative water-filling redistribution.
- Trailing 20-day volatility targeting (target annualized vol = 0.15, no leverage).
- Decision-date semantics: emitted `date` is decision date t (never shifted to t + 1).
- Complete target portfolio on every rebalance date; when all stocks target 0.0,
  emits explicit 0.0 rows for eligible tickers on date t so the backtester
  executes a liquidation rebalance to cash.
"""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

try:
    from .alphas import (
        MOMENTUM_WEIGHT,
        MOMENTUM_WINDOW,
        REVERSAL_WEIGHT,
        REVERSAL_WINDOW,
        compute_combined_alpha,
        compute_trailing_returns,
    )
    from .loader import build_close_matrix
except ImportError:
    from alphas import (
        MOMENTUM_WEIGHT,
        MOMENTUM_WINDOW,
        REVERSAL_WEIGHT,
        REVERSAL_WINDOW,
        compute_combined_alpha,
        compute_trailing_returns,
    )
    from loader import build_close_matrix

MAX_WEIGHT: float = 0.20
MAX_TOTAL_WEIGHT: float = 1.0
WEIGHT_SCALE: int = 10_000_000_000  # 1e10 exact decimal units (10 decimal places)
MAX_WEIGHT_UNITS: int = 2_000_000_000  # exactly 0.20
MAX_TOTAL_UNITS: int = 10_000_000_000  # exactly 1.00

REBALANCE_EVERY: int = 5
VOL_WINDOW: int = 20
VOL_MIN_OBS: int = 10
TARGET_ANNUAL_VOL: float = 0.15
TRADING_DAYS_PER_YEAR: int = 252

WEIGHT_COLUMNS = ("date", "ticker", "weight")


def format_weight_units(units: int) -> str:
    """Format non-negative integer units of 1e-10 as a clean fixed-decimal string."""
    if units < 0:
        raise ValueError(f"Negative weight units: {units}")
    if units == 0:
        return "0.0"
    whole, frac = divmod(units, WEIGHT_SCALE)
    if frac == 0:
        return f"{whole}.0"
    return f"{whole}.{frac:010d}".rstrip("0")


def quantize_weights_floor(
    weights: pd.Series,
    max_weight_units: int = MAX_WEIGHT_UNITS,
    max_total_units: int = MAX_TOTAL_UNITS,
) -> pd.Series:
    """Floor weights to exact 1e-10 decimal units so caps never round upward."""
    units = pd.Series(0, index=weights.index, dtype="int64")
    for ticker, raw_val in weights.items():
        val = float(raw_val)
        if not math.isfinite(val) or val <= 0.0:
            units.loc[ticker] = 0
            continue
        floored = int(math.floor(val * WEIGHT_SCALE))
        if floored < 0:
            floored = 0
        if floored > max_weight_units:
            floored = max_weight_units
        units.loc[ticker] = floored

    # Final defensive check against any hypothetical floating-point overshoot.
    total_units = int(units.sum())
    if total_units > max_total_units:
        excess = total_units - max_total_units
        # Remove 1 unit at a time deterministically from largest weight, then ticker name.
        ordered = sorted(
            units.index,
            key=lambda t: (-int(units.loc[t]), str(t)),
        )
        idx = 0
        while excess > 0 and ordered:
            t = ordered[idx % len(ordered)]
            if int(units.loc[t]) > 0:
                units.loc[t] = int(units.loc[t]) - 1
                excess -= 1
            idx += 1

    return units


def apply_long_only_and_cap(
    raw_scores: pd.Series,
    max_weight: float = MAX_WEIGHT,
    total_budget: float = MAX_TOTAL_WEIGHT,
) -> pd.Series:
    """Map raw scores to long-only weights with iterative max-weight capping.

    - Non-positive and non-finite scores receive 0.0.
    - When fewer than ceil(total_budget / max_weight) stocks have positive score,
      excess weight stays in cash (sum(w) <= n * max_weight <= total_budget).
    """
    if max_weight <= 0.0:
        raise ValueError(f"max_weight must be > 0, got {max_weight}")
    if total_budget < 0.0:
        raise ValueError(f"total_budget must be >= 0, got {total_budget}")

    weights = pd.Series(0.0, index=raw_scores.index, dtype="float64")
    if raw_scores.empty or total_budget == 0.0:
        return weights

    score_vals = raw_scores.astype("float64")
    positive = score_vals.where(np.isfinite(score_vals) & (score_vals > 0.0), 0.0)
    remaining = [t for t in positive.index if float(positive.loc[t]) > 0.0]
    remaining_budget = float(total_budget)

    while remaining and remaining_budget > 0.0:
        score_sum = float(positive.loc[remaining].sum())
        if not math.isfinite(score_sum) or score_sum <= 0.0:
            break
        alloc = positive.loc[remaining] * (remaining_budget / score_sum)
        capped = [t for t in remaining if float(alloc.loc[t]) >= max_weight]
        if not capped:
            for t in remaining:
                weights.loc[t] = float(alloc.loc[t])
            remaining_budget = 0.0
            break
        for t in capped:
            weights.loc[t] = max_weight
            remaining_budget -= max_weight
        capped_set = set(capped)
        remaining = [t for t in remaining if t not in capped_set]

    weights = weights.clip(lower=0.0, upper=max_weight)
    total = float(weights.sum())
    if total > total_budget:
        weights = weights * (total_budget / total)
    return weights


def compute_vol_target_scale(
    candidate_weights: pd.Series,
    trailing_returns: pd.DataFrame,
    target_annual_vol: float = TARGET_ANNUAL_VOL,
    min_obs: int = VOL_MIN_OBS,
    trading_days_per_year: int = TRADING_DAYS_PER_YEAR,
) -> float:
    """Compute a strictly causal leverage-free volatility-target scale in [0, 1].

    Uses only trailing_returns ending at decision date t. Never scales above 1.0.
    """
    active = candidate_weights[candidate_weights > 0.0]
    if active.empty or trailing_returns.empty:
        return 1.0
    if target_annual_vol <= 0.0:
        return 0.0

    # Align on active tickers only; rows with any missing active return are skipped
    # so we do not invent zero-return observations for missing data.
    sub = trailing_returns.reindex(columns=active.index)
    valid_rows = sub.dropna(how="any")
    if len(valid_rows) < min_obs:
        return 1.0

    w_vec = active.to_numpy(dtype="float64")
    port_rets = valid_rows.to_numpy(dtype="float64") @ w_vec
    daily_vol = float(np.std(port_rets, ddof=0))
    if not math.isfinite(daily_vol) or daily_vol <= 0.0:
        return 1.0

    annual_vol = daily_vol * math.sqrt(float(trading_days_per_year))
    if not math.isfinite(annual_vol) or annual_vol <= 0.0:
        return 1.0
    return min(1.0, target_annual_vol / annual_vol)


def build_target_weights(
    prices_df: pd.DataFrame,
    momentum_window: int = MOMENTUM_WINDOW,
    reversal_window: int = REVERSAL_WINDOW,
    momentum_weight: float = MOMENTUM_WEIGHT,
    reversal_weight: float = REVERSAL_WEIGHT,
    rebalance_every: int = REBALANCE_EVERY,
    max_weight: float = MAX_WEIGHT,
    vol_window: int = VOL_WINDOW,
    target_annual_vol: float = TARGET_ANNUAL_VOL,
) -> pd.DataFrame:
    """Build deterministic, causal decision-date target weights from validated prices.

    Returns a DataFrame with exact columns ('date', 'ticker', 'weight') sorted
    ascending by (date, ticker). The `date` column is the decision date t.
    """
    if rebalance_every < 1:
        raise ValueError(f"rebalance_every must be >= 1, got {rebalance_every}")
    if vol_window < 1:
        raise ValueError(f"vol_window must be >= 1, got {vol_window}")

    close_wide = build_close_matrix(prices_df)
    if close_wide.empty:
        return pd.DataFrame(columns=WEIGHT_COLUMNS)

    daily_returns = compute_trailing_returns(close_wide, window=1)
    combined_alpha = compute_combined_alpha(
        close_wide,
        momentum_window=momentum_window,
        reversal_window=reversal_window,
        momentum_weight=momentum_weight,
        reversal_weight=reversal_weight,
    )

    warmup = max(momentum_window, reversal_window)
    dates = list(close_wide.index)
    rows: list[dict[str, object]] = []

    for day_idx, dt in enumerate(dates):
        if day_idx < warmup:
            continue
        if (day_idx - warmup) % rebalance_every != 0:
            continue

        # Only tickers with an observed close on decision date t are eligible.
        close_row = close_wide.loc[dt]
        eligible_tickers = [
            t for t in close_wide.columns if pd.notna(close_row.loc[t]) and math.isfinite(float(close_row.loc[t]))
        ]
        if not eligible_tickers:
            continue

        score_row = combined_alpha.loc[dt, eligible_tickers]
        raw_weights = apply_long_only_and_cap(
            score_row,
            max_weight=max_weight,
            total_budget=MAX_TOTAL_WEIGHT,
        )

        # Strictly trailing return slice ending at day_idx (inclusive of date t).
        vol_start = max(0, day_idx - vol_window + 1)
        trailing_slice = daily_returns.iloc[vol_start : day_idx + 1]
        scale = compute_vol_target_scale(
            raw_weights,
            trailing_slice,
            target_annual_vol=target_annual_vol,
        )
        scaled_weights = raw_weights * scale

        max_w_units = int(math.floor(max_weight * WEIGHT_SCALE))
        units = quantize_weights_floor(
            scaled_weights,
            max_weight_units=max_w_units,
            max_total_units=MAX_TOTAL_UNITS,
        )

        positive_tickers = [t for t in eligible_tickers if int(units.loc[t]) > 0]
        if positive_tickers:
            for ticker in positive_tickers:
                u = int(units.loc[ticker])
                rows.append(
                    {
                        "date": str(dt),
                        "ticker": str(ticker),
                        "weight": u / WEIGHT_SCALE,
                        "weight_str": format_weight_units(u),
                    }
                )
        else:
            # All-cash target rebalance: emit explicit 0.0 rows so the backtester
            # recognizes the rebalance date and liquidates any prior holdings.
            for ticker in eligible_tickers:
                rows.append(
                    {
                        "date": str(dt),
                        "ticker": str(ticker),
                        "weight": 0.0,
                        "weight_str": "0.0",
                    }
                )

    if not rows:
        return pd.DataFrame(columns=WEIGHT_COLUMNS)

    out = pd.DataFrame.from_records(rows, columns=("date", "ticker", "weight", "weight_str"))
    out = out.sort_values(["date", "ticker"], kind="mergesort").reset_index(drop=True)
    return out
