from pathlib import Path
import pandas as pd

START_DATE = "1996-06-01"
END_DATE = "2026-06-15"

FRED_SERIES = "CPIAUCSL"
FRED_CSV_URL = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={FRED_SERIES}"

OUT_DIR = Path("data_raw/fred")
OUT_DIR.mkdir(parents=True, exist_ok=True)

print(f"Downloading FRED series directly as CSV: {FRED_SERIES}")

df = pd.read_csv(FRED_CSV_URL)

# FRED gives columns: observation_date, CPIAUCSL
df = df.rename(columns={
    "observation_date": "date",
    FRED_SERIES: "cpi"
})

df["date"] = pd.to_datetime(df["date"])
df["cpi"] = pd.to_numeric(df["cpi"], errors="coerce")

df = df.dropna(subset=["date", "cpi"])
df = df[(df["date"] >= START_DATE) & (df["date"] <= END_DATE)]
df = df.sort_values("date")

df["date"] = df["date"].dt.strftime("%Y-%m-%d")

out_path = OUT_DIR / "cpi_us.csv"
df.to_csv(out_path, index=False)

print(f"Saved: {out_path}")
print("\nHEAD:")
print(df.head())
print("\nTAIL:")
print(df.tail())