from pathlib import Path
import pandas as pd

CONTRIBUTION_START_DATE = "1999-03-01"
BASE_MONTHLY_CONTRIBUTION = 100.0

RAW_PATH = Path("data_raw/fred/cpi_us.csv")
OUT_DIR = Path("data_clean")
OUT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(RAW_PATH)
df["date"] = pd.to_datetime(df["date"])
df = df.sort_values("date")

base_cpi = df["cpi"].iloc[0]

df["inflation_multiplier"] = df["cpi"] / base_cpi
df["monthly_contribution"] = BASE_MONTHLY_CONTRIBUTION * df["inflation_multiplier"]

out = df[["date", "cpi", "inflation_multiplier", "monthly_contribution"]].copy()
out["date"] = out["date"].dt.strftime("%Y-%m-%d")

out_path = OUT_DIR / "contribution_schedule.csv"
out.to_csv(out_path, index=False)

print(f"Saved: {out_path}")
print(out.head())
print(out.tail())