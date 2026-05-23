"""
HDFC Stock - Manual Preprocessing Script
-----------------------------------------
Input : HDFC.csv  (raw Kaggle NIFTY-50 file)
Output: hdfc_features.csv  (ready to upload to ML Studio)

Target : Next_Day_Close  (predict tomorrow's closing price)
Problem: Regression
"""

import pandas as pd
import numpy as np
import os

# ─────────────────────────────────────────
# 1. LOAD
# ─────────────────────────────────────────
INPUT_FILE  = "HDFC.csv"          # put this script next to HDFC.csv
OUTPUT_FILE = "hdfc_features.csv"

df = pd.read_csv(INPUT_FILE)
print(f"Loaded {len(df)} rows, {len(df.columns)} columns")
print("Columns:", df.columns.tolist())

# ─────────────────────────────────────────
# 2. CLEAN COLUMN NAMES
# ─────────────────────────────────────────
df.columns = df.columns.str.strip()

# ─────────────────────────────────────────
# 3. PARSE DATE & SORT
# ─────────────────────────────────────────
df["Date"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce")
df = df.dropna(subset=["Date"])
df = df.sort_values("Date").reset_index(drop=True)
print(f"Date range: {df['Date'].min().date()}  →  {df['Date'].max().date()}")

# ─────────────────────────────────────────
# 4. DROP USELESS COLUMNS
# ─────────────────────────────────────────
drop_cols = ["Symbol", "Series", "ISIN"]   # constant / irrelevant
drop_cols = [c for c in drop_cols if c in df.columns]
df = df.drop(columns=drop_cols)

# ─────────────────────────────────────────
# 5. FIX NUMERIC COLUMNS
# ─────────────────────────────────────────
numeric_cols = ["Prev Close", "Open", "High", "Low", "Last",
                "Close", "VWAP", "Volume", "Turnover",
                "Trades", "Deliverable Volume", "%Deliverbl"]
numeric_cols = [c for c in numeric_cols if c in df.columns]

for col in numeric_cols:
    df[col] = pd.to_numeric(df[col], errors="coerce")

# ─────────────────────────────────────────
# 6. HANDLE MISSING VALUES (before feature engineering)
# ─────────────────────────────────────────
# Deliverable columns often missing in early data — fill with median
for col in ["Deliverable Volume", "%Deliverbl", "Trades"]:
    if col in df.columns:
        df[col] = df[col].fillna(df[col].median())

# Forward-fill any remaining price/volume gaps
price_vol_cols = ["Open", "High", "Low", "Close", "VWAP", "Volume", "Turnover", "Prev Close"]
price_vol_cols = [c for c in price_vol_cols if c in df.columns]
df[price_vol_cols] = df[price_vol_cols].ffill()

# ─────────────────────────────────────────
# 7. FEATURE ENGINEERING
# ─────────────────────────────────────────

# --- Lag features (previous N days close price) ---
for lag in [1, 2, 3, 5, 10]:
    df[f"Close_lag_{lag}"] = df["Close"].shift(lag)

# --- Lag features for volume ---
for lag in [1, 3, 5]:
    df[f"Volume_lag_{lag}"] = df["Volume"].shift(lag)

# --- Moving averages ---
for window in [5, 10, 20, 50]:
    df[f"MA_{window}"] = df["Close"].rolling(window=window).mean()

# --- Exponential moving averages ---
for span in [12, 26]:
    df[f"EMA_{span}"] = df["Close"].ewm(span=span, adjust=False).mean()

# --- MACD (12-day EMA - 26-day EMA) ---
df["MACD"] = df["EMA_12"] - df["EMA_26"]
df["MACD_signal"] = df["MACD"].ewm(span=9, adjust=False).mean()

# --- RSI (14-day Relative Strength Index) ---
delta = df["Close"].diff()
gain  = delta.clip(lower=0)
loss  = -delta.clip(upper=0)
avg_gain = gain.rolling(window=14).mean()
avg_loss = loss.rolling(window=14).mean()
rs = avg_gain / (avg_loss + 1e-9)
df["RSI_14"] = 100 - (100 / (1 + rs))

# --- Bollinger Bands ---
df["BB_mid"]   = df["Close"].rolling(20).mean()
df["BB_std"]   = df["Close"].rolling(20).std()
df["BB_upper"] = df["BB_mid"] + 2 * df["BB_std"]
df["BB_lower"] = df["BB_mid"] - 2 * df["BB_std"]
df["BB_width"]  = (df["BB_upper"] - df["BB_lower"]) / (df["BB_mid"] + 1e-9)
df["BB_pct"]    = (df["Close"] - df["BB_lower"]) / (df["BB_upper"] - df["BB_lower"] + 1e-9)

# --- Volatility ---
for window in [5, 10, 20]:
    df[f"Volatility_{window}"] = df["Close"].rolling(window).std()

# --- Daily return & price spreads ---
df["Daily_Return"]    = df["Close"].pct_change()
df["High_Low_spread"] = df["High"] - df["Low"]
df["Open_Close_diff"] = df["Close"] - df["Open"]

# --- Volume change % ---
df["Volume_change_pct"] = df["Volume"].pct_change()

# --- Price relative to moving averages ---
df["Price_vs_MA5"]  = df["Close"] / (df["MA_5"]  + 1e-9)
df["Price_vs_MA20"] = df["Close"] / (df["MA_20"] + 1e-9)

# --- VWAP distance ---
df["VWAP_distance"] = df["Close"] - df["VWAP"]

# ─────────────────────────────────────────
# 8. CREATE TARGET COLUMN
# ─────────────────────────────────────────
# Predict the NEXT day's closing price
df["Next_Day_Close"] = df["Close"].shift(-1)

# ─────────────────────────────────────────
# 9. DROP DATE COLUMN & ROWS WITH NaN
# ─────────────────────────────────────────
df = df.drop(columns=["Date"])

rows_before = len(df)
df = df.dropna()
rows_after = len(df)
print(f"Dropped {rows_before - rows_after} rows with NaN (lag/rolling warmup + last row)")
print(f"Final dataset: {rows_after} rows, {len(df.columns)} columns")

# ─────────────────────────────────────────
# 10. SANITY CHECK
# ─────────────────────────────────────────
print("\n--- Feature Summary ---")
print(df.describe().T[["mean", "std", "min", "max"]].round(4))

print("\n--- Target Stats ---")
print(df["Next_Day_Close"].describe().round(4))

print("\n--- Missing values ---")
print(df.isnull().sum().sum(), "total missing values (should be 0)")

# ─────────────────────────────────────────
# 11. SAVE
# ─────────────────────────────────────────
df.to_csv(OUTPUT_FILE, index=False)
print(f"\nSaved → {OUTPUT_FILE}")
print(f"Columns ({len(df.columns)}):")
for col in df.columns:
    print(f"  {col}")
