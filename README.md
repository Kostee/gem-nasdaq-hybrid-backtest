# GEM Nasdaq Hybrid Backtest

This repository contains a monthly backtest of three allocation strategies using inflation-adjusted monthly contributions:

1. **Nasdaq Buy & Hold**
   Every monthly contribution is invested into NASDAQ-100 Total Return.

2. **Expanded GEM**
   Each month the strategy invests fully into the asset with the highest 12-month momentum among six assets.

3. **Hybrid Never-Sell-Nasdaq**
   A hybrid rule that combines momentum rotation with a permanent Nasdaq sleeve:

   * if the 12-month momentum winner is Nasdaq, all non-Nasdaq holdings are sold and proceeds are invested into Nasdaq;
   * if the winner switches away from Nasdaq, existing Nasdaq holdings are not sold;
   * future contributions and the active non-Nasdaq sleeve follow the current momentum winner;
   * non-Nasdaq holdings rotate only when the non-Nasdaq winner changes.

The goal is to test whether a “never sell Nasdaq, but route new money by momentum” rule can outperform both pure Nasdaq Buy & Hold and a classical rotational GEM-style strategy.

---

## Backtest period

The common data window starts when all six assets are available:

* Common market data start: **2000-12-31**
* First raw 12M momentum signal: **2001-12-31**
* First tradable signal after 1-month lag: **2002-01-31**
* Backtest end: **2026-05-31**
* Backtest length: **293 monthly observations**

Monthly contributions start at **100 USD** on the first tradable backtest month and are adjusted over time using US CPI.

---

## Assets

The momentum universe contains six assets:

| Asset ID            | Description                                                                 |
| ------------------- | --------------------------------------------------------------------------- |
| `msci_acwi`         | MSCI ACWI Net Return USD                                                    |
| `sp500`             | S&P 500 Total Return                                                        |
| `nasdaq100`         | NASDAQ-100 Total Return                                                     |
| `developed_markets` | MSCI World Net Return USD                                                   |
| `emerging_markets`  | MSCI Emerging Markets Net Return USD                                        |
| `bonds`             | Vanguard Total Bond Market Index Fund Investor Shares / broad US bond proxy |

---

## Signal definition

For each month, the strategy computes 12-month momentum:

```text
momentum_12m(asset, t) = price(asset, t) / price(asset, t - 12 months) - 1
```

The winning asset is the asset with the highest 12-month momentum.

To avoid look-ahead bias, the signal observed at the end of month `t` is traded at month `t+1`.

---

## Contribution assumptions

* Initial capital: **0 USD**
* First monthly contribution: **100 USD**
* Contribution timing: monthly
* Contributions are adjusted using US CPI
* CPI baseline is reset at the first tradable backtest month

---

## Cost models

The backtest evaluates three cost/tax models:

| Cost model          | Description                                                                                         |
| ------------------- | --------------------------------------------------------------------------------------------------- |
| `frictionless`      | No taxes, no transaction fees                                                                       |
| `taxable_poland_19` | 19% capital gains tax on realized positive gains; FIFO lot accounting; tax paid immediately on sale |
| `ike_xtb_like`      | No capital gains tax; 0.5% fee on every buy and every sale                                          |

The taxable model is intentionally conservative. It assumes immediate taxation on every profitable sale and does not model annual PIT settlement or loss offsets.

The final comparison uses terminal liquidation value: the portfolio is sold at the end of the backtest and applicable taxes or fees are paid.

---

## Main results

### Final value after terminal liquidation

| Strategy                 | Frictionless | Taxable Poland 19% | IKE XTB-like |
| ------------------------ | -----------: | -----------------: | -----------: |
| Hybrid Never-Sell-Nasdaq |  **520,852** |        **411,792** |  **505,508** |
| Nasdaq Buy & Hold        |      442,586 |            366,011 |      438,182 |
| Expanded GEM             |      333,051 |            199,564 |      205,030 |

### Money-weighted return / IRR

| Strategy                 | Frictionless | Taxable Poland 19% | IKE XTB-like |
| ------------------------ | -----------: | -----------------: | -----------: |
| Hybrid Never-Sell-Nasdaq |   **18.74%** |         **18.45%** |   **18.57%** |
| Nasdaq Buy & Hold        |       17.68% |             17.68% |       17.65% |
| Expanded GEM             |       15.82% |             12.65% |       12.60% |

### Max drawdown

| Strategy                 | Frictionless | Taxable Poland 19% | IKE XTB-like |
| ------------------------ | -----------: | -----------------: | -----------: |
| Hybrid Never-Sell-Nasdaq |      -31.85% |            -31.83% |      -31.85% |
| Nasdaq Buy & Hold        |      -38.30% |            -38.30% |      -38.30% |
| Expanded GEM             |      -25.35% |            -26.74% |      -29.22% |

---

## Signal audit

The GEM 12M momentum signal selected assets with the following frequency:

| Asset             | Months |  Share | Entries |
| ----------------- | -----: | -----: | ------: |
| Nasdaq 100        |    129 | 44.03% |      20 |
| Emerging Markets  |     88 | 30.03% |      10 |
| Bonds             |     44 | 15.02% |      15 |
| S&P 500           |     27 |  9.22% |      12 |
| Developed Markets |      5 |  1.71% |       4 |
| MSCI ACWI         |      0 |  0.00% |       0 |

This is expected: MSCI ACWI is a broad blended index and rarely wins a pure 12-month momentum ranking against more concentrated assets.

---

## Interpretation

The hybrid strategy outperformed both pure Nasdaq Buy & Hold and classical Expanded GEM in all tested cost models.

The key reason is turnover control. Expanded GEM rotates the entire portfolio and therefore suffers heavily under taxes and transaction fees. Nasdaq Buy & Hold avoids turnover but remains fully exposed to Nasdaq drawdowns. The hybrid strategy keeps the long-term Nasdaq exposure while allowing new money and the active sleeve to follow momentum signals.

The result is not proof of future outperformance. It is a historical simulation over one specific period and depends on index choices, tax assumptions, data quality, signal timing, and contribution assumptions.

---

## Generated outputs

Important output files:

```text
outputs/tables/summary_all_cost_models.csv
outputs/tables/summary_report.csv
outputs/reports/summary_report.md
outputs/tables/gem_signal_audit.csv
outputs/charts/
```

Important strategy-level files:

```text
outputs/tables/nasdaq_buy_hold_frictionless_monthly.csv
outputs/tables/expanded_gem_frictionless_monthly.csv
outputs/tables/hybrid_never_sell_nasdaq_frictionless_monthly.csv
outputs/trades/
```

---

## Pipeline order

Run scripts in this approximate order:

```bat
python src\scripts\01_download_inflation.py
python src\scripts\02_build_contribution_schedule.py
python src\scripts\03_download_market_data_yahoo.py
python src\scripts\03d_merge_manual_nasdaq100_fred.py
python src\scripts\03e_import_manual_msci.py
python src\scripts\04_clean_market_data_monthly.py
python src\scripts\05_audit_market_data.py
python src\scripts\06_build_market_wide_table.py
python src\scripts\07_build_contribution_schedule_for_backtest.py
python src\scripts\08_prepare_backtest_inputs.py
python src\scripts\09_run_backtests_frictionless.py
python src\scripts\10_audit_frictionless_trades.py
python src\scripts\11_run_backtests_all_cost_models.py
python src\scripts\12_make_summary_report.py
python src\scripts\13_make_charts.py
python src\scripts\14_audit_gem_signals.py
```

Some data files are downloaded or imported manually, especially MSCI and NASDAQ-100 Total Return history.

---

## Caveats

* MSCI data may be subject to licensing restrictions. Raw MSCI files should not be redistributed unless allowed by the data provider.
* The tax model is simplified and conservative.
* The IKE/XTB-like model uses a simplified 0.5% buy and sell fee assumption.
* The bond proxy is a mutual fund adjusted close series, not a pure index.
* The strategy uses monthly data only.
* Past performance does not imply future results.
