from pathlib import Path
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick

TABLES_DIR = Path("outputs/tables")
CHARTS_DIR = Path("outputs/charts")
CHARTS_DIR.mkdir(parents=True, exist_ok=True)

STRATEGIES = [
    "nasdaq_buy_hold",
    "expanded_gem",
    "hybrid_never_sell_nasdaq",
]

STRATEGY_LABELS = {
    "nasdaq_buy_hold": "Nasdaq Buy & Hold",
    "expanded_gem": "Expanded GEM",
    "hybrid_never_sell_nasdaq": "Hybrid Never-Sell-Nasdaq",
}

COST_MODELS = [
    "frictionless",
    "taxable_poland_19",
    "ike_xtb_like",
]

COST_MODEL_LABELS = {
    "frictionless": "Frictionless",
    "taxable_poland_19": "Taxable Poland 19%",
    "ike_xtb_like": "IKE XTB-like",
}

def money_formatter(x, pos):
    if abs(x) >= 1_000_000:
        return f"${x / 1_000_000:.1f}M"
    if abs(x) >= 1_000:
        return f"${x / 1_000:.0f}k"
    return f"${x:.0f}"

def load_monthly(strategy, cost_model):
    path = TABLES_DIR / f"{strategy}_{cost_model}_monthly.csv"
    if not path.exists():
        raise FileNotFoundError(f"Missing file: {path}")

    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date")
    return df

def compute_drawdown(series):
    running_max = series.cummax()
    return series / running_max - 1.0

def make_equity_curves():
    for cost_model in COST_MODELS:
        plt.figure(figsize=(12, 7))

        for strategy in STRATEGIES:
            df = load_monthly(strategy, cost_model)
            plt.plot(
                df["date"],
                df["total_value"],
                label=STRATEGY_LABELS[strategy],
            )

        plt.title(f"Portfolio value — {COST_MODEL_LABELS[cost_model]}")
        plt.xlabel("Date")
        plt.ylabel("Portfolio value")
        plt.gca().yaxis.set_major_formatter(mtick.FuncFormatter(money_formatter))
        plt.legend()
        plt.grid(True, alpha=0.3)
        plt.tight_layout()

        out_path = CHARTS_DIR / f"equity_curve_{cost_model}.png"
        plt.savefig(out_path, dpi=160)
        plt.close()

        print(f"Saved: {out_path}")

def make_drawdown_charts():
    for cost_model in COST_MODELS:
        plt.figure(figsize=(12, 7))

        for strategy in STRATEGIES:
            df = load_monthly(strategy, cost_model)
            dd = compute_drawdown(df["total_value"])
            plt.plot(
                df["date"],
                dd,
                label=STRATEGY_LABELS[strategy],
            )

        plt.title(f"Drawdown — {COST_MODEL_LABELS[cost_model]}")
        plt.xlabel("Date")
        plt.ylabel("Drawdown")
        plt.gca().yaxis.set_major_formatter(mtick.PercentFormatter(1.0))
        plt.legend()
        plt.grid(True, alpha=0.3)
        plt.tight_layout()

        out_path = CHARTS_DIR / f"drawdown_{cost_model}.png"
        plt.savefig(out_path, dpi=160)
        plt.close()

        print(f"Saved: {out_path}")

def make_final_value_bar_chart():
    path = TABLES_DIR / "summary_report.csv"
    if not path.exists():
        path = TABLES_DIR / "summary_all_cost_models.csv"

    df = pd.read_csv(path)

    value_col = "final_value_after_terminal_liquidation"
    if value_col not in df.columns:
        raise ValueError(f"Missing column: {value_col}")

    pivot = df.pivot(
        index="cost_model",
        columns="strategy",
        values=value_col,
    )

    pivot = pivot.loc[COST_MODELS, STRATEGIES]
    pivot = pivot.rename(
        index=COST_MODEL_LABELS,
        columns=STRATEGY_LABELS,
    )

    ax = pivot.plot(kind="bar", figsize=(12, 7))

    ax.set_title("Final value after terminal liquidation")
    ax.set_xlabel("Cost model")
    ax.set_ylabel("Final value")
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(money_formatter))
    plt.xticks(rotation=0)
    plt.grid(True, axis="y", alpha=0.3)
    plt.tight_layout()

    out_path = CHARTS_DIR / "final_value_after_liquidation_by_cost_model.png"
    plt.savefig(out_path, dpi=160)
    plt.close()

    print(f"Saved: {out_path}")

def make_excess_vs_nasdaq_chart():
    path = TABLES_DIR / "summary_report.csv"
    if not path.exists():
        raise FileNotFoundError(f"Missing file: {path}")

    df = pd.read_csv(path)

    value_col = "excess_vs_nasdaq_bh_liquidated"
    if value_col not in df.columns:
        raise ValueError(f"Missing column: {value_col}")

    sub = df[df["strategy"] != "nasdaq_buy_hold"].copy()

    pivot = sub.pivot(
        index="cost_model",
        columns="strategy",
        values=value_col,
    )

    pivot = pivot.loc[COST_MODELS]
    pivot = pivot.rename(
        index=COST_MODEL_LABELS,
        columns=STRATEGY_LABELS,
    )

    ax = pivot.plot(kind="bar", figsize=(12, 7))

    ax.set_title("Excess final value vs Nasdaq Buy & Hold")
    ax.set_xlabel("Cost model")
    ax.set_ylabel("Excess value after terminal liquidation")
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(money_formatter))
    plt.xticks(rotation=0)
    plt.axhline(0, linewidth=1)
    plt.grid(True, axis="y", alpha=0.3)
    plt.tight_layout()

    out_path = CHARTS_DIR / "excess_vs_nasdaq_bh_after_liquidation.png"
    plt.savefig(out_path, dpi=160)
    plt.close()

    print(f"Saved: {out_path}")

def main():
    make_equity_curves()
    make_drawdown_charts()
    make_final_value_bar_chart()
    make_excess_vs_nasdaq_chart()

    print()
    print("All charts saved to:")
    print(CHARTS_DIR)

if __name__ == "__main__":
    main()