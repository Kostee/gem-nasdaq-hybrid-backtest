from pathlib import Path
from functools import reduce
import pandas as pd

CLEAN_DIR = Path("data_clean")
OUT_DIR = Path("outputs")
OUT_DIR.mkdir(parents=True, exist_ok=True)

MARKET_FILES = [
    "msci_acwi.csv",
    "sp500.csv",
    "nasdaq100.csv",
    "developed_markets.csv",
    "emerging_markets.csv",
    "bonds.csv",
]

frames = []

for filename in MARKET_FILES:
    path = CLEAN_DIR / filename
    asset_id = path.stem

    if not path.exists():
        print(f"WARNING: missing {path}, skipping")
        continue

    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna(subset=["date", "value"]).sort_values("date")
    df = df.rename(columns={"value": asset_id})

    frames.append(df[["date", asset_id]])

if not frames:
    raise RuntimeError("No clean market data files found.")

wide_outer = reduce(
    lambda left, right: pd.merge(left, right, on="date", how="outer"),
    frames,
).sort_values("date")

wide_common = wide_outer.dropna().copy()

wide_outer_out = wide_outer.copy()
wide_common_out = wide_common.copy()

wide_outer_out["date"] = wide_outer_out["date"].dt.strftime("%Y-%m-%d")
wide_common_out["date"] = wide_common_out["date"].dt.strftime("%Y-%m-%d")

outer_path = OUT_DIR / "monthly_prices_wide_outer.csv"
common_path = OUT_DIR / "monthly_prices_wide_common.csv"

wide_outer_out.to_csv(outer_path, index=False)
wide_common_out.to_csv(common_path, index=False)

print(f"Saved outer table:  {outer_path}")
print(f"Saved common table: {common_path}")
print()
print("OUTER HEAD:")
print(wide_outer_out.head().to_string(index=False))
print()
print("OUTER TAIL:")
print(wide_outer_out.tail().to_string(index=False))
print()
print("COMMON HEAD:")
print(wide_common_out.head().to_string(index=False))
print()
print("COMMON TAIL:")
print(wide_common_out.tail().to_string(index=False))
print()
print(f"Common months: {len(wide_common_out)}")
print(f"Common start:  {wide_common_out['date'].iloc[0] if len(wide_common_out) else None}")
print(f"Common end:    {wide_common_out['date'].iloc[-1] if len(wide_common_out) else None}")