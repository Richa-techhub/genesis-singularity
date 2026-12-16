
from pathlib import Path
import pandas as pd

# Project folders
DATA_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_FILE = PROCESSED_DIR / "prices.csv"
# Load selected 50-stock universe
UNIVERSE_FILE = DATA_DIR / "reference" / "selected_universe.csv"
MAPPING_FILE = DATA_DIR / "reference" / "ticker_mappings.csv"

universe = pd.read_csv(UNIVERSE_FILE)
selected_tickers = set(universe["ticker"].astype(str).str.strip())

mappings = pd.read_csv(MAPPING_FILE)
ticker_mapping = dict(zip(mappings["old_ticker"], mappings["new_ticker"]))

# Find all extracted CSV files
csv_files = sorted(RAW_DIR.glob("*.csv"))

if not csv_files:
    raise FileNotFoundError(f"No CSV files found in {RAW_DIR}")

all_data = []

# Process each NSE file
for input_file in csv_files:

    print(f"\nReading: {input_file.name}")
    df = pd.read_csv(input_file)

    # Detect new NSE UDiFF format
    if "TradDt" in df.columns:

        required = [
            "TradDt", "TckrSymb", "SctySrs",
            "OpnPric", "HghPric", "LwPric",
            "ClsPric", "TtlTradgVol"
        ]

        missing = [col for col in required if col not in df.columns]
        if missing:
            raise ValueError(f"Missing columns in {input_file.name}: {missing}")

        df = df[df["SctySrs"].astype(str).str.strip() == "EQ"].copy()

        df = df[
            ["TradDt", "TckrSymb", "OpnPric", "HghPric",
             "LwPric", "ClsPric", "TtlTradgVol"]
        ]

        df.columns = [
            "date", "ticker", "open", "high",
            "low", "close", "volume"
        ]

        df["date"] = pd.to_datetime(df["date"], errors="coerce")

        print("Detected format: New NSE UDiFF")

    # Detect old NSE format
    elif "TIMESTAMP" in df.columns:

        required = [
            "TIMESTAMP", "SYMBOL", "SERIES",
            "OPEN", "HIGH", "LOW", "CLOSE", "TOTTRDQTY"
        ]

        missing = [col for col in required if col not in df.columns]
        if missing:
            raise ValueError(f"Missing columns in {input_file.name}: {missing}")

        df = df[df["SERIES"].astype(str).str.strip() == "EQ"].copy()

        df = df[
            ["TIMESTAMP", "SYMBOL", "OPEN", "HIGH",
             "LOW", "CLOSE", "TOTTRDQTY"]
        ]

        df.columns = [
            "date", "ticker", "open", "high",
            "low", "close", "volume"
        ]

        df["date"] = pd.to_datetime(
            df["date"],
            format="%d-%b-%Y",
            errors="coerce"
        )

        print("Detected format: Old NSE bhavcopy")

    else:
        raise ValueError(
            f"Unrecognised NSE format in {input_file.name}"
        )

    # Clean data types
    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

        df["ticker"] = df["ticker"].astype("string").str.strip()

    # Apply historical ticker symbol changes
    df["ticker"] = df["ticker"].replace(ticker_mapping)

    # Keep only the selected 50 stocks
    df = df[df["ticker"].isin(selected_tickers)].copy()

    # Remove invalid records
    before_cleaning = len(df)

    missing_count = df.isna().any(axis=1).sum()
    print(f"Records with missing values: {missing_count}")

    df = df.dropna()

    df = df[
        (df["ticker"] != "") &
        (df["open"] > 0) &
        (df["high"] > 0) &
        (df["low"] > 0) &
        (df["close"] > 0) &
        (df["volume"] >= 0)
    ]
    # Check OHLC consistency
    df = df[
        (df["high"] >= df["low"]) &
        (df["high"] >= df["open"]) &
        (df["high"] >= df["close"]) &
        (df["low"] <= df["open"]) &
        (df["low"] <= df["close"])
    ]

    print(f"EQ records before cleaning: {before_cleaning}")
    print(f"Valid records after cleaning: {len(df)}")

    all_data.append(df)

# Combine all daily files
prices = pd.concat(all_data, ignore_index=True)

# Check duplicate stock-date records
duplicate_count = prices.duplicated(
    subset=["date", "ticker"]
).sum()

print(f"\nDuplicate stock-date records: {duplicate_count}")

if duplicate_count > 0:
    raise ValueError(
        f"Found {duplicate_count} duplicate stock-date records. "
        "Investigate before processing."
    )

# Sort and export
prices = prices.sort_values(["date", "ticker"])

prices.to_csv(OUTPUT_FILE, index=False)

print("\nProcessing complete!")
print(f"Total valid EQ records: {len(prices)}")
print(f"Unique stocks: {prices['ticker'].nunique()}")
print(f"Unique dates: {prices['date'].nunique()}")
print(f"Output saved to: {OUTPUT_FILE}")

print("\nRecords per date:")
print(prices.groupby("date").size())

print("\nSample output:")
print(prices.head())
