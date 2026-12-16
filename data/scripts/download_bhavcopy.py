"""Automated sequential downloader for historical NSE Bhavcopy archives."""

import argparse
import csv
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import shutil
import tempfile
import time
import zipfile

import requests

# Project folders
DATA_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = DATA_DIR / "raw"
LOGS_DIR = DATA_DIR / "logs"
TMP_ROOT = LOGS_DIR / "tmp"
LOG_FILE = LOGS_DIR / "download_log.csv"

# NSE archive URL patterns and format transition date
UDIFF_START_DATE = date(2024, 7, 8)
OLD_URL_TEMPLATE = (
    "https://nsearchives.nseindia.com/content/historical/EQUITIES/"
    "{year}/{month}/cm{day:02d}{month}{year}bhav.csv.zip"
)
UDIFF_URL_TEMPLATE = (
    "https://nsearchives.nseindia.com/content/cm/"
    "BhavCopy_NSE_CM_0_0_0_{ymd}_F_0000.csv.zip"
)
NSE_HOME_URL = "https://www.nseindia.com/"

MONTH_ABBR = (
    "JAN", "FEB", "MAR", "APR", "MAY", "JUN",
    "JUL", "AUG", "SEP", "OCT", "NOV", "DEC",
)

EXPECTED_COLUMNS_BY_FORMAT = {
    "old_bhavcopy": {"TIMESTAMP", "SYMBOL", "SERIES", "OPEN", "HIGH", "LOW", "CLOSE", "TOTTRDQTY"},
    "udiff": {"TradDt", "TckrSymb", "SctySrs", "OpnPric", "HghPric", "LwPric", "ClsPric", "TtlTradgVol"},
}

LOG_FIELDNAMES = [
    "timestamp",
    "date",
    "format",
    "zip_filename",
    "url",
    "status",
    "http_status",
    "attempts",
    "error",
]

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/zip,application/octet-stream,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": NSE_HOME_URL,
}


@dataclass(frozen=True)
class DownloadSpec:
    """Resolved filenames and URL for one NSE trading date."""

    target_date: date
    fmt: str
    csv_filename: str
    zip_filename: str
    url: str


@dataclass(frozen=True)
class DownloadRecord:
    """Audit record for one processed date."""

    timestamp: str
    date: str
    format: str
    zip_filename: str
    url: str
    status: str
    http_status: str
    attempts: int
    error: str


def parse_iso_date(value: str) -> date:
    """Parse a YYYY-MM-DD string into a date."""
    try:
        return datetime.strptime(value.strip(), "%Y-%m-%d").date()
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"Invalid date '{value}'. Expected YYYY-MM-DD."
        ) from exc


def subtract_years(anchor: date, years: int) -> date:
    """Subtract whole calendar years while handling Feb 29 safely."""
    try:
        return anchor.replace(year=anchor.year - years)
    except ValueError:
        return anchor.replace(year=anchor.year - years, day=28)


def load_special_dates(
    cli_dates: list[str] | None,
    dates_file: Path | None,
) -> set[date]:
    """Load optional weekend dates with exceptional trading sessions."""
    special: set[date] = set()

    for raw in cli_dates or []:
        for token in raw.split(","):
            token = token.strip().strip('"').strip("'")
            if token:
                special.add(parse_iso_date(token))

    if dates_file is not None:
        if not dates_file.exists():
            raise FileNotFoundError(f"Special dates file not found: {dates_file}")
        with dates_file.open("r", encoding="utf-8-sig", newline="") as handle:
            for row in csv.reader(handle):
                if not row:
                    continue
                first_col = row[0].strip().strip('"').strip("'")
                if (
                    not first_col
                    or first_col.startswith("#")
                    or first_col.lower() == "date"
                ):
                    continue
                special.add(parse_iso_date(first_col))

    return special


def iter_dates(start_date: date, end_date: date):
    """Yield calendar dates sequentially from start_date to end_date inclusive."""
    current = start_date
    while current <= end_date:
        yield current
        current += timedelta(days=1)


def build_download_spec(target_date: date) -> DownloadSpec:
    """Select old Bhavcopy or new UDiFF archive details for a date."""
    if target_date < UDIFF_START_DATE:
        month = MONTH_ABBR[target_date.month - 1]
        csv_filename = f"cm{target_date.day:02d}{month}{target_date.year}bhav.csv"
        zip_filename = f"{csv_filename}.zip"
        url = OLD_URL_TEMPLATE.format(
            year=target_date.year,
            month=month,
            day=target_date.day,
        )
        fmt = "old_bhavcopy"
    else:
        ymd = target_date.strftime("%Y%m%d")
        csv_filename = f"BhavCopy_NSE_CM_0_0_0_{ymd}_F_0000.csv"
        zip_filename = f"{csv_filename}.zip"
        url = UDIFF_URL_TEMPLATE.format(ymd=ymd)
        fmt = "udiff"

    return DownloadSpec(
        target_date=target_date,
        fmt=fmt,
        csv_filename=csv_filename,
        zip_filename=zip_filename,
        url=url,
    )


def create_session() -> requests.Session:
    """Create a requests session configured with browser-like headers."""
    session = requests.Session()
    session.headers.update(DEFAULT_HEADERS)
    return session


def refresh_session(session: requests.Session, timeout: int) -> None:
    """Visit NSE homepage to refresh session cookies after a 403/soft-block."""
    try:
        session.get(NSE_HOME_URL, timeout=timeout)
    except requests.RequestException:
        pass


def validate_zip(zip_path: Path, expected_csv_name: str) -> str:
    """Verify ZIP integrity and return the safe internal member name."""
    if not zip_path.exists() or zip_path.stat().st_size == 0:
        raise ValueError("ZIP file is missing or empty")

    with zipfile.ZipFile(zip_path, "r") as zf:
        bad_member = zf.testzip()
        if bad_member is not None:
            raise ValueError(f"Corrupt ZIP member: {bad_member}")

        members = zf.namelist()
        if not members:
            raise ValueError("ZIP archive is empty")

        # Match exact filename or basename without allowing path traversal
        for member in members:
            member_path = Path(member)
            if member_path.is_absolute() or ".." in member_path.parts:
                raise ValueError(f"Unsafe ZIP member path: {member}")
            if member_path.name == expected_csv_name:
                return member

        raise ValueError(
            f"Expected '{expected_csv_name}' inside ZIP, found: {members}"
        )


def validate_extracted_csv(csv_path: Path, fmt: str) -> None:
    """Verify the extracted CSV is non-empty, has expected columns, and has rows."""
    if not csv_path.exists() or csv_path.stat().st_size == 0:
        raise ValueError("Extracted CSV is missing or empty")

    expected_cols = EXPECTED_COLUMNS_BY_FORMAT[fmt]
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if not header:
            raise ValueError("Extracted CSV has no header row")

        header_cols = {col.strip() for col in header}
        missing_cols = sorted(expected_cols - header_cols)
        if missing_cols:
            raise ValueError(f"CSV missing expected columns: {missing_cols}")

        first_row = next(reader, None)
        if not first_row:
            raise ValueError("Extracted CSV has header only and no data rows")


def extract_and_validate_csv(
    zip_path: Path,
    member_name: str,
    fmt: str,
    temp_dir: Path,
    dest_csv_path: Path,
) -> Path:
    """Extract CSV to temp_dir, validate it, and return the validated temp path."""
    temp_csv_path = temp_dir / dest_csv_path.name
    with zipfile.ZipFile(zip_path, "r") as zf:
        with zf.open(member_name, "r") as src, temp_csv_path.open("wb") as dst:
            shutil.copyfileobj(src, dst)

    validate_extracted_csv(temp_csv_path, fmt)
    return temp_csv_path


def make_record(
    spec: DownloadSpec,
    status: str,
    http_status: str = "",
    attempts: int = 0,
    error: str = "",
) -> DownloadRecord:
    """Construct a timestamped audit record."""
    return DownloadRecord(
        timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        date=spec.target_date.isoformat(),
        format=spec.fmt,
        zip_filename=spec.zip_filename,
        url=spec.url,
        status=status,
        http_status=http_status,
        attempts=attempts,
        error=error,
    )


def append_log_records(log_file: Path, records: list[DownloadRecord]) -> None:
    """Append download records to the local CSV audit log."""
    if not records:
        return
    log_file.parent.mkdir(parents=True, exist_ok=True)
    write_header = not log_file.exists() or log_file.stat().st_size == 0
    with log_file.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=LOG_FIELDNAMES)
        if write_header:
            writer.writeheader()
        for record in records:
            writer.writerow(record.__dict__)


def process_date(
    target_date: date,
    special_dates: set[date],
    session: requests.Session,
    delay_seconds: float,
    max_attempts: int,
    timeout_seconds: int,
    made_network_request: bool,
) -> tuple[DownloadRecord, bool]:
    """Handle one calendar date sequentially and return (record, did_network_call)."""
    spec = build_download_spec(target_date)
    zip_path = RAW_DIR / spec.zip_filename
    csv_path = RAW_DIR / spec.csv_filename

    # 1. Skip normal weekends unless explicitly included as a special session
    if target_date.weekday() >= 5 and target_date not in special_dates:
        return make_record(spec, status="skipped_weekend"), False

    # 2. Check local cache first; never overwrite existing raw files
    if zip_path.exists():
        try:
            member_name = validate_zip(zip_path, spec.csv_filename)
        except Exception as exc:
            return (
                make_record(
                    spec,
                    status="failed",
                    error=f"Existing ZIP failed validation (not overwritten): {exc}",
                ),
                False,
            )

        if csv_path.exists() and csv_path.stat().st_size > 0:
            return make_record(spec, status="skipped_existing"), False

        if csv_path.exists():
            return (
                make_record(
                    spec,
                    status="failed",
                    error="Existing CSV is empty (not overwritten)",
                ),
                False,
            )

        with tempfile.TemporaryDirectory(dir=TMP_ROOT) as tmp_dir_str:
            tmp_dir = Path(tmp_dir_str)
            try:
                temp_csv = extract_and_validate_csv(
                    zip_path, member_name, spec.fmt, tmp_dir, csv_path
                )
                shutil.move(str(temp_csv), str(csv_path))
                return make_record(spec, status="extracted_from_cache"), False
            except Exception as exc:
                return (
                    make_record(
                        spec,
                        status="failed",
                        error=f"Cached ZIP extraction failed: {exc}",
                    ),
                    False,
                )

    # 3. Respect polite delay between sequential network requests
    if made_network_request and delay_seconds > 0:
        time.sleep(delay_seconds)

    # 4. Download to a temporary folder, validate ZIP & CSV, then move into data/raw
    last_http_status = ""
    last_error = ""
    did_refresh_for_403 = False
    attempts_used = 0

    for attempt in range(1, max_attempts + 1):
        attempts_used = attempt
        try:
            response = session.get(spec.url, timeout=timeout_seconds)
            last_http_status = str(response.status_code)

            if response.status_code == 404:
                return (
                    make_record(
                        spec,
                        status="not_found_404",
                        http_status="404",
                        attempts=attempt,
                    ),
                    True,
                )

            if response.status_code == 403:
                last_error = "HTTP 403 Forbidden"
                if attempt < max_attempts:
                    if not did_refresh_for_403:
                        refresh_session(session, timeout_seconds)
                        did_refresh_for_403 = True
                    time.sleep(2.0 * attempt)
                    continue
                break

            if response.status_code in {429, 500, 502, 503, 504}:
                last_error = f"HTTP {response.status_code}"
                if attempt < max_attempts:
                    time.sleep(2.0 * (2 ** (attempt - 1)))
                    continue
                break

            if response.status_code != 200:
                last_error = f"Unexpected HTTP status {response.status_code}"
                break

            with tempfile.TemporaryDirectory(dir=TMP_ROOT) as tmp_dir_str:
                tmp_dir = Path(tmp_dir_str)
                tmp_zip = tmp_dir / spec.zip_filename
                tmp_zip.write_bytes(response.content)

                member_name = validate_zip(tmp_zip, spec.csv_filename)
                tmp_csv = extract_and_validate_csv(
                    tmp_zip, member_name, spec.fmt, tmp_dir, csv_path
                )

                # Move validated artifacts into data/raw without overwriting
                if not zip_path.exists():
                    shutil.move(str(tmp_zip), str(zip_path))
                if not csv_path.exists():
                    shutil.move(str(tmp_csv), str(csv_path))

            return (
                make_record(
                    spec,
                    status="downloaded",
                    http_status="200",
                    attempts=attempt,
                ),
                True,
            )

        except (requests.RequestException, ValueError, zipfile.BadZipFile) as exc:
            last_error = str(exc)
            if attempt < max_attempts:
                if isinstance(exc, (ValueError, zipfile.BadZipFile)) and not did_refresh_for_403:
                    refresh_session(session, timeout_seconds)
                    did_refresh_for_403 = True
                time.sleep(2.0 * (2 ** (attempt - 1)))
                continue

    return (
        make_record(
            spec,
            status="failed",
            http_status=last_http_status,
            attempts=attempts_used,
            error=last_error,
        ),
        True,
    )


def run_download(
    start_date: date,
    end_date: date,
    special_dates: set[date],
    delay_seconds: float,
    max_attempts: int,
    timeout_seconds: int,
) -> list[DownloadRecord]:
    """Download NSE Bhavcopy files sequentially for the requested date range."""
    if start_date > end_date:
        raise ValueError(f"start_date ({start_date}) must be <= end_date ({end_date})")
    if max_attempts < 1:
        raise ValueError(f"max_attempts ({max_attempts}) must be at least 1")
    if timeout_seconds <= 0:
        raise ValueError(f"timeout_seconds ({timeout_seconds}) must be greater than 0")
    if delay_seconds < 0:
        raise ValueError(f"delay_seconds ({delay_seconds}) must be non-negative")

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    TMP_ROOT.mkdir(parents=True, exist_ok=True)

    session = create_session()
    records: list[DownloadRecord] = []
    made_network_request = False

    print(f"Downloading NSE Bhavcopy files from {start_date} to {end_date}")
    if special_dates:
        formatted_special = ", ".join(sorted(d.isoformat() for d in special_dates))
        print(f"Special weekend sessions enabled: {formatted_special}")

    try:
        for target_date in iter_dates(start_date, end_date):
            record, did_network = process_date(
                target_date=target_date,
                special_dates=special_dates,
                session=session,
                delay_seconds=delay_seconds,
                max_attempts=max_attempts,
                timeout_seconds=timeout_seconds,
                made_network_request=made_network_request,
            )
            if did_network:
                made_network_request = True

            records.append(record)
            append_log_records(LOG_FILE, [record])

            if record.status != "skipped_weekend":
                detail = f" ({record.error})" if record.error else ""
                print(
                    f"[{record.date}] {record.format:<12} -> "
                    f"{record.status} {record.http_status}{detail}".rstrip()
                )
    finally:
        session.close()

    return records


def print_summary(records: list[DownloadRecord]) -> None:
    """Print aggregate counts for the completed run."""
    counts: dict[str, int] = {}
    for record in records:
        counts[record.status] = counts.get(record.status, 0) + 1

    print("\nDownload summary:")
    for status in [
        "downloaded",
        "extracted_from_cache",
        "skipped_existing",
        "skipped_weekend",
        "not_found_404",
        "failed",
    ]:
        print(f"  {status}: {counts.get(status, 0)}")

    print(f"  total_dates: {len(records)}")
    print(f"  log_file: {LOG_FILE}")


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    default_end = date.today() - timedelta(days=1)
    default_start = subtract_years(default_end, 5)

    parser = argparse.ArgumentParser(
        description="Sequentially download historical NSE Bhavcopy ZIP archives."
    )
    parser.add_argument(
        "--start-date",
        type=parse_iso_date,
        default=default_start,
        help=f"Start date in YYYY-MM-DD (default: {default_start})",
    )
    parser.add_argument(
        "--end-date",
        type=parse_iso_date,
        default=default_end,
        help=f"End date in YYYY-MM-DD (default: {default_end})",
    )
    parser.add_argument(
        "--special-dates",
        nargs="*",
        default=[],
        help="Optional weekend trading dates (YYYY-MM-DD) to include.",
    )
    parser.add_argument(
        "--special-dates-file",
        type=Path,
        default=None,
        help="Optional file listing weekend trading dates (YYYY-MM-DD).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1.2,
        help="Seconds to pause between sequential network requests (default: 1.2).",
    )
    parser.add_argument(
        "--max-attempts",
        type=int,
        default=3,
        help="Maximum attempts per date for transient failures (default: 3).",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=30,
        help="HTTP request timeout in seconds (default: 30).",
    )
    args = parser.parse_args()
    if args.max_attempts < 1:
        parser.error("--max-attempts must be at least 1.")
    if args.timeout <= 0:
        parser.error("--timeout must be greater than 0.")
    if args.delay < 0:
        parser.error("--delay must be non-negative.")
    return args


def main() -> int:
    """Entry point for CLI execution."""
    args = parse_args()
    special_dates = load_special_dates(args.special_dates, args.special_dates_file)
    records = run_download(
        start_date=args.start_date,
        end_date=args.end_date,
        special_dates=special_dates,
        delay_seconds=args.delay,
        max_attempts=args.max_attempts,
        timeout_seconds=args.timeout,
    )
    print_summary(records)
    failed_count = sum(1 for record in records if record.status == "failed")
    return 1 if failed_count > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
