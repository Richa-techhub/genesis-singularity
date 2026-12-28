"""Strictly causal baseline cross-sectional alpha signals.

Baseline assumptions (NOT specified by the Submission Guide):
- 20-trading-day trailing momentum: close[t] / close[t - 20] - 1
- 5-trading-day trailing short-term reversal: -(close[t] / close[t - 5] - 1)
- Every calculation uses only observations at index <= t with zero forward-fill
  or back-fill.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

MOMENTUM_WINDOW: int = 20
REVERSAL_WINDOW: int = 5
MOMENTUM_WEIGHT: float = 0.5
REVERSAL_WEIGHT: float = 0.5


def compute_trailing_returns(close_wide: pd.DataFrame, window: int = 1) -> pd.DataFrame:
    """Compute strictly trailing simple returns: close[t] / close[t - window] - 1.

    Requires valid positive finite prices at both t and t - window; missing bars
    produce NaN rather than carrying prices across gaps.
    """
    if window < 1:
        raise ValueError(f"window must be >= 1, got {window}")
    if close_wide.empty:
        return close_wide.copy()
    shifted = close_wide.shift(window)
    with np.errstate(divide="ignore", invalid="ignore"):
        ret = (close_wide / shifted) - 1.0
    return ret.where(np.isfinite(ret))


def compute_momentum_alpha(close_wide: pd.DataFrame, window: int = MOMENTUM_WINDOW) -> pd.DataFrame:
    """Trailing N-day simple return momentum signal (uses only data <= t)."""
    return compute_trailing_returns(close_wide, window=window)


def compute_reversal_alpha(close_wide: pd.DataFrame, window: int = REVERSAL_WINDOW) -> pd.DataFrame:
    """Trailing N-day short-term mean-reversion signal: -return (uses only data <= t)."""
    return -compute_trailing_returns(close_wide, window=window)


def cross_sectional_zscore(signal_wide: pd.DataFrame) -> pd.DataFrame:
    """Compute per-date cross-sectional z-score (population std, ddof=0).

    Strictly causal: row t depends only on finite values in row t.
    If fewer than 2 finite values exist on date t, returns NaN for that row.
    If std == 0 (all finite values equal), returns 0.0 for finite entries.
    """
    if signal_wide.empty:
        return signal_wide.copy()

    out = pd.DataFrame(np.nan, index=signal_wide.index, columns=signal_wide.columns, dtype="float64")
    for dt in signal_wide.index:
        row = signal_wide.loc[dt]
        finite_mask = np.isfinite(row.to_numpy(dtype="float64", na_value=np.nan))
        count = int(finite_mask.sum())
        if count < 2:
            continue
        vals = row.to_numpy(dtype="float64", na_value=np.nan)[finite_mask]
        mean = float(np.mean(vals))
        std = float(np.std(vals, ddof=0))
        if not math_isfinite_positive(std):
            out.loc[dt, row.index[finite_mask]] = 0.0
        else:
            out.loc[dt, row.index[finite_mask]] = (vals - mean) / std
    return out


def math_isfinite_positive(value: float) -> bool:
    """Return True iff value is finite and strictly greater than zero."""
    return bool(np.isfinite(value) and value > 0.0)


def compute_combined_alpha(
    close_wide: pd.DataFrame,
    momentum_window: int = MOMENTUM_WINDOW,
    reversal_window: int = REVERSAL_WINDOW,
    momentum_weight: float = MOMENTUM_WEIGHT,
    reversal_weight: float = REVERSAL_WEIGHT,
) -> pd.DataFrame:
    """Combine z-scored trailing momentum and short-term reversal signals.

    A ticker receives a combined score on date t only when BOTH component
    signals are finite on date t.
    """
    mom_z = cross_sectional_zscore(compute_momentum_alpha(close_wide, window=momentum_window))
    rev_z = cross_sectional_zscore(compute_reversal_alpha(close_wide, window=reversal_window))
    combined = (momentum_weight * mom_z) + (reversal_weight * rev_z)
    return combined.where(np.isfinite(mom_z) & np.isfinite(rev_z))
