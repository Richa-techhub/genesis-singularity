"""Unit tests for Week 1 Guide 01 Section 8 personal 5-day exercise (TATAPOWER)."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[1]
OWN_STOCK_DIR = REPO_ROOT / "backtester" / "guide01_own_stock"
PRACTICE_DIR = REPO_ROOT / "backtester" / "guide01_practice"

if str(OWN_STOCK_DIR) not in sys.path:
    sys.path.insert(0, str(OWN_STOCK_DIR))

import replay  # noqa: E402


class TestGuide01OwnStockReplay(unittest.TestCase):
    """Verify TATAPOWER 5-day calculation, closed-form formula, guards, and validation."""

    def test_exact_tatapower_output_and_formula_agreement(self) -> None:
        bars = replay.load_price_bars(OWN_STOCK_DIR / "lab_prices.csv")
        snapshots = replay.simulate_five_days(bars)

        expected_lines = [
            "2026-12-09 5 5 1.64 363.37 1987.12 NA NA",
            "2026-12-10 0 5 0.00 363.37 1992.12 0.31 0.31",
            "2026-12-11 0 5 0.00 363.37 2004.87 0.78 0.78",
            "2026-12-14 0 5 0.00 363.37 2005.87 0.06 0.06",
            "2026-12-15 -5 0 1.64 2005.22 2005.22 -1.13 -1.13",
        ]
        rendered = [s.format_line() for s in snapshots]
        self.assertEqual(rendered, expected_lines)

        actual_file = (OWN_STOCK_DIR / "actual.txt").read_text(encoding="utf-8").splitlines()
        self.assertEqual(actual_file, expected_lines)

        formula_val = replay.calculator_final_equity(
            initial_cash=2000.0,
            quantity=5,
            buy_price=327.00,
            sell_price=328.70,
            fee_rate=0.001,
        )
        self.assertAlmostEqual(snapshots[-1].equity, formula_val, places=12)
        self.assertAlmostEqual(formula_val, 2005.2215, places=9)
        self.assertEqual(f"{snapshots[-1].equity:.2f}", "2005.22")

    def test_cli_execution_writes_expected_lines(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(OWN_STOCK_DIR / "replay.py")],
            cwd=str(OWN_STOCK_DIR),
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(
            proc.stdout.splitlines(),
            (OWN_STOCK_DIR / "actual.txt").read_text(encoding="utf-8").splitlines(),
        )

    def test_non_negative_cash_guard_before_buy(self) -> None:
        bars = replay.load_price_bars(OWN_STOCK_DIR / "lab_prices.csv")
        # Need 5 * 327.00 * 1.001 = 1636.635; Rs 1636.00 must be rejected cleanly
        with self.assertRaisesRegex(ValueError, "Insufficient cash on 2026-12-09"):
            replay.simulate_five_days(bars, initial_cash=1636.00)

    def test_rejects_duplicate_wrong_count_out_of_order_and_bad_price(self) -> None:
        base_rows = (OWN_STOCK_DIR / "lab_prices.csv").read_text(encoding="utf-8").splitlines()
        header, rows = base_rows[0], base_rows[1:]

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)

            # Duplicate date (Bug E guard)
            p_dup = tdir / "dup.csv"
            p_dup.write_text("\n".join([header, rows[0], rows[0], rows[2], rows[3], rows[4]]) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate date"):
                replay.load_price_bars(p_dup)

            # Fewer than 5 rows
            p_short = tdir / "short.csv"
            p_short.write_text("\n".join([header, *rows[:4]]) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Expected exactly 5 rows"):
                replay.load_price_bars(p_short)

            # Out-of-order dates
            p_order = tdir / "order.csv"
            p_order.write_text("\n".join([header, rows[0], rows[2], rows[1], rows[3], rows[4]]) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "oldest first"):
                replay.load_price_bars(p_order)

            # Non-positive price
            p_bad = tdir / "bad.csv"
            bad_day3 = rows[2].replace("328.30", "0")
            p_bad.write_text("\n".join([header, rows[0], rows[1], bad_day3, rows[3], rows[4]]) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Bad price on 2026-12-11"):
                replay.load_price_bars(p_bad)

    def test_practice_folder_preserved_untouched(self) -> None:
        self.assertTrue((PRACTICE_DIR / "replay.py").is_file())
        self.assertTrue((PRACTICE_DIR / "lab_prices.csv").is_file())
        self.assertTrue((PRACTICE_DIR / "expected.txt").is_file())
        self.assertTrue((PRACTICE_DIR / "actual.txt").is_file())
        self.assertTrue((PRACTICE_DIR / "README.md").is_file())


if __name__ == "__main__":
    unittest.main()
