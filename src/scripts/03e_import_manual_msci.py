from pathlib import Path
from datetime import date, datetime
import re

import pandas as pd

IN_DIR = Path("data_raw/msci_manual")
RAW_OUT_DIR = Path("data_raw/yahoo")
CLEAN_OUT_DIR = Path("data_clean")
AUDIT_OUT_DIR = Path("outputs/tables")

RAW_OUT_DIR.mkdir(parents=True, exist_ok=True)
CLEAN_OUT_DIR.mkdir(parents=True, exist_ok=True)
AUDIT_OUT_DIR.mkdir(parents=True, exist_ok=True)

ASSETS = {
    "msci_acwi": [
        "msci_acwi.xls",
        "msci_acwi.xlsx",
        "msci_acwi.csv",
        "msci_acwi_msci.xls",
        "msci_acwi_msci.xlsx",
        "msci_acwi_msci.csv",
    ],
    "developed_markets": [
        "msci_world.xls",
        "msci_world.xlsx",
        "msci_world.csv",
        "developed_markets_msci.xls",
        "developed_markets_msci.xlsx",
        "developed_markets_msci.csv",
    ],
    "emerging_markets": [
        "msci_emerging_martkets.xls",  # literówka z pobranego pliku
        "msci_emerging_markets.xls",
        "msci_emerging_martkets.xlsx",
        "msci_emerging_markets.xlsx",
        "msci_emerging_martkets.csv",
        "msci_emerging_markets.csv",
        "emerging_markets_msci.xls",
        "emerging_markets_msci.xlsx",
        "emerging_markets_msci.csv",
    ],
}

MIN_DATE = pd.Timestamp("1999-03-04")
MAX_DATE = pd.Timestamp("2026-06-15")


def find_existing_file(candidates: list[str]) -> Path:
    for filename in candidates:
        path = IN_DIR / filename
        if path.exists():
            return path
    raise FileNotFoundError(
        f"None of these files exist in {IN_DIR}: {candidates}"
    )


def read_workbook_or_csv(path: Path) -> dict[str, pd.DataFrame]:
    suffix = path.suffix.lower()

    if suffix == ".csv":
        return {"csv": pd.read_csv(path, header=None)}

    if suffix in [".xls", ".xlsx"]:
        xls = pd.ExcelFile(path)
        sheets = {}
        for sheet_name in xls.sheet_names:
            sheets[sheet_name] = pd.read_excel(
                path,
                sheet_name=sheet_name,
                header=None,
            )
        return sheets

    raise ValueError(f"Unsupported file type: {path}")


def parse_date_value(x):
    if pd.isna(x):
        return pd.NaT

    if isinstance(x, pd.Timestamp):
        return x

    if isinstance(x, (datetime, date)):
        return pd.Timestamp(x)

    s = str(x).strip()
    if not s or s.lower() in ["nan", "none", "null", "-", "--"]:
        return pd.NaT

    # Nie traktujemy czystych liczb jako dat, bo to zwykle poziomy indeksu.
    if re.fullmatch(r"\d+(\.\d+)?", s):
        return pd.NaT

    parsed = pd.to_datetime(s, errors="coerce", dayfirst=False)

    if pd.isna(parsed):
        return pd.NaT

    if parsed < pd.Timestamp("1980-01-01") or parsed > pd.Timestamp("2035-12-31"):
        return pd.NaT

    return parsed


def parse_number_value(x):
    if pd.isna(x):
        return None

    if isinstance(x, (int, float)):
        return float(x)

    s = str(x).strip()

    if not s or s.lower() in ["nan", "none", "null", "-", "--"]:
        return None

    s = s.replace(",", "")
    s = s.replace("%", "")
    s = s.replace('"', "")
    s = s.replace(" ", "")

    value = pd.to_numeric(s, errors="coerce")

    if pd.isna(value):
        return None

    return float(value)


def find_best_date_value_pair(df: pd.DataFrame):
    df = df.copy()
    df.columns = list(range(df.shape[1]))

    date_series_by_col = {}
    numeric_series_by_col = {}

    for col in df.columns:
        dates = df[col].apply(parse_date_value)
        dates = dates.where((dates >= pd.Timestamp("1980-01-01")) & (dates <= pd.Timestamp("2035-12-31")))

        nums = df[col].apply(parse_number_value)
        nums = pd.to_numeric(nums, errors="coerce")

        date_count = int(dates.notna().sum())
        num_count = int(nums.notna().sum())

        if date_count >= 12:
            date_series_by_col[col] = dates

        if num_count >= 12:
            numeric_series_by_col[col] = nums

    best = None

    for date_col, dates in date_series_by_col.items():
        for value_col, values in numeric_series_by_col.items():
            if value_col == date_col:
                continue

            valid = dates.notna() & values.notna() & (values > 0)
            overlap = int(valid.sum())

            if overlap < 12:
                continue

            # Preferujemy kolumnę wartości blisko i na prawo od daty.
            distance_penalty = abs(value_col - date_col)
            right_bonus = 5 if value_col > date_col else 0
            score = overlap * 1000 + right_bonus - distance_penalty

            candidate = {
                "score": score,
                "overlap": overlap,
                "date_col": date_col,
                "value_col": value_col,
                "dates": dates,
                "values": values,
            }

            if best is None or candidate["score"] > best["score"]:
                best = candidate

    if best is None:
        raise ValueError("Could not find a date/value column pair.")

    out = pd.DataFrame({
        "Date": best["dates"],
        "Adj Close": best["values"],
    })

    out = out.dropna(subset=["Date", "Adj Close"])
    out = out[out["Adj Close"] > 0]
    out = out.sort_values("Date")
    out = out.drop_duplicates(subset=["Date"], keep="last")

    return out, best


def import_one_asset(asset_id: str, path: Path):
    print("=" * 100)
    print(f"Importing {asset_id}: {path}")

    sheets = read_workbook_or_csv(path)

    best_result = None

    for sheet_name, df in sheets.items():
        try:
            out, meta = find_best_date_value_pair(df)

            # Przycinamy do okresu badania.
            out = out[(out["Date"] >= MIN_DATE) & (out["Date"] <= MAX_DATE)]

            if out.empty:
                continue

            candidate = {
                "sheet_name": sheet_name,
                "data": out,
                "meta": meta,
                "n_rows": len(out),
                "start": out["Date"].min(),
                "end": out["Date"].max(),
            }

            if best_result is None or candidate["n_rows"] > best_result["n_rows"]:
                best_result = candidate

        except Exception as e:
            print(f"  Sheet {sheet_name!r} skipped: {e}")

    if best_result is None:
        raise RuntimeError(f"No usable data found in {path}")

    out = best_result["data"].copy()

    # Format kompatybilny z yfinance.
    raw = out.copy()
    raw["Close"] = raw["Adj Close"]
    raw["Open"] = raw["Adj Close"]
    raw["High"] = raw["Adj Close"]
    raw["Low"] = raw["Adj Close"]
    raw["Volume"] = 0

    raw["Date"] = raw["Date"].dt.strftime("%Y-%m-%d")

    raw_path = RAW_OUT_DIR / f"{asset_id}.csv"
    raw[["Date", "Adj Close", "Close", "High", "Low", "Open", "Volume"]].to_csv(raw_path, index=False)

    # Od razu robimy też wersję miesięczną: ostatnia obserwacja miesiąca.
    monthly = out.copy()
    monthly = (
        monthly.set_index("Date")
        .resample("ME")
        .last()
        .dropna()
        .reset_index()
    )

    monthly = monthly.rename(columns={"Date": "date", "Adj Close": "value"})
    monthly["date"] = monthly["date"].dt.strftime("%Y-%m-%d")

    clean_path = CLEAN_OUT_DIR / f"{asset_id}.csv"
    monthly[["date", "value"]].to_csv(clean_path, index=False)

    print(f"Used sheet: {best_result['sheet_name']}")
    print(f"Date column index:  {best_result['meta']['date_col']}")
    print(f"Value column index: {best_result['meta']['value_col']}")
    print(f"Raw rows: {len(raw)}")
    print(f"Monthly rows: {len(monthly)}")
    print(f"First raw date: {raw['Date'].iloc[0]}")
    print(f"Last raw date:  {raw['Date'].iloc[-1]}")
    print(f"Saved raw:   {raw_path}")
    print(f"Saved clean: {clean_path}")
    print()
    print("Monthly HEAD:")
    print(monthly.head())
    print()
    print("Monthly TAIL:")
    print(monthly.tail())

    return {
        "asset": asset_id,
        "source_file": str(path),
        "used_sheet": best_result["sheet_name"],
        "date_col_index": best_result["meta"]["date_col"],
        "value_col_index": best_result["meta"]["value_col"],
        "raw_rows": len(raw),
        "monthly_rows": len(monthly),
        "first_raw_date": raw["Date"].iloc[0],
        "last_raw_date": raw["Date"].iloc[-1],
        "first_monthly_date": monthly["date"].iloc[0],
        "last_monthly_date": monthly["date"].iloc[-1],
        "first_monthly_value": float(monthly["value"].iloc[0]),
        "last_monthly_value": float(monthly["value"].iloc[-1]),
    }


audit_rows = []

for asset_id, candidates in ASSETS.items():
    path = find_existing_file(candidates)
    audit_rows.append(import_one_asset(asset_id, path))

audit = pd.DataFrame(audit_rows)

audit_path = AUDIT_OUT_DIR / "msci_import_audit.csv"
audit.to_csv(audit_path, index=False)

print("=" * 100)
print("MSCI import audit:")
print(audit.to_string(index=False))
print(f"\nSaved audit: {audit_path}")