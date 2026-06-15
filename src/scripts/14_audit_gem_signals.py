from pathlib import Path
import pandas as pd

SIGNALS_PATH = Path("outputs/gem_signals.csv")
OUT_PATH = Path("outputs/tables/gem_signal_audit.csv")
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(SIGNALS_PATH)
df["date"] = pd.to_datetime(df["date"])
df = df.sort_values("date")

counts = (
    df["signal"]
    .value_counts()
    .rename_axis("asset")
    .reset_index(name="months")
)

counts["share"] = counts["months"] / counts["months"].sum()

# Liczba wejść w dany sygnał.
df["previous_signal"] = df["signal"].shift(1)
switches = df[df["signal"] != df["previous_signal"]].copy()

entries = (
    switches["signal"]
    .value_counts()
    .rename_axis("asset")
    .reset_index(name="entries")
)

out = counts.merge(entries, on="asset", how="left")
out["entries"] = out["entries"].fillna(0).astype(int)
out = out.sort_values("months", ascending=False)

out.to_csv(OUT_PATH, index=False)

print(out.to_string(index=False))
print()
print(f"Saved: {OUT_PATH}")

print()
print("First 20 signals:")
print(df[["date", "signal"]].head(20).to_string(index=False))

print()
print("Last 20 signals:")
print(df[["date", "signal"]].tail(20).to_string(index=False))