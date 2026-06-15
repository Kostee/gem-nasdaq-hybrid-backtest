from pathlib import Path
import math
import pandas as pd
import numpy as np

PRICES_PATH = Path("outputs/backtest_prices.csv")
SIGNALS_PATH = Path("outputs/gem_signals.csv")
CONTRIB_PATH = Path("data_clean/contribution_schedule_backtest.csv")

OUT_TABLES = Path("outputs/tables")
OUT_TRADES = Path("outputs/trades")
OUT_TABLES.mkdir(parents=True, exist_ok=True)
OUT_TRADES.mkdir(parents=True, exist_ok=True)

NASDAQ_ASSET = "nasdaq100"

STRATEGIES = [
    "nasdaq_buy_hold",
    "expanded_gem",
    "hybrid_never_sell_nasdaq",
]


def load_inputs():
    prices = pd.read_csv(PRICES_PATH)
    prices["date"] = pd.to_datetime(prices["date"])
    prices = prices.sort_values("date").reset_index(drop=True)

    signals = pd.read_csv(SIGNALS_PATH)
    signals["date"] = pd.to_datetime(signals["date"])
    signals = signals.sort_values("date").reset_index(drop=True)

    contrib = pd.read_csv(CONTRIB_PATH)
    contrib["date"] = pd.to_datetime(contrib["date"])
    contrib = contrib.sort_values("date").reset_index(drop=True)

    df = prices.merge(signals, on="date", how="left")
    df = df.merge(contrib[["date", "monthly_contribution"]], on="date", how="left")
    df["monthly_contribution"] = df["monthly_contribution"].fillna(0.0)

    asset_cols = [c for c in prices.columns if c != "date"]

    return df, asset_cols


def portfolio_value(holdings, prices_row, cash):
    value = cash
    for asset, qty in holdings.items():
        value += qty * float(prices_row[asset])
    return value


def buy_with_all_cash(asset, holdings, cash, prices_row, trade_log, date, strategy):
    if cash <= 1e-9:
        return cash

    price = float(prices_row[asset])
    qty = cash / price

    holdings[asset] = holdings.get(asset, 0.0) + qty

    trade_log.append({
        "date": date,
        "strategy": strategy,
        "action": "BUY",
        "asset": asset,
        "price": price,
        "quantity": qty,
        "gross_value": cash,
    })

    return 0.0


def sell_asset(asset, holdings, cash, prices_row, trade_log, date, strategy):
    qty = holdings.get(asset, 0.0)

    if qty <= 1e-12:
        holdings.pop(asset, None)
        return cash

    price = float(prices_row[asset])
    gross_value = qty * price
    cash += gross_value

    trade_log.append({
        "date": date,
        "strategy": strategy,
        "action": "SELL",
        "asset": asset,
        "price": price,
        "quantity": qty,
        "gross_value": gross_value,
    })

    holdings.pop(asset, None)
    return cash


def run_strategy(df, asset_cols, strategy):
    holdings = {}
    cash = 0.0

    records = []
    trade_log = []

    for _, row in df.iterrows():
        date = row["date"]
        signal = row["signal"]
        contribution = float(row["monthly_contribution"])

        cash += contribution

        if strategy == "nasdaq_buy_hold":
            cash = buy_with_all_cash(
                NASDAQ_ASSET, holdings, cash, row, trade_log, date, strategy
            )

        elif strategy == "expanded_gem":
            target = signal

            current_assets = list(holdings.keys())
            needs_rebalance = (
                len(current_assets) != 1
                or (len(current_assets) == 1 and current_assets[0] != target)
            )

            if needs_rebalance:
                for asset in list(holdings.keys()):
                    cash = sell_asset(asset, holdings, cash, row, trade_log, date, strategy)

            cash = buy_with_all_cash(
                target, holdings, cash, row, trade_log, date, strategy
            )

        elif strategy == "hybrid_never_sell_nasdaq":
            target = signal

            non_nasdaq_assets = [
                asset for asset in holdings.keys()
                if asset != NASDAQ_ASSET and holdings.get(asset, 0.0) > 1e-12
            ]

            # Jeżeli target = Nasdaq:
            # sprzedajemy wszystkie aktywa non-Nasdaq i kupujemy Nasdaq.
            if target == NASDAQ_ASSET:
                for asset in list(non_nasdaq_assets):
                    cash = sell_asset(asset, holdings, cash, row, trade_log, date, strategy)

                cash = buy_with_all_cash(
                    NASDAQ_ASSET, holdings, cash, row, trade_log, date, strategy
                )

            # Jeżeli target != Nasdaq:
            # stary Nasdaq zostaje nietknięty.
            # aktywny sleeve non-Nasdaq rotuje tylko wtedy, gdy trzyma coś innego niż target.
            else:
                needs_rotation = (
                    len(non_nasdaq_assets) != 1
                    or non_nasdaq_assets[0] != target
                )

                if needs_rotation:
                    for asset in list(non_nasdaq_assets):
                        cash = sell_asset(asset, holdings, cash, row, trade_log, date, strategy)

                cash = buy_with_all_cash(
                    target, holdings, cash, row, trade_log, date, strategy
                )

        else:
            raise ValueError(f"Unknown strategy: {strategy}")

        total_value = portfolio_value(holdings, row, cash)

        record = {
            "date": date,
            "strategy": strategy,
            "signal": signal,
            "monthly_contribution": contribution,
            "cash": cash,
            "total_value": total_value,
        }

        for asset in asset_cols:
            qty = holdings.get(asset, 0.0)
            record[f"{asset}_quantity"] = qty
            record[f"{asset}_value"] = qty * float(row[asset])

        records.append(record)

    result = pd.DataFrame(records)
    trades = pd.DataFrame(trade_log)

    return result, trades


def max_drawdown(values):
    curve = pd.Series(values).astype(float)
    running_max = curve.cummax()
    dd = curve / running_max - 1.0
    return float(dd.min())


def xirr_like_monthly_irr(cashflows):
    try:
        import numpy_financial as npf

        irr_m = npf.irr(cashflows)

        if irr_m is None or math.isnan(irr_m):
            return np.nan

        return (1.0 + irr_m) ** 12 - 1.0

    except Exception:
        return np.nan


def summarize(result):
    r = result.copy()
    r["date"] = pd.to_datetime(r["date"])
    r = r.sort_values("date")

    total_contrib = r["monthly_contribution"].sum()
    final_value = r["total_value"].iloc[-1]

    prev_value = r["total_value"].shift(1)
    monthly_ret = (r["total_value"] - r["monthly_contribution"]) / prev_value - 1.0
    monthly_ret = monthly_ret.replace([np.inf, -np.inf], np.nan).dropna()

    years = len(r) / 12.0

    cagr_final_vs_contrib = (
        (final_value / total_contrib) ** (1 / years) - 1.0
        if total_contrib > 0
        else np.nan
    )

    if len(monthly_ret) > 0:
        twr_cagr = (1.0 + monthly_ret).prod() ** (12.0 / len(monthly_ret)) - 1.0
        vol = monthly_ret.std() * np.sqrt(12)
        sharpe_no_rf = (
            monthly_ret.mean() / monthly_ret.std() * np.sqrt(12)
            if monthly_ret.std() > 0
            else np.nan
        )
    else:
        twr_cagr = np.nan
        vol = np.nan
        sharpe_no_rf = np.nan

    cashflows = [-x for x in r["monthly_contribution"].tolist()]
    cashflows[-1] += final_value
    money_weighted_return = xirr_like_monthly_irr(cashflows)

    return {
        "strategy": r["strategy"].iloc[0],
        "start": r["date"].iloc[0].strftime("%Y-%m-%d"),
        "end": r["date"].iloc[-1].strftime("%Y-%m-%d"),
        "months": len(r),
        "total_contributions": total_contrib,
        "final_value": final_value,
        "profit": final_value - total_contrib,
        "final_value_div_contributions": final_value / total_contrib if total_contrib > 0 else np.nan,
        "cagr_final_vs_contributions": cagr_final_vs_contrib,
        "twr_cagr": twr_cagr,
        "money_weighted_return_irr": money_weighted_return,
        "max_drawdown": max_drawdown(r["total_value"]),
        "annual_volatility": vol,
        "sharpe_no_rf": sharpe_no_rf,
    }


def main():
    df, asset_cols = load_inputs()

    all_summaries = []

    for strategy in STRATEGIES:
        print("=" * 80)
        print(f"Running strategy: {strategy}")

        result, trades = run_strategy(df, asset_cols, strategy)

        result_out = result.copy()
        result_out["date"] = result_out["date"].dt.strftime("%Y-%m-%d")

        result_path = OUT_TABLES / f"{strategy}_frictionless_monthly.csv"
        result_out.to_csv(result_path, index=False)

        trades_out = trades.copy()
        if not trades_out.empty:
            trades_out["date"] = pd.to_datetime(trades_out["date"]).dt.strftime("%Y-%m-%d")

        trades_path = OUT_TRADES / f"{strategy}_frictionless_trades.csv"
        trades_out.to_csv(trades_path, index=False)

        summary = summarize(result)
        all_summaries.append(summary)

        print(f"Saved monthly: {result_path}")
        print(f"Saved trades:  {trades_path}")
        print(f"Final value:   {summary['final_value']:.2f}")
        print(f"Contributed:   {summary['total_contributions']:.2f}")
        print(f"Profit:        {summary['profit']:.2f}")

    summary_df = pd.DataFrame(all_summaries)
    summary_path = OUT_TABLES / "summary_frictionless.csv"
    summary_df.to_csv(summary_path, index=False)

    print("=" * 80)
    print("SUMMARY")
    print(summary_df.to_string(index=False))
    print()
    print(f"Saved summary: {summary_path}")


if __name__ == "__main__":
    main()