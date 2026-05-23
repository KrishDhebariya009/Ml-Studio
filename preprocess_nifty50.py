"""
NIFTY-50 All Stocks - Manual Preprocessing Script
---------------------------------------------------
Input : NIFTY50_all.csv  (multi-company dataset)
Output: nifty50_features.csv  (ready to upload to ML Studio)

Target  : Next_Day_Close  (tomorrow's closing price)
Problem : Regression
Features: 13 clean features + 1 company encoding
"""

import pandas as pd
import numpy as np
from sklearn.preprocessing import LabelEncoder

INPUT_FILE  = "NIFTY50_all.csv"
OUTPUT_FILE = "nifty50_features.csv"

# ─────────────────────────────────────────
# 1. LOAD
# ─────────────────────────────────────────
df = pd.read_csv(INPUT_FILE)
print(f"Loaded  : {len(df)} rows, {len(df.columns)} columns")
print(f"Columns : {df.columns.tolist()}")

# ─────────────────────────────────────────
# 2. CLEAN COLUMN NAMES
# ─────────────────────────────────────────
df.columns = df.columns.str.strip()

# ─────────────────────────────────────────
# 3. PARSE DATE & SORT
# ─────────────────────────────────────────
df["Date"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce")
df = df.dropna(subset=["Date"])
df = df.sort_values(["Symbol", "Date"]).reset_index(drop=True)
print(f"Date range : {df['Date'].min().date()}  →  {df['Date'].max().date()}")
print(f"Companies  : {df['Symbol'].nunique()} unique symbols")

# ─────────────────────────────────────────
# 4. DROP USELESS COLUMNS
# ─────────────────────────────────────────
drop_cols = ["Series", "ISIN", "Last", "Prev Close", "Turnover"]
drop_cols = [c for c in drop_cols if c in df.columns]
df = df.drop(columns=drop_cols)

# ─────────────────────────────────────────
# 5. FIX NUMERIC COLUMNS
# ─────────────────────────────────────────
numeric_cols = ["Open", "High", "Low", "Close", "VWAP",
                "Volume", "Trades", "Deliverable Volume", "%Deliverbl"]
numeric_cols = [c for c in numeric_cols if c in df.columns]

for col in numeric_cols:
    df[col] = pd.to_numeric(df[col], errors="coerce")

# ─────────────────────────────────────────
# 6. LABEL ENCODE SYMBOL → Company
# ─────────────────────────────────────────
le = LabelEncoder()
df["Company"] = le.fit_transform(df["Symbol"])
company_map = dict(zip(le.classes_, le.transform(le.classes_)))
print(f"\nCompany encoding (sample):")
for name, code in list(company_map.items())[:5]:
    print(f"  {name} → {code}")

# ─────────────────────────────────────────
# 7. FEATURE ENGINEERING — PER COMPANY
#    (so HDFC's MA_5 never mixes with RELIANCE's)
# ─────────────────────────────────────────
print("\nEngineering features per company...")

all_groups = []

for symbol, group in df.groupby("Symbol"):
    g = group.copy().reset_index(drop=True)

    # --- Fill missing price/volume ---
    for col in ["Open", "High", "Low", "Close", "VWAP", "Volume"]:
        if col in g.columns:
            g[col] = g[col].ffill()

    # --- Fill delivery columns with median ---
    for col in ["Deliverable Volume", "%Deliverbl", "Trades"]:
        if col in g.columns:
            g[col] = g[col].fillna(g[col].median())

    # --- Lag features ---
    g["Close_lag_1"] = g["Close"].shift(1)
    g["Close_lag_3"] = g["Close"].shift(3)
    g["Close_lag_5"] = g["Close"].shift(5)

    # --- Moving averages ---
    g["MA_5"]  = g["Close"].rolling(5).mean()
    g["MA_20"] = g["Close"].rolling(20).mean()

    # --- RSI 14 ---
    delta    = g["Close"].diff()
    gain     = delta.clip(lower=0)
    loss     = -delta.clip(upper=0)
    avg_gain = gain.rolling(14).mean()
    avg_loss = loss.rolling(14).mean()
    rs       = avg_gain / (avg_loss + 1e-9)
    g["RSI_14"] = 100 - (100 / (1 + rs))

    # --- Volatility ---
    g["Volatility_5"] = g["Close"].rolling(5).std()

    # --- Daily return (today's %) ---
    g["Daily_Return"] = g["Close"].pct_change() * 100

    # --- Intraday spread ---
    g["High_Low_spread"] = g["High"] - g["Low"]

    # --- VWAP distance ---
    if "VWAP" in g.columns:
        g["VWAP_distance"] = g["Close"] - g["VWAP"]
    else:
        g["VWAP_distance"] = 0.0

    # --- TARGET: next day closing price ---
    g["Next_Day_Close"] = g["Close"].shift(-1)

    all_groups.append(g)

df = pd.concat(all_groups, ignore_index=True)

# ─────────────────────────────────────────
# 8. SELECT ONLY THE COLUMNS WE NEED
# ─────────────────────────────────────────
keep_cols = [
    # Company identifier
    "Company",
    # Raw price & volume
    "Close", "Volume",
    # Lag features
    "Close_lag_1", "Close_lag_3", "Close_lag_5",
    # Trend
    "MA_5", "MA_20",
    # Momentum
    "RSI_14",
    # Risk
    "Volatility_5",
    # Price action
    "Daily_Return", "High_Low_spread", "VWAP_distance",
    # TARGET
    "Next_Day_Close",
]
keep_cols = [c for c in keep_cols if c in df.columns]
df = df[keep_cols]

# ─────────────────────────────────────────
# 9. DROP ROWS WITH NaN
#    (from rolling warmup + last row per company)
# ─────────────────────────────────────────
rows_before = len(df)
df = df.dropna()
rows_after = len(df)
print(f"\nDropped {rows_before - rows_after} rows (rolling warmup + last row per company)")
print(f"Final   : {rows_after} rows, {len(df.columns)} columns")

# ─────────────────────────────────────────
# 10. SANITY CHECK
# ─────────────────────────────────────────
print("\n--- Feature Summary ---")
print(df.describe().T[["mean", "std", "min", "max"]].round(4))

print("\n--- Target Stats (Next_Day_Close) ---")
print(df["Next_Day_Close"].describe().round(4))

print("\n--- Missing values ---")
print(df.isnull().sum().sum(), "total missing values (should be 0)")

# ─────────────────────────────────────────
# 11. SAVE
# ─────────────────────────────────────────
df.to_csv(OUTPUT_FILE, index=False)
print(f"\nSaved → {OUTPUT_FILE}")
print(f"\nFinal columns ({len(df.columns)}):")
for col in df.columns:
    marker = " ← TARGET" if col == "Next_Day_Close" else ""
    print(f"  {col}{marker}")
