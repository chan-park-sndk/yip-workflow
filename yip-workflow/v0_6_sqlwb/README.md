# YIP - WLBI Yield Improvement local project (v0.4)

## Upgrade from v0.2
Overwrite: yip.py, yip_app.py, yip_app.html, .github/copilot-instructions.md
Add:       yip_kanban.py
Existing investigations / journal / decisions are kept.

## Run
Double-click start_app.cmd -> browser opens http://127.0.0.1:8765 (keep the black window open)

## WLBI Kanban (new)
1. Spotfire B10_WLBI_KGD_Trend: filter to last ~60 days (30-day window + previous 30 for trend)
2. Fail-bin table/bar chart -> right-click -> Export -> Data (CSV or text/tab)
   Best columns: Date | Bin | Fail count | Tested die  (one row per date or lot x bin)
   Also works: Date | <BIN1> | <BIN2> ... (loss % per bin column)
3. App -> WLBI Kanban -> drop file. Check "detected" line under the Pareto.
   If wrong, open "Import settings" and type the exact column names.
4. Bins >= threshold (default 0.1%) become Backlog cards. Re-import updates loss + history.
5. Drag cards: Backlog -> Investigating -> DOE / FA -> Action -> Done | Keep
   Promote -> creates INV-xxx with baseline loss, G1 done.
   Action / Done blocked until linked INV has a G5 decision.

CLI: yip wlbi <export.csv>
Exports are kept in 04_data_sources/spotfire_exports, each import snapshot in 06_kanban/pareto_*.json

## v0.4 (2026-12-07) - verified with WLBI_Trend_Pivot_Output.csv (B10 1T, 842 rows)
- Spotfire WLBI_Trend_Pivot_Output: SBI1.* columns = per-wafer bin %, auto-detected (value=loss_pct_mean)
- Retest: latest test per fablot+wafer
- WLBI trend graph: weekly / monthly pass yield + top-8 bin loss + wafer count
- Pareto bar chart with threshold line; Device filter in Import settings
