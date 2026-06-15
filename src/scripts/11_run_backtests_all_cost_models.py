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

COST_MODELS = {
    "frictionless": {
        "tax_rate": 0.0,
        "buy_fee_rate": 0.0,
        "sell_fee_rate": 0.0,
    },
    "taxable_poland_19": {
        "tax_rate": 0.19,
        "buy_fee_rate": 0.0,
        "sell_fee_rate": 0.0,
    },
    "ike_xtb_like": {
        "tax_rate": 0.0,
        "buy_fee_rate": 0.005,
        "sell_fee_rate": 0.005,
    },
}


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


def add_lot(lots, asset, qty, cost_basis, date):
    if qty <= 1e-12:
        return

    lots.setdefault(asset, [])
    lots[asset].append({
        "date": date,
        "quantity": qty,
        "cost_basis": cost_basis,
    })


def close_lots_fifo(lots, asset, quantity_to_sell):
    if quantity_to_sell <= 1e-12:
        return 0.0

    asset_lots = lots.get(asset, [])
    remaining = quantity_to_sell
    cost_basis_sold = 0.0
    new_lots = []

    for lot in asset_lots:
        lot_qty = float(lot["quantity"])
        lot_basis = float(lot["cost_basis"])

        if remaining <= 1e-12:
            new_lots.append(lot)
            continue

        if lot_qty <= remaining + 1e-12:
            cost_basis_sold += lot_basis
            remaining -= lot_qty
        else:
            fraction = remaining / lot_qty
            sold_basis = lot_basis * fraction
            remaining_basis = lot_basis - sold_basis
            remaining_qty = lot_qty - remaining

            cost_basis_sold += sold_basis

            new_lots.append({
                "date": lot["date"],
                "quantity": remaining_qty,
                "cost_basis": remaining_basis,
            })

            remaining = 0.0

    if remaining > 1e-6:
        raise RuntimeError(
            f"Trying to sell more {asset} than available in lots. Remaining={remaining}"
        )

    lots[asset] = new_lots
    if not lots[asset]:
        lots.pop(asset, None)

    return cost_basis_sold


def buy_with_all_cash(asset, holdings, lots, cash, prices_row, trade_log, date, strategy, cost_model_name, cost_model):
    if cash <= 1e-9:
        return cash

    price = float(prices_row[asset])
    buy_fee_rate = float(cost_model["buy_fee_rate"])

    # Jeśli mamy cash C i opłatę f, to:
    # gross_buy + fee = C
    # fee = gross_buy * f
    # gross_buy = C / (1 + f)
    gross_buy_value = cash / (1.0 + buy_fee_rate)
    buy_fee = gross_buy_value * buy_fee_rate
    total_cash_used = gross_buy_value + buy_fee

    qty = gross_buy_value / price

    holdings[asset] = holdings.get(asset, 0.0) + qty

    # Cost basis obejmuje koszt zakupu razem z prowizją/opłatą.
    add_lot(
        lots=lots,
        asset=asset,
        qty=qty,
        cost_basis=total_cash_used,
        date=date,
    )

    trade_log.append({
        "date": date,
        "strategy": strategy,
        "cost_model": cost_model_name,
        "action": "BUY",
        "asset": asset,
        "price": price,
        "quantity": qty,
        "gross_value": gross_buy_value,
        "buy_fee": buy_fee,
        "sell_fee": 0.0,
        "cost_basis_sold": 0.0,
        "realized_gain": 0.0,
        "tax_paid": 0.0,
        "cash_after_trade": 0.0,
    })

    return max(cash - total_cash_used, 0.0)


def sell_asset_all(asset, holdings, lots, cash, prices_row, trade_log, date, strategy, cost_model_name, cost_model):
    qty = holdings.get(asset, 0.0)

    if qty <= 1e-12:
        holdings.pop(asset, None)
        return cash

    price = float(prices_row[asset])

    gross_sale_value = qty * price
    sell_fee_rate = float(cost_model["sell_fee_rate"])
    sell_fee = gross_sale_value * sell_fee_rate

    cost_basis_sold = close_lots_fifo(lots, asset, qty)

    net_sale_before_tax = gross_sale_value - sell_fee
    realized_gain = net_sale_before_tax - cost_basis_sold

    tax_rate = float(cost_model["tax_rate"])
    tax_paid = max(realized_gain, 0.0) * tax_rate

    net_cash_received = net_sale_before_tax - tax_paid
    cash += net_cash_received

    trade_log.append({
        "date": date,
        "strategy": strategy,
        "cost_model": cost_model_name,
        "action": "SELL",
        "asset": asset,
        "price": price,
        "quantity": qty,
        "gross_value": gross_sale_value,
        "buy_fee": 0.0,
        "sell_fee": sell_fee,
        "cost_basis_sold": cost_basis_sold,
        "realized_gain": realized_gain,
        "tax_paid": tax_paid,
        "cash_after_trade": cash,
    })

    holdings.pop(asset, None)
    return cash


def run_strategy(df, asset_cols, strategy, cost_model_name, cost_model):
    holdings = {}
    lots = {}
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
                NASDAQ_ASSET, holdings, lots, cash, row, trade_log,
                date, strategy, cost_model_name, cost_model
            )

        elif strategy == "expanded_gem":
            target = signal

            current_assets = [
                asset for asset in holdings.keys()
                if holdings.get(asset, 0.0) > 1e-12
            ]

            needs_rebalance = (
                len(current_assets) != 1
                or (len(current_assets) == 1 and current_assets[0] != target)
            )

            if needs_rebalance:
                for asset in list(current_assets):
                    cash = sell_asset_all(
                        asset, holdings, lots, cash, row, trade_log,
                        date, strategy, cost_model_name, cost_model
                    )

            cash = buy_with_all_cash(
                target, holdings, lots, cash, row, trade_log,
                date, strategy, cost_model_name, cost_model
            )

        elif strategy == "hybrid_never_sell_nasdaq":
            target = signal

            non_nasdaq_assets = [
                asset for asset in holdings.keys()
                if asset != NASDAQ_ASSET and holdings.get(asset, 0.0) > 1e-12
            ]

            if target == NASDAQ_ASSET:
                # Sprzedajemy tylko aktywny sleeve non-Nasdaq.
                # Nasdaq nigdy nie jest sprzedawany.
                for asset in list(non_nasdaq_assets):
                    cash = sell_asset_all(
                        asset, holdings, lots, cash, row, trade_log,
                        date, strategy, cost_model_name, cost_model
                    )

                cash = buy_with_all_cash(
                    NASDAQ_ASSET, holdings, lots, cash, row, trade_log,
                    date, strategy, cost_model_name, cost_model
                )

            else:
                # Nasdaq zostaje nietknięty.
                # Sleeve non-Nasdaq rotuje tylko, jeśli trzeba.
                needs_rotation = (
                    len(non_nasdaq_assets) != 1
                    or non_nasdaq_assets[0] != target
                )

                if needs_rotation:
                    for asset in list(non_nasdaq_assets):
                        cash = sell_asset_all(
                            asset, holdings, lots, cash, row, trade_log,
                            date, strategy, cost_model_name, cost_model
                        )

                cash = buy_with_all_cash(
                    target, holdings, lots, cash, row, trade_log,
                    date, strategy, cost_model_name, cost_model
                )

        else:
            raise ValueError(f"Unknown strategy: {strategy}")

        total_value = portfolio_value(holdings, row, cash)

        record = {
            "date": date,
            "strategy": strategy,
            "cost_model": cost_model_name,
            "signal": signal,
            "monthly_contribution": contribution,
            "cash": cash,
            "total_value": total_value,
            "total_tax_paid_cumulative": sum(t.get("tax_paid", 0.0) for t in trade_log),
            "total_fees_paid_cumulative": sum(
                t.get("buy_fee", 0.0) + t.get("sell_fee", 0.0)
                for t in trade_log
            ),
        }

        for asset in asset_cols:
            qty = holdings.get(asset, 0.0)
            record[f"{asset}_quantity"] = qty
            record[f"{asset}_value"] = qty * float(row[asset])

        records.append(record)

    result = pd.DataFrame(records)
    trades = pd.DataFrame(trade_log)

    # Terminal liquidation simulation: sprzedajemy wszystko na końcowej dacie
    # na kopii portfela, żeby nie zmieniać miesięcznego przebiegu strategii.
    terminal_holdings = dict(holdings)
    terminal_lots = {
        asset: [dict(lot) for lot in asset_lots]
        for asset, asset_lots in lots.items()
    }
    terminal_cash = cash
    terminal_trade_log = []

    last_row = df.iloc[-1]
    last_date = last_row["date"]

    for asset in list(terminal_holdings.keys()):
        terminal_cash = sell_asset_all(
            asset,
            terminal_holdings,
            terminal_lots,
            terminal_cash,
            last_row,
            terminal_trade_log,
            last_date,
            strategy,
            cost_model_name,
            cost_model,
        )

    terminal_trades = pd.DataFrame(terminal_trade_log)
    terminal_liquidation_value = terminal_cash

    result.attrs["terminal_liquidation_value"] = terminal_liquidation_value
    result.attrs["terminal_liquidation_trades"] = terminal_trades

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


def summarize(result, trades):
    r = result.copy()
    r["date"] = pd.to_datetime(r["date"])
    r = r.sort_values("date")

    total_contrib = r["monthly_contribution"].sum()
    final_value = r["total_value"].iloc[-1]
    terminal_liquidation_value = result.attrs.get("terminal_liquidation_value", final_value)
    terminal_liquidation_trades = result.attrs.get("terminal_liquidation_trades", pd.DataFrame())

    if trades.empty:
        total_tax_paid = 0.0
        total_buy_fees = 0.0
        total_sell_fees = 0.0
        n_buys = 0
        n_sells = 0
        gross_buys = 0.0
        gross_sells = 0.0
    else:
        total_tax_paid = float(trades["tax_paid"].sum())
        total_buy_fees = float(trades["buy_fee"].sum())
        total_sell_fees = float(trades["sell_fee"].sum())
        n_buys = int((trades["action"] == "BUY").sum())
        n_sells = int((trades["action"] == "SELL").sum())
        gross_buys = float(trades.loc[trades["action"] == "BUY", "gross_value"].sum())
        gross_sells = float(trades.loc[trades["action"] == "SELL", "gross_value"].sum())

    total_fees_paid = total_buy_fees + total_sell_fees
    if terminal_liquidation_trades is not None and not terminal_liquidation_trades.empty:
        terminal_tax_paid = float(terminal_liquidation_trades["tax_paid"].sum())
        terminal_fees_paid = float(
            terminal_liquidation_trades["buy_fee"].sum()
            + terminal_liquidation_trades["sell_fee"].sum()
        )
    else:
        terminal_tax_paid = 0.0
        terminal_fees_paid = 0.0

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
        "cost_model": r["cost_model"].iloc[0],
        "start": r["date"].iloc[0].strftime("%Y-%m-%d"),
        "end": r["date"].iloc[-1].strftime("%Y-%m-%d"),
        "months": len(r),
        "total_contributions": total_contrib,
        "final_value_mark_to_market": final_value,
        "profit_mark_to_market": final_value - total_contrib,
        "final_value_after_terminal_liquidation": terminal_liquidation_value,
        "profit_after_terminal_liquidation": terminal_liquidation_value - total_contrib,
        "final_value_div_contributions": final_value / total_contrib if total_contrib > 0 else np.nan,
        "cagr_final_vs_contributions": cagr_final_vs_contrib,
        "twr_cagr": twr_cagr,
        "money_weighted_return_irr": money_weighted_return,
        "max_drawdown": max_drawdown(r["total_value"]),
        "annual_volatility": vol,
        "sharpe_no_rf": sharpe_no_rf,
        "n_buys": n_buys,
        "n_sells": n_sells,
        "gross_buys": gross_buys,
        "gross_sells": gross_sells,
        "total_tax_paid": total_tax_paid,
        "total_buy_fees": total_buy_fees,
        "total_sell_fees": total_sell_fees,
        "total_fees_paid": total_fees_paid,
        "total_tax_and_fees": total_tax_paid + total_fees_paid,
        "terminal_tax_paid": terminal_tax_paid,
        "terminal_fees_paid": terminal_fees_paid,
        "terminal_tax_and_fees": terminal_tax_paid + terminal_fees_paid,
    }


def safe_name(strategy, cost_model_name):
    return f"{strategy}_{cost_model_name}"


def main():
    df, asset_cols = load_inputs()

    all_summaries = []

    for cost_model_name, cost_model in COST_MODELS.items():
        for strategy in STRATEGIES:
            print("=" * 100)
            print(f"Running strategy={strategy} | cost_model={cost_model_name}")

            result, trades = run_strategy(df, asset_cols, strategy, cost_model_name, cost_model)

            base = safe_name(strategy, cost_model_name)

            result_out = result.copy()
            result_out["date"] = result_out["date"].dt.strftime("%Y-%m-%d")
            result_path = OUT_TABLES / f"{base}_monthly.csv"
            result_out.to_csv(result_path, index=False)

            trades_out = trades.copy()
            if not trades_out.empty:
                trades_out["date"] = pd.to_datetime(trades_out["date"]).dt.strftime("%Y-%m-%d")

            trades_path = OUT_TRADES / f"{base}_trades.csv"
            trades_out.to_csv(trades_path, index=False)

            summary = summarize(result, trades)
            all_summaries.append(summary)

            print(f"Saved monthly: {result_path}")
            print(f"Saved trades:  {trades_path}")
            print(f"Final value MTM:          {summary['final_value_mark_to_market']:.2f}")
            print(f"Final value liquidated:   {summary['final_value_after_terminal_liquidation']:.2f}")
            print(f"Contributed:              {summary['total_contributions']:.2f}")
            print(f"Profit MTM:               {summary['profit_mark_to_market']:.2f}")
            print(f"Profit liquidated:        {summary['profit_after_terminal_liquidation']:.2f}")
            print(f"Tax paid:      {summary['total_tax_paid']:.2f}")
            print(f"Fees paid:     {summary['total_fees_paid']:.2f}")

    summary_df = pd.DataFrame(all_summaries)
    summary_path = OUT_TABLES / "summary_all_cost_models.csv"
    summary_df.to_csv(summary_path, index=False)

    print("=" * 100)
    print("SUMMARY")
    selected_cols = [
        "strategy",
        "cost_model",
        "total_contributions",
        "final_value_mark_to_market",
        "profit_mark_to_market",
        "final_value_after_terminal_liquidation",
        "profit_after_terminal_liquidation",
        "final_value_div_contributions",
        "money_weighted_return_irr",
        "max_drawdown",
        "n_buys",
        "n_sells",
        "total_tax_paid",
        "total_fees_paid",
        "total_tax_and_fees",
    ]
    print(summary_df[selected_cols].to_string(index=False))
    print()
    print(f"Saved summary: {summary_path}")


if __name__ == "__main__":
    main()