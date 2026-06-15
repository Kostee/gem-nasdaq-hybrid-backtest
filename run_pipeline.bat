@echo off
setlocal

echo Running GEM Nasdaq Hybrid backtest pipeline...

python src\scripts\04_clean_market_data_monthly.py
if errorlevel 1 exit /b 1

python src\scripts\05_audit_market_data.py
if errorlevel 1 exit /b 1

python src\scripts\06_build_market_wide_table.py
if errorlevel 1 exit /b 1

python src\scripts\07_build_contribution_schedule_for_backtest.py
if errorlevel 1 exit /b 1

python src\scripts\08_prepare_backtest_inputs.py
if errorlevel 1 exit /b 1

python src\scripts\11_run_backtests_all_cost_models.py
if errorlevel 1 exit /b 1

python src\scripts\12_make_summary_report.py
if errorlevel 1 exit /b 1

python src\scripts\13_make_charts.py
if errorlevel 1 exit /b 1

python src\scripts\14_audit_gem_signals.py
if errorlevel 1 exit /b 1

echo.
echo Done.
echo Main report: outputs\reports\summary_report.md
echo Charts: outputs\charts
