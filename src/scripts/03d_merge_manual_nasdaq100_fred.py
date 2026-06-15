from pathlib import Path
import pandas as pd

IN_DIR = Path("data_raw/fred")
OUT_DIR = Path("data_raw/yahoo")
OUT_DIR.mkdir(parents=True, exist_ok=True)

FILES = [
    "nasdaq100_fred_manual_1from3.csv",
    "nasdaq100_fred_manual_2from3.csv",
    "nasdaq100_fred_manual_3from3.csv",
]

FRED_SERIES = "NASDAQXNDX"

frames = []

for filename in FILES:
    path = IN_DIR / filename
    print("=" * 80)
    print(f"Reading: {path}")

    if not path.exists():
        raise FileNotFoundError(f"Missing file: {path}")

    df = pd.read_csv(path)
    df.columns = [str(c).strip().replace("\ufeff", "") for c in df.columns]

    if "observation_date" not in df.columns:
        raise ValueError(f"No observation_date column in {path}. Columns: {list(df.columns)}")

    if FRED_SERIES not in df.columns:
        raise ValueError(f"No {FRED_SERIES} column in {path}. Columns: {list(df.columns)}")

    df = df[["observation_date", FRED_SERIES]].copy()
    df = df.rename(columns={
        "observation_date": "Date",
        FRED_SERIES: "Adj Close",
    })

    df["Date"] = pd.to_datetime(df["Date"], errors="coerce")
    df["Adj Close"] = pd.to_numeric(df["Adj Close"], errors="coerce")

    df = df.dropna(subset=["Date", "Adj Close"])
    df = df.sort_values("Date")

    print(f"Rows: {len(df)}")
    print(f"First date: {df['Date'].iloc[0].date()}")
    print(f"Last date:  {df['Date'].iloc[-1].date()}")

    frames.append(df)

full = pd.concat(frames, ignore_index=True)
full = full.dropna(subset=["Date", "Adj Close"])
full = full.sort_values("Date")

duplicates_before = int(full.duplicated(subset=["Date"]).sum())
full = full.drop_duplicates(subset=["Date"], keep="last")

# Format taki jak z yfinance, żeby nasze kolejne skrypty działały bez zmian.
full["Close"] = full["Adj Close"]
full["Open"] = full["Adj Close"]
full["High"] = full["Adj Close"]
full["Low"] = full["Adj Close"]
full["Volume"] = 0

full["Date"] = full["Date"].dt.strftime("%Y-%m-%d")

out_path = OUT_DIR / "nasdaq100.csv"
full[["Date", "Adj Close", "Close", "High", "Low", "Open", "Volume"]].to_csv(out_path, index=False)

print("=" * 80)
print(f"Saved merged NASDAQ 100 TR file: {out_path}")
print(f"Rows after merge: {len(full)}")
print(f"Duplicates removed: {duplicates_before}")
print(f"First date: {full['Date'].iloc[0]}")
print(f"Last date:  {full['Date'].iloc[-1]}")
print()
print("HEAD:")
print(full.head())
print()
print("TAIL:")
print(full.tail())