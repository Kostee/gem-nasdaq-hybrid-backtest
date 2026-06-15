from pathlib import Path
import pandas as pd

CLEAN_DIR = Path("data_clean")
OUT_DIR = Path("outputs/tables")
OUT_DIR.mkdir(parents=True, exist_ok=True)

MARKET_FILES = [
    "msci_acwi.csv",
    "sp500.csv",
    "nasdaq100.csv",
    "developed_markets.csv",
    "emerging_markets.csv",
    "bonds.csv",
]

rows = []

for filename in MARKET_FILES:
    path = CLEAN_DIR / filename
    asset_id = path.stem

    if not path.exists():
        rows.append({
            "asset": asset_id,
            "exists": False,
            "n_months": 0,
            "start": None,
            "end": None,
            "missing_months": None,
            "first_value": None,
            "last_value": None,
            "total_return_pct": None,
        })
        continue

    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df = df.dropna(subset=["date", "value"]).sort_values("date")

    expected_months = pd.period_range(
        start=df["date"].min().to_period("M"),
        end=df["date"].max().to_period("M"),
        freq="M",
    )

    actual_months = df["date"].dt.to_period("M")
    missing_months = len(set(expected_months) - set(actual_months))

    first_value = df["value"].iloc[0]
    last_value = df["value"].iloc[-1]
    total_return_pct = (last_value / first_value - 1.0) * 100.0

    rows.append({
        "asset": asset_id,
        "exists": True,
        "n_months": len(df),
        "start": df["date"].min().strftime("%Y-%m-%d"),
        "end": df["date"].max().strftime("%Y-%m-%d"),
        "missing_months": missing_months,
        "first_value": first_value,
        "last_value": last_value,
        "total_return_pct": total_return_pct,
    })

audit = pd.DataFrame(rows)
out_path = OUT_DIR / "market_data_audit.csv"
audit.to_csv(out_path, index=False)

print(audit.to_string(index=False))
print()
print(f"Saved: {out_path}")