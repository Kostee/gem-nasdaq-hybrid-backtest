from pathlib import Path
import pandas as pd

IN_PATH = Path("outputs/tables/summary_all_cost_models.csv")
OUT_PATH = Path("outputs/tables/summary_report.csv")
OUT_MD_PATH = Path("outputs/reports/summary_report.md")

OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
OUT_MD_PATH.parent.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(IN_PATH)

# Kolumny, które na pewno mamy.
cols = [
    "strategy",
    "cost_model",
    "total_contributions",
    "final_value_mark_to_market",
    "final_value_after_terminal_liquidation",
    "profit_mark_to_market",
    "profit_after_terminal_liquidation",
    "money_weighted_return_irr",
    "max_drawdown",
    "n_buys",
    "n_sells",
    "total_tax_paid",
    "total_fees_paid",
    "total_tax_and_fees",
]

# Terminal tax/fees dodajemy tylko jeśli istnieją w pliku.
optional_cols = [
    "terminal_tax_paid",
    "terminal_fees_paid",
    "terminal_tax_and_fees",
]

for c in optional_cols:
    if c in df.columns:
        cols.append(c)

report = df[cols].copy()

# Benchmarki względem Nasdaq B&H w tym samym modelu kosztów.
bench = (
    report[report["strategy"] == "nasdaq_buy_hold"]
    [["cost_model", "final_value_after_terminal_liquidation"]]
    .rename(columns={"final_value_after_terminal_liquidation": "nasdaq_bh_liquidated"})
)

report = report.merge(bench, on="cost_model", how="left")
report["excess_vs_nasdaq_bh_liquidated"] = (
    report["final_value_after_terminal_liquidation"] - report["nasdaq_bh_liquidated"]
)
report["excess_vs_nasdaq_bh_pct"] = (
    report["final_value_after_terminal_liquidation"] / report["nasdaq_bh_liquidated"] - 1.0
)

# Benchmarki względem Expanded GEM w tym samym modelu kosztów.
gem = (
    report[report["strategy"] == "expanded_gem"]
    [["cost_model", "final_value_after_terminal_liquidation"]]
    .rename(columns={"final_value_after_terminal_liquidation": "expanded_gem_liquidated"})
)

report = report.merge(gem, on="cost_model", how="left")
report["excess_vs_expanded_gem_liquidated"] = (
    report["final_value_after_terminal_liquidation"] - report["expanded_gem_liquidated"]
)
report["excess_vs_expanded_gem_pct"] = (
    report["final_value_after_terminal_liquidation"] / report["expanded_gem_liquidated"] - 1.0
)

report.to_csv(OUT_PATH, index=False)

def money(x):
    return f"{x:,.0f}".replace(",", " ")

def pct(x):
    return f"{x * 100:.2f}%"

md = []
md.append("# Backtest summary report")
md.append("")
md.append("Main comparison uses terminal liquidation value: portfolio sold at the end, after applicable tax/fees.")
md.append("")

for cost_model in report["cost_model"].unique():
    sub = report[report["cost_model"] == cost_model].copy()
    sub = sub.sort_values("final_value_after_terminal_liquidation", ascending=False)

    md.append(f"## Cost model: {cost_model}")
    md.append("")
    md.append("| Strategy | Contributions | Final MTM | Final liquidated | MWR IRR | Max DD | vs Nasdaq B&H | vs Expanded GEM |")
    md.append("|---|---:|---:|---:|---:|---:|---:|---:|")

    for _, r in sub.iterrows():
        md.append(
            "| "
            + str(r["strategy"])
            + " | "
            + money(r["total_contributions"])
            + " | "
            + money(r["final_value_mark_to_market"])
            + " | "
            + money(r["final_value_after_terminal_liquidation"])
            + " | "
            + pct(r["money_weighted_return_irr"])
            + " | "
            + pct(r["max_drawdown"])
            + " | "
            + money(r["excess_vs_nasdaq_bh_liquidated"])
            + " / "
            + pct(r["excess_vs_nasdaq_bh_pct"])
            + " | "
            + money(r["excess_vs_expanded_gem_liquidated"])
            + " / "
            + pct(r["excess_vs_expanded_gem_pct"])
            + " |"
        )

    md.append("")

OUT_MD_PATH.write_text("\n".join(md), encoding="utf-8")

print(f"Saved CSV: {OUT_PATH}")
print(f"Saved Markdown report: {OUT_MD_PATH}")
print()
print(report.to_string(index=False))