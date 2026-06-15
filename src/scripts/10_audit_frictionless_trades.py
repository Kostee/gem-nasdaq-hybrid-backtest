from pathlib import Path
import pandas as pd

TRADES_DIR = Path("outputs/trades")
OUT_PATH = Path("outputs/tables/frictionless_trade_audit.csv")
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)

trade_files = sorted(TRADES_DIR.glob("*_frictionless_trades.csv"))

rows = []

for path in trade_files:
    df = pd.read_csv(path)

    strategy = path.name.replace("_frictionless_trades.csv", "")

    if df.empty:
        rows.append({
            "strategy": strategy,
            "n_trades": 0,
            "n_buys": 0,
            "n_sells": 0,
            "gross_buys": 0.0,
            "gross_sells": 0.0,
            "first_trade": None,
            "last_trade": None,
        })
        continue

    df["date"] = pd.to_datetime(df["date"])
    df["gross_value"] = pd.to_numeric(df["gross_value"], errors="coerce").fillna(0.0)

    rows.append({
        "strategy": strategy,
        "n_trades": len(df),
        "n_buys": int((df["action"] == "BUY").sum()),
        "n_sells": int((df["action"] == "SELL").sum()),
        "gross_buys": float(df.loc[df["action"] == "BUY", "gross_value"].sum()),
        "gross_sells": float(df.loc[df["action"] == "SELL", "gross_value"].sum()),
        "first_trade": df["date"].min().strftime("%Y-%m-%d"),
        "last_trade": df["date"].max().strftime("%Y-%m-%d"),
    })

audit = pd.DataFrame(rows)
audit.to_csv(OUT_PATH, index=False)

print(audit.to_string(index=False))
print()
print(f"Saved: {OUT_PATH}")