"""Clean, normalize, adjust, sanity-check, and store NSE Bhavcopy prices."""

from __future__ import annotations

import argparse
from contextlib import closing
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
import re
import sqlite3
import sys

import pandas as pd

# Project folders
DATA_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
LOGS_DIR = DATA_DIR / "logs"
REFERENCE_DIR = DATA_DIR / "reference"

UNIVERSE_FILE = REFERENCE_DIR / "selected_universe.csv"
MAPPING_FILE = REFERENCE_DIR / "ticker_mappings.csv"
CORP_ACTIONS_FILE = REFERENCE_DIR / "corporate_actions.csv"
SPECIAL_SESSIONS_FILE = REFERENCE_DIR / "special_trading_sessions.csv"
HOLIDAYS_FILE = REFERENCE_DIR / "nse_trading_holidays.csv"

SQLITE_FILE = PROCESSED_DIR / "prices.sqlite"
CSV_FILE = PROCESSED_DIR / "prices.csv"
SANITY_LOG_FILE = LOGS_DIR / "sanity_flags.csv"

CONTRACT_1_COLUMNS = ["date", "ticker", "open", "high", "low", "close", "volume"]


@dataclass(frozen=True)
class TickerMappingRule:
    """Single historical symbol-rename rule effective from effective_date."""

    old_ticker: str
    new_ticker: str
    effective_date: str
    mapping_type: str


@dataclass(frozen=True)
class CorporateActionEvent:
    """Verified corporate action entry for split/bonus adjustments or flagging."""

    ticker: str
    ex_date: str
    record_date: str
    action_type: str
    subject: str
    old_fv: float | None
    new_fv: float | None
    bonus_a: int | None
    bonus_b: int | None
    factor: float
    policy_treatment: str


@dataclass(frozen=True)
class TradingHoliday:
    """Verified official NSE CM trading-holiday entry."""

    date: str
    description: str
    holiday_type: str
    muhurat_session: bool
    circular_ref: str


def _parse_optional_float(value: object) -> float | None:
    if pd.isna(value) or str(value).strip() == "":
        return None
    return float(value)


def _parse_optional_int(value: object) -> int | None:
    if pd.isna(value) or str(value).strip() == "":
        return None
    return int(float(value))


def compute_exact_factor(
    action_type: str,
    old_fv: float | None,
    new_fv: float | None,
    bonus_a: int | None,
    bonus_b: int | None,
    raw_factor: float | None,
) -> float:
    """Compute exact split or bonus factor from canonical inputs."""
    if action_type == "split" and old_fv is not None and new_fv is not None:
        if new_fv <= 0 or old_fv <= 0:
            raise ValueError(f"Invalid split face values: {old_fv} -> {new_fv}")
        return old_fv / new_fv
    if action_type == "bonus" and bonus_a is not None and bonus_b is not None:
        if bonus_a < 0 or bonus_b <= 0:
            raise ValueError(f"Invalid bonus ratio: {bonus_a}:{bonus_b}")
        return (bonus_a + bonus_b) / bonus_b
    if raw_factor is not None and raw_factor > 0:
        return float(raw_factor)
    raise ValueError(f"Cannot determine positive factor for action_type={action_type}")


def load_corporate_actions(actions_file: Path = CORP_ACTIONS_FILE) -> list[CorporateActionEvent]:
    """Load corporate action reference table and compute exact adjustment factors."""
    df = pd.read_csv(actions_file)
    required = {"ticker", "ex_date", "action_type", "subject", "factor", "policy_treatment"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns in {actions_file}: {sorted(missing)}")

    events: list[CorporateActionEvent] = []
    for _, row in df.iterrows():
        ex_str = str(row["ex_date"]).strip()
        date.fromisoformat(ex_str)
        rec_raw = row.get("record_date", "")
        rec_str = "" if pd.isna(rec_raw) else str(rec_raw).strip()
        atype = str(row["action_type"]).strip().lower()
        old_fv = _parse_optional_float(row.get("old_fv"))
        new_fv = _parse_optional_float(row.get("new_fv"))
        bonus_a = _parse_optional_int(row.get("bonus_a"))
        bonus_b = _parse_optional_int(row.get("bonus_b"))
        raw_factor = _parse_optional_float(row.get("factor"))
        factor = compute_exact_factor(atype, old_fv, new_fv, bonus_a, bonus_b, raw_factor)

        events.append(
            CorporateActionEvent(
                ticker=str(row["ticker"]).strip(),
                ex_date=ex_str,
                record_date=rec_str,
                action_type=atype,
                subject=str(row["subject"]).strip(),
                old_fv=old_fv,
                new_fv=new_fv,
                bonus_a=bonus_a,
                bonus_b=bonus_b,
                factor=factor,
                policy_treatment=str(row["policy_treatment"]).strip(),
            )
        )
    events.sort(key=lambda e: (e.ticker, e.ex_date, e.action_type))
    return events


def apply_corporate_action_adjustments(
    df: pd.DataFrame,
    actions: list[CorporateActionEvent],
    flags: list[dict[str, str]] | None = None,
) -> pd.DataFrame:
    """Apply cumulative backward split/bonus adjustments while preserving raw OHLCV."""
    out = df.copy()
    raw_cols = ("open", "high", "low", "close", "volume")
    if "raw_open" not in out.columns:
        for col in raw_cols:
            out[f"raw_{col}"] = out[col]

    out["raw_volume"] = out["raw_volume"].round().astype("int64")
    out["adj_factor"] = 1.0

    if out.empty:
        for col in ("open", "high", "low", "close", "volume"):
            out[col] = out[f"raw_{col}"]
        return _canonicalize_output_df(out)

    date_iso = pd.to_datetime(out["date"]).dt.strftime("%Y-%m-%d")
    max_date = str(date_iso.max())
    present_tickers = set(out["ticker"].astype(str).str.strip())

    for ev in actions:
        if ev.ticker not in present_tickers:
            continue
        if ev.policy_treatment == "out_of_window" or ev.ex_date > max_date:
            continue

        if ev.policy_treatment == "flag_unadjusted_provisional":
            if flags is not None:
                flags.append(
                    {
                        "date": ev.ex_date,
                        "ticker": ev.ticker,
                        "check": f"provisional_unadjusted_{ev.action_type}",
                        "action_taken": (
                            f"{ev.subject}; left unadjusted (factor=1.0, provisional pending Member A confirmation)"
                        ),
                    }
                )
            continue

        if ev.policy_treatment != "adjust":
            raise ValueError(f"Unsupported policy_treatment '{ev.policy_treatment}' for {ev.ticker} on {ev.ex_date}")

        mask = (out["ticker"] == ev.ticker) & (date_iso < ev.ex_date)
        if mask.any():
            out.loc[mask, "adj_factor"] = out.loc[mask, "adj_factor"] * ev.factor
            if flags is not None:
                flags.append(
                    {
                        "date": ev.ex_date,
                        "ticker": ev.ticker,
                        "check": f"corporate_action_{ev.action_type}",
                        "action_taken": (
                            f"{ev.subject}; backward factor {ev.factor:.6g} applied to date < {ev.ex_date}"
                        ),
                    }
                )

    for col in ("open", "high", "low", "close"):
        out[col] = (out[f"raw_{col}"] / out["adj_factor"]).round(4)
    out["volume"] = (out["raw_volume"] * out["adj_factor"]).round().astype("int64")
    return _canonicalize_output_df(out)


SQLITE_COLUMNS = [
    "date",
    "ticker",
    "raw_ticker",
    "isin",
    "raw_open",
    "raw_high",
    "raw_low",
    "raw_close",
    "raw_volume",
    "adj_factor",
    "open",
    "high",
    "low",
    "close",
    "volume",
]


def _canonicalize_output_df(df: pd.DataFrame) -> pd.DataFrame:
    """Enforce exact SQLITE_COLUMNS order, row sort, and consistent dtypes."""
    out = df.copy()
    if "raw_ticker" not in out.columns:
        out["raw_ticker"] = out["ticker"]
    if "isin" not in out.columns:
        out["isin"] = ""
    out = out[SQLITE_COLUMNS].copy()
    for col in ("date", "ticker", "raw_ticker", "isin"):
        out[col] = out[col].astype("string").fillna("")
    for col in ("raw_open", "raw_high", "raw_low", "raw_close", "adj_factor", "open", "high", "low", "close"):
        out[col] = out[col].astype("float64")
    for col in ("raw_volume", "volume"):
        out[col] = out[col].astype("int64")
    return out.sort_values(["date", "ticker"]).reset_index(drop=True)


def load_selected_tickers(universe_file: Path = UNIVERSE_FILE) -> list[str]:
    """Load sorted list of selected universe tickers."""
    universe = pd.read_csv(universe_file)
    return sorted(universe["ticker"].astype(str).str.strip().unique())


def load_special_trading_sessions(sessions_file: Path = SPECIAL_SESSIONS_FILE) -> dict[str, str]:
    """Load special weekend NSE trading sessions mapped by YYYY-MM-DD -> reason."""
    if not sessions_file.is_file():
        return {}
    df = pd.read_csv(sessions_file)
    if "date" not in df.columns:
        return {}
    reasons = df["reason"] if "reason" in df.columns else pd.Series("Special session", index=df.index)
    return {
        str(d).strip(): str(r).strip()
        for d, r in zip(df["date"], reasons)
        if str(d).strip()
    }


def load_trading_holidays(
    holidays_file: Path = HOLIDAYS_FILE,
) -> tuple[dict[str, TradingHoliday], tuple[str, str] | None]:
    """Load official NSE weekday trading holidays and return (by_date, (start, end))."""
    if not holidays_file.is_file():
        return {}, None
    df = pd.read_csv(holidays_file)
    if df.empty or "date" not in df.columns:
        return {}, None

    holidays: dict[str, TradingHoliday] = {}
    years: list[int] = []
    for _, row in df.iterrows():
        d_str = str(row["date"]).strip()
        if not d_str:
            continue
        dt = date.fromisoformat(d_str)
        years.append(dt.year)
        h_type = str(row.get("holiday_type", "weekday_closed")).strip() or "weekday_closed"
        muhurat_raw = str(row.get("muhurat_session", "False")).strip().lower()
        is_muhurat = muhurat_raw in {"true", "1", "yes"} or h_type == "weekday_muhurat_session"
        holidays[d_str] = TradingHoliday(
            date=d_str,
            description=str(row.get("description", "NSE trading holiday")).strip(),
            holiday_type=h_type,
            muhurat_session=is_muhurat,
            circular_ref=str(row.get("circular_ref", "")).strip(),
        )
    if not years:
        return {}, None
    return holidays, (f"{min(years)}-01-01", f"{max(years)}-12-31")


def clean_and_validate_raw_rows(
    df: pd.DataFrame,
    flags: list[dict[str, str]] | None = None,
) -> pd.DataFrame:
    """Drop invalid/incomplete OHLCV rows, verify OHLC bounds, and enforce uniqueness."""
    out = df.copy()
    if out.empty:
        return out

    if "raw_ticker" not in out.columns:
        out["raw_ticker"] = out["ticker"]
    if "isin" not in out.columns:
        out["isin"] = ""
    out["isin"] = out["isin"].astype("string").fillna("").str.strip()

    na_mask = out[["date", "ticker", "open", "high", "low", "close", "volume"]].isna().any(axis=1)
    if na_mask.any():
        if flags is not None:
            for _, r in out[na_mask].iterrows():
                flags.append(
                    {
                        "date": str(r.get("date", "")),
                        "ticker": str(r.get("ticker", "")),
                        "check": "invalid_or_missing_field",
                        "action_taken": "row dropped during raw parsing",
                    }
                )
        out = out[~na_mask].copy()

    pos_mask = (
        (out["ticker"].astype(str).str.strip() != "")
        & (out["open"] > 0)
        & (out["high"] > 0)
        & (out["low"] > 0)
        & (out["close"] > 0)
        & (out["volume"] >= 0)
    )
    if (~pos_mask).any():
        if flags is not None:
            for _, r in out[~pos_mask].iterrows():
                flags.append(
                    {
                        "date": str(r["date"]),
                        "ticker": str(r["ticker"]),
                        "check": "non_positive_price_or_negative_volume",
                        "action_taken": "row dropped during cleaning",
                    }
                )
        out = out[pos_mask].copy()

    ohlc_mask = (
        (out["high"] >= out["low"])
        & (out["high"] >= out["open"])
        & (out["high"] >= out["close"])
        & (out["low"] <= out["open"])
        & (out["low"] <= out["close"])
    )
    if (~ohlc_mask).any():
        if flags is not None:
            for _, r in out[~ohlc_mask].iterrows():
                flags.append(
                    {
                        "date": str(r["date"]),
                        "ticker": str(r["ticker"]),
                        "check": "ohlc_consistency_violation",
                        "action_taken": "row dropped during cleaning",
                    }
                )
        out = out[ohlc_mask].copy()

    dup_mask = out.duplicated(subset=["date", "ticker"], keep=False)
    if dup_mask.any():
        sample = out.loc[dup_mask, ["date", "ticker"]].head(5).to_dict("records")
        raise ValueError(f"Found {int(dup_mask.sum())} duplicate (date, ticker) rows: {sample}")

    return out.sort_values(["date", "ticker"]).reset_index(drop=True)


def save_prices_sqlite(df: pd.DataFrame, sqlite_path: Path = SQLITE_FILE) -> None:
    """Persist cleaned raw and adjusted prices to SQLite cleanly."""
    sqlite_path.parent.mkdir(parents=True, exist_ok=True)
    ordered = df[SQLITE_COLUMNS].sort_values(["date", "ticker"]).reset_index(drop=True)

    with closing(sqlite3.connect(sqlite_path)) as conn:
        conn.execute("DROP TABLE IF EXISTS daily_prices")
        conn.execute(
            """
            CREATE TABLE daily_prices (
                date TEXT NOT NULL,
                ticker TEXT NOT NULL,
                raw_ticker TEXT NOT NULL,
                isin TEXT NOT NULL,
                raw_open REAL NOT NULL,
                raw_high REAL NOT NULL,
                raw_low REAL NOT NULL,
                raw_close REAL NOT NULL,
                raw_volume INTEGER NOT NULL,
                adj_factor REAL NOT NULL,
                open REAL NOT NULL,
                high REAL NOT NULL,
                low REAL NOT NULL,
                close REAL NOT NULL,
                volume INTEGER NOT NULL,
                PRIMARY KEY (date, ticker)
            )
            """
        )
        ordered.to_sql("daily_prices", conn, if_exists="append", index=False)
        conn.execute("CREATE INDEX idx_daily_prices_ticker_date ON daily_prices (ticker, date)")
        conn.commit()


def load_raw_from_sqlite(sqlite_path: Path = SQLITE_FILE) -> pd.DataFrame:
    """Load stored raw OHLCV records from SQLite for incremental recomputation."""
    if not sqlite_path.is_file():
        return pd.DataFrame()
    with closing(sqlite3.connect(sqlite_path)) as conn:
        df = pd.read_sql_query(
            """
            SELECT date, ticker, raw_ticker, isin,
                   raw_open AS open, raw_high AS high,
                   raw_low AS low, raw_close AS close,
                   raw_volume AS volume
            FROM daily_prices
            ORDER BY date, ticker
            """,
            conn,
        )
    return df


def export_contract1_csv(
    sqlite_path: Path | None = None,
    csv_path: Path | None = None,
) -> pd.DataFrame:
    """Export adjusted Contract 1 (7-column) prices.csv from SQLite."""
    sqlite_path = SQLITE_FILE if sqlite_path is None else sqlite_path
    csv_path = CSV_FILE if csv_path is None else csv_path
    if not sqlite_path.is_file():
        raise FileNotFoundError(f"SQLite price database not found: {sqlite_path}")
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(sqlite_path)) as conn:
        contract_df = pd.read_sql_query(
            """
            SELECT date, ticker, open, high, low, close, volume
            FROM daily_prices
            ORDER BY date, ticker
            """,
            conn,
        )
    contract_df.to_csv(csv_path, index=False)
    return contract_df


def run_section9_sanity_checks(
    df: pd.DataFrame,
    selected_tickers: list[str],
    actions: list[CorporateActionEvent],
    special_sessions: dict[str, str] | None = None,
    flags: list[dict[str, str]] | None = None,
    non_eq_index: dict[tuple[str, str], set[str]] | None = None,
    trading_holidays: dict[str, TradingHoliday] | None = None,
    holiday_coverage: tuple[str, str] | None = None,
) -> list[dict[str, str]]:
    """Run all Section 9 checks on the adjusted dataset and return structured flags."""
    out_flags: list[dict[str, str]] = list(flags) if flags is not None else []
    if df.empty:
        out_flags.append(
            {
                "date": "",
                "ticker": "ALL",
                "check": "dataset_empty",
                "action_taken": "no rows available after processing",
            }
        )
        return out_flags

    # 1. Final numeric & OHLC invariants check (zero violations permitted)
    bad_prices = (df[["open", "high", "low", "close"]] <= 0).any(axis=1) | (df["volume"] < 0)
    bad_ohlc = (
        (df["high"] < df["low"])
        | (df["high"] < df["open"])
        | (df["high"] < df["close"])
        | (df["low"] > df["open"])
        | (df["low"] > df["close"])
    )
    if bad_prices.any() or bad_ohlc.any():
        raise ValueError(
            f"Adjusted dataset failed OHLC/positivity invariant: "
            f"bad_prices={int(bad_prices.sum())}, bad_ohlc={int(bad_ohlc.sum())}"
        )

    dups = df.duplicated(subset=["date", "ticker"]).sum()
    if dups > 0:
        raise ValueError(f"Duplicate (date, ticker) rows found after processing: {int(dups)}")

    # 2. Trading-day calendar, official NSE holidays, special weekend sessions & missing market days
    special = special_sessions or {}
    holidays = trading_holidays or {}
    all_dates = sorted(df["date"].astype(str).unique())
    all_dates_set = set(all_dates)
    for d_str in all_dates:
        dt = date.fromisoformat(d_str)
        if dt.weekday() >= 5:
            if d_str in special:
                out_flags.append(
                    {
                        "date": d_str,
                        "ticker": "ALL",
                        "check": "not_a_weekday",
                        "action_taken": f"special weekend session ({special[d_str]}); rows kept",
                    }
                )
            else:
                out_flags.append(
                    {
                        "date": d_str,
                        "ticker": "ALL",
                        "check": "unexpected_weekend_date",
                        "action_taken": "not in special_trading_sessions.csv; review required",
                    }
                )
        elif d_str in holidays:
            hol = holidays[d_str]
            if hol.muhurat_session:
                out_flags.append(
                    {
                        "date": d_str,
                        "ticker": "ALL",
                        "check": "official_holiday_muhurat_session",
                        "action_taken": (
                            f"official NSE holiday with live Muhurat Trading session "
                            f"({hol.description}; {hol.circular_ref}); rows kept"
                        ),
                    }
                )
            else:
                out_flags.append(
                    {
                        "date": d_str,
                        "ticker": "ALL",
                        "check": "unexpected_holiday_trading_date",
                        "action_taken": (
                            f"Bhavcopy present on official closed NSE holiday "
                            f"({hol.description}; {hol.circular_ref}); review required"
                        ),
                    }
                )

    cur_dt = date.fromisoformat(all_dates[0])
    end_dt = date.fromisoformat(all_dates[-1])
    while cur_dt <= end_dt:
        if cur_dt.weekday() < 5:
            d_str = cur_dt.isoformat()
            if d_str not in all_dates_set:
                if d_str in holidays:
                    hol = holidays[d_str]
                    if hol.muhurat_session:
                        out_flags.append(
                            {
                                "date": d_str,
                                "ticker": "ALL",
                                "check": "missing_full_market_bhavcopy_date",
                                "action_taken": (
                                    f"expected live Muhurat Trading Bhavcopy missing "
                                    f"({hol.description}; {hol.circular_ref}); review required"
                                ),
                            }
                        )
                    else:
                        out_flags.append(
                            {
                                "date": d_str,
                                "ticker": "ALL",
                                "check": "official_nse_trading_holiday",
                                "action_taken": (
                                    f"official NSE trading holiday ({hol.description}; "
                                    f"{hol.circular_ref}); expected no Bhavcopy"
                                ),
                            }
                        )
                elif holiday_coverage is not None and holiday_coverage[0] <= d_str <= holiday_coverage[1]:
                    out_flags.append(
                        {
                            "date": d_str,
                            "ticker": "ALL",
                            "check": "missing_full_market_bhavcopy_date",
                            "action_taken": (
                                "ordinary weekday missing full-market Bhavcopy "
                                "(not an official NSE holiday); review required"
                            ),
                        }
                    )
                else:
                    out_flags.append(
                        {
                            "date": d_str,
                            "ticker": "ALL",
                            "check": "unverified_calendar_missing_weekday",
                            "action_taken": (
                                "weekday missing Bhavcopy outside verified NSE holiday "
                                "calendar coverage; calendar check incomplete"
                            ),
                        }
                    )
        cur_dt += timedelta(days=1)

    # 3. Missing trading days per stock
    global_min = all_dates[0]
    non_eq = non_eq_index or {}
    for sym in selected_tickers:
        sym_rows = df[df["ticker"] == sym]
        if sym_rows.empty:
            out_flags.append(
                {
                    "date": global_min,
                    "ticker": sym,
                    "check": "missing_ticker",
                    "action_taken": "zero EQ rows present in dataset",
                }
            )
            continue
        sym_dates = set(sym_rows["date"].astype(str))
        sym_first = min(sym_dates)
        if sym_first > global_min:
            out_flags.append(
                {
                    "date": sym_first,
                    "ticker": sym,
                    "check": "listed_or_active_after_start",
                    "action_taken": f"first EQ date {sym_first} > window start {global_min}; no backfill",
                }
            )
        expected_sym_dates = {d for d in all_dates_set if d >= sym_first}
        for miss_d in sorted(expected_sym_dates - sym_dates):
            raw_syms = set(sym_rows["raw_ticker"].astype(str).unique()) | {sym}
            other_series: set[str] = set()
            for rs in raw_syms:
                other_series |= non_eq.get((miss_d, rs), set())
            if other_series:
                series_txt = "/".join(sorted(other_series))
                out_flags.append(
                    {
                        "date": miss_d,
                        "ticker": sym,
                        "check": "missing_eq_non_eq_series_provisional",
                        "action_taken": (
                            f"raw series={series_txt} excluded by EQ-only policy "
                            "(provisional pending Member A confirmation); no forward-fill"
                        ),
                    }
                )
            else:
                out_flags.append(
                    {
                        "date": miss_d,
                        "ticker": sym,
                        "check": "missing_trading_day",
                        "action_taken": "missing from EQ Bhavcopy (halt/suspension/holiday gap); no forward-fill",
                    }
                )

    # 4. Post-adjustment +/-20% daily close moves
    action_lookup = {(e.ticker, e.ex_date): e for e in actions}
    ordered = df.sort_values(["ticker", "date"]).copy()
    ordered["prev_close"] = ordered.groupby("ticker")["close"].shift(1)
    ordered["adj_ret"] = ordered["close"] / ordered["prev_close"] - 1.0
    big_moves = ordered[ordered["adj_ret"].abs() >= 0.20]
    for _, r in big_moves.iterrows():
        t_val = str(r["ticker"])
        d_val = str(r["date"])
        pct = float(r["adj_ret"]) * 100.0
        ev = action_lookup.get((t_val, d_val))
        if ev is not None:
            note = f"{ev.subject}; policy={ev.policy_treatment} (return {pct:+.2f}%)"
        else:
            note = f"post-adjustment move {pct:+.2f}% kept (no split/bonus on date)"
        out_flags.append(
            {
                "date": d_val,
                "ticker": t_val,
                "check": "move_beyond_20pct",
                "action_taken": note,
            }
        )

    # 5. ISIN transitions audit
    if "isin" in df.columns:
        for sym in selected_tickers:
            isins = sorted({i for i in df.loc[df["ticker"] == sym, "isin"].astype(str) if i})
            if len(isins) > 1:
                has_event = any(e.ticker == sym for e in actions)
                note = f"multiple ISINs observed ({', '.join(isins)})"
                out_flags.append(
                    {
                        "date": global_min,
                        "ticker": sym,
                        "check": "isin_change_observed" if has_event else "isin_change_unexpected",
                        "action_taken": note + (" alongside corporate action; series preserved by ticker" if has_event else "; review required"),
                    }
                )

    # 6. Coverage summary row
    max_possible = len(selected_tickers) * len(all_dates)
    out_flags.append(
        {
            "date": all_dates[-1],
            "ticker": "ALL",
            "check": "row_count_coverage_summary",
            "action_taken": (
                f"observed={len(df)} EQ rows across {df['ticker'].nunique()} stocks x "
                f"{len(all_dates)} dates (theoretical max={max_possible})"
            ),
        }
    )

    return out_flags


def write_sanity_log(flags: list[dict[str, str]], log_path: Path = SANITY_LOG_FILE) -> pd.DataFrame:
    """Write structured Section 9 sanity flags to CSV."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    cols = ["date", "ticker", "check", "action_taken"]
    log_df = pd.DataFrame(flags, columns=cols)
    if not log_df.empty:
        log_df = log_df.sort_values(["date", "ticker", "check"]).reset_index(drop=True)
    log_df.to_csv(log_path, index=False)
    return log_df


def _extract_non_eq_index(
    csv_files: list[Path],
    candidate_symbols: set[str],
) -> dict[tuple[str, str], set[str]]:
    """Collect (date, symbol) -> {SERIES...} for non-EQ rows to classify BE/halt gaps."""
    index: dict[tuple[str, str], set[str]] = {}
    for fp in csv_files:
        raw_df = pd.read_csv(fp, low_memory=False)
        if "TradDt" in raw_df.columns:
            sym_col, srs_col, dt_col, dt_fmt = "TckrSymb", "SctySrs", "TradDt", None
        elif "TIMESTAMP" in raw_df.columns:
            sym_col, srs_col, dt_col, dt_fmt = "SYMBOL", "SERIES", "TIMESTAMP", "%d-%b-%Y"
        else:
            continue
        sub = raw_df[
            raw_df[sym_col].astype(str).str.strip().isin(candidate_symbols)
            & (raw_df[srs_col].astype(str).str.strip() != "EQ")
        ]
        if sub.empty:
            continue
        dates = pd.to_datetime(sub[dt_col], format=dt_fmt, errors="coerce").dt.strftime("%Y-%m-%d")
        for d_val, sym_val, srs_val in zip(dates, sub[sym_col], sub[srs_col]):
            if pd.isna(d_val):
                continue
            key = (str(d_val), str(sym_val).strip())
            index.setdefault(key, set()).add(str(srs_val).strip())
    return index


def build_pipeline(
    raw_dir: Path | None = None,
    universe_file: Path | None = None,
    mapping_file: Path | None = None,
    actions_file: Path | None = None,
    sessions_file: Path | None = None,
    holidays_file: Path | None = None,
    sqlite_path: Path | None = None,
    csv_path: Path | None = None,
    sanity_log_path: Path | None = None,
    incremental: bool = False,
    target_date: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run full or incremental NSE Bhavcopy processing pipeline."""
    raw_dir = RAW_DIR if raw_dir is None else raw_dir
    universe_file = UNIVERSE_FILE if universe_file is None else universe_file
    mapping_file = MAPPING_FILE if mapping_file is None else mapping_file
    actions_file = CORP_ACTIONS_FILE if actions_file is None else actions_file
    sessions_file = SPECIAL_SESSIONS_FILE if sessions_file is None else sessions_file
    holidays_file = HOLIDAYS_FILE if holidays_file is None else holidays_file
    sqlite_path = SQLITE_FILE if sqlite_path is None else sqlite_path
    csv_path = CSV_FILE if csv_path is None else csv_path
    sanity_log_path = SANITY_LOG_FILE if sanity_log_path is None else sanity_log_path
    csv_files = sorted(raw_dir.glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No CSV files found in {raw_dir}")

    selected_tickers = load_selected_tickers(universe_file)
    selected_set = set(selected_tickers)
    rules = load_ticker_mappings(mapping_file)
    actions = load_corporate_actions(actions_file)
    special_sessions = load_special_trading_sessions(sessions_file)
    trading_holidays, holiday_coverage = load_trading_holidays(holidays_file)
    candidate_symbols = selected_set | {r.old_ticker for r in rules}

    flags: list[dict[str, str]] = []
    existing_raw = load_raw_from_sqlite(sqlite_path) if (incremental or target_date) else pd.DataFrame()
    existing_dates = set(existing_raw["date"].astype(str).unique()) if not existing_raw.empty else set()

    new_frames: list[pd.DataFrame] = []
    parsed_files: list[Path] = []
    for fp in csv_files:
        parsed = parse_bhavcopy_file(fp, series_filter="EQ")
        if parsed.empty:
            continue
        file_dates = set(parsed["date"].dropna().astype(str).unique())
        if target_date and target_date not in file_dates:
            continue
        if incremental and not target_date and file_dates.issubset(existing_dates):
            continue
        parsed_files.append(fp)
        mapped = apply_date_aware_ticker_mapping(parsed, rules, flags=flags)
        filtered = mapped[mapped["ticker"].isin(selected_set)].copy()
        cleaned = clean_and_validate_raw_rows(filtered, flags=flags)
        new_frames.append(cleaned)

    if target_date and not new_frames:
        raise FileNotFoundError(
            f"No raw Bhavcopy data found for target date {target_date} in {raw_dir}"
        )

    if existing_raw.empty and not new_frames:
        raise ValueError("No valid EQ rows produced from raw files.")

    frames_to_combine = []
    if not existing_raw.empty:
        if target_date:
            existing_raw = existing_raw[existing_raw["date"] != target_date].copy()
        frames_to_combine.append(existing_raw)
    frames_to_combine.extend(new_frames)

    combined_raw = pd.concat(frames_to_combine, ignore_index=True)
    combined_raw = clean_and_validate_raw_rows(combined_raw, flags=flags)
    adjusted_df = apply_corporate_action_adjustments(combined_raw, actions, flags=flags)

    non_eq_index = _extract_non_eq_index(csv_files, candidate_symbols)
    all_flags = run_section9_sanity_checks(
        adjusted_df,
        selected_tickers=selected_tickers,
        actions=actions,
        special_sessions=special_sessions,
        flags=flags,
        non_eq_index=non_eq_index,
        trading_holidays=trading_holidays,
        holiday_coverage=holiday_coverage,
    )

    save_prices_sqlite(adjusted_df, sqlite_path)
    export_contract1_csv(sqlite_path, csv_path)
    log_df = write_sanity_log(all_flags, sanity_log_path)
    return adjusted_df, log_df


_BHAVCOPY_SPECS = (
    (
        "TradDt",
        None,
        {
            "date": "TradDt",
            "ticker": "TckrSymb",
            "series": "SctySrs",
            "open": "OpnPric",
            "high": "HghPric",
            "low": "LwPric",
            "close": "ClsPric",
            "volume": "TtlTradgVol",
        },
        "UDiFF",
    ),
    (
        "TIMESTAMP",
        "%d-%b-%Y",
        {
            "date": "TIMESTAMP",
            "ticker": "SYMBOL",
            "series": "SERIES",
            "open": "OPEN",
            "high": "HIGH",
            "low": "LOW",
            "close": "CLOSE",
            "volume": "TOTTRDQTY",
        },
        "old-format",
    ),
)


def load_ticker_mappings(mapping_file: Path = MAPPING_FILE) -> list[TickerMappingRule]:
    """Load and validate effective-date ticker rename rules."""
    df = pd.read_csv(mapping_file)
    required_fields = ("old_ticker", "new_ticker", "effective_date", "mapping_type")
    missing = set(required_fields) - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns in {mapping_file}: {sorted(missing)}")

    rules: list[TickerMappingRule] = []
    seen_old_tickers: set[str] = set()

    for idx, row in df.iterrows():
        row_num = idx + 2
        cleaned: dict[str, str] = {}
        for field in required_fields:
            raw_val = row[field]
            if pd.isna(raw_val):
                raise ValueError(
                    f"Invalid ticker mapping row {row_num} in {mapping_file}: "
                    f"required field '{field}' is missing/NaN"
                )
            val_str = str(raw_val).strip()
            if not val_str:
                raise ValueError(
                    f"Invalid ticker mapping row {row_num} in {mapping_file}: "
                    f"required field '{field}' is empty"
                )
            cleaned[field] = val_str

        old_t = cleaned["old_ticker"]
        new_t = cleaned["new_ticker"]
        m_type = cleaned["mapping_type"]

        try:
            eff_str = _validate_iso_date(cleaned["effective_date"])
        except ValueError as exc:
            raise ValueError(
                f"Invalid effective_date for ticker mapping '{old_t} -> {new_t}' "
                f"(row {row_num} in {mapping_file}): {exc}"
            ) from exc

        if old_t == new_t:
            raise ValueError(
                f"Self-mapping is not allowed for '{old_t} -> {new_t}' "
                f"(row {row_num} in {mapping_file})"
            )

        if old_t in seen_old_tickers:
            raise ValueError(
                f"Duplicate old_ticker '{old_t}' in {mapping_file} "
                f"(row {row_num}: '{old_t} -> {new_t}')"
            )
        seen_old_tickers.add(old_t)

        rules.append(
            TickerMappingRule(
                old_ticker=old_t,
                new_ticker=new_t,
                effective_date=eff_str,
                mapping_type=m_type,
            )
        )

    old_tickers = {r.old_ticker for r in rules}
    new_tickers = {r.new_ticker for r in rules}
    chained = sorted(old_tickers & new_tickers)
    if chained:
        involved = ", ".join(
            f"{r.old_ticker} -> {r.new_ticker}"
            for r in rules
            if r.old_ticker in chained or r.new_ticker in chained
        )
        raise ValueError(
            f"Chained ticker mappings are not allowed in {mapping_file}: "
            f"{chained} appears as both old_ticker and new_ticker ({involved})"
        )

    rules.sort(key=lambda r: (r.effective_date, r.old_ticker))
    return rules


def apply_date_aware_ticker_mapping(
    df: pd.DataFrame,
    rules: list[TickerMappingRule],
    flags: list[dict[str, str]] | None = None,
) -> pd.DataFrame:
    """Map old_ticker -> new_ticker strictly for date < effective_date.

    Prevents post-effective-date reuse of old_ticker from corrupting new_ticker,
    and preserves the original symbol in 'raw_ticker'.
    """
    out = df.copy()
    if "raw_ticker" not in out.columns:
        out["raw_ticker"] = out["ticker"].astype("string").str.strip()
    out["ticker"] = out["ticker"].astype("string").str.strip()

    if out.empty:
        return out

    date_iso = pd.to_datetime(out["date"]).dt.strftime("%Y-%m-%d")

    for rule in rules:
        is_old = out["ticker"] == rule.old_ticker
        if not is_old.any():
            continue

        pre_mask = is_old & (date_iso < rule.effective_date)
        reuse_mask = is_old & (date_iso >= rule.effective_date)

        if pre_mask.any():
            out.loc[pre_mask, "ticker"] = rule.new_ticker

        if reuse_mask.any() and flags is not None:
            for d_val in sorted(date_iso[reuse_mask].unique()):
                flags.append(
                    {
                        "date": d_val,
                        "ticker": rule.old_ticker,
                        "check": "post_effective_date_old_ticker",
                        "action_taken": (
                            f"kept unmapped on/after {rule.effective_date}; "
                            f"prevented reuse corruption into {rule.new_ticker}"
                        ),
                    }
                )

    return out


def parse_bhavcopy_file(input_file: Path, series_filter: str = "EQ") -> pd.DataFrame:
    """Parse one old-format or UDiFF NSE Bhavcopy CSV into normalized raw columns."""
    df = pd.read_csv(input_file, low_memory=False)
    for sentinel, dt_fmt, cols, label in _BHAVCOPY_SPECS:
        if sentinel not in df.columns:
            continue
        missing = [c for c in cols.values() if c not in df.columns]
        if missing:
            raise ValueError(f"Missing {label} columns in {input_file.name}: {missing}")
        if series_filter:
            df = df[df[cols["series"]].astype(str).str.strip() == series_filter].copy()
        isin_series = (
            df["ISIN"].astype("string").str.strip().fillna("")
            if "ISIN" in df.columns
            else pd.Series("", index=df.index, dtype="string")
        )
        out = pd.DataFrame(
            {
                "date": pd.to_datetime(df[cols["date"]], format=dt_fmt, errors="coerce").dt.strftime("%Y-%m-%d"),
                "ticker": df[cols["ticker"]].astype("string").str.strip(),
                "isin": isin_series,
                "open": pd.to_numeric(df[cols["open"]], errors="coerce"),
                "high": pd.to_numeric(df[cols["high"]], errors="coerce"),
                "low": pd.to_numeric(df[cols["low"]], errors="coerce"),
                "close": pd.to_numeric(df[cols["close"]], errors="coerce"),
                "volume": pd.to_numeric(df[cols["volume"]], errors="coerce"),
            }
        )
        return out.reset_index(drop=True)

    raise ValueError(f"Unrecognised NSE format in {input_file.name}")


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="Process NSE Bhavcopies into adjusted SQLite + Contract 1 CSV.")
    parser.add_argument("--incremental", action="store_true", help="Ingest only new raw Bhavcopy dates not yet in SQLite.")
    parser.add_argument("--date", type=str, default=None, help="Ingest/refresh a single YYYY-MM-DD trading date incrementally.")
    parser.add_argument("--export-only", action="store_true", help="Re-export Contract 1 CSV from existing SQLite database.")
    return parser.parse_args()


def _validate_iso_date(date_str: str) -> str:
    """Validate strict YYYY-MM-DD calendar date format."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_str):
        raise ValueError(f"Invalid date '{date_str}'; expected YYYY-MM-DD")
    try:
        date.fromisoformat(date_str)
    except ValueError as exc:
        raise ValueError(f"Invalid date '{date_str}'; expected YYYY-MM-DD") from exc
    return date_str


def main() -> int:
    """CLI entrypoint."""
    args = parse_args()
    try:
        if args.date is not None:
            _validate_iso_date(args.date)
        if args.export_only:
            contract_df = export_contract1_csv()
            print(f"Exported {len(contract_df)} rows to {CSV_FILE} from {SQLITE_FILE}")
            return 0
        adjusted_df, log_df = build_pipeline(incremental=args.incremental, target_date=args.date)
    except (FileNotFoundError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"Processing complete! SQLite: {SQLITE_FILE} | CSV: {CSV_FILE}")
    print(f"Valid EQ rows: {len(adjusted_df)} | Unique tickers: {adjusted_df['ticker'].nunique()} | Dates: {adjusted_df['date'].nunique()}")
    print(f"Sanity log entries: {len(log_df)} saved to {SANITY_LOG_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
