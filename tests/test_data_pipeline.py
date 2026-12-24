"""Unit tests for the Week 1 data pipeline (synthetic and boundary checks)."""

from __future__ import annotations

from contextlib import closing, redirect_stderr
from datetime import date
import io
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / "data" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import process_bhavcopy as pb  # noqa: E402


class TestDateAwareTickerMapping(unittest.TestCase):
    """Verify date-aware ticker renames and post-effective-date reuse guard."""

    def test_reference_mappings_contain_verified_effective_dates(self) -> None:
        rules = {(r.old_ticker, r.new_ticker): r.effective_date for r in pb.load_ticker_mappings()}
        self.assertEqual(rules[("SWANENERGY", "SWANCORP")], "2025-09-04")
        self.assertEqual(rules[("MCDOWELL-N", "UNITDSPR")], "2024-06-07")
        self.assertEqual(rules[("MOTHERSUMI", "MOTHERSON")], "2022-06-09")
        self.assertEqual(rules[("NBVENTURES", "NAVA")], "2022-07-29")

    def test_maps_only_before_effective_date_and_blocks_reuse(self) -> None:
        rules = [
            pb.TickerMappingRule("MOTHERSUMI", "MOTHERSON", "2022-06-09", "Symbol change"),
            pb.TickerMappingRule("NBVENTURES", "NAVA", "2022-07-29", "Symbol change"),
        ]
        sample = pd.DataFrame(
            {
                "date": ["2022-06-08", "2022-06-09", "2022-07-28", "2022-07-29"],
                "ticker": ["MOTHERSUMI", "MOTHERSUMI", "NBVENTURES", "NBVENTURES"],
                "open": [123.3, 50.0, 198.7, 40.0],
                "high": [125.0, 52.0, 202.0, 42.0],
                "low": [122.0, 49.0, 197.0, 39.0],
                "close": [124.0, 51.0, 200.8, 41.0],
                "volume": [1000, 2000, 3000, 4000],
            }
        )
        flags: list[dict[str, str]] = []
        mapped = pb.apply_date_aware_ticker_mapping(sample, rules, flags=flags)

        # Pre-effective-date rows map cleanly and preserve raw_ticker.
        self.assertEqual(list(mapped["ticker"]), ["MOTHERSON", "MOTHERSUMI", "NAVA", "NBVENTURES"])
        self.assertEqual(list(mapped["raw_ticker"]), ["MOTHERSUMI", "MOTHERSUMI", "NBVENTURES", "NBVENTURES"])

        # Post-effective-date reuse is NOT mapped into MOTHERSON/NAVA and emits flags.
        reuse_flags = [(f["date"], f["ticker"], f["check"]) for f in flags]
        self.assertEqual(
            reuse_flags,
            [
                ("2022-06-09", "MOTHERSUMI", "post_effective_date_old_ticker"),
                ("2022-07-29", "NBVENTURES", "post_effective_date_old_ticker"),
            ],
        )

    def test_real_boundary_bhavcopies_when_present(self) -> None:
        boundary_files = [
            pb.RAW_DIR / "cm08JUN2022bhav.csv",
            pb.RAW_DIR / "cm09JUN2022bhav.csv",
            pb.RAW_DIR / "cm28JUL2022bhav.csv",
            pb.RAW_DIR / "cm29JUL2022bhav.csv",
        ]
        if not all(p.is_file() for p in boundary_files):
            self.skipTest("Raw NSE boundary files not present on fresh clone")

        rules = pb.load_ticker_mappings()
        frames = [pb.parse_bhavcopy_file(p) for p in boundary_files]
        combined = pd.concat(frames, ignore_index=True)
        flags: list[dict[str, str]] = []
        mapped = pb.apply_date_aware_ticker_mapping(combined, rules, flags=flags)
        motherson = mapped[
            (mapped["ticker"] == "MOTHERSON") & (mapped["date"].isin(["2022-06-08", "2022-06-09"]))
        ].sort_values("date")
        nava = mapped[
            (mapped["ticker"] == "NAVA") & (mapped["date"].isin(["2022-07-28", "2022-07-29"]))
        ].sort_values("date")

        self.assertEqual(list(motherson["date"]), ["2022-06-08", "2022-06-09"])
        self.assertEqual(list(motherson["raw_ticker"]), ["MOTHERSUMI", "MOTHERSON"])
        self.assertEqual(list(nava["date"]), ["2022-07-28", "2022-07-29"])
        self.assertEqual(list(nava["raw_ticker"]), ["NBVENTURES", "NAVA"])
        self.assertEqual(flags, [])


class TestCorporateActionAdjustments(unittest.TestCase):
    """Verify backward cumulative split/bonus adjustments and provisional rules."""

    def test_reference_actions_counts_and_provisional_events(self) -> None:
        events = pb.load_corporate_actions()
        adjust_events = [e for e in events if e.policy_treatment == "adjust"]
        provisional = [e for e in events if e.policy_treatment == "flag_unadjusted_provisional"]
        out_of_win = [e for e in events if e.policy_treatment == "out_of_window"]

        self.assertEqual(len(adjust_events), 23)
        self.assertEqual(sum(1 for e in adjust_events if e.action_type == "split"), 8)
        self.assertEqual(sum(1 for e in adjust_events if e.action_type == "bonus"), 15)
        self.assertEqual(len(provisional), 5)  # 4 demergers + NATCOPHARM rights
        self.assertEqual(len(out_of_win), 3)   # DIXON 2021-03-18, BOSCHLTD 2026-12-23 x2

    def test_nestleind_double_event_worked_example(self) -> None:
        events = [e for e in pb.load_corporate_actions() if e.ticker == "NESTLEIND"]
        raw_df = pd.DataFrame(
            {
                "date": ["2024-01-04", "2024-01-05", "2025-08-07", "2025-08-08"],
                "ticker": ["NESTLEIND", "NESTLEIND", "NESTLEIND", "NESTLEIND"],
                "open": [26851.05, 2754.00, 2236.00, 1122.00],
                "high": [27150.05, 2754.00, 2246.40, 1126.40],
                "low": [26652.05, 2642.45, 2215.00, 1093.40],
                "close": [27116.40, 2666.40, 2234.60, 1096.50],
                "volume": [132390, 2577064, 507115, 1242852],
            }
        )
        flags: list[dict[str, str]] = []
        adj = pb.apply_corporate_action_adjustments(raw_df, events, flags=flags)

        self.assertEqual(list(adj["adj_factor"]), [20.0, 2.0, 2.0, 1.0])
        # Raw prices and volume must remain intact
        self.assertAlmostEqual(float(adj.loc[0, "raw_close"]), 27116.40)
        self.assertEqual(int(adj.loc[0, "raw_volume"]), 132390)
        # Adjusted prices and volumes match worked calculations
        self.assertAlmostEqual(float(adj.loc[0, "open"]), 1342.5525, places=4)
        self.assertAlmostEqual(float(adj.loc[0, "close"]), 1355.8200, places=4)
        self.assertEqual(int(adj.loc[0, "volume"]), 2647800)

        self.assertAlmostEqual(float(adj.loc[1, "close"]), 1333.2000, places=4)
        self.assertEqual(int(adj.loc[1, "volume"]), 5154128)
        self.assertAlmostEqual(float(adj.loc[2, "close"]), 1117.3000, places=4)
        self.assertEqual(int(adj.loc[2, "volume"]), 1014230)
        self.assertAlmostEqual(float(adj.loc[3, "close"]), 1096.5000, places=4)
        self.assertEqual(int(adj.loc[3, "volume"]), 1242852)

        # Ex-date returns are normal trading moves (-1.67% and -1.86%)
        ret_split = float(adj.loc[1, "close"]) / float(adj.loc[0, "close"]) - 1.0
        ret_bonus = float(adj.loc[3, "close"]) / float(adj.loc[2, "close"]) - 1.0
        self.assertAlmostEqual(ret_split * 100.0, -1.66836, places=2)
        self.assertAlmostEqual(ret_bonus * 100.0, -1.86163, places=2)

    def test_demerger_rights_and_out_of_window_remain_unadjusted(self) -> None:
        events = pb.load_corporate_actions()
        sample = pd.DataFrame(
            {
                "date": [
                    "2023-07-19", "2023-07-20",
                    "2026-04-29", "2026-04-30",
                    "2026-09-30", "2026-10-01",
                    "2026-12-14", "2026-12-15",
                ],
                "ticker": [
                    "RELIANCE", "RELIANCE",
                    "VEDL", "VEDL",
                    "NATCOPHARM", "NATCOPHARM",
                    "BOSCHLTD", "BOSCHLTD",
                ],
                "open": [2830.0, 2580.0, 745.0, 289.5, 845.0, 814.95, 35000.0, 35100.0],
                "high": [2856.0, 2630.95, 780.0, 292.0, 849.0, 827.1, 35200.0, 35300.0],
                "low": [2797.0, 2580.0, 732.2, 268.7, 821.1, 804.0, 34900.0, 35000.0],
                "close": [2841.85, 2619.85, 773.6, 271.55, 827.5, 821.3, 35100.0, 35200.0],
                "volume": [100, 100, 100, 100, 100, 100, 100, 100],
            }
        )
        flags: list[dict[str, str]] = []
        adj = pb.apply_corporate_action_adjustments(sample, events, flags=flags)

        # RELIANCE (before 2024-10-28 bonus) gets 2x for 2024-10-28 bonus ONLY (not 2023-07-20 demerger).
        rel_factors = list(adj[adj["ticker"] == "RELIANCE"]["adj_factor"])
        self.assertEqual(rel_factors, [2.0, 2.0])
        # VEDL, NATCOPHARM, and out-of-window BOSCHLTD (2026-12-23) must remain factor 1.0.
        self.assertEqual(list(adj[adj["ticker"] == "VEDL"]["adj_factor"]), [1.0, 1.0])
        self.assertEqual(list(adj[adj["ticker"] == "NATCOPHARM"]["adj_factor"]), [1.0, 1.0])
        self.assertEqual(list(adj[adj["ticker"] == "BOSCHLTD"]["adj_factor"]), [1.0, 1.0])
        checks = {f["check"] for f in flags}
        self.assertIn("provisional_unadjusted_demerger", checks)
        self.assertIn("provisional_unadjusted_rights", checks)


class TestStorageSanityAndPipelineEndToEnd(unittest.TestCase):
    """Verify SQLite raw+adjusted storage, Contract 1 export, incremental update, and Section 9 checks."""

    def test_sqlite_raw_preservation_contract1_csv_and_incremental_pipeline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw_dir = root / "raw"
            raw_dir.mkdir()
            universe_csv = root / "selected_universe.csv"
            mappings_csv = root / "ticker_mappings.csv"
            actions_csv = root / "corporate_actions.csv"
            sessions_csv = root / "special_trading_sessions.csv"
            sqlite_path = root / "processed" / "prices.sqlite"
            csv_path = root / "processed" / "prices.csv"
            log_path = root / "logs" / "sanity_flags.csv"

            pd.DataFrame(
                [
                    {"company": "Nestle India", "ticker": "NESTLEIND", "avg_market_cap_crore": 1, "category": "Large Cap"},
                    {"company": "Motherson", "ticker": "MOTHERSON", "avg_market_cap_crore": 1, "category": "Large Cap"},
                ]
            ).to_csv(universe_csv, index=False)

            pd.DataFrame(
                [
                    {"old_ticker": "MOTHERSUMI", "new_ticker": "MOTHERSON", "effective_date": "2024-01-05", "mapping_type": "Symbol change"}
                ]
            ).to_csv(mappings_csv, index=False)

            pd.DataFrame(
                [
                    {
                        "ticker": "NESTLEIND",
                        "ex_date": "2024-01-05",
                        "record_date": "2024-01-05",
                        "action_type": "split",
                        "subject": "Face Value Split Rs 10 to Re 1",
                        "old_fv": 10,
                        "new_fv": 1,
                        "bonus_a": "",
                        "bonus_b": "",
                        "factor": 10,
                        "policy_treatment": "adjust",
                        "source": "NSE",
                        "verified_date": "2026-12-23",
                    }
                ]
            ).to_csv(actions_csv, index=False)

            pd.DataFrame(
                [{"date": "2024-01-06", "reason": "Special test Saturday", "official_circular": "TEST/1"}]
            ).to_csv(sessions_csv, index=False)

            # Day 1: pre-split NESTLEIND + old-symbol MOTHERSUMI (old bhavcopy format)
            pd.DataFrame(
                [
                    {"SYMBOL": "NESTLEIND", "SERIES": "EQ", "OPEN": 26851.05, "HIGH": 27150.05, "LOW": 26652.05, "CLOSE": 27116.40, "TOTTRDQTY": 132390, "TIMESTAMP": "04-JAN-2024", "ISIN": "INE239A01016"},
                    {"SYMBOL": "MOTHERSUMI", "SERIES": "EQ", "OPEN": 123.3, "HIGH": 125.0, "LOW": 122.0, "CLOSE": 124.0, "TOTTRDQTY": 1000, "TIMESTAMP": "04-JAN-2024", "ISIN": "INE775A01035"},
                ]
            ).to_csv(raw_dir / "cm04JAN2024bhav.csv", index=False)

            # Day 2: split ex-date on NESTLEIND + MOTHERSUMI omitted -> missing_trading_day flag expected (new UDiFF format)
            pd.DataFrame(
                [
                    {"TradDt": "2024-01-05", "TckrSymb": "NESTLEIND", "SctySrs": "EQ", "OpnPric": 2754.0, "HghPric": 2754.0, "LwPric": 2642.45, "ClsPric": 2666.40, "TtlTradgVol": 2577064, "ISIN": "INE239A01024"},
                    {"TradDt": "2024-01-05", "TckrSymb": "MOTHERSON", "SctySrs": "BE", "OpnPric": 100.0, "HghPric": 102.0, "LOW": 99.0, "LwPric": 99.0, "ClsPric": 101.0, "TtlTradgVol": 500, "ISIN": "INE775A01035"},
                ]
            ).to_csv(raw_dir / "BhavCopy_NSE_CM_0_0_0_20240105_F_0000.csv", index=False)

            adj_df, log_df = pb.build_pipeline(
                raw_dir=raw_dir,
                universe_file=universe_csv,
                mapping_file=mappings_csv,
                actions_file=actions_csv,
                sessions_file=sessions_csv,
                sqlite_path=sqlite_path,
                csv_path=csv_path,
                sanity_log_path=log_path,
            )

            # Verify Contract 1 CSV columns and adjusted NESTLEIND value
            exported = pd.read_csv(csv_path)
            self.assertEqual(list(exported.columns), pb.CONTRACT_1_COLUMNS)
            self.assertEqual(len(exported), 3)
            nestle_pre = exported[(exported["date"] == "2024-01-04") & (exported["ticker"] == "NESTLEIND")].iloc[0]
            self.assertAlmostEqual(float(nestle_pre["close"]), 2711.64, places=4)
            self.assertEqual(int(nestle_pre["volume"]), 1323900)

            # Verify SQLite preserves unmodified raw OHLCV alongside adjusted OHLCV
            with closing(sqlite3.connect(sqlite_path)) as conn:
                db_row = pd.read_sql_query(
                    "SELECT * FROM daily_prices WHERE date='2024-01-04' AND ticker='NESTLEIND'", conn
                ).iloc[0]
            self.assertAlmostEqual(float(db_row["raw_close"]), 27116.40)
            self.assertEqual(int(db_row["raw_volume"]), 132390)
            self.assertAlmostEqual(float(db_row["adj_factor"]), 10.0)
            self.assertAlmostEqual(float(db_row["close"]), 2711.64, places=4)

            # Verify Section 9 log flags include BE-series provisional gap and ISIN transition
            self.assertTrue((log_df["check"] == "missing_eq_non_eq_series_provisional").any())
            self.assertTrue((log_df["check"] == "isin_change_observed").any())
            self.assertTrue((log_df["check"] == "row_count_coverage_summary").any())

            # Incremental special weekend session ingestion preserves everything and logs weekend session
            pd.DataFrame(
                [
                    {"TradDt": "2024-01-06", "TckrSymb": "NESTLEIND", "SctySrs": "EQ", "OpnPric": 2670.0, "HghPric": 2680.0, "LwPric": 2650.0, "ClsPric": 2665.0, "TtlTradgVol": 100000, "ISIN": "INE239A01024"},
                    {"TradDt": "2024-01-06", "TckrSymb": "MOTHERSON", "SctySrs": "EQ", "OpnPric": 102.0, "HghPric": 103.0, "LwPric": 101.0, "ClsPric": 102.5, "TtlTradgVol": 2000, "ISIN": "INE775A01035"},
                ]
            ).to_csv(raw_dir / "BhavCopy_NSE_CM_0_0_0_20240106_F_0000.csv", index=False)

            adj_inc, log_inc = pb.build_pipeline(
                raw_dir=raw_dir,
                universe_file=universe_csv,
                mapping_file=mappings_csv,
                actions_file=actions_csv,
                sessions_file=sessions_csv,
                sqlite_path=sqlite_path,
                csv_path=csv_path,
                sanity_log_path=log_path,
                incremental=True,
            )
            self.assertEqual(len(adj_inc), 5)
            self.assertTrue(
                ((log_inc["date"] == "2024-01-06") & (log_inc["check"] == "not_a_weekday")).any()
            )

    def test_section9_rejects_bad_ohlc_and_duplicate_date_ticker(self) -> None:
        bad_ohlc = pd.DataFrame(
            [{"date": "2024-01-04", "ticker": "WIPRO", "open": 100.0, "high": 95.0, "low": 90.0, "close": 94.0, "volume": 10}]
        )
        flags: list[dict[str, str]] = []
        cleaned = pb.clean_and_validate_raw_rows(bad_ohlc, flags=flags)
        self.assertTrue(cleaned.empty)
        self.assertEqual(flags[0]["check"], "ohlc_consistency_violation")

        dup_df = pd.DataFrame(
            [
                {"date": "2024-01-04", "ticker": "WIPRO", "open": 100.0, "high": 105.0, "low": 99.0, "close": 102.0, "volume": 10},
                {"date": "2024-01-04", "ticker": "WIPRO", "open": 100.0, "high": 105.0, "low": 99.0, "close": 102.0, "volume": 10},
            ]
        )
        with self.assertRaises(ValueError):
            pb.clean_and_validate_raw_rows(dup_df)

    def test_nse_holiday_reference_integrity_and_calendar_distinctions(self) -> None:
        raw_df = pd.read_csv(pb.HOLIDAYS_FILE)
        holidays, coverage = pb.load_trading_holidays(pb.HOLIDAYS_FILE)
        self.assertEqual(coverage, ("2021-01-01", "2026-12-31"))
        self.assertNotIn("2023-06-28", holidays)
        self.assertIn("2023-06-29", holidays)
        for req in ("2024-01-22", "2024-05-20", "2024-11-20", "2026-01-15"):
            self.assertIn(req, holidays)
            self.assertFalse(holidays[req].muhurat_session)
        for muh in ("2022-10-24", "2024-11-01", "2025-10-21"):
            self.assertIn(muh, holidays)
            self.assertTrue(holidays[muh].muhurat_session)
        for _, row in raw_df.iterrows():
            dt = date.fromisoformat(str(row["date"]).strip())
            self.assertLess(dt.weekday(), 5)
            self.assertEqual(dt.strftime("%A"), str(row["day"]).strip())

        sample = pb._canonicalize_output_df(
            pd.DataFrame(
                [
                    {"date": "2024-03-27", "ticker": "INFY", "raw_ticker": "INFY", "isin": "", "raw_open": 100.0, "raw_high": 105.0, "raw_low": 99.0, "raw_close": 102.0, "raw_volume": 100, "adj_factor": 1.0, "open": 100.0, "high": 105.0, "low": 99.0, "close": 102.0, "volume": 100},
                    {"date": "2024-03-27", "ticker": "TCS", "raw_ticker": "TCS", "isin": "", "raw_open": 200.0, "raw_high": 205.0, "raw_low": 199.0, "raw_close": 202.0, "raw_volume": 200, "adj_factor": 1.0, "open": 200.0, "high": 205.0, "low": 199.0, "close": 202.0, "volume": 200},
                    {"date": "2024-03-30", "ticker": "INFY", "raw_ticker": "INFY", "isin": "", "raw_open": 101.0, "raw_high": 105.0, "raw_low": 99.0, "raw_close": 103.0, "raw_volume": 110, "adj_factor": 1.0, "open": 101.0, "high": 105.0, "low": 99.0, "close": 103.0, "volume": 110},
                    {"date": "2024-03-30", "ticker": "TCS", "raw_ticker": "TCS", "isin": "", "raw_open": 201.0, "raw_high": 205.0, "raw_low": 199.0, "raw_close": 203.0, "raw_volume": 210, "adj_factor": 1.0, "open": 201.0, "high": 205.0, "low": 199.0, "close": 203.0, "volume": 210},
                    {"date": "2024-04-01", "ticker": "INFY", "raw_ticker": "INFY", "isin": "", "raw_open": 102.0, "raw_high": 105.0, "raw_low": 99.0, "raw_close": 104.0, "raw_volume": 120, "adj_factor": 1.0, "open": 102.0, "high": 105.0, "low": 99.0, "close": 104.0, "volume": 120},
                ]
            )
        )
        out_flags = pb.run_section9_sanity_checks(
            sample,
            selected_tickers=["INFY", "TCS"],
            actions=[],
            special_sessions={"2024-03-30": "Special test Saturday"},
            trading_holidays=holidays,
            holiday_coverage=coverage,
        )
        by_pair = {(f["date"], f["check"]) for f in out_flags}
        # 2024-03-28 (Thu) ordinary weekday missing full-market Bhavcopy
        self.assertIn(("2024-03-28", "missing_full_market_bhavcopy_date"), by_pair)
        # 2024-03-29 (Fri) Good Friday verified NSE trading holiday
        self.assertIn(("2024-03-29", "official_nse_trading_holiday"), by_pair)
        # 2024-03-30 (Sat) weekend special trading session
        self.assertIn(("2024-03-30", "not_a_weekday"), by_pair)
        # 2024-04-01 (Mon) TCS missing EQ on an active market date
        self.assertIn(("2024-04-01", "missing_trading_day"), by_pair)

    def test_deterministic_column_order_and_dataframe_equality_across_modes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw_dir = root / "raw"
            raw_dir.mkdir()
            universe_csv = root / "selected_universe.csv"
            mappings_csv = root / "ticker_mappings.csv"
            actions_csv = root / "corporate_actions.csv"
            sessions_csv = root / "special_trading_sessions.csv"
            holidays_csv = root / "nse_trading_holidays.csv"
            sqlite_inc = root / "inc" / "prices.sqlite"
            csv_inc = root / "inc" / "prices.csv"
            log_inc = root / "inc" / "sanity.csv"
            sqlite_full = root / "full" / "prices.sqlite"
            csv_full = root / "full" / "prices.csv"
            log_full = root / "full" / "sanity.csv"

            pd.DataFrame([{"company": "Nestle India", "ticker": "NESTLEIND", "avg_market_cap_crore": 1, "category": "Large Cap"}]).to_csv(universe_csv, index=False)
            pd.DataFrame(columns=["old_ticker", "new_ticker", "effective_date", "mapping_type"]).to_csv(mappings_csv, index=False)
            pd.DataFrame(
                [
                    {
                        "ticker": "NESTLEIND",
                        "ex_date": "2024-01-05",
                        "record_date": "2024-01-05",
                        "action_type": "split",
                        "subject": "Face Value Split Rs 10 to Re 1",
                        "old_fv": 10,
                        "new_fv": 1,
                        "bonus_a": "",
                        "bonus_b": "",
                        "factor": 10,
                        "policy_treatment": "adjust",
                        "source": "NSE",
                        "verified_date": "2026-12-23",
                    }
                ]
            ).to_csv(actions_csv, index=False)
            pd.DataFrame(columns=["date", "reason", "official_circular"]).to_csv(sessions_csv, index=False)
            pd.DataFrame(columns=["date", "day", "description", "holiday_type", "muhurat_session", "circular_ref", "source_url", "retrieval_date"]).to_csv(holidays_csv, index=False)

            pd.DataFrame(
                [{"TradDt": "2024-01-04", "TckrSymb": "NESTLEIND", "SctySrs": "EQ", "OpnPric": 26851.05, "HghPric": 27150.05, "LwPric": 26652.05, "ClsPric": 27116.40, "TtlTradgVol": 132390, "ISIN": "INE239A01016"}]
            ).to_csv(raw_dir / "BhavCopy_NSE_CM_0_0_0_20240104_F_0000.csv", index=False)

            # Seed incremental DB with Day 1
            pb.build_pipeline(
                raw_dir=raw_dir, universe_file=universe_csv, mapping_file=mappings_csv,
                actions_file=actions_csv, sessions_file=sessions_csv, holidays_file=holidays_csv,
                sqlite_path=sqlite_inc, csv_path=csv_inc, sanity_log_path=log_inc,
            )

            # Add Day 2 and update incrementally and via --date
            pd.DataFrame(
                [{"TradDt": "2024-01-05", "TckrSymb": "NESTLEIND", "SctySrs": "EQ", "OpnPric": 2754.0, "HghPric": 2754.0, "LwPric": 2642.45, "ClsPric": 2666.40, "TtlTradgVol": 2577064, "ISIN": "INE239A01024"}]
            ).to_csv(raw_dir / "BhavCopy_NSE_CM_0_0_0_20240105_F_0000.csv", index=False)

            df_inc, _ = pb.build_pipeline(
                raw_dir=raw_dir, universe_file=universe_csv, mapping_file=mappings_csv,
                actions_file=actions_csv, sessions_file=sessions_csv, holidays_file=holidays_csv,
                sqlite_path=sqlite_inc, csv_path=csv_inc, sanity_log_path=log_inc,
                incremental=True,
            )
            df_date, _ = pb.build_pipeline(
                raw_dir=raw_dir, universe_file=universe_csv, mapping_file=mappings_csv,
                actions_file=actions_csv, sessions_file=sessions_csv, holidays_file=holidays_csv,
                sqlite_path=sqlite_inc, csv_path=csv_inc, sanity_log_path=log_inc,
                target_date="2024-01-05",
            )
            df_full, _ = pb.build_pipeline(
                raw_dir=raw_dir, universe_file=universe_csv, mapping_file=mappings_csv,
                actions_file=actions_csv, sessions_file=sessions_csv, holidays_file=holidays_csv,
                sqlite_path=sqlite_full, csv_path=csv_full, sanity_log_path=log_full,
            )

            self.assertEqual(list(df_full.columns), pb.SQLITE_COLUMNS)
            self.assertEqual(list(df_inc.columns), pb.SQLITE_COLUMNS)
            self.assertEqual(list(df_date.columns), pb.SQLITE_COLUMNS)
            self.assertTrue(df_inc.equals(df_full))
            self.assertTrue(df_date.equals(df_full))

    def test_missing_target_date_fails_cleanly_without_modifying_existing_db(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            raw_dir = root / "raw"
            raw_dir.mkdir()
            universe_csv = root / "selected_universe.csv"
            mappings_csv = root / "ticker_mappings.csv"
            actions_csv = root / "corporate_actions.csv"
            sessions_csv = root / "special_trading_sessions.csv"
            holidays_csv = root / "nse_trading_holidays.csv"
            sqlite_path = root / "processed" / "prices.sqlite"
            csv_path = root / "processed" / "prices.csv"
            log_path = root / "logs" / "sanity_flags.csv"

            pd.DataFrame([{"company": "Wipro", "ticker": "WIPRO", "avg_market_cap_crore": 1, "category": "Large Cap"}]).to_csv(universe_csv, index=False)
            pd.DataFrame(columns=["old_ticker", "new_ticker", "effective_date", "mapping_type"]).to_csv(mappings_csv, index=False)
            pd.DataFrame(columns=["ticker", "ex_date", "record_date", "action_type", "subject", "old_fv", "new_fv", "bonus_a", "bonus_b", "factor", "policy_treatment", "source", "verified_date"]).to_csv(actions_csv, index=False)
            pd.DataFrame(columns=["date", "reason", "official_circular"]).to_csv(sessions_csv, index=False)
            pd.DataFrame(columns=["date", "day", "description", "holiday_type", "muhurat_session", "circular_ref", "source_url", "retrieval_date"]).to_csv(holidays_csv, index=False)

            pd.DataFrame(
                [{"TradDt": "2024-01-04", "TckrSymb": "WIPRO", "SctySrs": "EQ", "OpnPric": 450.0, "HghPric": 455.0, "LwPric": 448.0, "ClsPric": 452.0, "TtlTradgVol": 1000, "ISIN": "INE075A01022"}]
            ).to_csv(raw_dir / "BhavCopy_NSE_CM_0_0_0_20240104_F_0000.csv", index=False)

            pb.build_pipeline(
                raw_dir=raw_dir, universe_file=universe_csv, mapping_file=mappings_csv,
                actions_file=actions_csv, sessions_file=sessions_csv, holidays_file=holidays_csv,
                sqlite_path=sqlite_path, csv_path=csv_path, sanity_log_path=log_path,
            )
            csv_before = csv_path.read_bytes()
            with closing(sqlite3.connect(sqlite_path)) as conn:
                rows_before = conn.execute("SELECT * FROM daily_prices ORDER BY date, ticker").fetchall()

            with self.assertRaises(FileNotFoundError):
                pb.build_pipeline(
                    raw_dir=raw_dir, universe_file=universe_csv, mapping_file=mappings_csv,
                    actions_file=actions_csv, sessions_file=sessions_csv, holidays_file=holidays_csv,
                    sqlite_path=sqlite_path, csv_path=csv_path, sanity_log_path=log_path,
                    target_date="2024-01-26",
                )

            stderr_buf = io.StringIO()
            with (
                mock.patch.object(sys, "argv", ["process_bhavcopy.py", "--date", "2024-01-26"]),
                mock.patch.multiple(
                    pb,
                    RAW_DIR=raw_dir,
                    UNIVERSE_FILE=universe_csv,
                    MAPPING_FILE=mappings_csv,
                    CORP_ACTIONS_FILE=actions_csv,
                    SPECIAL_SESSIONS_FILE=sessions_csv,
                    HOLIDAYS_FILE=holidays_csv,
                    SQLITE_FILE=sqlite_path,
                    CSV_FILE=csv_path,
                    SANITY_LOG_FILE=log_path,
                ),
                redirect_stderr(stderr_buf),
            ):
                exit_code = pb.main()

            self.assertEqual(exit_code, 1)
            self.assertIn("2024-01-26", stderr_buf.getvalue())
            self.assertEqual(csv_path.read_bytes(), csv_before)
            with closing(sqlite3.connect(sqlite_path)) as conn:
                rows_after = conn.execute("SELECT * FROM daily_prices ORDER BY date, ticker").fetchall()
            self.assertEqual(rows_after, rows_before)


if __name__ == "__main__":
    unittest.main()
