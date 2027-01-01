"""Week 2 Guide 01 backtester integration and validation tests.

Covers:
- Category A1: Horizon coexistence, Week 1 deliverable preservation, doc links,
  and Docker packaging checks.
- Category A2: Schema-neutral (accepting ``weight`` or ``target_weight``) input
  panel validation, canonical fixture invariance, and closed-form reference math
  checks derived from ``W2Guide01``.
- Category B: Persistent subprocess integration tests for
  ``backtester/guide02_portfolio/replay.py`` and
  ``backtester/guide02_portfolio/strategy.py`` covering all 11 starter cases,
  Buy-and-Hold and Crossover end-to-end strategies, look-ahead invariance,
  determinism, and 3-close warm-up handling (CI-safe using temporary fixtures).
"""

from __future__ import annotations

import csv
import fnmatch
import hashlib
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
CONTRACT1_PRICES = REPO_ROOT / "data" / "processed" / "prices.csv"
TESTS_DIR = Path(__file__).resolve().parent
GUIDE02_PORTFOLIO_DIR = REPO_ROOT / "backtester" / "guide02_portfolio"
REPLAY_SCRIPT = GUIDE02_PORTFOLIO_DIR / "replay.py"
STRATEGY_SCRIPT = GUIDE02_PORTFOLIO_DIR / "strategy.py"

if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

from test_horizon_config import parse_horizon_yaml  # noqa: E402
from test_week0_governance import MD_LINK_RE  # noqa: E402


def inspect_price_panel(path: Path) -> dict[str, object]:
    """Inspect an OHLCV CSV panel for rectangular coverage and positive OHLC values."""
    days: dict[str, set[str]] = {}
    duplicates: list[tuple[str, str]] = []
    bad_ohlc: list[tuple[str, str]] = []
    all_tickers: set[str] = set()
    max_open = 0.0
    row_count = 0

    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        fieldnames = tuple(reader.fieldnames or ())
        for row in reader:
            row_count += 1
            trade_date = row["date"]
            ticker = row["ticker"]
            all_tickers.add(ticker)
            seen = days.setdefault(trade_date, set())
            if ticker in seen:
                duplicates.append((trade_date, ticker))
            seen.add(ticker)

            open_px = float(row["open"])
            high_px = float(row["high"])
            low_px = float(row["low"])
            close_px = float(row["close"])
            vals = (open_px, high_px, low_px, close_px)
            if not all(math.isfinite(v) and 0.0 < v for v in vals) or not (
                low_px <= open_px <= high_px and low_px <= close_px <= high_px
            ):
                bad_ohlc.append((trade_date, ticker))
            if open_px > max_open:
                max_open = open_px

    date_count = len(days)
    ticker_count = len(all_tickers)
    expected_rectangular = date_count * ticker_count
    missing_slots = expected_rectangular - row_count
    complete_tickers = sorted(
        t for t in all_tickers if all(t in tickers_on_day for tickers_on_day in days.values())
    )
    return {
        "fieldnames": fieldnames,
        "row_count": row_count,
        "date_count": date_count,
        "ticker_count": ticker_count,
        "missing_slots": missing_slots,
        "duplicates": duplicates,
        "bad_ohlc": bad_ohlc,
        "max_open": max_open,
        "complete_tickers": complete_tickers,
    }


def inspect_weight_panel(
    path: Path,
    price_dates: set[str] | None = None,
    price_tickers: set[str] | None = None,
    sum_tol: float = 1e-10,
) -> dict[str, object]:
    """Inspect a weights CSV in a schema-neutral way (weight or target_weight)."""
    by_date: dict[str, dict[str, float]] = {}
    duplicates: list[tuple[str, str]] = []
    negative_weights: list[tuple[str, str, float]] = []
    invalid_values: list[tuple[str, str, str]] = []

    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        fieldnames = tuple(reader.fieldnames or ())
        if "date" not in fieldnames or "ticker" not in fieldnames:
            raise ValueError(f"Missing required date/ticker headers in {path}: {fieldnames}")
        if "weight" in fieldnames and "target_weight" in fieldnames:
            raise ValueError(f"Ambiguous weight headers in {path}: {fieldnames}")
        if "target_weight" in fieldnames:
            weight_col = "target_weight"
        elif "weight" in fieldnames:
            weight_col = "weight"
        else:
            raise ValueError(f"Weights file must include 'weight' or 'target_weight': {fieldnames}")

        for row in reader:
            trade_date = row["date"].strip()
            ticker = row["ticker"].strip()
            day_map = by_date.setdefault(trade_date, {})
            if ticker in day_map:
                duplicates.append((trade_date, ticker))

            raw_val = (row.get(weight_col) or "").strip()
            try:
                val = float(raw_val)
            except ValueError:
                invalid_values.append((trade_date, ticker, raw_val))
                continue
            if not math.isfinite(val):
                invalid_values.append((trade_date, ticker, raw_val))
                continue
            if val < 0.0:
                negative_weights.append((trade_date, ticker, val))
            day_map[ticker] = val

    overweight_dates = {
        d: sum(tickers.values())
        for d, tickers in sorted(by_date.items())
        if sum(tickers.values()) > 1.0 + sum_tol
    }
    unknown_price_dates = (
        sorted(d for d in by_date if d not in price_dates)
        if price_dates is not None
        else []
    )
    expected_tickers = sorted(price_tickers) if price_tickers is not None else None
    incomplete_ticker_dates = (
        sorted(d for d, tickers in by_date.items() if sorted(tickers) != expected_tickers)
        if expected_tickers is not None
        else []
    )
    canonical = {
        d: {t: by_date[d][t] for t in sorted(by_date[d])}
        for d in sorted(by_date)
    }
    return {
        "weight_column": weight_col,
        "duplicates": duplicates,
        "negative_weights": negative_weights,
        "invalid_values": invalid_values,
        "overweight_dates": overweight_dates,
        "unknown_price_dates": unknown_price_dates,
        "incomplete_ticker_dates": incomplete_ticker_dates,
        "canonical": canonical,
    }


def canonicalize_price_panel(path: Path) -> dict[str, dict[str, tuple[float, float, float, float, float]]]:
    """Read prices CSV into sorted {date: {ticker: OHLCV tuple}} for row-order invariance tests."""
    by_date: dict[str, dict[str, tuple[float, float, float, float, float]]] = {}
    with path.open(newline="", encoding="utf-8-sig") as handle:
        for row in csv.DictReader(handle):
            day = by_date.setdefault(row["date"].strip(), {})
            day[row["ticker"].strip()] = (
                float(row["open"]),
                float(row["high"]),
                float(row["low"]),
                float(row["close"]),
                float(row["volume"]),
            )
    return {
        d: {t: by_date[d][t] for t in sorted(by_date[d])}
        for d in sorted(by_date)
    }


class TestWeek2HorizonCoexistence(unittest.TestCase):
    """Verify Week 2 preparation preserves Horizon CLI contracts and Week 1 files."""

    def test_horizon_yaml_preserves_production_backtest_and_strategy_commands(self) -> None:
        top_level, reported = parse_horizon_yaml(REPO_ROOT / "horizon.yaml")
        self.assertEqual(top_level["team"], "tectonic")
        self.assertEqual(
            top_level["backtest"],
            "python backtester/main.py --prices {prices} --weights {weights} --cash {cash} --cost {cost} --out {out}",
        )
        self.assertEqual(
            top_level["strategy"],
            "python research/main.py --data {prices} --out {weights}",
        )
        self.assertEqual(
            reported,
            {
                "bot_summary": "results/bot_summary.csv",
                "scenario_claims": "results/backtest_summary.csv",
            },
        )

    def test_week1_backtester_deliverables_remain_intact(self) -> None:
        expected_files = (
            REPO_ROOT / "backtester" / "README.md",
            REPO_ROOT / "backtester" / "guide01_practice" / "replay.py",
            REPO_ROOT / "backtester" / "guide01_practice" / "expected.txt",
            REPO_ROOT / "backtester" / "guide01_own_stock" / "replay.py",
            REPO_ROOT / "backtester" / "guide01_own_stock" / "actual.txt",
            REPO_ROOT / "backtester" / "guide01_own_stock" / "VALIDATION.md",
        )
        for path in expected_files:
            self.assertTrue(path.is_file(), f"Missing Week 1 backtester file: {path}")

    def test_guide02_portfolio_submission_docs_and_artifacts_present(self) -> None:
        required_docs_and_artifacts = (
            GUIDE02_PORTFOLIO_DIR / "README.md",
            GUIDE02_PORTFOLIO_DIR / "DESIGN.md",
            GUIDE02_PORTFOLIO_DIR / "VALIDATION.md",
            GUIDE02_PORTFOLIO_DIR / "worksheet.csv",
            GUIDE02_PORTFOLIO_DIR / "outputs" / "manual_base_fee0.001_slip0.txt",
            GUIDE02_PORTFOLIO_DIR / "outputs" / "hold_fee0.001_slip0.txt",
            GUIDE02_PORTFOLIO_DIR / "outputs" / "cross_fee0.001_slip0.txt",
            GUIDE02_PORTFOLIO_DIR / "outputs" / "stress_fee0.001_slip0.002.txt",
        )
        for path in required_docs_and_artifacts:
            self.assertTrue(path.is_file(), f"Missing Guide 01 deliverable file: {path}")

    def test_week2_markdown_relative_links_resolve(self) -> None:
        doc_names = ("README.md", "DESIGN.md", "VALIDATION.md")
        for doc_name in doc_names:
            md_file = GUIDE02_PORTFOLIO_DIR / doc_name
            text = md_file.read_text(encoding="utf-8")
            for match in MD_LINK_RE.finditer(text):
                raw_target = match.group(1).strip()
                if raw_target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                target_path = raw_target.split("#", 1)[0]
                if not target_path:
                    continue
                resolved = (md_file.parent / target_path).resolve()
                self.assertTrue(
                    resolved.exists(),
                    f"Broken link in {md_file.relative_to(REPO_ROOT)}: {raw_target}",
                )

    def test_dockerignore_does_not_exclude_backtester_paths(self) -> None:
        dockerignore_path = REPO_ROOT / ".dockerignore"
        patterns = [
            line.strip().lstrip("/")
            for line in dockerignore_path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#") and not line.strip().startswith("!")
        ]
        protected_paths = (
            "backtester",
            "backtester/main.py",
            "backtester/guide02_portfolio",
            "backtester/guide02_portfolio/replay.py",
        )
        for candidate in protected_paths:
            parts = candidate.split("/")
            prefixes = ["/".join(parts[:idx]) for idx in range(1, len(parts) + 1)]
            for pattern in patterns:
                matched = any(fnmatch.fnmatch(prefix, pattern) for prefix in prefixes)
                self.assertFalse(
                    matched,
                    f".dockerignore pattern {pattern!r} excludes protected path {candidate!r}",
                )


class TestWeek2PanelCompatibilityPreflight(unittest.TestCase):
    """Verify synthetic panel compatibility rules and CI-guarded Contract 1 NSE checks."""

    def test_synthetic_rectangular_vs_sparse_and_duplicate_panel_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)

            rect_csv = tdir / "rectangular.csv"
            rect_csv.write_text(
                "\n".join(
                    [
                        "date,ticker,open,high,low,close,volume",
                        "2026-01-05,A,98,101,97,100,1200",
                        "2026-01-05,B,51,52,49,50,900",
                        "2026-01-06,A,102,111,101,110,1100",
                        "2026-01-06,B,49,50,47,48,800",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            rect_info = inspect_price_panel(rect_csv)
            self.assertEqual(rect_info["fieldnames"], ("date", "ticker", "open", "high", "low", "close", "volume"))
            self.assertEqual(rect_info["missing_slots"], 0)
            self.assertEqual(rect_info["duplicates"], [])
            self.assertEqual(rect_info["bad_ohlc"], [])
            self.assertEqual(rect_info["complete_tickers"], ["A", "B"])

            sparse_csv = tdir / "sparse.csv"
            sparse_csv.write_text(
                "\n".join(
                    [
                        "date,ticker,open,high,low,close,volume",
                        "2026-01-05,A,98,101,97,100,1200",
                        "2026-01-05,B,51,52,49,50,900",
                        "2026-01-06,A,102,111,101,110,1100",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            sparse_info = inspect_price_panel(sparse_csv)
            self.assertEqual(sparse_info["missing_slots"], 1)
            self.assertEqual(sparse_info["complete_tickers"], ["A"])

            dup_csv = tdir / "duplicate.csv"
            dup_csv.write_text(
                "\n".join(
                    [
                        "date,ticker,open,high,low,close,volume",
                        "2026-01-05,A,98,101,97,100,1200",
                        "2026-01-05,A,98,101,97,100,1200",
                        "2026-01-05,B,51,52,49,50,900",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            dup_info = inspect_price_panel(dup_csv)
            self.assertEqual(dup_info["duplicates"], [("2026-01-05", "A")])

    def test_synthetic_bad_ohlc_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_csv = Path(tmp) / "bad_ohlc.csv"
            bad_csv.write_text(
                "\n".join(
                    [
                        "date,ticker,open,high,low,close,volume",
                        "2026-01-05,GOOD,98,101,97,100,1200",
                        "2026-01-05,ZERO_OPEN,0,101,0,100,1200",
                        "2026-01-05,NEG_CLOSE,98,101,97,-10,1200",
                        "2026-01-05,OPEN_GT_HIGH,105,101,97,100,1200",
                        "2026-01-05,CLOSE_LT_LOW,98,101,97,95,1200",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            bad_info = inspect_price_panel(bad_csv)
            self.assertEqual(
                bad_info["bad_ohlc"],
                [
                    ("2026-01-05", "ZERO_OPEN"),
                    ("2026-01-05", "NEG_CLOSE"),
                    ("2026-01-05", "OPEN_GT_HIGH"),
                    ("2026-01-05", "CLOSE_LT_LOW"),
                ],
            )
            self.assertEqual(bad_info["duplicates"], [])

    def test_price_panel_nonfinite_strings_caught_in_bad_ohlc(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            nonfinite_csv = Path(tmp) / "nonfinite_ohlc.csv"
            nonfinite_csv.write_text(
                "\n".join(
                    [
                        "date,ticker,open,high,low,close,volume",
                        "2026-01-05,NAN_PX,nan,101,97,100,1200",
                        "2026-01-05,INF_PX,98,101,97,inf,1200",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            info = inspect_price_panel(nonfinite_csv)
            self.assertEqual(
                info["bad_ohlc"],
                [("2026-01-05", "NAN_PX"), ("2026-01-05", "INF_PX")],
            )

    @unittest.skipUnless(
        CONTRACT1_PRICES.is_file(),
        "Optional Contract 1 data/processed/prices.csv is absent (gitignored in clean CI clones).",
    )
    def test_contract1_nse_panel_compatibility_preflight(self) -> None:
        info = inspect_price_panel(CONTRACT1_PRICES)
        self.assertEqual(info["fieldnames"], ("date", "ticker", "open", "high", "low", "close", "volume"))
        self.assertEqual(info["ticker_count"], 50)
        self.assertGreaterEqual(int(info["date_count"]), 1241)
        self.assertGreaterEqual(int(info["row_count"]), 61334)
        expected_slots = int(info["date_count"]) * int(info["ticker_count"])
        self.assertEqual(info["missing_slots"], expected_slots - int(info["row_count"]))
        self.assertGreater(int(info["missing_slots"]), 0)
        self.assertEqual(info["duplicates"], [])
        self.assertEqual(info["bad_ohlc"], [])
        self.assertGreater(float(info["max_open"]), 1000.0)
        self.assertGreater(len(info["complete_tickers"]), 0)
        self.assertLess(len(info["complete_tickers"]), int(info["ticker_count"]))


class TestWeek2SchemaNeutralValidationFixtures(unittest.TestCase):
    """Schema-neutral fixture validation and independent Week 2 starter math checks.

    Note: These tests validate input-panel helpers, fixture invariants, and
    closed-form starter arithmetic without invoking Vanshika's unfinished engine.
    Live subprocess replay checks remain pending until Q1-Q5 are resolved.
    """

    BASE_PRICE_ROWS = (
        "2026-01-05,A,98,101,97,100,1200",
        "2026-01-05,B,51,52,49,50,900",
        "2026-01-06,A,102,111,101,110,1100",
        "2026-01-06,B,49,50,47,48,800",
        "2026-01-07,A,108,109,99,100,1300",
        "2026-01-07,B,50,53,49,52,1000",
        "2026-01-08,A,99,100,94,95,1300",
        "2026-01-08,B,54,56,53,55,1100",
        "2026-01-09,A,96,106,95,105,1050",
        "2026-01-09,B,53,54,49,50,1150",
        "2026-01-12,A,104,114,103,112,1800",
        "2026-01-12,B,51,52,44,45,850",
    )

    BASE_WEIGHT_ROWS = (
        "2026-01-05,A,0.4",
        "2026-01-05,B,0.3",
        "2026-01-06,A,0",
        "2026-01-06,B,0.6",
        "2026-01-08,A,0",
        "2026-01-08,B,0",
        "2026-01-12,A,0.5",
        "2026-01-12,B,0",
    )

    def test_weight_duplicate_date_ticker_detected_across_schemas(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for col in ("weight", "target_weight"):
                w_csv = Path(tmp) / f"dup_{col}.csv"
                w_csv.write_text(
                    "\n".join(
                        [
                            f"date,ticker,{col}",
                            "2026-01-05,A,0.4",
                            "2026-01-05,B,0.3",
                            "2026-01-05,A,0.2",
                        ]
                    )
                    + "\n",
                    encoding="utf-8",
                )
                info = inspect_weight_panel(w_csv)
                self.assertEqual(info["weight_column"], col)
                self.assertEqual(info["duplicates"], [("2026-01-05", "A")])

    def test_negative_weights_and_daily_sum_gt_one_detected_across_schemas(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for col in ("weight", "target_weight"):
                bad_csv = Path(tmp) / f"bad_{col}.csv"
                bad_csv.write_text(
                    "\n".join(
                        [
                            f"date,ticker,{col}",
                            "2026-01-05,A,0.9",
                            "2026-01-05,B,0.3",
                            "2026-01-06,A,-0.1",
                            "2026-01-06,B,0.5",
                            "2026-01-08,A,0.4",
                            "2026-01-08,B,0.6",
                        ]
                    )
                    + "\n",
                    encoding="utf-8",
                )
                info = inspect_weight_panel(bad_csv)
                self.assertEqual(info["weight_column"], col)
                self.assertEqual(info["negative_weights"], [("2026-01-06", "A", -0.1)])
                self.assertIn("2026-01-05", info["overweight_dates"])
                self.assertAlmostEqual(info["overweight_dates"]["2026-01-05"], 1.2)
                self.assertNotIn("2026-01-08", info["overweight_dates"])

    def test_missing_price_panel_and_weight_cross_panel_combinations(self) -> None:
        price_dates = {"2026-01-05", "2026-01-06", "2026-01-07", "2026-01-08", "2026-01-09", "2026-01-12"}
        price_tickers = {"A", "B"}
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)

            # 1) Starter tests/missing fixture: omit 2026-01-06,B mid-series
            missing_p = tdir / "missing_prices.csv"
            missing_rows = [r for r in self.BASE_PRICE_ROWS if not r.startswith("2026-01-06,B,")]
            missing_p.write_text(
                "\n".join(["date,ticker,open,high,low,close,volume", *missing_rows]) + "\n",
                encoding="utf-8",
            )
            p_info = inspect_price_panel(missing_p)
            self.assertEqual(p_info["row_count"], 11)
            self.assertEqual(p_info["missing_slots"], 1)
            self.assertEqual(p_info["complete_tickers"], ["A"])

            # 2) Multi-day staggered listing + single-day halt gaps (3-ticker panel)
            staggered_p = tdir / "staggered_prices.csv"
            staggered_p.write_text(
                "\n".join(
                    [
                        "date,ticker,open,high,low,close,volume",
                        "2026-01-05,A,100,101,99,100,100",
                        "2026-01-05,B,50,51,49,50,100",
                        "2026-01-06,A,100,101,99,100,100",
                        "2026-01-07,A,100,101,99,100,100",
                        "2026-01-07,B,51,52,50,51,100",
                        "2026-01-07,NEW,20,21,19,20,100",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            stag_info = inspect_price_panel(staggered_p)
            self.assertEqual(stag_info["date_count"], 3)
            self.assertEqual(stag_info["ticker_count"], 3)
            self.assertEqual(stag_info["missing_slots"], 3)
            self.assertEqual(stag_info["complete_tickers"], ["A"])

            # 3) Weight panel referencing non-existent price date & partial ticker set
            w_cross = tdir / "cross_check_weights.csv"
            w_cross.write_text(
                "\n".join(
                    [
                        "date,ticker,weight",
                        "2026-01-05,A,0.4",
                        "2026-01-13,A,0.5",
                        "2026-01-13,B,0.0",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            w_info = inspect_weight_panel(w_cross, price_dates=price_dates, price_tickers=price_tickers)
            self.assertEqual(w_info["unknown_price_dates"], ["2026-01-13"])
            self.assertEqual(w_info["incomplete_ticker_dates"], ["2026-01-05"])

    def test_whole_share_allocation_reference_math_fixture(self) -> None:
        # Independent W2Guide01 base case close-valued whole-share sizing:
        # 2026-01-05 close: A=100, B=50, equity=1000.0, targets=(0.4, 0.3)
        eq_day1 = 1000.0
        target_a_day1 = math.floor(eq_day1 * 0.4 / 100.0 + 1e-10)
        target_b_day1 = math.floor(eq_day1 * 0.3 / 50.0 + 1e-10)
        self.assertEqual((target_a_day1, target_b_day1), (4, 6))

        # Fill at 2026-01-06 open: A=102, B=49, fee=0.001, slip=0 -> close equity 1025.2980
        fee_rate = 0.001
        cost_a1 = target_a_day1 * 102.0 * fee_rate
        cost_b1 = target_b_day1 * 49.0 * fee_rate
        cash_day2 = eq_day1 - (target_a_day1 * 102.0 + cost_a1) - (target_b_day1 * 49.0 + cost_b1)
        eq_day2 = cash_day2 + target_a_day1 * 110.0 + target_b_day1 * 48.0
        self.assertAlmostEqual(cash_day2, 297.2980, places=4)
        self.assertAlmostEqual(eq_day2, 1025.2980, places=4)

        # 2026-01-06 close rebalance: targets=(0.0, 0.6), B close=48 -> floor(1025.2980*0.6/48)=12 (+6 shares)
        target_b_day2 = math.floor(eq_day2 * 0.6 / 48.0 + 1e-10)
        self.assertEqual(target_b_day2, 12)

    def test_non_negative_cash_cap_after_fees_reference_fixture(self) -> None:
        # Independent W2Guide01 cap case: weight(A)=1.0 on 2026-01-05 (close=100) -> 10 shares requested,
        # but at next-day open=102 with fee=0.001, 10 shares need 1021.02 > 1000.0 cash.
        cash0 = 1000.0
        fill_open = 102.0
        fee_rate = 0.001
        uncapped_q = math.floor(cash0 * 1.0 / 100.0 + 1e-10)
        self.assertEqual(uncapped_q, 10)
        uncapped_cash_after = cash0 - (uncapped_q * fill_open * (1.0 + fee_rate))
        self.assertLess(uncapped_cash_after, 0.0)

        capped_q = min(uncapped_q, math.floor(cash0 / (fill_open * (1.0 + fee_rate)) + 1e-10))
        self.assertEqual(capped_q, 9)
        fee_cap = capped_q * fill_open * fee_rate
        cash_after = cash0 - (capped_q * fill_open + fee_cap)
        equity_end = cash_after + capped_q * 112.0  # 2026-01-12 close=112
        self.assertGreaterEqual(cash_after, 0.0)
        self.assertAlmostEqual(fee_cap, 0.9180, places=4)
        self.assertAlmostEqual(cash_after, 81.0820, places=4)
        self.assertAlmostEqual(equity_end, 1089.0820, places=4)

        # Confirm sells-first ordering frees proceeds for buys on 2026-01-07 (base: sell A(-4)@108, buy B(+6)@50)
        cash_before_d3 = 297.2980
        buy_needed_first = 6 * 50.0 * (1.0 + fee_rate)
        self.assertGreater(buy_needed_first, cash_before_d3)
        cash_after_sell_a = cash_before_d3 + 4 * 108.0 - 4 * 108.0 * fee_rate
        cash_after_buy_b = cash_after_sell_a - buy_needed_first
        self.assertAlmostEqual(cash_after_buy_b, 428.5660, places=4)
        self.assertGreaterEqual(cash_after_buy_b, 0.0)

    def test_adverse_slippage_and_fee_reference_math_fixture(self) -> None:
        # Independent W2Guide01 stress case (fee=0.001, slip=0.002) vs free case (fee=0, slip=0)
        fee_rate = 0.001
        slip = 0.002

        fill_a_buy = 102.0 * (1.0 + slip)
        cost_a_buy = 4 * fill_a_buy * fee_rate
        fill_b_buy = 49.0 * (1.0 + slip)
        cost_b_buy = 6 * fill_b_buy * fee_rate
        cash_d2 = 1000.0 - (4 * fill_a_buy + cost_a_buy) - (6 * fill_b_buy + cost_b_buy)
        eq_d2 = cash_d2 + 4 * 110.0 + 6 * 48.0
        self.assertAlmostEqual(fill_a_buy, 102.2040, places=4)
        self.assertAlmostEqual(cost_a_buy, 0.4088, places=4)
        self.assertAlmostEqual(fill_b_buy, 49.0980, places=4)
        self.assertAlmostEqual(cost_b_buy, 0.2946, places=4)
        self.assertAlmostEqual(cash_d2, 295.8926, places=4)
        self.assertAlmostEqual(eq_d2, 1023.8926, places=4)

        fill_a_sell = 108.0 * (1.0 - slip)
        cost_a_sell = 4 * fill_a_sell * fee_rate
        self.assertAlmostEqual(fill_a_sell, 107.7840, places=4)
        self.assertAlmostEqual(cost_a_sell, 0.4311, places=4)

    def test_future_price_mutation_preserves_causal_prefix_fixtures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            p_base = tdir / "base_prices.csv"
            p_future = tdir / "future_prices.csv"
            p_mid_mut = tdir / "mid_mut_prices.csv"

            base_text = "\n".join(["date,ticker,open,high,low,close,volume", *self.BASE_PRICE_ROWS]) + "\n"
            future_text = base_text.replace("2026-01-12,A,104,114,103,112,1800", "2026-01-12,A,104,200,103,199,1800")
            mid_text = base_text.replace("2026-01-08,A,99,100,94,95,1300", "2026-01-08,A,99,131,94,130,1300")

            p_base.write_text(base_text, encoding="utf-8")
            p_future.write_text(future_text, encoding="utf-8")
            p_mid_mut.write_text(mid_text, encoding="utf-8")

            c_base = canonicalize_price_panel(p_base)
            c_future = canonicalize_price_panel(p_future)
            c_mid = canonicalize_price_panel(p_mid_mut)

            # Future mutation (tests/future): strictly pre-2026-01-12 bars identical, only 2026-01-12 A H/C changed
            self.assertEqual({d: c_base[d] for d in c_base if d < "2026-01-12"}, {d: c_future[d] for d in c_future if d < "2026-01-12"})
            self.assertNotEqual(c_base["2026-01-12"]["A"], c_future["2026-01-12"]["A"])

            # Mid-series close mutation (verify.py): < 2026-01-08 identical and 2026-01-08 open unchanged (99.0)
            self.assertEqual({d: c_base[d] for d in c_base if d < "2026-01-08"}, {d: c_mid[d] for d in c_mid if d < "2026-01-08"})
            self.assertEqual(c_base["2026-01-08"]["A"][0], c_mid["2026-01-08"]["A"][0])

    def test_shuffled_input_rows_canonicalize_identically(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            p_base = tdir / "base_prices.csv"
            p_shuf = tdir / "shuffle_prices.csv"
            p_base.write_text("\n".join(["date,ticker,open,high,low,close,volume", *self.BASE_PRICE_ROWS]) + "\n", encoding="utf-8")
            p_shuf.write_text("\n".join(["date,ticker,open,high,low,close,volume", *reversed(self.BASE_PRICE_ROWS)]) + "\n", encoding="utf-8")
            self.assertEqual(canonicalize_price_panel(p_base), canonicalize_price_panel(p_shuf))

            for col in ("weight", "target_weight"):
                w_base = tdir / f"base_{col}.csv"
                w_shuf = tdir / f"shuffle_{col}.csv"
                w_base.write_text("\n".join([f"date,ticker,{col}", *self.BASE_WEIGHT_ROWS]) + "\n", encoding="utf-8")
                w_shuf.write_text("\n".join([f"date,ticker,{col}", *reversed(self.BASE_WEIGHT_ROWS)]) + "\n", encoding="utf-8")
                self.assertEqual(
                    inspect_weight_panel(w_base)["canonical"],
                    inspect_weight_panel(w_shuf)["canonical"],
                )

    def test_weight_malformed_headers_invalid_values_and_sum_tolerance_boundary(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)

            # Invalid strings & NaN/Inf weights must be flagged across both schemas
            for col in ("weight", "target_weight"):
                malformed = tdir / f"malformed_{col}.csv"
                malformed.write_text(
                    "\n".join(
                        [
                            f"date,ticker,{col}",
                            "2026-01-05,BLANK,",
                            "2026-01-05,NAN_VAL,NaN",
                            "2026-01-05,INF_VAL,inf",
                            "2026-01-05,TEXT_VAL,abc",
                            "2026-01-06,OK,0.5",
                        ]
                    )
                    + "\n",
                    encoding="utf-8",
                )
                info = inspect_weight_panel(malformed)
                self.assertEqual(
                    info["invalid_values"],
                    [
                        ("2026-01-05", "BLANK", ""),
                        ("2026-01-05", "NAN_VAL", "NaN"),
                        ("2026-01-05", "INF_VAL", "inf"),
                        ("2026-01-05", "TEXT_VAL", "abc"),
                    ],
                )

            # Missing or ambiguous weight headers must raise ValueError cleanly
            missing_col = tdir / "missing_col.csv"
            missing_col.write_text("date,ticker,allocation\n2026-01-05,A,0.5\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                inspect_weight_panel(missing_col)

            ambig_col = tdir / "ambig_col.csv"
            ambig_col.write_text("date,ticker,weight,target_weight\n2026-01-05,A,0.5,0.5\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                inspect_weight_panel(ambig_col)

            # Boundary: 1.0 + 1e-11 passes strict 1e-10 tolerance; 1.0 + 1e-9 fails
            boundary = tdir / "boundary.csv"
            boundary.write_text(
                "\n".join(
                    [
                        "date,ticker,target_weight",
                        "2026-01-05,A,0.5",
                        f"2026-01-05,B,{0.5 + 1e-11:.15f}",
                        "2026-01-06,A,0.5",
                        f"2026-01-06,B,{0.5 + 1e-9:.15f}",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            b_info = inspect_weight_panel(boundary)
            self.assertNotIn("2026-01-05", b_info["overweight_dates"])
            self.assertIn("2026-01-06", b_info["overweight_dates"])

    def test_hold_multi_stock_drift_and_residual_cash_fixture(self) -> None:
        # W2Guide01 hold case: (A=0.4, B=0.4) on 2026-01-05 -> 4 A @ 102, 8 B @ 49, fee=0.001
        fee_rate = 0.001
        q_a = math.floor(1000.0 * 0.4 / 100.0 + 1e-10)
        q_b = math.floor(1000.0 * 0.4 / 50.0 + 1e-10)
        self.assertEqual((q_a, q_b), (4, 8))

        cost_a = q_a * 102.0 * fee_rate
        cost_b = q_b * 49.0 * fee_rate
        cash_const = 1000.0 - (q_a * 102.0 + cost_a) - (q_b * 49.0 + cost_b)
        self.assertAlmostEqual(cost_a, 0.4080, places=4)
        self.assertAlmostEqual(cost_b, 0.3920, places=4)
        self.assertAlmostEqual(cash_const, 199.2000, places=4)

        expected_hold = [
            ("2026-01-06", 110.0, 48.0, "1023.2000"),
            ("2026-01-07", 100.0, 52.0, "1015.2000"),
            ("2026-01-08", 95.0, 55.0, "1019.2000"),
            ("2026-01-09", 105.0, 50.0, "1019.2000"),
            ("2026-01-12", 112.0, 45.0, "1007.2000"),
        ]
        for _, close_a, close_b, expected_eq_str in expected_hold:
            equity = cash_const + q_a * close_a + q_b * close_b
            self.assertEqual(f"{equity:.4f}", expected_eq_str)

    def test_cross_rotation_zero_exit_and_pnl_decomposition_fixture(self) -> None:
        # W2Guide01 cross case: delayed entry (2026-01-07 -> 01-08), sells-first rotation A->B,
        # unexecuted trailing weight on 2026-01-12, and SG/11 P&L conservation (-69.151).
        fee_rate = 0.001
        q_a_buy = math.floor(1000.0 * 0.4 / 100.0 + 1e-10)
        self.assertEqual(q_a_buy, 4)

        fee_a_buy = q_a_buy * 99.0 * fee_rate
        cash_d4 = 1000.0 - (q_a_buy * 99.0 + fee_a_buy)
        eq_d4 = cash_d4 + q_a_buy * 95.0
        self.assertAlmostEqual(cash_d4, 603.6040, places=4)
        self.assertAlmostEqual(eq_d4, 983.6040, places=4)

        # Evening 2026-01-08: A->0, B->0.4 (close=55) => floor(983.6040 * 0.4 / 55) = 7 shares
        q_b_buy = math.floor(eq_d4 * 0.4 / 55.0 + 1e-10)
        self.assertEqual(q_b_buy, 7)

        fee_a_sell = q_a_buy * 96.0 * fee_rate
        fee_b_buy = q_b_buy * 53.0 * fee_rate
        cash_d5 = cash_d4 + (q_a_buy * 96.0 - fee_a_sell) - (q_b_buy * 53.0 + fee_b_buy)
        eq_d5 = cash_d5 + q_b_buy * 50.0
        eq_d6 = cash_d5 + q_b_buy * 45.0
        self.assertAlmostEqual(cash_d5, 615.8490, places=4)
        self.assertAlmostEqual(eq_d5, 965.8490, places=4)
        self.assertAlmostEqual(eq_d6, 930.8490, places=4)

        realized_a = q_a_buy * (96.0 - 99.0)
        unrealized_b = q_b_buy * (45.0 - 53.0)
        total_fees = fee_a_buy + fee_a_sell + fee_b_buy
        self.assertAlmostEqual(eq_d6 - 1000.0, realized_a + unrealized_b - total_fees, places=9)
        self.assertAlmostEqual(total_fees, 1.1510, places=4)

    def test_base_vs_free_full_exit_and_fee_conservation_fixture(self) -> None:
        # Base sells final B(-12) @ 53 on 2026-01-09; Free keeps identical share quantities at zero fee.
        fee_rate = 0.001
        base_fees = [
            4 * 102.0 * fee_rate,
            6 * 49.0 * fee_rate,
            4 * 108.0 * fee_rate,
            6 * 50.0 * fee_rate,
            12 * 53.0 * fee_rate,
        ]
        gross_cash_flow = -4 * 102.0 - 6 * 49.0 + 4 * 108.0 - 6 * 50.0 + 12 * 53.0
        cash_free_end = 1000.0 + gross_cash_flow
        cash_base_end = cash_free_end - sum(base_fees)
        self.assertEqual(f"{cash_free_end:.4f}", "1066.0000")
        self.assertEqual(f"{cash_base_end:.4f}", "1063.9300")
        self.assertAlmostEqual(cash_free_end - cash_base_end, sum(base_fees), places=9)
        self.assertAlmostEqual(sum(base_fees), 2.0700, places=4)

    def test_stress_full_horizon_and_unrounded_fee_precision_fixture(self) -> None:
        # Completes W2Guide01 stress through 2026-01-09/2026-01-12 and guards unrounded fee accumulation.
        fee_rate = 0.001
        slip = 0.002
        cash_d2 = 1000.0 - 4 * (102.0 * (1.0 + slip)) * (1.0 + fee_rate) - 6 * (49.0 * (1.0 + slip)) * (1.0 + fee_rate)
        sell_a = 4 * (108.0 * (1.0 - slip)) * (1.0 - fee_rate)
        fill_b_buy = 50.0 * (1.0 + slip)
        cost_b_buy = 6 * fill_b_buy * fee_rate
        cash_d3 = cash_d2 + sell_a - (6 * fill_b_buy + cost_b_buy)
        eq_d3 = cash_d3 + 12 * 52.0
        eq_d4 = cash_d3 + 12 * 55.0

        fill_b_sell = 53.0 * (1.0 - slip)
        cost_b_sell = 12 * fill_b_sell * fee_rate
        cash_d5_exact = cash_d3 + 12 * fill_b_sell - cost_b_sell
        self.assertEqual(f"{fill_b_buy:.4f}", "50.1000")
        self.assertEqual(f"{cost_b_buy:.4f}", "0.3006")
        self.assertEqual(f"{cash_d3:.4f}", "425.6969")
        self.assertEqual(f"{eq_d3:.4f}", "1049.6969")
        self.assertEqual(f"{eq_d4:.4f}", "1085.6969")
        self.assertEqual(f"{fill_b_sell:.4f}", "52.8940")
        self.assertEqual(f"{cost_b_sell:.4f}", "0.6347")
        self.assertEqual(f"{cash_d5_exact:.4f}", "1059.7901")

        # Prematurely rounding each trade's fee to 4 decimals breaks expected.txt by +0.0001
        rounded_fees = [round(4 * 102.204 * fee_rate, 4), round(6 * 49.098 * fee_rate, 4), round(4 * 107.784 * fee_rate, 4), round(cost_b_buy, 4), round(cost_b_sell, 4)]
        gross_stress = -4 * 102.204 - 6 * 49.098 + 4 * 107.784 - 6 * 50.1 + 12 * 52.894
        self.assertEqual(f"{1000.0 + gross_stress - sum(rounded_fees):.4f}", "1059.7902")

    def test_cap_intermediate_mark_to_close_equity_path_fixture(self) -> None:
        # Confirms residual cash 81.0820 remains fixed while 9 A shares track daily closes.
        cash_cap = 1000.0 - 9 * 102.0 * 1.001
        expected_cap_curve = [
            (110.0, "1071.0820"),
            (100.0, "981.0820"),
            (95.0, "936.0820"),
            (105.0, "1026.0820"),
            (112.0, "1089.0820"),
        ]
        for close_a, expected_str in expected_cap_curve:
            self.assertEqual(f"{cash_cap + 9 * close_a:.4f}", expected_str)


class TestWeek2Guide01SubprocessIntegration(unittest.TestCase):
    """End-to-end subprocess integration tests for Week 2 replay.py and strategy.py."""

    PRICE_HEADER = "date,ticker,open,high,low,close,volume"
    WEIGHT_HEADER = "date,ticker,target_weight"
    BASE_PRICES = TestWeek2SchemaNeutralValidationFixtures.BASE_PRICE_ROWS
    BASE_WEIGHTS = TestWeek2SchemaNeutralValidationFixtures.BASE_WEIGHT_ROWS

    HOLD_WEIGHTS = (
        "2026-01-05,A,0.4",
        "2026-01-05,B,0.4",
    )
    CROSS_WEIGHTS = (
        "2026-01-07,A,0.4",
        "2026-01-07,B,0",
        "2026-01-08,A,0",
        "2026-01-08,B,0.4",
        "2026-01-12,A,0.4",
        "2026-01-12,B,0",
    )
    CAP_WEIGHTS = (
        "2026-01-05,A,1",
        "2026-01-05,B,0",
    )

    EXPECTED_BASE = (
        "DAY 2026-01-05 1000.0000 1000.0000",
        "FILL 2026-01-06 A 4 102.0000 0.4080",
        "FILL 2026-01-06 B 6 49.0000 0.2940",
        "DAY 2026-01-06 297.2980 1025.2980",
        "FILL 2026-01-07 A -4 108.0000 0.4320",
        "FILL 2026-01-07 B 6 50.0000 0.3000",
        "DAY 2026-01-07 428.5660 1052.5660",
        "DAY 2026-01-08 428.5660 1088.5660",
        "FILL 2026-01-09 B -12 53.0000 0.6360",
        "DAY 2026-01-09 1063.9300 1063.9300",
        "DAY 2026-01-12 1063.9300 1063.9300",
    )
    EXPECTED_HOLD = (
        "DAY 2026-01-05 1000.0000 1000.0000",
        "FILL 2026-01-06 A 4 102.0000 0.4080",
        "FILL 2026-01-06 B 8 49.0000 0.3920",
        "DAY 2026-01-06 199.2000 1023.2000",
        "DAY 2026-01-07 199.2000 1015.2000",
        "DAY 2026-01-08 199.2000 1019.2000",
        "DAY 2026-01-09 199.2000 1019.2000",
        "DAY 2026-01-12 199.2000 1007.2000",
    )
    EXPECTED_CROSS = (
        "DAY 2026-01-05 1000.0000 1000.0000",
        "DAY 2026-01-06 1000.0000 1000.0000",
        "DAY 2026-01-07 1000.0000 1000.0000",
        "FILL 2026-01-08 A 4 99.0000 0.3960",
        "DAY 2026-01-08 603.6040 983.6040",
        "FILL 2026-01-09 A -4 96.0000 0.3840",
        "FILL 2026-01-09 B 7 53.0000 0.3710",
        "DAY 2026-01-09 615.8490 965.8490",
        "DAY 2026-01-12 615.8490 930.8490",
    )
    EXPECTED_FREE = (
        "DAY 2026-01-05 1000.0000 1000.0000",
        "FILL 2026-01-06 A 4 102.0000 0.0000",
        "FILL 2026-01-06 B 6 49.0000 0.0000",
        "DAY 2026-01-06 298.0000 1026.0000",
        "FILL 2026-01-07 A -4 108.0000 0.0000",
        "FILL 2026-01-07 B 6 50.0000 0.0000",
        "DAY 2026-01-07 430.0000 1054.0000",
        "DAY 2026-01-08 430.0000 1090.0000",
        "FILL 2026-01-09 B -12 53.0000 0.0000",
        "DAY 2026-01-09 1066.0000 1066.0000",
        "DAY 2026-01-12 1066.0000 1066.0000",
    )
    EXPECTED_STRESS = (
        "DAY 2026-01-05 1000.0000 1000.0000",
        "FILL 2026-01-06 A 4 102.2040 0.4088",
        "FILL 2026-01-06 B 6 49.0980 0.2946",
        "DAY 2026-01-06 295.8926 1023.8926",
        "FILL 2026-01-07 A -4 107.7840 0.4311",
        "FILL 2026-01-07 B 6 50.1000 0.3006",
        "DAY 2026-01-07 425.6969 1049.6969",
        "DAY 2026-01-08 425.6969 1085.6969",
        "FILL 2026-01-09 B -12 52.8940 0.6347",
        "DAY 2026-01-09 1059.7901 1059.7901",
        "DAY 2026-01-12 1059.7901 1059.7901",
    )
    EXPECTED_CAP = (
        "DAY 2026-01-05 1000.0000 1000.0000",
        "FILL 2026-01-06 A 9 102.0000 0.9180",
        "DAY 2026-01-06 81.0820 1071.0820",
        "DAY 2026-01-07 81.0820 981.0820",
        "DAY 2026-01-08 81.0820 936.0820",
        "DAY 2026-01-09 81.0820 1026.0820",
        "DAY 2026-01-12 81.0820 1089.0820",
    )

    @staticmethod
    def _write_csv(path: Path, header: str, rows: tuple[str, ...]) -> Path:
        path.write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")
        return path

    @staticmethod
    def _run_replay(prices_path: Path, weights_path: Path, *extra_args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(REPLAY_SCRIPT), str(prices_path), str(weights_path), *extra_args],
            capture_output=True,
            text=True,
        )

    @staticmethod
    def _run_strategy(prices_path: Path, weights_path: Path, mode: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(STRATEGY_SCRIPT), "--data", str(prices_path), "--out", str(weights_path), "--mode", mode],
            capture_output=True,
            text=True,
        )

    def test_starter_positive_scenarios_match_expected_ledgers_and_final_equity(self) -> None:
        future_prices = tuple(
            "2026-01-12,A,104,200,103,199,1800" if r == "2026-01-12,A,104,114,103,112,1800" else r
            for r in self.BASE_PRICES
        )
        scenarios = (
            ("base", self.BASE_PRICES, self.BASE_WEIGHTS, (".001", "0"), self.EXPECTED_BASE, "1063.9300"),
            ("hold", self.BASE_PRICES, self.HOLD_WEIGHTS, (".001", "0"), self.EXPECTED_HOLD, "1007.2000"),
            ("cross", self.BASE_PRICES, self.CROSS_WEIGHTS, (".001", "0"), self.EXPECTED_CROSS, "930.8490"),
            ("free", self.BASE_PRICES, self.BASE_WEIGHTS, ("0", "0"), self.EXPECTED_FREE, "1066.0000"),
            ("stress", self.BASE_PRICES, self.BASE_WEIGHTS, (".001", ".002"), self.EXPECTED_STRESS, "1059.7901"),
            ("cap", self.BASE_PRICES, self.CAP_WEIGHTS, (".001", "0"), self.EXPECTED_CAP, "1089.0820"),
            ("future", future_prices, self.BASE_WEIGHTS, (".001", "0"), self.EXPECTED_BASE, "1063.9300"),
            ("shuffle", tuple(reversed(self.BASE_PRICES)), tuple(reversed(self.BASE_WEIGHTS)), (".001", "0"), self.EXPECTED_BASE, "1063.9300"),
        )
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            for name, p_rows, w_rows, rates, expected_lines, expected_final_eq in scenarios:
                with self.subTest(case=name):
                    p_file = self._write_csv(tdir / f"{name}_p.csv", self.PRICE_HEADER, p_rows)
                    w_file = self._write_csv(tdir / f"{name}_w.csv", self.WEIGHT_HEADER, w_rows)
                    proc = self._run_replay(p_file, w_file, *rates)
                    self.assertEqual(proc.returncode, 0, f"{name} stderr: {proc.stderr}")
                    lines = proc.stdout.splitlines()
                    self.assertEqual(tuple(lines), expected_lines)
                    self.assertEqual(lines[-1].split()[-1], expected_final_eq)

    def test_starter_invalid_scenarios_fail_nonzero_without_partial_stdout(self) -> None:
        dup_prices = (*self.BASE_PRICES, "2026-01-05,A,98,101,97,100,1200")
        missing_prices = tuple(r for r in self.BASE_PRICES if not r.startswith("2026-01-06,B,"))
        overweight_rows = ("2026-01-05,A,0.9", "2026-01-05,B,0.3", *self.BASE_WEIGHTS[2:])
        negative_rows = ("2026-01-05,A,-0.1", "2026-01-05,B,0.5")

        invalid_cases = (
            ("duplicate", dup_prices, self.BASE_WEIGHTS),
            ("missing", missing_prices, self.BASE_WEIGHTS),
            ("overweight", self.BASE_PRICES, overweight_rows),
            ("negative_weight", self.BASE_PRICES, negative_rows),
        )
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            for name, p_rows, w_rows in invalid_cases:
                with self.subTest(case=name):
                    p_file = self._write_csv(tdir / f"{name}_p.csv", self.PRICE_HEADER, p_rows)
                    w_file = self._write_csv(tdir / f"{name}_w.csv", self.WEIGHT_HEADER, w_rows)
                    proc = self._run_replay(p_file, w_file, ".001", "0")
                    self.assertNotEqual(proc.returncode, 0)
                    self.assertEqual(proc.stdout, "")
                    self.assertTrue(proc.stderr.strip().startswith("Error:"))

    def test_strategy_buy_and_hold_and_crossover_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            p_file = self._write_csv(tdir / "prices.csv", self.PRICE_HEADER, self.BASE_PRICES)

            cases = (
                ("hold", self.HOLD_WEIGHTS, self.EXPECTED_HOLD, "1007.2000"),
                ("cross", self.CROSS_WEIGHTS, self.EXPECTED_CROSS, "930.8490"),
            )
            for mode, expected_w_rows, expected_ledger, expected_final_eq in cases:
                with self.subTest(mode=mode):
                    w_file = tdir / f"{mode}_weights.csv"
                    s_proc = self._run_strategy(p_file, w_file, mode)
                    self.assertEqual(s_proc.returncode, 0, s_proc.stderr)
                    self.assertEqual(
                        w_file.read_text(encoding="utf-8").splitlines(),
                        [self.WEIGHT_HEADER, *expected_w_rows],
                    )
                    r_proc = self._run_replay(p_file, w_file, "0.001", "0")
                    self.assertEqual(r_proc.returncode, 0, r_proc.stderr)
                    lines = r_proc.stdout.splitlines()
                    self.assertEqual(tuple(lines), expected_ledger)
                    self.assertEqual(lines[-1].split()[-1], expected_final_eq)

    def test_lookahead_close_mutation_invariance(self) -> None:
        mutated_prices = tuple(
            "2026-01-08,A,99,131,94,130,1300" if r == "2026-01-08,A,99,100,94,95,1300" else r
            for r in self.BASE_PRICES
        )
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            p_base = self._write_csv(tdir / "p_base.csv", self.PRICE_HEADER, self.BASE_PRICES)
            p_mut = self._write_csv(tdir / "p_mut.csv", self.PRICE_HEADER, mutated_prices)
            w_base = tdir / "w_base.csv"
            w_mut = tdir / "w_mut.csv"

            self.assertEqual(self._run_strategy(p_base, w_base, "cross").returncode, 0)
            self.assertEqual(self._run_strategy(p_mut, w_mut, "cross").returncode, 0)

            w_base_rows = w_base.read_text(encoding="utf-8").splitlines()[1:]
            w_mut_rows = w_mut.read_text(encoding="utf-8").splitlines()[1:]
            self.assertNotEqual(w_base_rows, w_mut_rows)
            self.assertEqual(
                [r for r in w_base_rows if r[:10] < "2026-01-08"],
                [r for r in w_mut_rows if r[:10] < "2026-01-08"],
            )

            r_base = self._run_replay(p_base, w_base, "0.001", "0")
            r_mut = self._run_replay(p_mut, w_mut, "0.001", "0")
            self.assertEqual(r_base.returncode, 0)
            self.assertEqual(r_mut.returncode, 0)

            def _pre_mutation_prefix(output_lines: list[str]) -> list[str]:
                return [ln for ln in output_lines if ln.split()[1] < "2026-01-08" or ln.startswith("FILL 2026-01-08")]

            self.assertEqual(
                _pre_mutation_prefix(r_base.stdout.splitlines()),
                _pre_mutation_prefix(r_mut.stdout.splitlines()),
            )

    def test_deterministic_repeated_execution_across_strategy_and_replay(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            p_file = self._write_csv(tdir / "prices.csv", self.PRICE_HEADER, self.BASE_PRICES)

            for mode in ("hold", "cross"):
                with self.subTest(mode=mode):
                    w1 = tdir / f"{mode}_1.csv"
                    w2 = tdir / f"{mode}_2.csv"
                    self.assertEqual(self._run_strategy(p_file, w1, mode).returncode, 0)
                    self.assertEqual(self._run_strategy(p_file, w2, mode).returncode, 0)
                    self.assertEqual(
                        hashlib.sha256(w1.read_bytes()).hexdigest(),
                        hashlib.sha256(w2.read_bytes()).hexdigest(),
                    )
                    r1 = self._run_replay(p_file, w1, "0.001", "0")
                    r2 = self._run_replay(p_file, w2, "0.001", "0")
                    self.assertEqual(r1.returncode, 0)
                    self.assertEqual(r2.returncode, 0)
                    self.assertEqual(r1.stdout, r2.stdout)

    def test_two_day_crossover_emits_no_premature_signal_and_holds_cash_flat(self) -> None:
        # 2026-01-05 (A=100, B=50) and 2026-01-06 (A=110, B=48): only 2 closes (< 3 required).
        two_day_prices = self.BASE_PRICES[:4]
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            p_file = self._write_csv(tdir / "two_days.csv", self.PRICE_HEADER, two_day_prices)
            w_file = tdir / "two_days_weights.csv"

            s_proc = self._run_strategy(p_file, w_file, "cross")
            self.assertEqual(s_proc.returncode, 0, s_proc.stderr)
            self.assertEqual(w_file.read_text(encoding="utf-8"), f"{self.WEIGHT_HEADER}\n")

            r_proc = self._run_replay(p_file, w_file, "0.001", "0")
            self.assertEqual(r_proc.returncode, 0, r_proc.stderr)
            self.assertEqual(
                r_proc.stdout.splitlines(),
                [
                    "DAY 2026-01-05 1000.0000 1000.0000",
                    "DAY 2026-01-06 1000.0000 1000.0000",
                ],
            )


if __name__ == "__main__":
    unittest.main()
