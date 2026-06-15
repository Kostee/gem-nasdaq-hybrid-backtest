from pathlib import Path
import pandas as pd
import numpy as np

LOOKBACK_MONTHS = 12
BASE_MONTHLY_CONTRIBUTION = 100.0

PRICES_PATH = Path("outputs/monthly_prices_wide_common.csv")
CPI_PATH = Path("data_raw/fred/cpi_us.csv")

OUT_DIR = Path("outputs")
CLEAN_DIR = Path("data_clean")
OUT_DIR.mkdir(parents=True, exist_ok=True)
CLEAN_DIR.mkdir(parents=True, exist_ok=True)

prices = pd.read_csv(PRICES_PATH)
prices["date"] = pd.to_datetime(prices["date"])
prices = prices.sort_values("date").reset_index(drop=True)

asset_cols = [c for c in prices.columns if c != "date"]

for col in asset_cols:
    prices[col] = pd.to_numeric(prices[col], errors="coerce")

prices = prices.dropna(subset=asset_cols).reset_index(drop=True)

# 12M momentum
momentum_values = prices[asset_cols] / prices[asset_cols].shift(LOOKBACK_MONTHS) - 1.0

# idxmax nie lubi wierszy, gdzie wszystko jest NaN.
raw_signal = pd.Series(index=prices.index, dtype="object")
valid_momentum_rows = momentum_values.notna().any(axis=1)
raw_signal.loc[valid_momentum_rows] = momentum_values.loc[valid_momentum_rows].idxmax(axis=1)

# Bez look-ahead bias:
# momentum znane na końcu miesiąca t obowiązuje w miesiącu t+1.
tradable_signal = raw_signal.shift(1)

signals = pd.DataFrame({
    "date": prices["date"],
    "signal": tradable_signal,
})

valid_signals = signals["signal"].notna()

if not valid_signals.any():
    raise RuntimeError("No valid GEM signals were generated. Check price data and lookback window.")

first_valid_signal_date = signals.loc[valid_signals, "date"].iloc[0]

prices_bt = prices[prices["date"] >= first_valid_signal_date].copy().reset_index(drop=True)
signals_bt = signals[signals["date"] >= first_valid_signal_date].copy().reset_index(drop=True)

# Harmonogram wpłat resetowany do 100 USD na początku właściwego backtestu.
cpi = pd.read_csv(CPI_PATH)
cpi["date"] = pd.to_datetime(cpi["date"])
cpi["cpi"] = pd.to_numeric(cpi["cpi"], errors="coerce")
cpi = cpi.dropna(subset=["date", "cpi"]).sort_values("date")
cpi["month"] = cpi["date"].dt.to_period("M")

contrib = prices_bt[["date"]].copy()
contrib["month"] = contrib["date"].dt.to_period("M")
contrib = contrib.merge(cpi[["month", "cpi"]], on="month", how="left")
contrib["cpi"] = contrib["cpi"].ffill()

if contrib["cpi"].isna().any():
    raise RuntimeError("Missing CPI values in backtest contribution schedule.")

base_cpi = contrib["cpi"].iloc[0]
contrib["inflation_multiplier"] = contrib["cpi"] / base_cpi
contrib["monthly_contribution"] = BASE_MONTHLY_CONTRIBUTION * contrib["inflation_multiplier"]
contrib = contrib[["date", "cpi", "inflation_multiplier", "monthly_contribution"]]

# Zapis
prices_bt_out = prices_bt.copy()
signals_bt_out = signals_bt.copy()
contrib_out = contrib.copy()

prices_bt_out["date"] = prices_bt_out["date"].dt.strftime("%Y-%m-%d")
signals_bt_out["date"] = signals_bt_out["date"].dt.strftime("%Y-%m-%d")
contrib_out["date"] = contrib_out["date"].dt.strftime("%Y-%m-%d")

prices_bt_out.to_csv(OUT_DIR / "backtest_prices.csv", index=False)
signals_bt_out.to_csv(OUT_DIR / "gem_signals.csv", index=False)
contrib_out.to_csv(CLEAN_DIR / "contribution_schedule_backtest.csv", index=False)

momentum_out = pd.DataFrame({"date": prices["date"]})
for col in asset_cols:
    momentum_out[col] = momentum_values[col]

momentum_out["raw_signal"] = raw_signal
momentum_out["tradable_signal_next_month"] = tradable_signal
momentum_out["date"] = momentum_out["date"].dt.strftime("%Y-%m-%d")
momentum_out.to_csv(OUT_DIR / "momentum_12m.csv", index=False)

print("Saved:")
print(f" - {OUT_DIR / 'backtest_prices.csv'}")
print(f" - {OUT_DIR / 'gem_signals.csv'}")
print(f" - {OUT_DIR / 'momentum_12m.csv'}")
print(f" - {CLEAN_DIR / 'contribution_schedule_backtest.csv'}")
print()
print(f"Common data start:        {prices['date'].iloc[0].date()}")
print(f"Common data end:          {prices['date'].iloc[-1].date()}")
print(f"First raw 12M signal:     {signals.loc[raw_signal.notna(), 'date'].iloc[0].date()}")
print(f"First tradable signal:    {first_valid_signal_date.date()}")
print(f"Backtest months:          {len(prices_bt)}")
print(f"Assets:                   {asset_cols}")
print()
print("Signals HEAD:")
print(signals_bt_out.head(10).to_string(index=False))
print()
print("Contributions HEAD:")
print(contrib_out.head().to_string(index=False))
print()
print("Contributions TAIL:")
print(contrib_out.tail().to_string(index=False))