"""Unit, causality, constraint, and CLI tests for `research/main.py`."""

from __future__ import annotations

import csv
from decimal import Decimal
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
RESEARCH_MAIN = REPO_ROOT / "research" / "main.py"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from research import alphas, loader, main as strategy_main, portfolio  # noqa: E402


def _make_synthetic_prices(
    n_days: int = 50,
    tickers: tuple[str, ...] = ("ALPHA", "BETA", "GAMMA", "DELTA", "EPSIL", "ZETA", "ETA", "THETA"),
    seed: int = 42,
    start_date: str = "2026-01-01",
    late_ticker: tuple[str, int] | None = None,
    missing_bars: list[tuple[int, str]] | None = None,
    zero_volume_bars: list[tuple[int, str]] | None = None,
) -> pd.DataFrame:
    """Build deterministic synthetic Contract 1 OHLCV prices (weekdays only)."""
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(start=start_date, periods=n_days).strftime("%Y-%m-%d").tolist()
    missing_set = set(missing_bars or [])
    zero_vol_set = set(zero_volume_bars or [])

    rows: list[dict[str, object]] = []
    for t_idx, ticker in enumerate(tickers):
        price = 100.0 + 25.0 * t_idx
        drift = 0.002 * (t_idx - (len(tickers) - 1) / 2.0)
        start_idx = late_ticker[1] if late_ticker and late_ticker[0] == ticker else 0
        for d_idx, dt in enumerate(dates):
            if d_idx < start_idx or (d_idx, ticker) in missing_set:
                continue
            ret = float(drift + rng.normal(0.0, 0.015))
            open_px = round(max(1.0, price * (1.0 + float(rng.normal(0.0, 0.003)))), 4)
            close_px = round(max(1.0, price * (1.0 + ret)), 4)
            high_px = round(max(open_px, close_px) * (1.0 + abs(float(rng.normal(0.0, 0.004)))), 4)
            low_px = round(max(0.5, min(open_px, close_px) * (1.0 - abs(float(rng.normal(0.0, 0.004))))), 4)
            vol = 0 if (d_idx, ticker) in zero_vol_set else int(rng.integers(10_000, 500_000))
            rows.append(
                {
                    "date": dt,
                    "ticker": ticker,
                    "open": open_px,
                    "high": high_px,
                    "low": low_px,
                    "close": close_px,
                    "volume": vol,
                }
            )
            price = close_px

    return pd.DataFrame(rows).sort_values(["date", "ticker"]).reset_index(drop=True)


def _read_weights_exact(csv_path: Path) -> tuple[list[str], list[tuple[str, str, Decimal]]]:
    """Read weights CSV preserving exact header and decimal strings."""
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader)
        rows = [(r[0], r[1], Decimal(r[2])) for r in reader]
    return header, rows


def _run_cli(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(RESEARCH_MAIN), *args],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )


class TestStrategyCLIAndContract(unittest.TestCase):
    """Verify exact Strategy CLI flags, schema, determinism, and error handling."""

    def test_cli_accepts_only_data_and_out_flags(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prices_csv = root / "prices.csv"
            out_csv = root / "weights.csv"
            _make_synthetic_prices(n_days=35).to_csv(prices_csv, index=False)

            proc_extra = _run_cli(["--data", str(prices_csv), "--out", str(out_csv), "--extra", "1"])
            self.assertNotEqual(proc_extra.returncode, 0)
            self.assertFalse(out_csv.exists())

            proc_missing_out = _run_cli(["--data", str(prices_csv)])
            self.assertNotEqual(proc_missing_out.returncode, 0)

            proc_missing_data = _run_cli(["--out", str(out_csv)])
            self.assertNotEqual(proc_missing_data.returncode, 0)

            proc_abbrev = _run_cli(["--da", str(prices_csv), "--ou", str(out_csv)])
            self.assertNotEqual(proc_abbrev.returncode, 0)

    def test_cli_produces_exact_header_sorted_rows_and_deterministic_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prices_csv = root / "prices.csv"
            out_1 = root / "nested" / "run1" / "weights.csv"
            out_2 = root / "nested" / "run2" / "weights.csv"
            prices_df = _make_synthetic_prices(n_days=45)
            # Scramble input order to ensure output sorting does not depend on file order.
            prices_df.sample(frac=1.0, random_state=7).to_csv(prices_csv, index=False)

            proc_1 = _run_cli(["--data", str(prices_csv), "--out", str(out_1)])
            proc_2 = _run_cli(["--data", str(prices_csv), "--out", str(out_2)])
            self.assertEqual(proc_1.returncode, 0, msg=proc_1.stderr)
            self.assertEqual(proc_2.returncode, 0, msg=proc_2.stderr)
            self.assertEqual(out_1.read_bytes(), out_2.read_bytes())

            raw_bytes = out_1.read_bytes()
            self.assertNotIn(b"\r\n", raw_bytes)
            header, rows = _read_weights_exact(out_1)
            self.assertEqual(header, ["date", "ticker", "weight"])
            self.assertGreater(len(rows), 0)
            keys = [(d, t) for d, t, _ in rows]
            self.assertEqual(keys, sorted(keys))
            self.assertEqual(len(keys), len(set(keys)))

    def test_cli_rejects_missing_empty_and_invalid_inputs_without_partial_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_csv = root / "weights.csv"

            # Missing input file
            proc_missing = _run_cli(["--data", str(root / "does_not_exist.csv"), "--out", str(out_csv)])
            self.assertEqual(proc_missing.returncode, 1)
            self.assertIn("ERROR:", proc_missing.stderr)
            self.assertFalse(out_csv.exists())

            # Empty file (no header)
            empty_csv = root / "empty.csv"
            empty_csv.write_text("", encoding="utf-8")
            proc_empty = _run_cli(["--data", str(empty_csv), "--out", str(out_csv)])
            self.assertEqual(proc_empty.returncode, 1)
            self.assertFalse(out_csv.exists())

            # Header-only CSV
            hdr_csv = root / "header_only.csv"
            hdr_csv.write_text("date,ticker,open,high,low,close,volume\n", encoding="utf-8")
            proc_hdr = _run_cli(["--data", str(hdr_csv), "--out", str(out_csv)])
            self.assertEqual(proc_hdr.returncode, 1)
            self.assertFalse(out_csv.exists())

            # Missing required column
            bad_col_csv = root / "bad_col.csv"
            bad_col_csv.write_text("date,symbol,price\n2026-01-02,ABC,100.0\n", encoding="utf-8")
            proc_col = _run_cli(["--data", str(bad_col_csv), "--out", str(out_csv)])
            self.assertEqual(proc_col.returncode, 1)
            self.assertFalse(out_csv.exists())

            # Invalid date, duplicate row, negative price, OHLC violation
            bad_cases = {
                "bad_date.csv": "date,ticker,close\n2026/01/02,ABC,100.0\n",
                "dup.csv": "date,ticker,close\n2026-01-02,ABC,100.0\n2026-01-02,ABC,101.0\n",
                "neg_px.csv": "date,ticker,close\n2026-01-02,ABC,-5.0\n",
                "bad_ohlc.csv": "date,ticker,open,high,low,close,volume\n2026-01-02,ABC,100,95,90,94,10\n",
                "neg_vol.csv": "date,ticker,open,high,low,close,volume\n2026-01-02,ABC,100,105,95,102,-1\n",
            }
            for fname, content in bad_cases.items():
                with self.subTest(case=fname):
                    bad_file = root / fname
                    bad_file.write_text(content, encoding="utf-8")
                    proc = _run_cli(["--data", str(bad_file), "--out", str(out_csv)])
                    self.assertEqual(proc.returncode, 1)
                    self.assertIn("ERROR:", proc.stderr)
                    self.assertFalse(out_csv.exists())

    def test_short_history_emits_valid_header_only_csv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prices_csv = root / "short.csv"
            out_csv = root / "weights.csv"
            _make_synthetic_prices(n_days=10).to_csv(prices_csv, index=False)

            proc = _run_cli(["--data", str(prices_csv), "--out", str(out_csv)])
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            header, rows = _read_weights_exact(out_csv)
            self.assertEqual(header, ["date", "ticker", "weight"])
            self.assertEqual(rows, [])

    def test_slim_date_ticker_close_csv_is_supported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prices_csv = root / "slim.csv"
            out_csv = root / "weights.csv"
            df = _make_synthetic_prices(n_days=35)[["date", "ticker", "close"]]
            df.to_csv(prices_csv, index=False)

            proc = _run_cli(["--data", str(prices_csv), "--out", str(out_csv)])
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            header, rows = _read_weights_exact(out_csv)
            self.assertEqual(header, ["date", "ticker", "weight"])
            self.assertGreater(len(rows), 0)

    def test_cli_is_offline_and_does_not_read_repo_data(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prices_csv = root / "prices.csv"
            out_csv = root / "weights.csv"
            _make_synthetic_prices(n_days=30, tickers=("SYN1", "SYN2", "SYN3", "SYN4", "SYN5", "SYN6")).to_csv(
                prices_csv, index=False
            )
            # Run from temp dir outside the repository to prove no hidden relative path reads.
            proc = subprocess.run(
                [sys.executable, str(RESEARCH_MAIN), "--data", str(prices_csv), "--out", str(out_csv)],
                cwd=str(root),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            _, rows = _read_weights_exact(out_csv)
            emitted_tickers = {t for _, t, _ in rows}
            self.assertTrue(emitted_tickers.issubset({"SYN1", "SYN2", "SYN3", "SYN4", "SYN5", "SYN6"}))


class TestCausalityAndLookAhead(unittest.TestCase):
    """Prove Evaluator causality checks: truncation and post-t perturbation invariance."""

    def test_truncating_after_date_t_preserves_weights_through_t(self) -> None:
        full_df = _make_synthetic_prices(
            n_days=65,
            late_ticker=("THETA", 35),
            missing_bars=[(22, "GAMMA"), (23, "GAMMA"), (30, "ALPHA")],
            zero_volume_bars=[(25, "BETA")],
        )
        all_dates = sorted(full_df["date"].unique())
        full_weights = portfolio.build_target_weights(full_df)
        self.assertFalse(full_weights.empty)

        for cut_idx in (20, 25, 30, 35, 45, 55):
            cutoff_date = all_dates[cut_idx]
            with self.subTest(cutoff_date=cutoff_date):
                trunc_df = full_df[full_df["date"] <= cutoff_date].copy()
                trunc_weights = portfolio.build_target_weights(trunc_df)

                full_prefix = full_weights[full_weights["date"] <= cutoff_date].reset_index(drop=True)
                self.assertEqual(
                    list(zip(trunc_weights["date"], trunc_weights["ticker"], trunc_weights["weight_str"])),
                    list(zip(full_prefix["date"], full_prefix["ticker"], full_prefix["weight_str"])),
                )

    def test_perturbing_prices_after_date_t_preserves_weights_through_t(self) -> None:
        base_df = _make_synthetic_prices(n_days=60)
        all_dates = sorted(base_df["date"].unique())
        base_weights = portfolio.build_target_weights(base_df)

        cutoff_date = all_dates[35]
        perturbed_df = base_df.copy()
        future_mask = perturbed_df["date"] > cutoff_date
        for col in ("open", "high", "low", "close"):
            perturbed_df.loc[future_mask, col] = perturbed_df.loc[future_mask, col] * 100.0
        # Also inject a brand-new ticker strictly after cutoff_date.
        future_dates = sorted(base_df.loc[future_mask, "date"].unique())
        extra_rows = pd.DataFrame(
            [
                {
                    "date": dt,
                    "ticker": "FUTURE_ONLY",
                    "open": 500.0,
                    "high": 510.0,
                    "low": 490.0,
                    "close": 505.0,
                    "volume": 100000,
                }
                for dt in future_dates
            ]
        )
        perturbed_df = pd.concat([perturbed_df, extra_rows], ignore_index=True)

        pert_weights = portfolio.build_target_weights(perturbed_df)
        base_prefix = base_weights[base_weights["date"] <= cutoff_date].reset_index(drop=True)
        pert_prefix = pert_weights[pert_weights["date"] <= cutoff_date].reset_index(drop=True)
        self.assertEqual(
            list(zip(pert_prefix["date"], pert_prefix["ticker"], pert_prefix["weight_str"])),
            list(zip(base_prefix["date"], base_prefix["ticker"], base_prefix["weight_str"])),
        )
        self.assertNotIn("FUTURE_ONLY", set(pert_prefix["ticker"]))

    def test_alpha_and_zscore_use_no_future_rows(self) -> None:
        prices = _make_synthetic_prices(n_days=40)
        wide = loader.build_close_matrix(prices)
        cutoff = wide.index[28]

        mom_full = alphas.compute_momentum_alpha(wide).loc[:cutoff]
        mom_trunc = alphas.compute_momentum_alpha(wide.loc[:cutoff])
        pd.testing.assert_frame_equal(mom_full, mom_trunc)

        rev_full = alphas.compute_reversal_alpha(wide).loc[:cutoff]
        rev_trunc = alphas.compute_reversal_alpha(wide.loc[:cutoff])
        pd.testing.assert_frame_equal(rev_full, rev_trunc)

        comb_full = alphas.compute_combined_alpha(wide).loc[:cutoff]
        comb_trunc = alphas.compute_combined_alpha(wide.loc[:cutoff])
        pd.testing.assert_frame_equal(comb_full, comb_trunc)

    def test_decision_date_not_shifted_to_execution_date(self) -> None:
        prices = _make_synthetic_prices(n_days=30)
        dates = sorted(prices["date"].unique())
        weights = portfolio.build_target_weights(prices)
        # First decision date is index 20 (the 21st trading day), strictly in dates.
        self.assertEqual(weights["date"].min(), dates[alphas.MOMENTUM_WINDOW])
        self.assertTrue(set(weights["date"]).issubset(set(dates)))

    def test_rebalance_schedule_uses_five_day_cadence_and_decision_dates(self) -> None:
        prices = _make_synthetic_prices(n_days=45)
        dates = sorted(prices["date"].unique())
        weights = portfolio.build_target_weights(prices)
        expected_dates = [dates[i] for i in range(20, len(dates), 5)]
        self.assertEqual(expected_dates, [dates[20], dates[25], dates[30], dates[35], dates[40]])
        actual_dates = sorted(weights["date"].unique())
        self.assertEqual(actual_dates, expected_dates)
        self.assertTrue(set(actual_dates).issubset(set(dates)))


class TestPortfolioConstraintsAndEdgeCases(unittest.TestCase):
    """Verify hand-checked math, cap redistribution, cash handling, and validator."""

    def test_iterative_water_filling_cap_never_exceeds_020(self) -> None:
        scores = pd.Series(
            {"A": 100.0, "B": 2.0, "C": 1.0, "D": 1.0, "E": 1.0, "F": 1.0}
        )
        w = portfolio.apply_long_only_and_cap(scores, max_weight=0.20, total_budget=1.0)
        self.assertAlmostEqual(float(w["A"]), 0.20, places=12)
        self.assertAlmostEqual(float(w["B"]), 0.20, places=12)
        for t in ("C", "D", "E", "F"):
            self.assertAlmostEqual(float(w[t]), 0.15, places=12)
        self.assertLessEqual(float(w.max()), 0.20)
        self.assertAlmostEqual(float(w.sum()), 1.0, places=12)

    def test_fewer_than_five_positive_stocks_keeps_residual_in_cash(self) -> None:
        scores = pd.Series({"A": 5.0, "B": 2.0, "C": 1.0, "D": -1.0, "E": -2.0})
        w = portfolio.apply_long_only_and_cap(scores, max_weight=0.20, total_budget=1.0)
        self.assertAlmostEqual(float(w["A"]), 0.20, places=12)
        self.assertAlmostEqual(float(w["B"]), 0.20, places=12)
        self.assertAlmostEqual(float(w["C"]), 0.20, places=12)
        self.assertEqual(float(w["D"]), 0.0)
        self.assertEqual(float(w["E"]), 0.0)
        self.assertAlmostEqual(float(w.sum()), 0.60, places=12)

    def test_flat_prices_emit_explicit_zero_weight_rebalance_rows(self) -> None:
        dates = pd.bdate_range("2026-01-01", periods=26).strftime("%Y-%m-%d").tolist()
        rows = [
            {"date": dt, "ticker": t, "open": 100.0, "high": 100.0, "low": 100.0, "close": 100.0, "volume": 1000}
            for dt in dates
            for t in ("A", "B", "C", "D", "E", "F")
        ]
        weights = portfolio.build_target_weights(pd.DataFrame(rows))
        self.assertFalse(weights.empty)
        self.assertTrue((weights["weight"] == 0.0).all())
        self.assertEqual(set(weights["ticker"]), {"A", "B", "C", "D", "E", "F"})

    def test_compute_vol_target_scale_cases(self) -> None:
        weights = pd.Series({"A": 0.5, "B": 0.5})
        dates_20 = pd.bdate_range("2026-01-01", periods=20).strftime("%Y-%m-%d").tolist()

        # Alternating +/-d gives mean = 0 and exact population daily std (ddof=0) = d.
        d_30 = 0.30 / math.sqrt(252.0)
        rets_30 = pd.DataFrame(
            {"A": [d_30 if i % 2 == 0 else -d_30 for i in range(20)],
             "B": [d_30 if i % 2 == 0 else -d_30 for i in range(20)]},
            index=dates_20,
        )
        self.assertAlmostEqual(
            portfolio.compute_vol_target_scale(weights, rets_30, target_annual_vol=0.15, min_obs=10),
            0.5,
            places=12,
        )

        d_10 = 0.10 / math.sqrt(252.0)
        rets_10 = pd.DataFrame(
            {"A": [d_10 if i % 2 == 0 else -d_10 for i in range(20)],
             "B": [d_10 if i % 2 == 0 else -d_10 for i in range(20)]},
            index=dates_20,
        )
        self.assertEqual(
            portfolio.compute_vol_target_scale(weights, rets_10, target_annual_vol=0.15, min_obs=10),
            1.0,
        )

        # Fewer than 10 complete-case rows -> scale 1.0 even when remaining rows are high-vol.
        rets_short = rets_30.iloc[:10].copy()
        rets_short.iloc[9, 1] = np.nan
        self.assertEqual(
            portfolio.compute_vol_target_scale(weights, rets_short, target_annual_vol=0.15, min_obs=10),
            1.0,
        )

        # Zero volatility (constant returns -> std == 0) -> scale 1.0.
        rets_zero_vol = pd.DataFrame({"A": [0.01] * 20, "B": [0.01] * 20}, index=dates_20)
        self.assertEqual(
            portfolio.compute_vol_target_scale(weights, rets_zero_vol, target_annual_vol=0.15, min_obs=10),
            1.0,
        )

    def test_hand_checked_zscore_and_momentum_values(self) -> None:
        wide = pd.DataFrame(
            {"A": [100.0, 110.0], "B": [100.0, 100.0], "C": [100.0, 90.0]},
            index=["2026-01-01", "2026-01-02"],
        )
        mom = alphas.compute_momentum_alpha(wide, window=1)
        self.assertTrue(mom.iloc[0].isna().all())
        self.assertAlmostEqual(float(mom.loc["2026-01-02", "A"]), 0.10, places=12)
        self.assertAlmostEqual(float(mom.loc["2026-01-02", "B"]), 0.00, places=12)
        self.assertAlmostEqual(float(mom.loc["2026-01-02", "C"]), -0.10, places=12)

        z = alphas.cross_sectional_zscore(mom)
        expected_std = float(np.std([0.10, 0.00, -0.10], ddof=0))
        self.assertAlmostEqual(float(z.loc["2026-01-02", "A"]), 0.10 / expected_std, places=12)
        self.assertAlmostEqual(float(z.loc["2026-01-02", "B"]), 0.0, places=12)
        self.assertAlmostEqual(float(z.loc["2026-01-02", "C"]), -0.10 / expected_std, places=12)

        # Equal cross-section -> 0.0 z-score; single finite entry -> NaN.
        equal_df = pd.DataFrame({"A": [1.0], "B": [1.0]}, index=["2026-01-01"])
        self.assertEqual(list(alphas.cross_sectional_zscore(equal_df).iloc[0]), [0.0, 0.0])
        single_df = pd.DataFrame({"A": [1.0], "B": [np.nan]}, index=["2026-01-01"])
        self.assertTrue(alphas.cross_sectional_zscore(single_df).iloc[0].isna().all())

    def test_exact_decimal_constraints_hold_on_every_rebalance_date(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prices_csv = root / "prices.csv"
            out_csv = root / "weights.csv"
            prices_df = _make_synthetic_prices(
                n_days=80,
                tickers=tuple(f"STK{i:02d}" for i in range(15)),
                seed=123,
            )
            prices_df.to_csv(prices_csv, index=False)
            known = set(prices_df["ticker"].unique())

            proc = _run_cli(["--data", str(prices_csv), "--out", str(out_csv)])
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            header, rows = _read_weights_exact(out_csv)
            self.assertEqual(header, ["date", "ticker", "weight"])
            self.assertGreater(len(rows), 0)

            daily_sum: dict[str, Decimal] = {}
            for dt, ticker, w in rows:
                loader.parse_iso_date(dt)
                self.assertIn(ticker, known)
                self.assertTrue(w.is_finite())
                self.assertGreaterEqual(w, Decimal("0"))
                self.assertLessEqual(w, Decimal("0.20"))
                daily_sum[dt] = daily_sum.get(dt, Decimal("0")) + w

            for dt, total in daily_sum.items():
                with self.subTest(date=dt):
                    self.assertLessEqual(total, Decimal("1.0"))

    def test_validate_weights_output_rejects_bad_weights(self) -> None:
        known = {"A", "B", "C", "D", "E", "F"}
        bad_cases = [
            pd.DataFrame([{"date": "2026-01-02", "ticker": "A", "weight": -0.01}]),
            pd.DataFrame([{"date": "2026-01-02", "ticker": "A", "weight": float("nan")}]),
            pd.DataFrame([{"date": "2026-01-02", "ticker": "A", "weight": float("inf")}]),
            pd.DataFrame([{"date": "2026-01-02", "ticker": "A", "weight": 0.21}]),
            pd.DataFrame([{"date": "2026-01-02", "ticker": "UNKNOWN", "weight": 0.10}]),
            pd.DataFrame(
                [
                    {"date": "2026-01-02", "ticker": t, "weight": 0.20}
                    for t in ("A", "B", "C", "D", "E", "F")
                ]
            ),
            pd.DataFrame(
                [
                    {"date": "2026-01-02", "ticker": "A", "weight": 0.10},
                    {"date": "2026-01-02", "ticker": "A", "weight": 0.10},
                ]
            ),
        ]
        for idx, df in enumerate(bad_cases):
            with self.subTest(case=idx):
                with self.assertRaises(ValueError):
                    strategy_main.validate_weights_output(df, known_tickers=known)

    def test_backtester_horizon_integration_when_present(self) -> None:
        backtester_main = REPO_ROOT / "backtester" / "main.py"
        if not backtester_main.is_file():
            self.skipTest("backtester/main.py not present on this branch yet (PR #13)")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prices_csv = root / "prices.csv"
            weights_csv = root / "weights.csv"
            equity_csv = root / "equity.csv"
            _make_synthetic_prices(n_days=45).to_csv(prices_csv, index=False)

            strat = _run_cli(["--data", str(prices_csv), "--out", str(weights_csv)])
            self.assertEqual(strat.returncode, 0, msg=strat.stderr)

            bt = subprocess.run(
                [
                    sys.executable,
                    str(backtester_main),
                    "--prices", str(prices_csv),
                    "--weights", str(weights_csv),
                    "--cash", "100000",
                    "--cost", "0.001",
                    "--out", str(equity_csv),
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(bt.returncode, 0, msg=bt.stderr)
            eq_df = pd.read_csv(equity_csv)
            self.assertEqual(list(eq_df.columns), ["date", "equity"])
            self.assertEqual(len(eq_df), 45)
            self.assertTrue(np.isfinite(eq_df["equity"]).all())


if __name__ == "__main__":
    unittest.main()
