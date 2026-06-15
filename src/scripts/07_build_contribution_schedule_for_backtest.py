from pathlib import Path
import pandas as pd

BASE_MONTHLY_CONTRIBUTION = 100.0

CPI_PATH = Path("data_raw/fred/cpi_us.csv")
PRICES_PATH = Path("outputs/monthly_prices_wide_common.csv")
OUT_PATH = Path("data_clean/contribution_schedule.csv")

if not CPI_PATH.exists():
    raise FileNotFoundError(f"Missing CPI file: {CPI_PATH}")

if not PRICES_PATH.exists():
    raise FileNotFoundError(f"Missing common prices file: {PRICES_PATH}")

cpi = pd.read_csv(CPI_PATH)
cpi["date"] = pd.to_datetime(cpi["date"], errors="coerce")
cpi["cpi"] = pd.to_numeric(cpi["cpi"], errors="coerce")
cpi = cpi.dropna(subset=["date", "cpi"]).sort_values("date")

prices = pd.read_csv(PRICES_PATH)
prices["date"] = pd.to_datetime(prices["date"], errors="coerce")
prices = prices.dropna(subset=["date"]).sort_values("date")

if prices.empty:
    raise RuntimeError("Common prices table is empty.")

common_start = prices["date"].min()
common_end = prices["date"].max()

cpi["month"] = cpi["date"].dt.to_period("M")

price_months = prices[["date"]].copy()
price_months["month"] = price_months["date"].dt.to_period("M")
price_months = price_months.drop_duplicates(subset=["month"])

schedule = price_months.merge(cpi[["month", "cpi"]], on="month", how="left")
schedule = schedule.sort_values("date")

# Jeśli CPI dla najnowszego miesiąca jeszcze nie istnieje, używamy ostatniego znanego CPI.
schedule["cpi"] = schedule["cpi"].ffill()

if schedule["cpi"].isna().any():
    missing = schedule[schedule["cpi"].isna()]
    raise RuntimeError(f"Some CPI values are missing even after forward-fill:\n{missing}")

base_cpi = schedule["cpi"].iloc[0]

schedule["inflation_multiplier"] = schedule["cpi"] / base_cpi
schedule["monthly_contribution"] = BASE_MONTHLY_CONTRIBUTION * schedule["inflation_multiplier"]

out = schedule[["date", "cpi", "inflation_multiplier", "monthly_contribution"]].copy()
out["date"] = out["date"].dt.strftime("%Y-%m-%d")

OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
out.to_csv(OUT_PATH, index=False)

print(f"Saved: {OUT_PATH}")
print(f"Common price start: {common_start.date()}")
print(f"Common price end:   {common_end.date()}")
print(f"Base CPI:           {base_cpi}")
print()
print("HEAD:")
print(out.head().to_string(index=False))
print()
print("TAIL:")
print(out.tail().to_string(index=False))
print()
print(f"Rows: {len(out)}")