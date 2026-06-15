from pathlib import Path
import pandas as pd

RAW_DIR = Path("data_raw/yahoo")
CLEAN_DIR = Path("data_clean")
CLEAN_DIR.mkdir(parents=True, exist_ok=True)

MARKET_FILES = [
    "msci_acwi.csv",
    "sp500.csv",
    "nasdaq100.csv",
    "developed_markets.csv",
    "emerging_markets.csv",
    "bonds.csv",
]

def clean_yahoo_like_file(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)

    if "Date" not in df.columns:
        raise ValueError(f"No Date column in {path}. Columns: {list(df.columns)}")

    df["date"] = pd.to_datetime(df["Date"], errors="coerce")

    value_col = None
    for candidate in ["Adj Close", "Close"]:
        if candidate in df.columns:
            value_col = candidate
            break

    if value_col is None:
        raise ValueError(f"No Adj Close or Close column in {path}. Columns: {list(df.columns)}")

    out = df[["date", value_col]].rename(columns={value_col: "value"}).copy()
    out["value"] = pd.to_numeric(out["value"], errors="coerce")
    out = out.dropna(subset=["date", "value"])
    out = out.sort_values("date")

    # Ostatnia dostępna obserwacja w każdym miesiącu.
    out["month"] = out["date"].dt.to_period("M")
    monthly = (
        out.sort_values("date")
        .groupby("month", as_index=False)
        .tail(1)
        .copy()
    )

    # Ujednolicamy datę do końca miesiąca.
    monthly["date"] = monthly["month"].dt.to_timestamp("M")
    monthly = monthly[["date", "value"]].sort_values("date")

    monthly["date"] = monthly["date"].dt.strftime("%Y-%m-%d")
    return monthly

for filename in MARKET_FILES:
    path = RAW_DIR / filename
    asset_id = path.stem

    print("=" * 80)
    print(f"Cleaning {asset_id}: {path}")

    if not path.exists():
        print(f"WARNING: missing file: {path}")
        continue

    clean = clean_yahoo_like_file(path)

    out_path = CLEAN_DIR / filename
    clean.to_csv(out_path, index=False)

    print(f"Saved: {out_path}")
    print(f"Rows/months: {len(clean)}")
    print("HEAD:")
    print(clean.head(3).to_string(index=False))
    print("TAIL:")
    print(clean.tail(3).to_string(index=False))