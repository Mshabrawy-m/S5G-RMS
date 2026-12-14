# S5G-RMS Acceptance Audit (Slice 7)

Legend: **Verified** = automated test and/or direct code evidence in this session. **Partial** = implemented but needs manual browser/live confirmation. **Missing** = not implemented.

## Blueprint §15.4 Acceptance Criteria

| Requirement | Status | Evidence |
|---|---|---|
| All core pages load without errors | Verified (AppTest smoke) | `tests/test_app_smoke.py`, `tests/test_app_interactions.py`, `tests/test_reports_and_lab.py`, `tests/test_agents.py` (page 07 smoke) — 136 passed total |
| Demo scenario works without a Groq API key | Verified | `simulation_service.ensure_simulator()`/preset loaders work with no Groq; agent workflows return deterministic fallback when no key; tests run with no key |
| Simulator produces repeatable results for fixed seed | Verified | `tests/test_simulator.py`, `tests/test_reports_and_lab.py::test_same_seed_identical_experiment_results` |
| All allocations pass deterministic validation before application | Verified | `src/optimization/allocation_validator.py`; `Simulator.apply_allocation()` validates; UI apply paths check validator; agent `apply_allocation_after_approval` validates |
| Infeasible allocations are rejected safely | Verified | `tests/test_optimization.py` (infeasible rejection/unchanged state), `tests/test_agents.py` invalid proposal blocked, Network Config Scenario F refused |
| Baseline and optimized strategies can be compared fairly | Verified | `tests/test_reports_and_lab.py` same initial conditions/seed; `pages/06_Resource_Optimization.py` and `08_Simulation_Lab.py` comparison flows |
| Agent workflow failures are visible and recoverable | Verified (mocked) / Partial (live) | `tests/test_agents.py` no-key/429/timeout/malformed fallback; UI shows text status; live Groq failure behavior unverified |
| App runs locally and on Streamlit Community Cloud | Partial | Local pytest/AppTest pass; Cloud deployment not executed (manual) |
| UI clearly identifies all data as simulated/user-provided | Partial | Simulation labels/captions present on pages; manual visual review recommended |
| Reports include assumptions and limitations | Verified | `src/services/report_service.py` includes assumptions/limitations/metadata; `tests/test_reports_and_lab.py` |

## Blueprint §15.3 User Acceptance Flow (mapped)

| Step | Status | Evidence |
|---|---|---|
| 1. Open application | Partial | AppTest smoke loads pages; manual browser not run |
| 2. Load a demo scenario | Verified | `pages/01_Home.py` load demo; tests/smoke; Simulation Lab init |
| 3. Understand current network state | Verified | Overview/Slices pages show KPI/slice tables; simulation labels present |
| 4. Trigger a traffic spike | Verified | Simulation Lab/Traffic Analytics event controls; simulator supports TrafficEvent |
| 5. Identify affected slice | Verified | Alerts/KPI by slice/cell in monitoring/analytics; rule-based alerts labeled |
| 6. Run a prediction | Verified | `pages/05_Prediction.py` AppTest interaction + prediction tests |
| 7. Request AI-assisted optimization | Verified (mocked fallback) / Partial (live Groq) | Page 07 AppTest smoke with AI unavailable; agent tests mocked; live Groq unverified |
| 8. Review and apply a valid allocation | Verified | Optimizer page apply path + agent approval path; validator+Simulator checks; tests |
| 9. Compare before/after results | Verified | Optimizer strategy comparison and Simulation Lab comparison/multi-seed; tests |
| 10. Export a report | Verified | Reports page exports CSV/JSON/Markdown; import validation; tests |

## Module/Feature Gaps (honest)

| Gap | Status | Notes |
|---|---|---|
| Live Groq API end-to-end | Missing (manual) | Requires user real key/model; not run in tests |
| Browser/manual click-through on Streamlit UI | Missing (manual) | AppTest covers smoke/interactions but not full visual UX |
| Streamlit Community Cloud deploy | Missing (manual) | No push/deploy performed |
| Continuous auto-play "speed" simulation loop | Partial | Safe step/run-N controls exist; no background timer loop (by design for Cloud safety) |
| Global filter widget across all pages | Partial | Pages provide local filters/controls; no single global cross-page filter component |
| Full accessibility audit (screen reader/contrast automated) | Partial | Text labels used, chart titles/units added in most charts; manual audit recommended |

## Summary
- **Verified:** 16
- **Partial:** 5
- **Missing:** 3 (all manual/external: live Groq, browser click-through, Cloud deploy)

## Real recorded-series Prediction + offline benchmark (verified 2026-12-14)
- [x] Real workspace Prediction builds cell/slice/aggregate series from the full recorded data payload (bundled: 1,344 timestamps/cell), not replay progress; UI shows source `recorded data`, `n_test`, train/test periods. Evidence: `tests/test_prediction_real_recorded.py::test_real_prediction_uses_recorded_series_and_trains_tree_model`, `test_bundled_payload_exposes_full_recorded_series`.
- [x] Chronological 80/20 split configurable on the page; identical split/`n_test` for every model; one-step walk-forward; train-only fit/scalers via `compare_models_on_series`. Evidence: comparison rows share `n_test >= 20` on the default Real cell.
- [x] Real mode has no "Run more simulation steps" warning; genuinely short series show a clear insufficient-data message. Simulated mode keeps its original history-based flow and warning. Evidence: `test_simulated_prediction_keeps_history_warning`, Real no-run-more assertion.
- [x] Low-`n_test` tables are always accompanied by a prominent "Too few test points ... not meaningful" warning; MAPE only when valid; fallback rows labeled. Evidence: `test_real_prediction_warns_when_recorded_series_too_short`; `prediction_min_test_points` setting.
- [x] Torch-absent deployments show the exact offline banner and a read-only benchmark section with provenance/date/n_cells/n_test/model table/disclaimers; missing JSON shows generator command only. Evidence: `test_torch_absent_shows_banner_and_offline_benchmark_section`, `docs/results.json`, `scripts/benchmark_real_forecast.py`.
- [ ] Manual browser/Streamlit Cloud visual confirmation of the Real Prediction table and the torch-free banner.

## Honest percentage metrics + seasonal baseline + regenerated benchmark (verified 2026-12-14)
- [x] MAPE is never shown for zero/tiny actuals: guard skips when any `|actual| <= 1e-9`, any `|actual| < 1%` of median `|actual|`, or >1% of actuals below 5% of that median. UI displays `n/a (near-zero actuals)`; exact reason retained in `MAPE_note`. Evidence: `tests/test_prediction.py::test_mape_guard_near_zero_and_wape_known_arrays`, `test_prediction_real_recorded.py` MAPE-cell assertion; `docs/results.json` has `MAPE_%: null` for all 7 models.
- [x] WAPE (`sum|err| / sum|actual|`) is reported for every evaluated model, including where MAPE is skipped. Evidence: `src/ml/evaluation.py::wape`, `WAPE_%` in comparison/metric/offline rows, tests in `test_prediction.py` and `test_prediction_real_recorded.py`.
- [x] Seasonal naive (lag 96 = same time previous day; optional lag 672 recorded) is present in every comparison on the identical split and `n_test`, with labeled fallbacks. Evidence: `tests/test_prediction.py::test_seasonal_naive_known_values_and_guards`, `test_compare_models_includes_seasonal_naive_with_identical_n_test`, `test_model_vs_baseline_comparison_runs`; `tests/test_dl_forecasting.py::test_model_vs_baseline_comparison_runs`; `test_prediction_real_recorded.py` Real comparison assertion.
- [x] `docs/results.json` is not a placeholder: regenerated by `scripts/benchmark_real_forecast.py --csv data/samples/zenodo17815388_dataset01_nr_sample.csv` from the SHA-256 verified bundled sample (`bb672f7d...f8494`, `csv_path`/`csv_sha256` stored), 8 sectors, identical `n_test=269`, 7 models, `torch_available=true`, mean and spread (std, min..max) for MAE/RMSE/WAPE. Evidence: `test_offline_results_json_is_regenerated_and_honest`.
- [ ] Manual browser/Streamlit Cloud visual confirmation of the guarded MAPE/WAPE cells, seasonal-naive rows and read-only offline section.

## Slice 8 - Real Data Mode (verified locally, synthetic fixtures only)
- [x] User-provided CSV can be mapped (timestamp/cell_id/demand, optional slice_type) with explicit unit conversion/timezone/resampling/missing policy; invalid/hostile CSV handled (formula cells sanitized; bad values rejected with actionable errors). (tests 	est_real_data_mode.py)
- [x] Missing-data policies behave explicitly (reject/interpolate_short_gaps/drop) with counts; outliers flagged (robust z-score), not silently removed; no-slice column requires explicit labeled split assumption.
- [x] Deterministic replay traffic source uses same demand interface; supports events on top; shorter-than-steps behavior explicit (stop/loop). Same mapped data => same results.
- [x] Capacity calibration suggestion is explicit/user-confirmed assumption (never silent); demand is user-provided, KPIs/capacity/latency remain modeled.
- [x] Real-format mapped series runs through prediction with chronological backtest (no leakage) on synthetic fixture.
- [x] Provenance (name/source/license/SHA-256/rows/time range/mapping/unit/resample/missing policy+counts/assumptions/calibration/replay policy) included in JSON/Markdown report exports and visible in UI.
- [x] Prompt-injection-like strings in data do not trigger tool execution / no unsafe apply path.
- [x] AppTest end-to-end (synthetic fixture): map -> activate replay -> run -> predict -> export report with provenance.
- [x] Row-level provenance (verified 2026-12-08, `python -m pytest -q` -> 168 passed): known gap -> exactly interpolated rows flagged (`is_filled`), outlier rows flagged (`is_outlier_flagged`) and not removed; flags survive resample+replay into simulator history; Traffic Analytics chart shows flagged points with marker+legend text (not color only); JSON export includes `history_provenance.per_step_flags` + counts; Markdown report includes filled/outlier flag counts; hostile CSV still sanitized.
- [ ] Manual browser upload wizard UX review (not run).
- [ ] Real user dataset validation (no real dataset bundled/used in tests).
- [ ] Streamlit Cloud deploy evidence (not run).

## Slice 9 - Open Datasets (Recorded) + Live Replay (local mock-verified)

### Verified locally (automated)
- [x] `python -m pytest -q` passes: **176 passed** (includes 8 new Slice 9 tests).
- [x] Allowlist enforced (no free-text URL at runtime; unknown dataset id rejected; non-HTTPS/unknown domain rejected).
- [x] Redirect to non-allowlisted domain rejected (mocked).
- [x] Oversize download rejected; timeout reported as safe error (mocked).
- [x] Row/cell caps enforced; chunked ZIP CSV sample selection by selected cells/rows works (synthetic fixture).
- [x] Schema mismatch produces clear error.
- [x] SHA-256 + license + citation + sample selection recorded in provenance.
- [x] Adapter mapping on synthetic Slovak-shaped fixture maps into existing demand pipeline (demand only; flags preserved).
- [x] Replay determinism (same data+seed/config => same results) and step/pause/cap logic verified.
- [x] AppTest: Open datasets tab renders; license gate present; offline download shows safe error (mocked, no network).
- [x] AppTest: Simulation Lab renders replay controls and step control smoke (no exception).

### Unverified (needs user + internet / manual)
- [ ] DATA-URL-009 Real download end-to-end (Zenodo) - **unverified (needs user, internet)**.
- [ ] DATA-URL-010 Streamlit Cloud deploy / live browser visual check - **unverified (needs user)**.

### Manual checklist (user)
1. Run `streamlit run app.py`.
2. Open **Traffic Analytics** -> **Open datasets (recorded)** tab.
3. Confirm dataset metadata shows Zenodo DOI/license/citation and "recorded/not live feed" labels.
4. Without checking license box, confirm download is blocked/gated.
5. Check license box, click "Download allowlisted dataset (bounded)" (requires internet). Confirm SHA-256 and bytes shown.
6. Select 1-3 cells, small row cap/time window, click "Load sampled data". Confirm sample table appears.
7. Map timestamp/cell/demand columns (defaults prefilled), validate/map, review quality report.
8. Click "Use this open-dataset sample as simulation traffic..." then activate in Real Data Mode.
9. Open **Simulation Lab**: confirm "Live Replay (Recorded Data)" section and "not a live network feed" badge/text.
10. Use Step +1, Play/Pause, speed selector; confirm auto-step cap stops playback and cap can be reset/continued.
11. Export report (Reports page) and confirm provenance includes dataset name/URL/license/citation/SHA-256/sample selection.
12. Negative check: disconnect internet / use invalid state and confirm safe error (no crash, no fake data).

### Addendum (NR column verification/fix)
- [x] Checked `Dataset_01_NR_1800.csv` real columns from cached Dataset_01.zip (verified earlier) and Zenodo README (allowlisted URL fetched earlier: https://zenodo.org/api/records/17815388/files/README.md/content). README confirms mandatory columns `Base station, Sector, Timestamp` and says "remaining columns are technology-specific PM counters; see Data Descriptor for full field dictionary" (README does NOT specify data-volume units).
- [x] NR adapter default demand column: `5G data volume DL` (real verified column name). **Unit is not guessed**: UI requires explicit unit+interval; default UI selection is `mb_per_interval` with 900s interval (15-min, verified). Conversion when `mb_per_interval` is selected: `demand_mbps = value * 8.0 / interval_seconds` (explicit user-selected assumption).
- [x] cell_id fix: loader adds derived `cell_id_site_sector = "<Base station>|S<Sector>"` (sector-granular, avoids merging sectors). Raw `Base station` remains available. Mapping still uses user-selected column as-is.
- [x] `python -m pytest tests/test_remote_sources.py -q` -> 9 passed (added NR real-column-name synthetic fixture test).
- [x] `python -m pytest -q` -> 177 passed.

## Slice 9 addendum (Data Descriptor rules / NR safety)
- [x] NR default demand column confirmed as `5G data volume DL` (real NR CSV column). Unit default documented as MB per 15-min interval (`mb_per_interval`, 900s) per Data Descriptor Table 4 (as confirmed in instruction); unit/interval remain explicit user choices in UI/mapping (not hardcoded guess).
- [x] Missing demand is never imputed as zero. Rows where energy and nearly all other KPIs are missing/zero and demand is missing/zero are flagged `unavailable/possibly non-operational` and excluded from demand statistics by default (`unavailable_policy=flag_exclude`, user-selectable: `flag_keep`/`reject`). Counted in quality/provenance.
- [x] Citation/provenance includes both DOIs: Data Descriptor `10.1038/s41597-026-07723-0` and Zenodo record `10.5281/zenodo.17815388` (v1) plus dataset file used.
- [x] Calibration note shown in UI and included in provenance assumptions: calibration rescales demand; results show demand shape, not real congestion levels; descriptor states 5G utilisation was low; PRB count/subcarrier spacing are user assumptions.
- [x] Tests: `python -m pytest tests/test_remote_sources.py tests/test_real_data_mode.py -q` -> 30 passed; `python -m pytest -q` -> 178 passed.

## Slice 11 (Two workspaces) - PARTIAL (P1/P2 verified)

### P1/P2 (verified)
- [x] Default workspace is `sim`; existing tests remain green.
- [x] P1a: no direct `st.session_state` writes outside `src/core/state_manager.py` (AST scan test). (Ran: `pytest tests/test_workspace_isolation.py -q`)
- [x] P1b: real actions do not mutate sim namespace and vice versa (leakage test, both directions). Widget-key helper added. (Ran: `pytest tests/test_workspace_isolation.py -q`)
- [x] Workspace namespaces isolated (sim/real) and switching preserves both states. (Ran: `pytest tests/test_workspace_isolation.py -q`)
- [x] Real workspace without loaded data does not generate synthetic traffic (`ensure_simulator` returns None). (Ran: `pytest tests/test_workspace_isolation.py -q`)
- [x] Forecast cache key includes workspace + data SHA. (Ran: `pytest tests/test_workspace_isolation.py -q`)
- [x] Report export includes workspace + workspace_label + data provenance; import accepts additive workspace fields. (Ran: `pytest tests/test_workspace_isolation.py -q`, `pytest tests/test_reports_and_lab.py::test_json_export_import_round_trip -q`)
- [x] P2: pages 01,02,03,05,06,07,08,09,10 in Real no-data show actionable empty state (exact next step), no exception, no generated traffic. Page 04 remains usable as data-loading destination and handles missing simulator safely. (Ran: AppTest parametrized test)
- [x] P2: Slice 8/9 loading writes into active workspace only (state_manager namespacing) - verified by test.

### Not completed (P3/P4)
- [ ] Imported-reports bucket, compare-workspaces panel, config JSON round-trip workspace field.
- [ ] 08 what-if "modified" per step/exported.
- [ ] 07 AI tool outputs/prompts carry workspace label.
- [ ] 02 Real-mode calibration flow (page currently guarded in no-data state; needs P3 flow).
- [ ] AppTest end-to-end Real flow.

### Known issue
- [!] `pages/04_Traffic_Analytics.py` Real Data Mode mapping/calibration UI stubbed after accidental mangling during P2 repair; compile/tests pass but detailed UI must be restored.

## Surgical Fixes (post-Slice-10) - VERIFIED (project venv)
- [x] `icon="??"` corruption removed; no `icon="??"` literals remain in `.py` files; raw emoji icon literals replaced with Material icon shortcodes; AST+UTF-8 test added. (Ran: `pytest tests/test_surgical_fixes.py -q`)
- [x] Duplicate mapping no longer silently drops sector-merged rows by default. Default `sum` aggregates additive demand; `reject`/`keep_first` explicit; conflicts reported; sector-aware `cell_id_site_sector` default. Real-column-name tests added. (Ran: `pytest tests/test_surgical_fixes.py -q`)
- [x] Tests isolated from machine env: conftest removes `GROQ_API_KEY`/`GROQ_MODEL`, masks Streamlit secrets, blocks real HTTP/socket calls. 4 previously failing Groq tests pass in venv. (Ran: `pytest tests/test_acceptance_flow.py::test_acceptance_flow_end_to_end_no_groq tests/test_agents.py::test_no_key_fallback tests/test_agents.py::test_deterministic_fallback_labeling tests/test_agents.py::test_app_page_07_ai_unavailable_smoke -q`)
- [x] Model comparison uses identical chronological holdout and identical `n_test` across all models (baselines included), one-step walk-forward. Honest re-measure reported (n_test=10 all rows; mixed results; no DL-superiority claim). (Ran: comparison script in project venv; see AGENT_HANDOFF)
- [x] `requirements-dl.txt` pinned to tested `torch==2.15.0+cpu` with `--index-url https://download.pytorch.org/whl/cpu` documented.
- [x] Full suite in project venv: `198 passed in 25.95s` (0 failed, 0 skipped). (Ran: `E:\Graduation Projects\S5G-RMS\.venv\Scripts\python.exe -m pytest -q`)

## Slice 10 (DL forecasters + performance pass) - local verification
- [x] `python -m pytest -q` baseline before Slice 10 changes: 178 passed.
- [x] `python -m pytest -q` after Slice 10: 186 passed, 4 failed (environment-only: real GROQ_API_KEY present so Groq-unavailable tests see live AI; not caused by Slice 10). New tests added: 12 (DL + integration + page smoke).
- [x] DL models (GRU/TCN) are candidates only; same-series/horizon comparison table shows baselines/tree/DL with honest fallback labels. No tuning on test period.
- [x] Torch imported lazily; app/tests collect without torch. DL tests use `pytest.importorskip('torch')` (explicit skip reason when torch missing). In this environment torch 2.10.0+cpu was installed so DL tests executed (not skipped).
- [x] Artifact safety: state_dict `.pt` + `metadata.json`; load uses `torch.load(..., weights_only=True)`; schema/shape/extension validation; tampered/mismatched/non-pt rejected.
- [ ] Pre-change performance baseline not captured before edits (missed "measure first"). Post-change measurements recorded in handoff. No numerical-result changes intended.
- [ ] Browser/Streamlit Cloud manual check for DL UI (unverified).

## 2026-12-12 addendum (Slice 11 wizard rebuild, verified locally)
- Real Data Mode wizard on pages/04_Traffic_Analytics.py rebuilt from backend APIs/tests after stub incident (no backup existed). **Verified** by 	ests/test_real_data_wizard_ui.py and full suite **214 passed, 0 failed, 0 skipped** (project venv).
- Open-datasets license gate/offline error path remains covered by existing AppTest.
- Still **unverified/manual**: real Zenodo download end-to-end in browser, Streamlit Cloud deploy/browser visual check, live Groq API behavior.

## 2026-12-13 addendum (bundled real sample + out-of-the-box Real Data) - VERIFIED (project venv)
- **Bundled sample committed:** `data/samples/zenodo17815388_dataset01_nr_sample.csv` (588,646 canonical LF-only bytes, 10,749 rows, 8 cells, UTC 2023-10-06T21:45Z -> 2023-10-20T21:30Z, SHA-256 `bb672f7d09d2cda03b9af8e34fe0f9522ad796fc6aad0f2253f752fd871f8494`), plus `SAMPLE_PROVENANCE.json` (both DOIs, source ZIP + sample SHA-256 + `sample_bytes`, selection rule, row counts, changes) and `NOTICE.md` (CC BY 4.0 attribution/citations/modified-subset statement). Built deterministically by `scripts/make_real_sample.py`; hashed on raw bytes. The earlier CRLF-dependent hash `0952c802...` was corrected on 2026-12-13 (see addendum below).
- [x] Real Data workspace auto-loads the bundled sample on first use through the existing mapping/replay path (no synthetic generator). Verified: `test_real_workspace_without_data_autoloads_bundled_sample`, `test_real_workspace_auto_loads_bundled_sample_on_pages` (all 10 pages; `real_data_loaded True`, bundled info True, Simulated namespace untouched).
- [x] SHA-256 verified against provenance before load; tampered sample raises and falls back to explicit empty state with a clear message. Verified: `test_tampered_bundled_sample_raises`, auto-load fallback path.
- [x] Default calibration applied visibly (target peak utilization 0.75, 100 PRBs/cell, eta adjusted; magnitude rescaled, shape preserved) and recorded in provenance/export. Verified: `test_bundled_payload_uses_defaults_and_calibration`, `test_bundled_provenance_in_export`, `test_real_workspace_badge_shows_default_calibration_banner`.
- [x] Export contains `workspace=real`, both DOIs, sample SHA-256, calibration note. Verified: `test_bundled_provenance_in_export`.
- [x] Source switching UI (Bundled sample / Open datasets / Upload CSV) and REAL-only reset; REAL resets never fall back to a synthetic preset while replay is active. Verified: `test_source_switch_reset_clears_only_real_namespace`, `test_real_workspace_reset_never_falls_back_to_synthetic`.
- [x] `make_real_sample` builder logic on a synthetic ZIP, no network. Verified: `test_make_real_sample_build_sample_from_synthetic_zip`.
- [x] Full suite: **224 passed, 0 failed, 0 skipped** (107.18s).
- [ ] Still **unverified/manual**: browser/Streamlit Cloud visual check of bundled auto-load, data-source switching, and calibration banner; full Zenodo download in a live browser.

## 2026-12-13 addendum (Streamlit Cloud failure hardening) - VERIFIED LOCALLY
- [x] **CLOUD-001 (cross-OS sample hash):** `.gitattributes` now marks `data/samples/* -text`; the CSV/provenance/NOTICE are committed LF-only; `make_real_sample.py` writes LF and records `sample_bytes`; provenance regenerated from final committed bytes. Evidence: old Windows working file 599,396 B with 10,750 CR -> `0952c802...`; committed blob 588,646 B with 0 CR -> `bb672f7d...`; after fix, `git ls-files --eol data/samples/` shows `i/lf w/lf attr/-text` for all three files.
- [x] **Clone check:** fresh temp `git clone` + the app's `verify_bundled_sample()` -> `bb672f7d09d2cda03b9af8e34fe0f9522ad796fc6aad0f2253f752fd871f8494`, 588,646 bytes, no CR.
- [x] **Tests:** sample is LF-only and size matches provenance; SHA of committed `HEAD` blob matches provenance and working tree (skips outside a checkout); a CRLF-converted copy fails with `SHA-256 mismatch` / `Expected ... got ...`.
- [x] **CLOUD-002 (dataclass crash):** exact `AttributeError: 'NoneType' object has no attribute '__dict__'` reproduced on Python 3.12.10 and 3.14.3 by importlib-exec'ing a `from __future__ import annotations` + `@dataclass` module without `sys.modules` registration. The repo's only such loader now registers before `exec_module` and cleans up on failure; regression tests + AST guard added. Page import via `AppTest` (`app.py`, `pages/01_Home.py`) on 3.14.3: 0 exceptions.
- [x] **CI matrix:** `.github/workflows/tests.yml` runs Python `3.12` and `3.14`; both are required to pass.
- [x] **Counts:** project venv 3.12.10 + CPU torch -> **230 passed** (114.44s); clean 3.14.3 venv with `requirements.txt` only -> **221 passed, 1 skipped** (101.02s, torch DL module skipped); fresh remote clone `b35842a` + new 3.12.10 venv + `requirements.txt` -> **221 passed, 1 skipped** (114.66s).
- [x] Commits pushed: `9630be2`, `b35842a`.
- [ ] Still **unverified/manual**: redeploy Streamlit Community Cloud with Python 3.12 selected and confirm browser behavior (bundled auto-load, calibration banner, source switching).
