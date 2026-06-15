# Backtest summary report

Main comparison uses terminal liquidation value: portfolio sold at the end, after applicable tax/fees.

## Cost model: frictionless

| Strategy | Contributions | Final MTM | Final liquidated | MWR IRR | Max DD | vs Nasdaq B&H | vs Expanded GEM |
|---|---:|---:|---:|---:|---:|---:|---:|
| hybrid_never_sell_nasdaq | 39 562 | 520 852 | 520 852 | 18.74% | -31.85% | 78 266 / 17.68% | 187 801 / 56.39% |
| nasdaq_buy_hold | 39 562 | 442 586 | 442 586 | 17.68% | -38.30% | 0 / 0.00% | 109 535 / 32.89% |
| expanded_gem | 39 562 | 333 051 | 333 051 | 15.82% | -25.35% | -109 535 / -24.75% | 0 / 0.00% |

## Cost model: taxable_poland_19

| Strategy | Contributions | Final MTM | Final liquidated | MWR IRR | Max DD | vs Nasdaq B&H | vs Expanded GEM |
|---|---:|---:|---:|---:|---:|---:|---:|
| hybrid_never_sell_nasdaq | 39 562 | 498 095 | 411 792 | 18.45% | -31.83% | 45 781 / 12.51% | 212 228 / 106.35% |
| nasdaq_buy_hold | 39 562 | 442 586 | 366 011 | 17.68% | -38.30% | 0 / 0.00% | 166 447 / 83.41% |
| expanded_gem | 39 562 | 207 588 | 199 564 | 12.65% | -26.74% | -166 447 / -45.48% | 0 / 0.00% |

## Cost model: ike_xtb_like

| Strategy | Contributions | Final MTM | Final liquidated | MWR IRR | Max DD | vs Nasdaq B&H | vs Expanded GEM |
|---|---:|---:|---:|---:|---:|---:|---:|
| hybrid_never_sell_nasdaq | 39 562 | 508 049 | 505 508 | 18.57% | -31.85% | 67 326 / 15.36% | 300 479 / 146.55% |
| nasdaq_buy_hold | 39 562 | 440 384 | 438 182 | 17.65% | -38.30% | 0 / 0.00% | 233 152 / 113.72% |
| expanded_gem | 39 562 | 206 060 | 205 030 | 12.60% | -29.22% | -233 152 / -53.21% | 0 / 0.00% |
