from pathlib import Path
from io import StringIO
import time

import pandas as pd
import requests

FRED_SERIES = "NASDAQXNDX"

# 8 mniejszych kawałków od startu NASDAQ-100 Total Return
CHUNKS = [
    ("1999-03-04", "2002-12-31"),
    ("2003-01-01", "2006-06-30"),
    ("2006-07-01", "2009-12-31"),
    ("2010-01-01", "2013-06-30"),
    ("2013-07-01", "2016-12-31"),
    ("2017-01-01", "2020-06-30"),
    ("2020-07-01", "2023-12-31"),
    ("2024-01-01", "2026-06-15"),
]

RAW_FRED_DIR = Path("data_raw/fred")
RAW_FRED_DIR.mkdir(parents=True, exist_ok=True)

OUT_DIR = Path("data_raw/yahoo")
OUT_DIR.mkdir(parents=True, exist_ok=True)

headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0 Safari/537.36"
    )
}

def chunk_filename(start_date: str, end_date: str) -> Path:
    safe_start = start_date.replace("-", "")
    safe_end = end_date.replace("-", "")
    return RAW_FRED_DIR / f"nasdaq100_{safe_start}_to_{safe_end}.csv"

def validate_chunk(df: pd.DataFrame, path: Path) -> pd.DataFrame:
    df.columns = [str(c).strip().replace("\ufeff", "") for c in df.columns]

    if "observation_date" in df.columns:
        date_col = "observation_date"
    elif "DATE" in df.columns:
        date_col = "DATE"
    else:
        raise ValueError(f"No date column in {path}. Columns: {list(df.columns)}")

    if FRED_SERIES not in df.columns:
        raise ValueError(f"No {FRED_SERIES} column in {path}. Columns: {list(df.columns)}")

    out = df[[date_col, FRED_SERIES]].copy()
    out = out.rename(columns={date_col: "Date", FRED_SERIES: "Adj Close"})

    out["Date"] = pd.to_datetime(out["Date"], errors="coerce")
    out["Adj Close"] = pd.to_numeric(out["Adj Close"], errors="coerce")
    out = out.dropna(subset=["Date", "Adj Close"]).sort_values("Date")

    if out.empty:
        raise ValueError(f"Chunk is empty after cleaning: {path}")

    return out

def download_fred_chunk(series_id: str, start_date: str, end_date: str) -> pd.DataFrame:
    raw_path = chunk_filename(start_date, end_date)

    # Jeśli chunk już istnieje, nie pobieramy ponownie.
    if raw_path.exists() and raw_path.stat().st_size > 0:
        print("=" * 80)
        print(f"Using existing chunk: {raw_path}")
        existing = pd.read_csv(raw_path)
        return validate_chunk(existing, raw_path)

    url = (
        f"https://fred.stlouisfed.org/graph/fredgraph.csv"
        f"?id={series_id}&cosd={start_date}&coed={end_date}"
    )

    print("=" * 80)
    print(f"Downloading {series_id}: {start_date} -> {end_date}")
    print(url)

    response_text = None
    last_error = None

    for attempt in range(1, 8):
        try:
            print(f"Attempt {attempt}/7...")

            response = requests.get(
                url,
                headers=headers,
                timeout=(30, 180),  # 30s connect, 180s read
            )

            if response.status_code == 200 and response.text.strip():
                response_text = response.text

                # Wstępna walidacja: czasem serwer może zwrócić HTML zamiast CSV.
                if "observation_date" not in response_text and "DATE" not in response_text:
                    last_error = response_text[:300]
                    print(f"Downloaded response does not look like CSV: {last_error}")
                else:
                    print("Download OK.")
                    break
            else:
                last_error = f"HTTP {response.status_code}: {response.text[:300]}"
                print(f"Failed attempt: {last_error}")

        except Exception as e:
            last_error = str(e)
            print(f"Failed attempt: {last_error}")

        time.sleep(10 * attempt)

    if response_text is None or ("observation_date" not in response_text and "DATE" not in response_text):
        raise RuntimeError(
            f"Could not download {series_id} chunk {start_date} -> {end_date}. "
            f"Last error: {last_error}\n\n"
            f"Manual fallback URL:\n{url}\n\n"
            f"If needed, open this URL in browser and save the CSV as:\n{raw_path}"
        )

    raw_df = pd.read_csv(StringIO(response_text))
    raw_df.to_csv(raw_path, index=False)
    print(f"Saved raw chunk: {raw_path}")

    return validate_chunk(raw_df, raw_path)

frames = []

for start_date, end_date in CHUNKS:
    chunk = download_fred_chunk(FRED_SERIES, start_date, end_date)
    frames.append(chunk)

df = pd.concat(frames, ignore_index=True)
df = df.dropna(subset=["Date", "Adj Close"])
df = df.sort_values("Date")
df = df.drop_duplicates(subset=["Date"], keep="last")

# Format jak z yfinance, żeby następne skrypty działały bez zmian.
df["Close"] = df["Adj Close"]
df["Open"] = df["Adj Close"]
df["High"] = df["Adj Close"]
df["Low"] = df["Adj Close"]
df["Volume"] = 0

df["Date"] = df["Date"].dt.strftime("%Y-%m-%d")

out_path = OUT_DIR / "nasdaq100.csv"
df[["Date", "Adj Close", "Close", "High", "Low", "Open", "Volume"]].to_csv(out_path, index=False)

print("=" * 80)
print(f"Saved merged NASDAQ 100 TR file: {out_path}")
print(f"Rows: {len(df)}")
print(f"First date: {df['Date'].iloc[0]}")
print(f"Last date:  {df['Date'].iloc[-1]}")
print()
print("HEAD:")
print(df.head())
print()
print("TAIL:")
print(df.tail())