
import pandas as pd
import yfinance as yf

ticker = "RELIANCE.NS"

# Download historical data
data = yf.download(
    ticker,
    period="1mo",
    interval="1d",
    auto_adjust=False
)

# Flatten the column headers
if isinstance(data.columns, pd.MultiIndex):
    data.columns = data.columns.get_level_values(0)

# Convert the date index into a normal column
data = data.reset_index()

# Rename columns to our project format
data = data.rename(columns={
    "Date": "date",
    "Open": "open",
    "High": "high",
    "Low": "low",
    "Close": "close",
    "Volume": "volume"
})

# Add stock ticker
data["ticker"] = ticker

# Keep only the required columns
data = data[
    ["date", "ticker", "open", "high", "low", "close", "volume"]
]

# Remove incomplete records
data = data.dropna(
    subset=["open", "high", "low", "close", "volume"]
)

# Format dates
data["date"] = pd.to_datetime(data["date"]).dt.strftime("%Y-%m-%d")


# Remove the extra pandas column label
data.columns.name = None

# Check data quality
print("\n--- DATA VALIDATION ---")

print("Missing values:")
print(data[["date", "ticker", "open", "high", "low", "close", "volume"]].isnull().sum())

print("\nDuplicate records:",
      data.duplicated(subset=["date", "ticker"]).sum())

print("\nNon-positive prices:",
      (data[["open", "high", "low", "close"]] <= 0).any(axis=1).sum())

print("\nNegative volumes:",
      (data["volume"] < 0).sum())

invalid_ohlc = (
    (data["low"] > data["open"]) |
    (data["low"] > data["close"]) |
    (data["high"] < data["open"]) |
    (data["high"] < data["close"])
)

print("\nInvalid OHLC records:", invalid_ohlc.sum())

# Save the seven required columns only
data[["date", "ticker", "open", "high", "low", "close", "volume"]].to_csv(
    "research/sample_prices.csv", index=False
)

print("\nData shape:", data.shape)
print("Saved successfully!")


# Calculate daily percentage returns
data["daily_return"] = data["close"].pct_change()

print("\nDaily returns:")
print(data[["date", "close", "daily_return"]].tail(10))
# Basic data validation
print("\n--- DATA VALIDATION ---")

print("Missing values:")
print(data.isnull().sum())

print("\nDuplicate date-ticker records:",
      data.duplicated(subset=["date", "ticker"]).sum())

print("\nNon-positive prices:",
      (data[["open", "high", "low", "close"]] <= 0).any(axis=1).sum())

print("\nNegative volumes:",
      (data["volume"] < 0).sum())

print("\nInvalid OHLC records:",
      ((data["low"] > data["open"]) |
       (data["low"] > data["close"]) |
       (data["high"] < data["open"]) |
       (data["high"] < data["close"])).sum())