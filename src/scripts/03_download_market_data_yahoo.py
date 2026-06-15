from pathlib import Path
import yaml
import pandas as pd
import yfinance as yf

CONFIG_PATH = Path("config/assets.yml")
OUT_DIR = Path("data_raw/yahoo")
OUT_DIR.mkdir(parents=True, exist_ok=True)

with open(CONFIG_PATH, "r", encoding="utf-8") as f:
    config = yaml.safe_load(f)

start_date = config["start_date"]
end_date = config["end_date"]
assets = config["assets"]

failed = []

for asset_id, meta in assets.items():
    ticker = meta.get("yahoo_ticker")

    if not ticker:
        print(f"SKIP {asset_id}: no yahoo_ticker")
        continue

    print("=" * 80)
    print(f"Downloading {asset_id}: {ticker}")
    print(f"Name: {meta.get('name')}")

    try:
        df = yf.download(
            ticker,
            start=start_date,
            end=end_date,
            interval="1d",
            auto_adjust=False,
            progress=False,
            threads=False,
        )

        if df.empty:
            print(f"WARNING: empty data for {asset_id} / {ticker}")
            failed.append({
                "asset_id": asset_id,
                "ticker": ticker,
                "reason": "empty dataframe",
            })
            continue

        # Newer yfinance versions may return MultiIndex columns even for one ticker.
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [col[0] for col in df.columns]

        df = df.reset_index()

        out_path = OUT_DIR / f"{asset_id}.csv"
        df.to_csv(out_path, index=False)

        print(f"Saved: {out_path}")
        print(f"Rows: {len(df)}")
        print(f"First date: {df['Date'].min()}")
        print(f"Last date:  {df['Date'].max()}")

    except Exception as e:
        print(f"ERROR for {asset_id} / {ticker}: {e}")
        failed.append({
            "asset_id": asset_id,
            "ticker": ticker,
            "reason": str(e),
        })

if failed:
    failed_path = OUT_DIR / "_failed_downloads.csv"
    pd.DataFrame(failed).to_csv(failed_path, index=False)
    print("=" * 80)
    print("Some downloads failed:")
    print(pd.DataFrame(failed))
    print(f"Saved failed list to: {failed_path}")
else:
    print("=" * 80)
    print("All Yahoo downloads completed successfully.")