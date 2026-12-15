
from pathlib import Path
import pandas as pd

# Locate project folders
DATA_DIR = Path(__file__).resolve().parents[1]
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"

PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

# Find the extracted NSE CSV
csv_files = list(RAW_DIR.glob("*.csv"))

if len(csv_files) != 1:
    raise ValueError(
        f"Expected exactly one CSV in {RAW_DIR}, found {len(csv_files)}"
    )

input_file = csv_files[0]
print(f"Reading: {input_file.name}")

# Read NSE data
df = pd.read_csv(input_file)

# Required NSE UDiFF columns
required_columns = [
    "TradDt", "TckrSymb", "SctySrs",
    "OpnPric", "HghPric", "LwPric",
    "ClsPric", "TtlTradgVol"
]

missing = [col for col in required_columns if col not in df.columns]

if missing:
    raise ValueError(f"Missing NSE columns: {missing}")

# Keep only ordinary equity shares
df = df[df["SctySrs"].astype(str).str.strip() == "EQ"].copy()

# Select and rename columns
df = df[
    ["TradDt", "TckrSymb", "OpnPric", "HghPric",
     "LwPric", "ClsPric", "TtlTradgVol"]
]

df.columns = [
    "date", "ticker", "open", "high",
    "low", "close", "volume"
]

# Clean data types
df["date"] = pd.to_datetime(df["date"], errors="coerce")

for col in ["open", "high", "low", "close", "volume"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")

df["ticker"] = df["ticker"].astype("string").str.strip()

# Remove invalid or missing records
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

# Remove duplicate stock-date records
df = df.drop_duplicates(subset=["date", "ticker"])

# Sort records
df = df.sort_values(["date", "ticker"])

# Export cleaned data
output_file = PROCESSED_DIR / "prices.csv"
df.to_csv(output_file, index=False)

print("\nProcessing complete!")
print(f"Valid EQ records: {len(df)}")
print(f"Unique stocks: {df['ticker'].nunique()}")
print(f"Output saved to: {output_file}")
print(df.head())
