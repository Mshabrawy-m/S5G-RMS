# Changelog

## 2026-12-22 - Optimizer honesty, new baselines, p99 calibration & SIMULATED benchmark

### Added
- `EXTENDED_STRATEGIES` for stress/simulated modes only: `Proportional-reactive` (integer PRBs proportional to current demand within min/max) and `Oracle-proportional` (true next-step demand; **upper-bound reference only, not deployable**). Default `STRATEGIES`, `docs/OPTIMIZER_RESULTS.md`, and `docs/optimizer_results.json` are unchanged.
- Stress grid expanded from 5 to 8 scenarios: S1–S5 max-peak calibration unchanged; P1–P3 p99-of-train calibration (0.9/1.0/1.2 at PRB=100), with mean modeled PRB utilization per scenario (S1–S5: 3.72/4.12/4.94/4.12/4.92%; P1–P3: 15.19/16.61/19.30%). Heavy-tail explanation: train mean 0.89 Mbps, p99 6.34 Mbps, peak 28.17 Mbps; peak/mean = 31.70, p99/mean = 7.14, peak/p99 = 4.44.
- `scripts/benchmark_optimizer_real.py --simulated` writing labeled `docs/optimizer_simulated_results.json` / `docs/OPTIMIZER_SIMULATED_RESULTS.md` (**SIMULATED, not real data**): 4 existing preset dynamics × 20 fixed seeds × 48 steps, 7 strategies, paired 95% CIs vs Static, Equal, and Proportional-reactive, plus "Where Optimized does NOT help". No optimizer/simulator code changed.

### Changed
- Corrected the unsupported stress-centric overclaim in `docs/OPTIMIZER_STRESS_RESULTS.md`, `pages/09_Reports.py` offline expander, and doc set. Supported statement: under stress, Equal and Optimized both beat Static with 95% CIs excluding 0; there is no stable difference between Optimized and Equal (most 95% CIs vs Equal cross 0), and Optimized-predictive is slightly worse than Equal on unserved in S3 (+0.049 pp, 95% CI [0.007, 0.082]).
- Added structural limitation: the recorded dataset has no slice labels; the 50/20/30 split is an assumption, so slice demands are perfectly correlated and the recorded benchmark cannot show benefit from moving PRBs between slices. Slice-differentiated value must be studied on the labeled SIMULATED presets.
- `pages/09_Reports.py` offline expander now renders curated tables for all 7 strategies, calibration + modeled mean PRB utilization, heavy-tail note, and the labeled SIMULATED results (no raw dict dumps).
- Tests: 9 new benchmark helper/mode tests in `tests/test_optimizer_benchmark_real.py` and 2 Reports expander tests in `tests/test_reports_offline_expander.py`. Full suite: **294 passed in 54.05s** (baseline 283 passed).

### Finding (honest)
- In the SIMULATED presets, Optimized beats Static/Equal/Proportional-reactive on SLA/unserved in all 4 scenarios (e.g. unserved Δ vs Equal for Optimized-reactive: −15.26, −20.92, −18.02, −11.19 pp); "where Optimized does NOT help": none in these four preset metrics. This is modeled preset behavior, not real-network evidence. Oracle-proportional ≈ Proportional-reactive in recorded stress and slightly worse than Optimized in simulated presets.

## 2026-12-22 - Optimizer stress test (model-only, rescaled recorded demand)

### Added
- `scripts/benchmark_optimizer_real.py --stress` generates a labeled stress-test grid (separate outputs `docs/optimizer_stress_results.json` / `docs/OPTIMIZER_STRESS_RESULTS.md`): eta rescaled so recorded peak demand hits 0.9/1.0/1.2 of capacity (PRB=100) plus tighter PRB=50 at 1.0/1.2. Explicitly model stress on rescaled recorded demand, not measurements.
- Paired differences vs Static and vs Equal with 95% bootstrap CIs (day×sector clusters) per stress scenario.
- Low-load/weight-sensitivity diagnosis (no optimizer code change): peak-demand representative decision evaluated under balanced/latency-heavy/reconfig-heavy/fairness-heavy profiles; reports objective/alloc differences and binding.

### Changed
- `pages/09_Reports.py` offline evaluation expander shows stress summary and paired deltas vs Static and vs Equal with honest model-only wording and key finding.

### Finding (honest)
- Default real-data calibration remains near-idle (~3.1% PRB util); Static/Equal/Optimized equivalent within CIs, Rule-Based worse (unchanged real-data results).
- Under stress (model-only rescaling) Static degrades (SLA ~0.17%→1.19%, unserved ~0.47%→2.55%); Equal stays much lower. Optimized is slightly better than Equal on some SLA/unserved deltas, but several 95% CIs cross 0; predictive can be marginally worse than Equal on unserved in some cases.
- Diagnosis: at low load Equal is feasible and MILP gains are only small imbalance/reconfig terms; under peak-binding stress weights/objectives diverge. **Corrected in the entry above:** the earlier stress-centric claim was overclaimed; Equal and Optimized both beat Static under stress with no stable difference between them (and see the structural limitation of unlabeled slice demands).

## 2026-12-22 - P2 security/robustness hardening

### Added
- ZIP archive guards in `src/data/remote_sources.py`: reject unsafe paths, excessive member counts, oversized uncompressed payloads, and unsafe compression ratios before reading CSV content.
- Friendly top-level error boundary (`run_safely`) in `src/ui/safe_messages.py`, used by `app.py` to show a generic message while logging redacted server-side details.
- `tests/test_p2_hardening.py` covering ZIP guard, CSV formula escaping, and error-boundary behavior.

### Changed
- `src/services/report_service.py` CSV exports now escape spreadsheet-formula-leading cells.

### Measured
- `compare_models_on_series` re-measured 3x in one process (8 cells, 4 classical models, full recorded series, 80/20, cache cleared each run): 30886.6 / 27156.0 / 28029.5 ms; median 28029.5 ms. No refactor implemented. Proposal only: precompute mapped payload keyed by sample SHA + provenance/settings hash, verify SHA/metadata at load, fall back to current mapping on mismatch.

## 2026-12-20 - Test hardening (Hypothesis, coverage, flaky smoke fix)

### Added
- `requirements-dev.txt` (Hypothesis 6.177.1 + coverage 7.18.0, layered on runtime requirements) and `.coveragerc` scoped to `src/` with branch coverage and missing-line report.
- `tests/test_property_hardening.py`: 7 Hypothesis properties covering validator `ok`/error consistency, bool and unknown-key rejection, agreement with simulator hard checks, config-level cell checks, optimizer determinism/validity, objective dominance over the static baseline, and formula-injection escaping in data mapping.
- `tests/test_critical_function_hardening.py`: 7 contract tests for `validate_sim_config_dict`, `validate_sim_config`, ZIP listing/reading helpers, `tool_compare_strategies`, solver infeasible fallback, `predict_series`/`compare_models_on_series`, and `validate_and_map_upload`.

### Changed
- `tests/test_app_interactions.py`: removed redundant `Run 10 Steps` clicks from the prediction smoke; `Load Demo Scenario` already generates the required history. `tests/conftest.py` now clears the in-process forecast cache between tests. No timeout increase and no skips.

### Verified
- Prediction smoke passed 5/5 consecutive isolated runs.
- Full suite: **279 passed in 84.62s** under coverage; coverage total **80%** (up from 78%), 19 files complete. Pytest remains in `requirements.txt`; runtime requirements were not touched.

## 2026-12-20 - Forecast external validity script path (Dataset_02 NR 2100)

### Added
- `scripts/prepare_dataset02_nr2100_sample.py`: CC BY 4.0 `--accept-license` gate, streamed two-pass sector ranking, deterministic contiguous window, hard 8-sector cap, and sample/provenance output with actual SHA-256. No automatic download; an uncached ZIP prints the exact `curl.exe` command.
- `scripts/compare_forecast_benchmarks.py`: compares shared models by mean WAPE and reports exact ranking changes plus mean WAPE delta with a declared ±5 pp reporting convention (not a statistical test).
- `tests/test_dataset02_forecast_path.py`: license/download-command gate, 8-sector cap, provenance SHA verification, and both not-evaluated and ranking/WAPE report paths.

### Changed
- `scripts/benchmark_real_forecast.py`: added `--provenance`, `--accept-license` and `--max-cells` (hard cap 8). Existing bundled `--csv` behavior is unchanged. A second-dataset sample is only benchmarked after explicit license confirmation and exact SHA match.

### Status
- `data/cache/Dataset_02.zip` is **not cached**, so `docs/FORECAST_EXTERNAL_VALIDITY.md` is `NOT EVALUATED` and shows the exact commands. No ranking or WAPE numbers were invented. App behavior unchanged; no Groq key was read, printed, logged, or committed.

## 2026-12-20 - Offline optimizer evaluation on recorded demand

### Added
- `scripts/benchmark_optimizer_real.py`: additive, read-only benchmark over the SHA-verified bundled Zenodo sample (8 sectors, 192-step held-out tail in the main run). Uses the existing replay traffic source, simulator, `evaluate_slice`, baselines and MILP optimizer; no new network model and no app behavior change.
- `docs/OPTIMIZER_RESULTS.md` and `docs/optimizer_results.json`: per-sector and mean KPIs (SLA violation, unserved Mbps/%, PRB utilization, Jain fairness, reconfiguration count, solver/infeasible status, runtime per decision), fixed-seed day×sector bootstrap CIs, paired `strategy - Static` differences, calibration/split sensitivity grid, no-calibration-beyond-unit-conversion case, and full provenance (both DOIs, sample SHA-256, split, seeds, library versions).
- `tests/test_optimizer_benchmark_real.py`: synthetic-fixture checks for identical replay windows, paired differences, bootstrap determinism and generated-result schema.
- A read-only `Offline evaluation results` expander in Reports that loads the JSON if present and shows curated tables plus attribution/caveats; no raw dict dumps.

### Method notes
- Optimized-predictive selects the best candidate by validation **inside the train split only**, fits on full train only, and uses recursive forecasts that append predictions rather than test actuals.
- Sensitivity grid: calibration target peak utilization 0.6/0.75/0.9 and slice split 50/20/30, 70/10/20, 34/33/33, plus eta=1.0 no-calibration case.
- Honesty: modeled network response on recorded demand from ONE operator sample; no live network; gains are relative to the model, not field results.

### Verified
- Benchmark completed all 10 scenarios in about 80 s with a 540 s cap; status `complete`, zero infeasible decisions.
- Baseline `pytest -q`: 257 passed in 63.49s; after Phase 1: **261 passed in 47.51s**. No Groq key was read, printed, logged, or committed.

## 2026-12-18 - Readable UI, Real-control cleanup, 8-cell re-measurement

### Added
- `src/ui/layout.py`: `real_workspace_active()` and `friendly_table()` shared helpers. `tests/test_no_raw_ui_dumps.py` is an AST guard that fails on `st.json` and dict/list arguments to `st.write`/`st.code`/`st.text`, with an explicit empty `ALLOWED_RAW_DUMPS` allowlist. `tests/test_real_ui_clean.py` pins the new Data source strings and hiding of demo controls in the Real workspace.

### Changed
- Replaced the raw Data source dict dump with a human card in `src/ui/real_data_wizard.py`: title `Slovak commercial mobile network counters (Zenodo 17815388)`, exact line `Recorded demand from a commercial mobile network in Slovakia, 15-min counters`, compact `Rows` / `Sectors` / `Period (UTC)` / `CC BY 4.0`, clickable `doi:10.1038/s41597-026-07723-0` and `doi:10.5281/zenodo.17815388`, plus `How to cite` and `Technical details` expanders. Full technical provenance remains in exported reports.
- Swept `pages/` and `src/ui/` for raw UI dumps: quality/calibration/schema/dataset/report/tool-call details now use labeled tables, metrics, captions and curated preview rows. Validation-error bullets (`st.write(f"- {e}")`) remain as actionable domain messages.
- Machine-readable import/export/download surfaces (config JSON, report JSON/Markdown/CSV, example CSV) now live inside expanders; no raw machine-readable text is shown inline.
- Hid simulator-only Load Demo Scenario, seed, scenario presets, traffic-event presets and contradictory "simulation" wording in the Real workspace across pages 01-08; Simulated workspace behavior is unchanged.
- Updated `tests/test_real_data_wizard_ui.py` to assert the friendly "Quality checks" table instead of raw JSON.

### Performance (measure only, no refactor)
- 8-cell comparison re-measured with 1,343 steps/cell, models `last_value`, `moving_average`, `random_forest`, `hist_gradient_boosting`, `window=3`, `test_fraction=0.2`, `n_test=269`, cache cleared before each run, same process. Cold runs: **28,253 / 28,161 / 26,990 ms**, median **28,161 ms**.
- The earlier 30.2 s check and the audit's 10.5 s baseline were not the same configuration; the current check uses the full recorded series and tree models. Run variance was about 4%, so machine load is secondary.
- Proposal only (not implemented): ship a precomputed mapped payload keyed by sample SHA plus provenance/settings hash, verify SHA and metadata at load, and fall back to current mapping on mismatch. This would remove roughly 4.9 s of cold mapping cost.

### Verified
- Baseline: **254 passed in 47.37s** (one earlier prediction smoke failure passed in isolation and did not recur).
- After changes: targeted 3 + 3 + 11 tests passed; full suite **257 passed in 45.98s**. `compileall` and `git diff --check` clean (CRLF conversion warnings only). No Groq key was read, printed, logged, or committed.

### Commits
- `c0175b8` (UI), `1156952` (tests), plus this docs commit; all on `dev`, never `main`.

## 2026-12-18 - P1 label honesty, caching, and AI gate hardening

### Added
- `src/services/prediction_comparison.py`: explicit `(workspace, data SHA, params)` `st.cache_data` keys for both selected-series and all-cells comparisons. The 8-cell run is behind a separate button with a spinner; the default comparison remains the selected cell.
- `tests/test_real_label_honesty.py` (AST scan of display strings in `pages/` + `src/ui`), `tests/test_performance_caching.py` (same-input=>same-output cache tests and progress assertions), and two new AI gate tests (backoff + no logging).

### Changed
- Reworded 49 ambiguous labels across pages 01/03/04/06/07/08/09 and `src/ui/real_data_wizard.py`: recorded demand vs modeled latency/SLA/capacity; no behavior or numbers changed.
- `src/data/bundled_sample.py`: mapped payload cached by the verified sample SHA; SHA verification stays outside the cache so a corrupt/changed file is still rejected. Spinner added to auto-load and the wizard's bundled-load button; `app.py` now shows a friendly first-load message.
- `src/services/ai_access.py`: keeps `hmac.compare_digest`, adds a per-session failure counter (3 immediate typo-tolerant attempts, then 2/4/8...60 s backoff), clears counters on success/lock, and never echoes or logs the code. Page 07 shows a retry message instead of "incorrect" while backing off.

### Performance (local venv, same inputs)
- Sample-load breakdown before caching (median of 3): SHA verify 2.1 ms, read 0.6 ms, recorded-series build 29.3 ms, slice-to-cap 20.0 ms, `validate_and_map_upload` 4,942.1 ms, calibration 2.4 ms. Mapping dominates (~99%); SHA is negligible.
- Bundled payload end-to-end: cold 4,184 ms before caching; warm 5 ms after caching (verification retained).
- All-cells comparison: audit baseline 10,547 ms for its original configuration. With the current 4-model/full-recorded-series configuration used for the before/after check, cold 30,186 ms and warm repeat 10 ms; identical rows returned. No model, split, or metric behavior changed.

### Verified
- Targeted: 48 passed in 20.69 s; full suite: **254 passed in 48.49 s** (baseline before this work: 248 passed in 130.12 s). No Groq key was read, printed, logged, or committed.

### Commits
- `f75fa6e` (labels), `4205069` (caching/progress), `67f2750` (AI gate), plus the docs commit; all on `dev`, never `main`.

## 2026-12-17 - Audit and P0 product-safety fixes

### Added
- `docs/AUDIT.md`: full audit tables (A leaks, B Real workspace, C function timings, D load/resources, E public-deployment risks, F prioritized backlog) with measured local timings and Cloud estimates.
- `src/ui/safe_messages.py`: `report_internal()` logs exception type and redacted detail server-side; user widgets never receive raw exceptions or paths.
- `src/services/ai_access.py` + `AppSettings.ai_access_required` (default `True`): AI summaries are disabled on public deployments until an `APP_ACCESS_CODE` secret is configured and entered in-session.
- Tests: `tests/test_user_facing_safety.py` (4) and `tests/test_ai_access_gate.py` (4).

### Fixed
- Removed developer-only text from the product: AI manual-test checklist and secret-variable names, benchmark generator command/path, library/function names in About, repo paths in attribution, and Groq status messages exposing configuration names.
- Replaced raw exception text in all user-facing error widgets with friendly messages; validation-reason bullets were preserved as actionable domain messages.
- Removed the misleading "Forecasts use real simulator history only" label in Real-mode Prediction.
- AI run buttons no longer create a Groq client while the access gate is locked; deterministic workflows remain available.

### Changed
- Updated one existing benchmark-section test to assert provenance labels (`Source:` / `SHA-256`) rather than the removed `docs/results.json` path.

### Commits
- `a4a3f64`, `501e78f`, `0c288b4` (branch `dev`) plus a test-alignment commit. Full suite after fixes: **248 passed in 118.16s**.

## 2026-12-14 - Honest percentage metrics, seasonal-naive baseline, regenerated benchmark

### Fixed
- **Misleading MAPE on the Real comparison:** the unguarded rule produced 723%/1281%/9930%/3545% for `Site 107|S1`. `mape()` now skips when any `|actual| <= 1e-9`, when any `|actual| < 1%` of the median `|actual|`, or when more than 1% of actuals are below 5% of that median (thresholds configurable in `AppSettings`). The UI renders `n/a (near-zero actuals)` instead of a number and keeps the exact skip reason in `MAPE_note`.
- **Missing scale-safe percentage metric:** added WAPE (`sum|err| / sum|actual| * 100`) to `RegressionMetrics`, per-result metrics, comparison rows, DL results and the offline benchmark table. WAPE is reported even where MAPE is skipped.

### Added
- **Seasonal-naive baseline** `seasonal_naive_forecast(history, horizon, lag=96)` (same time previous day at 15-min steps; lag 672 = previous week is documented as optional). It is included in the model selector, `_baseline_eval`, `compare_models_on_series`, the Real comparison, the DL baseline comparison and the per-result baseline table, always on the same chronological split and `n_test`. Insufficient history or `horizon > lag` raise explicit errors; evaluation fallbacks are labeled with the count.
- `--csv` for `scripts/benchmark_real_forecast.py`: the CSV's raw bytes are SHA-256 verified against `SAMPLE_PROVENANCE.json` before any metric is computed; the path and hash are stored in `docs/results.json`.
- Tests: known-array MAPE/WAPE guards (zeros, tiny values, normal values); seasonal-naive known values and guards; seasonal-naive presence and identical `n_test` in app/Real/DL comparisons; structural/provenance checks on the regenerated `docs/results.json`.

### Changed
- Regenerated `docs/results.json` from `data/samples/zenodo17815388_dataset01_nr_sample.csv` with all 7 models (`last_value`, `moving_average`, `seasonal_naive`, `random_forest`, `hist_gradient_boosting`, `gru`, `tcn`), 8 sectors, identical 80/20 chronological split, `n_test=269`, `torch_available=true`. Aggregated rows now include MAE/RMSE/WAPE mean plus spread (population std and min..max) across cells; MAPE is `null` for all models because the guard skips near-zero actuals.

### Verified
- Targeted: `pytest -q tests/test_prediction.py tests/test_prediction_real_recorded.py` -> 18 passed (TASK 1); `pytest -q tests/test_prediction.py tests/test_dl_forecasting.py tests/test_prediction_real_recorded.py` -> 29 passed (TASK 2); `pytest -q tests/test_prediction_real_recorded.py` -> 7 passed (TASK 3).
- Full suite (project venv, after all changes): `pytest -q` -> **240 passed in 125.24s (0:02:05)** (0 failed, 0 skipped; baseline before changes was 236 passed).
- Commits: `1876cca`, `887eadc`, `9367c21`, plus final docs commit (all pushed to `main`).

## 2026-12-14 - Real recorded-series forecasting + honest offline benchmark

### Fixed
- **Real Data Prediction used replay progress (~10 steps) instead of the recorded sample (~1,344 steps/sector)**, producing `Insufficient data`, `random_forest: insufficient_train_rows`, and `n_test=2`. The bundled payload now carries a full recorded series (`recorded_df`, 32,247 rows across 8 cells / 3 explicit slices) built with a fast vectorized helper that mirrors the upload mapping conventions; it is preserved through activation. Real-mode Prediction builds its series from this payload (generic uploads use `mapped_df`), shows the source, `n_test`, train/test periods and a configurable chronological 80/20 split. Simulated mode still uses simulator history and keeps its original guidance; Real mode never says "Run more simulation steps".
- **Misleading table metrics:** added `prediction_min_test_points` (default 20). Low-`n_test` comparison/metric tables now warn prominently that results are not meaningful; fallback rows are marked; MAPE is rendered only when valid with an explicit near-zero caveat.

### Added
- `scripts/benchmark_real_forecast.py`: deterministic offline benchmark over all recorded cells using the app's own `compare_models_on_series` (same 80/20 chronological holdout and `n_test` for every model). Writes `docs/results.json` with source/date/dataset provenance/SHA-256, `n_cells=8`, `n_test=269`, model metrics, per-cell details and disclaimers.
- Prediction page offline path: when torch is unavailable, shows the exact banner *"Deep-learning models are not available in this deployment (PyTorch not installed). Results below marked 'offline' were computed locally."* and a read-only `docs/results.json` section. Missing file -> clear message + generator command; no fabricated numbers.
- Tests (`tests/test_prediction_real_recorded.py`): full recorded series in payload, default Real cell `n_test >= 20` with identical `n_test` and a trained random forest, no run-more warning, torch-absent banner/offline section, too-few-test warning, Simulated behavior unchanged, recorded-series helper precedence.

### Verified
- Project venv `E:\Graduation Projects\S5G-RMS\.venv\Scripts\python.exe -m pytest -q`: **236 passed in 119.30s (0:01:59)**.
- Commits: `95c40a4`, `baedfc4`, `fa95ded`, `dd10882` (all pushed to `main`).

## 2026-12-13 - Streamlit Cloud failure hardening: cross-OS sample hash, dataclass import, CI 3.12/3.14

### Fixed
- **Bundled sample SHA-256 mismatch on Streamlit Cloud.** Root cause: `.gitattributes` `* text=auto` stored the CSV as LF in git, while `SAMPLE_PROVENANCE.json` recorded the SHA-256 of the CRLF Windows working copy. Windows computed `0952c802...7b16` (599,396 B, 10,750 CR); Cloud/Linux checked out the LF blob `bb672f7d...f8494` (588,646 B, 0 CR) and verification failed. Fix: `data/samples/* -text` disables EOL conversion; `scripts/make_real_sample.py` writes LF deterministically (`lineterminator="\n"`, provenance `newline="\n"`) and records `sample_bytes`; sample/provenance/NOTICE normalized to LF; provenance regenerated from the final committed bytes.
- **Importlib dataclass crash (`AttributeError: 'NoneType' object has no attribute '__dict__'`).** Root cause: a module loaded with `spec_from_file_location` + `module_from_spec` + `exec_module` but never registered in `sys.modules`. With `from __future__ import annotations`, `dataclasses._is_type` resolves string annotations through `sys.modules.get(cls.__module__)`, which returns `None`. Reproduced on both CPython 3.12.10 and 3.14.3, so it is not a 3.14-only regression. The repository's only such loader (`tests/test_bundled_sample.py::_load_builder_module`) now registers the module before `exec_module` and removes it on failure.

### Added
- Regression tests: bundled sample is LF-only and its byte size matches provenance; SHA-256 of the committed `git show HEAD:<path>` blob matches provenance and the working tree (skipped outside a git checkout); a CRLF-converted copy is rejected with the clear `SHA-256 mismatch` message; unregistered vs registered importlib dataclass loading; builder loader registers in `sys.modules`; AST guard rejecting any `exec_module` helper without `sys.modules` registration (`tests/test_surgical_fixes.py`).

### Changed
- `.github/workflows/tests.yml`: CI matrix now runs Python `3.12` and `3.14` (both required to pass, `fail-fast: false`, 15-minute timeout).
- `README.md`: 3.12 recommended for Streamlit Community Cloud Advanced settings; 3.14 measured supported; counts updated to the numbers below.
- `src/data/bundled_sample.py`: documented that hashing is binary/raw bytes on LF-only files, never decoded text.

### Verified
- Project venv, Python 3.12.10 + CPU torch: `pytest -q` -> **230 passed, 0 failed, 0 skipped** (114.44s).
- Clean Python 3.14.3 venv, `requirements.txt` only: `pytest -q` -> **221 passed, 1 skipped** (101.02s; torch DL module skipped because torch is not a core requirement).
- Fresh remote clone of `b35842a` + brand-new Python 3.12.10 venv + `requirements.txt`: **221 passed, 1 skipped** (114.66s).
- Fresh temp `git clone` verified with the app's `verify_bundled_sample()`: SHA-256 `bb672f7d...f8494`, 588,646 bytes, no CR bytes.
- Streamlit page import via `AppTest` (`app.py`, `pages/01_Home.py`) on 3.14.3: 0 exceptions.
- Commits: `9630be2` (sample hash/gitattributes/tests), `b35842a` (dataclass root cause + CI matrix + README).

## 2026-12-13 - Bundled real sample + out-of-the-box Real Data auto-activation (verified)

### Added
- `scripts/make_real_sample.py`: deterministic builder for a small CC BY 4.0 subset of Zenodo 17815388 `Dataset_01` / `Dataset_01_NR_1800.csv` (cached ZIP or allowlisted fetch requiring `--accept-license`). Writes `data/samples/zenodo17815388_dataset01_nr_sample.csv`, `data/samples/SAMPLE_PROVENANCE.json` (both DOIs, source ZIP + sample SHA-256, selection rule, row counts, changes, UTC), and `data/samples/NOTICE.md` (attribution/citations/modified-subset statement).
- `src/data/bundled_sample.py`: SHA-256 verification + existing-path mapping + documented default calibration + replay config. No network, no synthetic traffic.
- `tests/test_bundled_sample.py` (10 tests): verification, tamper fallback, defaults/calibration, determinism, export provenance, synthetic-ZIP builder (no network), REAL-only reset, no-synthetic reset guard, visible banner.

### Changed
- `src/services/simulation_service.py`: `auto_activate_bundled_real_data()` auto-loads the verified bundled sample in the REAL workspace on first use; synthetic generator is never used (even when a preset scenario label is passed while replay is active); missing/corrupt sample falls back to explicit empty state with a clear error.
- `src/ui/layout.py`: `require_real_data_ready()` attempts bundled auto-load before blocking; badge shows bundled sample + CC BY 4.0 attribution-in-NOTICE suffix; visible "default calibration applied" warning.
- `src/ui/real_data_wizard.py`: added `render_data_source_selector()` (Bundled sample / Open datasets / Upload CSV) with provenance/citations and a confirm-gated REAL-only reset.
- `pages/04_Traffic_Analytics.py`: calls the data-source selector inside Real Data Mode (rest unchanged).
- `pages/10_About_Help.py`: added bundled-sample attribution/citation section.
- `tests/test_workspace_isolation.py`: no-data generation test replaced by bundled auto-load test; all-pages AppTest now asserts auto-load, `real_data_loaded True`, bundled info, and untouched Simulated namespace.
- `README.md`: documents the bundled sample, license/attribution, default calibration, and that the full dataset remains downloadable via Open datasets.

### Bundled sample facts
- File: `588,646` bytes (LF-only canonical bytes), 10,749 rows, 8 cells.
- Time range: UTC `2023-10-06T21:45:00Z` -> `2023-10-20T21:30:00Z`.
- Sample SHA-256: `bb672f7d09d2cda03b9af8e34fe0f9522ad796fc6aad0f2253f752fd871f8494`. (An earlier build recorded the CRLF working-copy hash `0952c802...`; that value was platform-dependent and was corrected in the 2026-12-13 hardening entry above.)
- Simulation step cap: committed CSV keeps the full window (1,344 unique timestamps); replay maps the first 200 timestamps (app max) to keep auto-load fast. Recorded in provenance.

### Verified
- Full suite: `E:\Graduation Projects\S5G-RMS\.venv\Scripts\python.exe -m pytest -q` -> **224 passed, 0 failed, 0 skipped** (107.18s).

## 2026-12-12 - Post-publish hardening (tasks 1-3, partial)

### Changed
- Python version consistency: `runtime.txt` set to `python-3.12` (informational), README clarified Python 3.12.10 tested / Streamlit Cloud select Python 3.12, added `.python-version` (`3.12`).

### Added
- CI workflow: `.github/workflows/tests.yml` (Python 3.12, pip cache, `pytest -q`, no secrets/network; 10-min timeout). README Tests badge added.

### Partial / not completed
- Task 2 (widget isolation): `src/ui/real_data_wizard.py` already uses workspace-scoped keys; behavioral workspace isolation covered by existing state_manager tests. **Not completed:** mechanical workspace-key pass for remaining stateful widgets in `pages/*.py` (attempted, reverted to avoid unsafe partial refactor). No AST guard added for pages.
- Tasks 4-6 not completed (context limit). Task 7 LICENSE not added (user did not choose MIT/none).

### Verified
- Full suite after Task 1: **214 passed, 0 failed, 0 skipped**.
- Full suite after Task 3: **214 passed, 0 failed, 0 skipped**.

## 2026-12-12 - GitHub publish (verified)

### Repo hygiene / publish
- Backup created before publish: `E:\Graduation Projects\S5G-RMS-backup-v13` (excluded `.venv/__pycache__/.pytest_cache`).
- Secret scan (file names/line numbers only; no values printed): real secret only in gitignored `.streamlit/secrets.toml`; other `gsk_` matches were code/test checks or placeholders (`secrets.toml.example`, blueprint). No secrets committed.
- Git: local `main` committed as `dfc6674` ("S5G-RMS v1: simulator, monitoring, optimizer, prediction, Groq agents, real-data and simulated workspaces"), remote `https://github.com/Mshabrawy-m/S5G-RMS.git` had initial commit `1d8d993`; pulled with `--allow-unrelated-histories --no-rebase` (README add/add conflict resolved keeping our project README), merge commit `d256cc6`, pushed to `origin/main`.
- Verification: `git ls-files` contains only `.streamlit/secrets.toml.example` (no real secrets/.venv/caches).
- Tests before push and after merge resolution: **214 passed, 0 failed, 0 skipped** (project venv).

## 2026-12-12 - Real Data Mode wizard rebuild (verified, no P3/P4)

### Added
- `src/ui/real_data_wizard.py`: rebuilt Real Data Mode wizard (6 small functions: `render_upload`, `render_mapping`, `render_cleaning_policies`, `render_quality_report`, `render_calibration`, `render_activate`). Workspace-aware (`state_manager` + `workspace_widget_key()`); Material icons only.
- `tests/test_real_data_wizard_ui.py`: regression tests (6 render_* guard, page-not-stubbed guard, end-to-end synthetic CSV with gap+outlier+duplicate -> map -> policies -> quality counts -> calibrate -> activate -> `real_data_loaded` True in ACTIVE workspace only; sim workspace untouched).

### Changed
- `pages/04_Traffic_Analytics.py`: replaced only the stubbed Real Data Mode section with wizard calls (rest of page unchanged). Open-datasets/manual upload tabs preserved.

### Verified
- Targeted: `pytest -q tests/test_real_data_wizard_ui.py tests/test_remote_sources.py::test_app_open_datasets_tab_offline_error_and_license_gate` (pass during development).
- Full suite (project venv): `E:\Graduation Projects\S5G-RMS\.venv\Scripts\python.exe -m pytest -q` -> **214 passed, 0 failed, 0 skipped** (29.52s).

### Incident (recorded honestly)
- `pages/04_Traffic_Analytics.py` Real Data Mode UI was mangled during a P2 repair and had been left as a stub. Requested backup `E:\Graduation Projects\S5G-RMS-backup-v10\pages\04_Traffic_Analytics.py` did **not exist**. Wizard rebuilt from existing backend APIs/tests; no backend behavior changed. P3/P4 not started.

## 2026-12-12 - Slice 11 P1/P2 isolation + Real-no-data guards (verified)

### Added
- `src/ui/layout.py`: `require_real_data_ready()` guard (actionable Real-no-data empty state; no synthetic generation).
- `src/core/workspace.py`: `workspace_widget_key()` helper for workspace-namespaced widget keys.
- `tests/test_workspace_isolation.py`: expanded to 13 tests (AST scan, leakage both directions, widget-key namespacing, Slice 8/9 load-to-active-workspace, AppTest all-pages Real-no-data guard).

### Changed
- Pages 01,02,03,05,06,07,08,09,10: Real workspace no-data shows actionable next step and stops (no exception, no generated traffic).
- Page 04: handles missing simulator safely (no crash) so data-loading destination remains usable.

### Known issue
- (resolved by wizard rebuild above) Real Data Mode mapping/calibration UI was stubbed after P2 refactor; rebuilt from backend/tests (no backup).

## 2026-12-11 - Slice 11 two workspaces (core, partial, verified)

### Added
- `src/core/workspace.py`: workspace model (`sim`/`real`), honest labels, normalization.
- `app.py`: sidebar workspace switcher (Simulated | Real Data) with honest caption; switching preserves state.
- `tests/test_workspace_isolation.py`: 8 tests (isolation/default/switching/no-generator/cache-key/export metadata).

### Changed (additive)
- `src/core/state_manager.py`: workspace-namespaced state (`__workspaces__`, `active_workspace`, default `sim`) with backward-compat flat-key mirror; `reset_state()` resets active workspace only.
- `src/ui/layout.py`: workspace badge/honest labels; Real workspace shows recorded-demand/not-real-network note and next-step empty-state warning when no data loaded.
- `src/services/simulation_service.py`: Real workspace blocks synthetic generator when no replay payload loaded (`ensure_simulator`/`reset_simulator` return `None`, explicit error). Sim unchanged.
- `src/ml/traffic_predictor.py`: forecast cache key includes workspace + data SHA.
- `src/services/report_service.py`: exports include `workspace`, `workspace_label`, data provenance; import accepts additive workspace fields.

### Not completed (deferred)
- Per-page Real-mode empty-state refinements, 02 Real-mode preset/calibration flow, 07 workspace-labeled tool outputs, 08 what-if modified flags exported, imported-reports bucket, Reports compare-workspaces panel, config JSON round-trip workspace field, AppTest end-to-end Real flow.

## 2026-12-11 - Surgical fixes (post-Slice-10, verified project venv)

### Fixed
- `pages/04_Traffic_Analytics.py`: removed corrupted `icon="??"` literals causing `StreamlitAPIException`; replaced with Material icon shortcodes. Replaced raw emoji icon literals across pages/src with Material icon shortcodes. Stripped UTF-8 BOMs from affected `.py` files.
- `src/data/data_mapping.py`: fixed duplicate/data-loss risk for real open-dataset mappings. Added explicit `duplicate_policy` (`sum` default, `reject`, `keep_first`), additive sum aggregation for duplicate timestamp/cell/slice rows (sector-merge safe), conflict counting/reporting, and provenance/quality fields (`duplicate_rows_aggregated`, `duplicate_rows_dropped`, `duplicate_conflicts`). Duplicate-policy validation added.
- `pages/04_Traffic_Analytics.py`: Real Data Mode now defaults to sector-aware `cell_id_site_sector` and exposes duplicate policy selector.
- `src/ml/traffic_predictor.py`: added `compare_models_on_series(...)` for IDENTICAL chronological holdout, identical `n_test`, and identical one-step walk-forward evaluation across baselines/tree/DL (no split/n_test mismatch).
- `pages/05_Prediction.py`: model comparison uses identical holdout/n_test and honest wording (no DL-superiority claim).
- `src/ml/dl/forecasting.py`: chronological split supports explicit `test_fraction`/`val_fraction` (used by comparison path; default preserved).

### Tests / env
- `tests/conftest.py`: autouse isolation removes `GROQ_API_KEY`/`GROQ_MODEL`, masks Streamlit secrets, clears cached settings when present, blocks real HTTP/socket network calls (localhost exempt).
- `tests/test_surgical_fixes.py`: added UTF-8/invalid-icon AST scan, real-column duplicate-policy tests (sum aggregate, reject conflicts, keep_first reported, sector-aware no-merge), and network-guard proof.
- Re-ran previously failing Groq tests in project venv: 4 passed.
- Full project-venv suite: `E:\Graduation Projects\S5G-RMS\.venv\Scripts\python.exe -m pytest -q` -> **198 passed in 25.95s** (0 failed, 0 skipped). DL tests executed (torch 2.15.0+cpu installed).

### Dependencies
- `requirements-dl.txt`: pinned to tested `torch==2.15.0+cpu`; documented `--index-url https://download.pytorch.org/whl/cpu`.

### Honest comparison note (corrected)
- Synthetic 40-step series (seed=42, not real network data), same holdout `n_test=10` for all models: last_value MAE/RMSE=4.2027/5.4443, moving_average=7.2034/8.0024, random_forest=5.5759/6.8548, GRU=2.8163/3.2605, TCN=4.8346/5.6996. Mixed result; no DL-superiority claim.

## 2026-12-08 - Row-level data provenance (Slice 8 hardening)

### Added
- `src/data/data_mapping.py`: row-level provenance flags after resampling/missing handling — `is_filled` (exact interpolated rows) and `is_outlier_flagged` (robust z-score flagged rows) carried in mapped dataframe; `demand_mbps_filled_flag` kept as backward-compat alias. Provenance includes `row_level_flags` counts/note. Flagged values are never removed or altered silently.
- `src/simulation/data_replay.py`: `demand_flags()` exposes per-step provenance (`is_filled`, `is_outlier_flagged`) for replayed mapped rows.
- `src/simulation/models.py`: additive `Observation.is_filled` / `Observation.is_outlier_flagged` defaults (synthetic mode unchanged).
- `src/simulation/simulator.py`: records replay provenance flags into observations/history.
- `pages/04_Traffic_Analytics.py`: Traffic-over-time chart shows row-level provenance markers (diamond `filled`, X `outlier`) with legend text + caption (not color only).
- `src/services/report_service.py`: JSON export includes `history_provenance` with per-step flags and filled/outlier counts; Markdown report includes row-level provenance flag counts; import accepts `history_provenance` (additive).
- `tests/test_real_data_mode.py`: +5 tests (known gap -> exactly interpolated rows flagged; outlier exact-row flagged/not removed; flags survive resample+replay history; JSON export contains per-step flags/counts and Markdown counts; hostile CSV still sanitized with flag columns present).

### Verified
- `python -m pytest tests/test_real_data_mode.py -q` -> 20 passed.
- `python -m pytest -q` -> 168 passed (previous verified baseline 163).


## 2026-12-07 — Slice 8 Real Data Mode (user-provided demand, modeled KPIs)

### Added
- `src/data/data_mapping.py`: deterministic CSV mapping/validation for user-provided demand data (timestamp/cell_id/demand + optional slice_type), explicit unit conversion, timezone handling, resampling, missing-data policies (reject/interpolate_short_gaps/drop) with counted/flagged handling, robust z-score outlier flagging (no silent removal), hostile/formula-cell sanitization, explicit slice-split assumption labeling, SHA-256 provenance, capacity calibration suggestion (explicit/user-confirmed assumption).
- `src/simulation/data_replay.py`: deterministic replay traffic source with same `demand(cell_idx,slice_idx,t)` interface; supports events on top; explicit shorter-than-steps stop/loop and missing-value policy.
- `tests/test_real_data_mode.py` (15 tests): mapping/conversion/timezone/resample/missing/outliers/split labeling, replay determinism+events+shorter-than-steps, calibration math, provenance/SHA-256 in exports, limits, hostile CSV sanitization/rejection, prompt-injection string safety, chronological backtest no-leakage on real-format series, AppTest end-to-end.

### Changed (additive)
- `src/simulation/simulator.py`: optional `traffic_source` arg (default synthetic generator unchanged).
- `src/simulation/models.py`: optional `data_source`/`data_source_label` fields on `SimConfig` (defaults unchanged).
- `src/services/simulation_service.py`: real-data replay activation/reset/session provenance (`activate_user_data_mode`, `get_data_source_info`).
- `src/services/report_service.py`: optional `extra_metadata` and `reproducibility.data_provenance` in exports; Markdown includes provenance when present; import accepts `extra_metadata`.
- `src/core/validators.py` / `src/config/config_io.py`: strict schema accepts optional `data_source`/`data_source_label` for round-trip; unknown keys still rejected.
- `pages/04_Traffic_Analytics.py`: Real Data Mode wizard (upload/map/validate/calibrate/use-as-simulation) with honesty labels.
- `src/ui/layout.py` + pages 01/03/05/06/07/08/09: visible data-source badge (simulated vs user-provided demand; KPIs modeled).
- `README.md`, `TODO.md`, `ACCEPTANCE.md`, `AGENT_HANDOFF.md` updated.

### Honesty / limits
- User-provided data supplies DEMAND only. Latency/SLA/PRB capacity/KPIs remain simulated/modeled (`C=x*eta`). No real network measurement/control claims.
- No real dataset bundled. Tests use synthetic fixtures only.
- Uploaded data session-only; no raw rows/secrets sent to LLM.

### Verified
- `tests/test_real_data_mode.py`: 15 passed.
- Full `python -m pytest -q`: 163 passed (baseline 148 + 15 new).
## [Unreleased]

### 2026-12-07 — Fresh-venv forecast timeout fix (reproducible) + requirements pin
**Root cause (profiled in fresh py -3.12 venv):** loose `requirements.txt` ranges resolved to pandas 2.3.3 / numpy 2.5.5 / scikit-learn 1.9.1 / scipy 1.18.1 / streamlit 1.68.0 / plotly 6.9.0 (vs main env pandas 3.1.1 / numpy 2.4.3 / sklearn 1.9.0 / scipy 1.17.1 / streamlit 1.67.0 / plotly 7.1.0). In that env the default RF forecast (C01 aggregate, 20 steps, horizon=5) showed cold sklearn first-call overhead: `StandardScaler.fit_transform` ~3.06s + `RandomForestRegressor.fit` ~0.92s (first call) on a 15x10 matrix (subsequent call ~0.28s total). Full fresh-venv suite ran 290.69s and `tests/test_app_interactions.py::test_prediction_page_smoke_and_forecast_interaction` hit the 60s AppTest timeout; the same test passed alone (2.96s) but was reproducibly slow/failing in full-suite context.

**Fix (no AppTest timeout change, no skip, deterministic/no-leakage preserved):**
- `src/ml/traffic_predictor.py`: reduced RF `n_estimators` 200->100 (deterministic, same API/output shape), HistGB `max_iter` 200->100; added bounded deterministic in-process forecast cache keyed by hashable inputs (target/horizon/model/window/settings + rounded series values/steps). No behavior change for same inputs.
- `tests/test_prediction.py`: added `test_default_forecast_time_budget` (default RF aggregate forecast, 20-step history, horizon=5; asserts <15s and valid result) as regression guard outside AppTest.
- `requirements.txt`: pinned exact tested versions (main env): `streamlit==1.67.0 pandas==3.1.1 numpy==2.4.3 plotly==7.1.0 scipy==1.17.1 scikit-learn==1.9.0 groq==1.7.0 pytest==9.1.1` (Python 3.11 runtime.txt compatible).

**Tests (verified):**
- Fresh venv (py -3.12, pinned requirements): `.\.venv-check\Scripts\python.exe -m pytest -q` → **148 passed in 122.84s (0:02:02)** (includes new guard test; includes previously failing prediction AppTest interaction). Venv deleted after.
- Main env (hermes venv, Python 3.11, packages pandas 3.1.1/numpy 2.4.3/sklearn 1.9.0/scipy 1.17.1/streamlit 1.67.0): `python -m pytest -q` could **not** be re-run after this code change because `C:\Users\USER\AppData\Local\hermes\hermes-agent\venv\Scripts\python.exe` is blocked by Windows Application Control policy in this shell (blocked on direct invocation). Last verified main-env run before this change in-session was **147 passed in 25.89s**; change is additive/deterministic and fresh-venv pinned-version suite passes.


### 2026-12-07 — Slice 7 (UX polish, deployment hardening, acceptance)
**Summary:** Final local hardening/documentation/acceptance pass. No working module rewrites.

**Added/changed:**
- `src/ui/help_text.py`: contextual help/glossary/assumptions/limitations.
- `pages/10_About_Help.py`: expanded (how it works, reproducibility, glossary, assumptions, limitations, Groq safety).
- `README.md`: final install/run/test/structure/secrets-names/deploy/troubleshooting.
- `.streamlit/secrets.toml.example`: secrets names only (no real values).
- `requirements.txt`: pinned compatible ranges; `runtime.txt` added (`python-3.11`).
- `ACCEPTANCE.md`: requirement->status->evidence audit (Verified/Partial/Missing).
- `tests/test_acceptance_flow.py`: §15.3 end-to-end deterministic flow (no Groq) + all 10 pages AppTest load.

**Security/guardrails checks (verified):**
- No real hardcoded Groq key found in source/docs (only placeholder in blueprint, pattern checks in code/tests, local gitignored secrets.toml).
- `.gitignore` covers `.streamlit/secrets.toml`, venvs, caches.
- Guardrails present: MAX_CELLS/MAX_STEPS/CSV size+rows/forecast horizon/LLM call caps/multi-seed cap.
- Measured typical local run: sim24=0.02s, forecast=1.01s, comparison=0.09s, report=0.41s, total=1.53s.

**Tests:**
- `python -m pytest tests/test_acceptance_flow.py -q` → **11 passed in 6.52s**
- `python -m pytest -q` → **147 passed** (final)

**Remaining manual (unverified):** live Groq with real key/model, browser click-through, Streamlit Community Cloud deploy.


### 2026-12-07 — Slice 6 (Simulation Lab + Reports)
**Summary:** Extended Simulation Lab additively and added real deterministic reports/exports from stored simulation results.

**What already existed (Slice 1, preserved):** `pages/08_Simulation_Lab.py` already had scenario selector, start/run/pause/step/reset (with confirmation), traffic event on initialize, KPI trends, and event log. These were kept.

**Added/changed:**
- `pages/08_Simulation_Lab.py` (extended): event presets (traffic spike/hotspot/slice overload), same-conditions strategy comparison (Static/Equal/Rule-Based/Optimized/Predictive when available) using real simulator/optimizer, multi-seed experiment (capped) with per-seed and aggregate mean/std/min/max KPIs; no-benefit/worse cases reported explicitly.
- `src/services/experiment_service.py` (new, deterministic/no Streamlit): strategy comparison on identical config/seed/initial allocations; multi-seed runs + aggregation; reproducibility metadata (config snapshot, seeds, assumptions, limitations).
- `pages/09_Reports.py` (real): builds reports from real stored results only (history/KPIs/alerts/forecast/optimization/comparison/multi-seed/agent runs). Section selector; CSV/JSON/Markdown exports via `st.download_button`; strict JSON import (schema version, unknown-key rejection, size limit, malformed rejection, no pickle); imported reports labeled/separated.
- `src/services/report_service.py` (new, deterministic/no Streamlit): report assembly, sanitization (no secrets/raw prompts/internal paths), reproducibility metadata, Markdown/JSON/CSV export, strict import validation.
- `tests/test_reports_and_lab.py`: same-seed identical results, identical initial conditions, multi-seed aggregation math, seed cap, no-benefit reported, metadata present, no-secrets export (fake env key injected), JSON round-trip, import rejection (unknown keys/wrong version/oversized/malformed), raw prompt/path sanitization, AppTest for page 08 comparison and page 09 empty/export.

**Notes:**
- No new LLM features. Agent summaries (when present) labeled "AI-generated explanation (not a measured result)".
- No secrets/API keys/raw prompts/internal paths exported.

**Tests:**
- `python -m pytest tests/test_reports_and_lab.py -q` → **12 passed in 6.30s**
- `python -m pytest -q` → **136 passed in 22.33s**


### 2026-12-07 — Slice 5 (Agentic AI layer, Groq-optional)
**Summary:** Added real tool-driven agent workflows and AI Control Center UI. LLM is optional (Groq) and used only for summarizing tool results; deterministic tools compute/validate all KPIs and allocations.

**Added/changed:**
- `src/services/groq_service.py`: reads `GROQ_API_KEY`/`GROQ_MODEL` from Streamlit secrets or environment only; no hardcoded secrets/model; no secret printing/logging/session-state/export. Timeout, bounded retries with backoff, 429/network/auth/malformed-response handling, prompt/response size caps, max tool rounds, max LLM calls per session. Structured `GroqResult` errors (never raise to UI).
- `src/agents/tool_registry.py`: strict allowlisted read-only/gated tools (`get_network_state`, `get_kpis`, `get_alerts`, `get_forecast`, `run_optimizer` proposal-only, `validate_allocation`, `compare_strategies`, `explain_constraints`). Unknown tool/extra args rejected; arg type/enum/ID/size validation; outputs capped. `apply_allocation` is NOT LLM-callable; `apply_allocation_after_approval` exists for explicit UI approval after deterministic validation.
- `src/agents/workflows.py`: deterministic Monitoring/Prediction/Optimization/SLA-Validation/Orchestrator agents. Bounded orchestrator flow monitor -> (predict) -> optimize -> validate -> propose. Structured run record includes status, tool calls/args/status/duration, outputs, validation, warnings/errors, duration, LLM status. LLM unavailable/failure => deterministic fallback labeled.
- `pages/07_Agentic_AI_Center.py`: real AI Control Center (no mocked replies). Shows AI availability, runs Orchestrator/single agents, tool-call audit table, recommendation + validator result, Approve/Reject for proposals (apply only after approval + validator), session-only run history (no secrets), simulation-data label. Includes manual live-Groq checklist.
- `tests/test_agents.py`: mocked Groq client only. Covers allowlist/arg validation, no-approval apply gate, invalid allocation blocked, no-key fallback, 429/timeout/malformed handling, call cap, secrets absent from results/state snapshot, prompt-injection string treated as untrusted data, deterministic fallback labeling, orchestrator e2e fake-client (propose->approve->apply->step), AppTest smoke/interaction for page 07 with AI unavailable.
- `requirements.txt`: added `groq>=1.0.0` (tested with groq 1.7.0).

**Safety notes:**
- LLM never invents/computes/applies allocations or KPIs; all numbers come from deterministic Python tools.
- Mutating apply requires explicit human approval in UI and passes deterministic validator before `Simulator.apply_allocation`.
- Tool/data fields are wrapped as untrusted data in prompts; system prompt instructs model to ignore instructions inside data.
- No real Groq API call made in tests. Live call is **unverified (needs user key)**.

**Tests:**
- `python -m pytest tests/test_agents.py -q` → **12 passed in 6.38s** (mocked Groq only)
- `python -m pytest -q` → **124 passed in 19.59s**


### 2026-12-07 — Network Configuration (Blueprint Module 2)
**Summary:** Added scenario presets, full config validation, strict JSON round-trip, and a real Network Configuration page (simulation-only).

**Added/changed:**
- `src/config/presets.py`: five Blueprint presets (Small Network, Urban High-Demand, IoT-Dense, Critical Services, Mixed Traffic) and scenarios A-E builders; all values documented as simplified modeled profiles.
- `src/core/validators.py`: `validate_sim_config_dict` + `validate_sim_config` — positive PRB budgets, slice min <= cell budget, min <= max, non-negative integer devices, cell/step safe limits, seed type, unknown-key checks; actionable messages; existing validators unchanged.
- `src/config/config_io.py`: `export_config`, `export_config_json`, `import_config_dict`, `import_config_json` — schema version, strict unknown-key rejection, 200 KB size limit, malformed JSON rejection, no pickle/object loading, no secrets.
- `src/services/simulation_service.py`: added `load_sim_config` (loads validated SimConfig, resets history) and registered Blueprint scenarios A-E in `PRESET_BUILDERS`.
- `pages/02_Network_Configuration.py`: guided grouped form (network size, cell resources, slice profiles, traffic, simulation settings, initial allocation strategy Static/Equal/Rule-Based), preset selector, live summary before creation, advanced expander, inline validator errors, create via `simulation_service` (history reset), JSON export/import, history-clear warning + confirmation, Scenario F infeasible demo with exact conflict and refusal.
- `tests/test_network_config.py`: validation rules, preset determinism, A-E selectable, JSON round-trip, unknown/oversized/malformed rejection, infeasible refusal, confirmation gating, AppTest page 02 interactions.

**Tests:**
- `python -m pytest tests/test_network_config.py -q` → **19 passed in 3.89s**
- `python -m pytest -q` → **112 passed in 14.26s**

**Notes:**
- Simulation-only. No Groq/LLM. No real network data. No serialized/pickled configs accepted.

### 2026-12-06 — Slice 4 (Traffic Prediction)
**Summary:** Added deterministic simulation-history forecasting (baselines + ML), chronological evaluation (no leakage), prediction page, and optional measured predictive-vs-reactive optimizer comparison.

**Added/changed:**
- `src/ml/baselines.py`: last-value and moving-average forecasters (configurable window).
- `src/ml/evaluation.py`: MAE/RMSE/MAPE (MAPE skipped with reason on zero/near-zero targets), chronological split, residual-based range helper.
- `src/ml/traffic_predictor.py`: `RandomForestRegressor` (+ `HistGradientBoostingRegressor` option) with past-only lag/rolling/diff/step features; chronological train/eval split; `StandardScaler` fit on train only; recursive multi-step forecast; horizon capped by settings; structured `ForecastResult` (model, fallback+reason, horizon, forecasts, metrics, train/eval periods, uncertainty, limitations); explicit baseline fallback on insufficient history/training failure.
- `src/config/settings.py`: prediction settings (min history steps, default/max horizon, test fraction, random state).
- `pages/05_Prediction.py`: real simulator-history-only forecast chart (history + prediction + residual-based range), horizon/model selectors, baseline comparison, metrics, training/evaluation summary, insufficient-data warning/empty state.
- `pages/06_Resource_Optimization.py`: optional off-by-default predictive optimization integration using existing `demands_by_cell`; measured Static vs Reactive (current demand) vs Predictive (forecast demand) comparison on same scenario/seed/initial conditions via real simulator (§17.1 Q1), including no-benefit case.
- Replaced deprecated `use_container_width` with `width="stretch"/"width="content"` across pages (`01_Home`, `03_Network_Slicing`, `04_Traffic_Analytics`, `06_Resource_Optimization`, `08_Simulation_Lab`).
- `tests/test_prediction.py`: leakage/future-row isolation, chronological split, scaler fit-on-train-only, fallback short history/training failure labeled, MAE/RMSE/MAPE-zero-skip, horizon cap, determinism, model-vs-baseline, forecast->optimizer->validate integration.
- `tests/test_app_interactions.py`: AppTest smoke/interaction for `pages/05_Prediction.py`.

**Tests:**
- `python -m pytest tests/test_prediction.py -q` → **10 passed in 3.95s**
- `python -m pytest tests/test_prediction.py tests/test_app_interactions.py -q` → **15 passed in 7.38s**
- `python -m pytest -q` → **93 passed in 12.16s**

**Notes:**
- Simulation-only; no real/operator data. No Groq/LLM. No fake confidence intervals (uncertainty is residual-based range from validation errors).

### 2026-12-06 — Slice 3 (Resource Optimization)
**Summary:** Added deterministic, constraint-aware integer PRB optimizer (MILP), baselines, validator, optimization page, and tests.

**Added/changed:**
- `src/optimization/models.py`: `AllocationResult` + `ObjectiveProfile` (configurable weights / URLLC reserve / max-change / safe-load).
- `src/optimization/allocation_validator.py`: deterministic hard-constraint validator (§9.3) reusing `check_allocation`; exact reasons for invalid allocations.
- `src/optimization/baseline_strategies.py`: Static/Equal/Rule-Based baselines returning structured `AllocationResult`; expected KPIs via simulator `evaluate_slice`.
- `src/optimization/allocation_solver.py`: integer MILP optimizer (`scipy.optimize.milp`, HiGHS). Variables `x[cell,slice]` integer; constraints: budget, min/max, optional URLLC reserve, optional max-change. Linearized penalties (unserved, latency/load shortfall PRB proxy, imbalance L1, reconfiguration L1). Infeasible => previous allocation kept, conflict explained.
- `pages/06_Resource_Optimization.py`: scope/profile/constraints, run optimizer, previous vs proposed, validation, expected KPI delta, Apply via validator+`Simulator.apply_allocation`, strategy comparison (Static/Equal/Rule-Based/Optimized) on same scenario/seed/initial conditions with real simulator.
- `pages/10_About_Help.py`: added optimizer assumptions/limitations note.
- `pages/01_Home.py`: small guard around `st.page_link` for AppTest/direct-run robustness.
- `tests/test_optimization.py`: constraints/property-style, infeasible unchanged-state, optimizer not worse than Static on objective, integer/determinism, validator rejection, integration optimize->validate->apply->step.
- `tests/test_app_interactions.py`: AppTest interactions (Home load+run, Traffic Analytics CSV upload valid/invalid, Optimization run).

**PKG-001 decision:** `scipy.optimize.milp` (SciPy 1.17.1, HiGHS) used; OR-Tools not required for current linearized formulation.

**Tests:**
- `python -m pytest -q` → **82 passed in 10.28s**

**Notes:**
- No Groq/LLM. No fake KPIs/charts. All values simulation-derived. Hard constraints never weakened silently.


### 2026-12-06 — Slice 2 (Monitoring, congestion detection, Traffic Analytics)
**Summary:** Added deterministic rule-based congestion/SLA detection, CSV validation/loading, and wired monitoring into UI (simulation/user-provided only).

**Added/changed:**
- `src/ml/congestion_detector.py`: rule-based alerts (utilization warning/critical, latency SLA warning/violation, throughput SLA violation) + optional IsolationForest ML anomaly detection only when history >= `anomaly_min_history_rows`; otherwise explicit fallback reason. Alerts labeled `rule-based` vs `ml-anomaly`.
- `src/config/settings.py`: configurable thresholds (util warning/critical, SLA warning ratios, anomaly min history, CSV size/row limits).
- `src/data/csv_validator.py`: validates required columns, dtypes, missing values, timestamps, duplicates, invalid numerics, slice_type values, file size/row limits; actionable errors; never silently accepts partial invalid file.
- `src/data/data_loader.py`: converts validated CSV into dataset with user-declared source/limitations (never assumes real operator data).
- `data/examples/example_traffic.csv` + `data/examples/traffic_csv_schema.md`.
- `src/simulation/adapter.py`: added `targets_from_sim_config()`.
- `pages/04_Traffic_Analytics.py`: real charts (time/cell/slice/distribution), spike/hotspot/slice-overload controls via TrafficEvent reset, CSV upload+validation+download example.
- `pages/01_Home.py`: latest-step rule-based alerts with TEXT severity and links to affected pages.
- `pages/03_Network_Slicing.py`: per-slice SLA warning/violation context from detector.
- `tests/test_congestion_detector.py`, `tests/test_csv_validator.py`.

**Tests:**
- `python -m pytest -q` → **71 passed in 7.01s**

**Notes:**
- No Groq/LLM. No fake KPIs/charts. Data labeled Simulation / User-provided.


### 2026-12-06 — Slice 1 integration (Simulator + KPIs wired to UI)
**Summary:** Integrated existing simulation module into the app with real deterministic outputs.

**Verified present (not rewritten):** `src/simulation/{models,traffic_generator,simulator,kpi_calculator,presets}.py`, `tests/test_simulator.py`.

**Changes (smallest additions):**
- Added `src/simulation/adapter.py` (Network/Cell/NetworkSlice -> SimConfig) and `src/services/simulation_service.py` (session_state-backed sim control).
- Added hotspot/mixed scenario helpers in `src/simulation/presets.py` and 2 tests in `tests/test_simulator.py`.
- Wired real simulator into pages: `01_Home.py` (live KPIs/cards/table/charts), `03_Network_Slicing.py` (per-slice demand/PRBs/throughput/latency/SLA text), `08_Simulation_Lab.py` (run/pause/step/reset-confirm/seed/scenario selector/traffic event controls).
- Extended `src/core/state_manager.py` with simulator state keys.
- Added `tests/test_simulation_integration.py` (adapter, full step, reset reproducibility, invalid allocation rejected, same-seed).

**Tests:**
- `python -m pytest -q` → **52 passed in 12.24s**

**Notes:**
- All displayed metrics/charts come from simulator outputs (no hardcoded KPIs).
- Pages 02,04,05,06,07,09 remain not implemented.

### 2026-12-06 — Blueprint realignment (PROMPT 02 setup)
**Summary:** Realigned Phase 1 scaffold to the actual `PROJECT_BLUEPRINT.md` (which was missing in the previous session).

**Files changed/added/removed:**
- Added: `PROJECT_BLUEPRINT.md` (user-provided blueprint copy)
- Renamed/replaced pages to Blueprint §6.3/§10.1: `02_Network_Configuration.py`, `03_Network_Slicing.py`, `04_Traffic_Analytics.py`, `05_Prediction.py`, `06_Resource_Optimization.py`, `07_Agentic_AI_Center.py`, `08_Simulation_Lab.py`, `09_Reports.py`, `10_About_Help.py`
- Removed old mismatched stubs: `02_Scenario_Setup.py`, `03_Simulation.py`, `04_Analytics.py`, `05_Optimization.py`, `06_AI_Agent.py`, `07_Reports.py`, `08_Settings.py`, `09_About.py`
- Updated: `app.py` (Blueprint nav labels/order), `src/core/schemas.py` (extended with Blueprint §7 fields + compatibility), `src/data/demo_data.py` (aligned field names), `src/ui/layout.py` (removed "Coming soon" stub helper), `tests/test_app_smoke.py` (new page names)
- Rebuilt: `TODO.md` (Blueprint §16 roadmap + §21 priority order)

**Decisions:**
- Kept schema compatibility aliases to avoid breaking existing Phase 1 code/tests.
- Replaced "Coming soon" stub text with honest "not implemented / tracked in TODO" notices; no fake actions/charts.

**Tests:**
- `python -m pytest -q` → **31 passed in 5.36s** (after realignment + schema/icon fixes)

**Follow-up:**
- Start Slice 1 (Simulator + KPIs): SIM-001..SIM-007.

### 2026-12-06 — Phase 1: Project Foundation (initial)
**Added**
- Initial repository structure for S5G-RMS (software-only 5G simulation project).
- Core domain schemas, validators, exceptions, config, state manager.
- Deterministic "Balanced Network" demo scenario (3 cells x 3 slices, seed 42).
- Streamlit app entry with sidebar navigation, Simulation badge/disclaimer, theme.
- Home page with KPI cards, slice status cards, cell table, and Load Demo Scenario.
- Stub pages (later replaced by Blueprint-aligned pages in realignment).
- Pytest suite: schema tests, validator tests, and Streamlit AppTest smoke tests.
- Docs: README, TODO, AGENT_HANDOFF, CHANGELOG.

**Notes**
- Simulation-only. No real 5G network, no hardware, no Docker.
- No Groq/LLM integration.
- `plotly` listed in requirements for later phases; not used by Phase 1 code.

## 2026-12-10 - Slice 9: Open datasets (recorded) + Live Replay (local mock-verified)

### Added
- `src/data/remote_sources.py`: allowlisted verified open-dataset registry and safe fetch/sampling.
  - Seeded with verified Slovak live-network PM-counter dataset (CETIN/Slovakia; Lehoczky et al., Scientific Data 2026; Zenodo record 17815388, DOI 10.5281/zenodo.17815388, CC BY 4.0). Verified metadata via Zenodo API/README/ZIP inspection.
  - Enabled in-app entries: Dataset_01 LTE 2100 and NR 1800 CSVs inside `Dataset_01.zip` (8,333,223 bytes, verified). Dataset_02/03 not enabled for in-app fetch due size/cap.
  - Safety: HTTPS-only, allowlisted domains (`zenodo.org`/subdomains), DNS private/reserved-IP block, redirect allowlist enforcement, timeout, max download bytes (12 MB), streamed read cap, HTML content-type block, no auth/secrets, SHA-256 recorded.
  - Bounded chunked ZIP CSV sampling by selected cells/time window/row cap before full processing (max 10 cells, 20000 rows).
- `tests/test_remote_sources.py` (mock HTTP / synthetic Slovak-shaped fixture; no real network): allowlist/HTTPS/redirect/oversize/timeout rejection, caps, schema mismatch, chunked selection, SHA-256+license+citation provenance, adapter mapping, replay determinism, step/pause/cap logic, AppTest open-datasets offline error+license gate, AppTest Simulation Lab replay controls smoke.

### Changed
- `pages/04_Traffic_Analytics.py`: added "Open datasets (recorded)" tab (allowlisted pick, license/citation/size/columns, license confirmation gate, bounded download, cell/time-window sample selection, mapping/quality/calibration handoff into existing Real Data Mode flow). Manual CSV upload preserved. Clear offline/blocked/too-large/schema-mismatch errors.
- `pages/08_Simulation_Lab.py`: added "Live Replay (Recorded Data)" controls (play/pause/step, speed, hard auto-step cap). Rerun-based `st.fragment(run_every=1.0)` when available; fallback disables auto-play (no tight rerun loop). Labeled "Replay of recorded data (not a live network feed)". No background threads.

### Honesty / limits
- Real data = recorded demand/counter input only. Latency/SLA/PRB capacity/KPIs remain modeled. No live network feed/connection/control.
- Real dataset download/end-to-end manual verification: **unverified (needs user + internet)**.
- Streamlit Cloud/browser visual check for new tab/replay: **unverified (needs user)**.

### Verified
- `cd "E:\Graduation Projects\S5G-RMS"; & "C:\Users\USER\AppData\Local\Programs\Python\Python312\python.exe" -m pytest tests/test_remote_sources.py -q` -> `8 passed`.
- `cd "E:\Graduation Projects\S5G-RMS"; & "C:\Users\USER\AppData\Local\Programs\Python\Python312\python.exe" -m pytest -q` -> `176 passed in 36.44s`.
- `python -m py_compile src/data/remote_sources.py pages/04_Traffic_Analytics.py pages/08_Simulation_Lab.py` -> `PY_COMPILE_OK`.

## 2026-12-10 - Slice 9 addendum: NR column/cell_id verification fix
- Checked NR real columns from cached `Dataset_01_NR_1800.csv` (Dataset_01.zip) and fetched Zenodo README (allowlisted). README states mandatory columns and that full field dictionary is in Data Descriptor (no explicit data-volume unit in README).
- `src/data/remote_sources.py`: NR spec now documents `5G data volume DL` as verified default demand column; `5G RB utilization` exposed as optional PRB/load column; added derived `cell_id_site_sector` (`<Base station>|S<Sector>`) to avoid sector merge; default mapping cell id prefers derived column. Unit is explicit user choice (no guessed hardcoded unit).
- `pages/04_Traffic_Analytics.py`: preselects derived mapping cell-id column when present.
- `tests/test_remote_sources.py`: added NR real-column-name synthetic fixture test (demand column, sector cell_id derivation, explicit mb_per_interval conversion).
- Verified: `python -m pytest tests/test_remote_sources.py -q` -> 9 passed; `python -m pytest -q` -> 177 passed.

## 2026-12-10 - Slice 9 addendum: Data Descriptor rules (NR demand/missingness/citation/calibration)
- `src/data/remote_sources.py`: citation now includes both Data Descriptor DOI `10.1038/s41597-026-07723-0` and Zenodo DOI `10.5281/zenodo.17815388` (v1) + file used; provenance includes both DOIs/version/file. NR demand column remains `5G data volume DL` (verified); unit documented as MB per 15-min interval default per Data Descriptor Table 4 (user-confirmed instruction), but unit/interval remain explicit user-selectable (no guessed hardcode).
- `src/data/data_mapping.py`: added unavailable/non-operational row detection (`energy+nearly_all_other_kpis_missing_or_zero` AND demand missing/zero) with default `flag_exclude` (counted, never imputed as zero demand), user-selectable `flag_keep`/`reject`; quality/provenance fields added. Provenance assumptions include calibration/demand-shape/5G-low-utilisation/PRB-subcarrier-assumption note.
- `pages/04_Traffic_Analytics.py`: unavailable-policy selector + calibration note/warning; missing-demand-never-zero caption.
- `tests/test_remote_sources.py`: added NR fixture test for unavailable-row flag+exclude (no zero-demand imputation) and both-DOI citation/provenance.
- Verified: `python -m pytest tests/test_remote_sources.py tests/test_real_data_mode.py -q` -> 30 passed; `python -m pytest -q` -> 178 passed.

## 2026-12-11 - Slice 10: DL forecasters (GRU/TCN) + perf measurement pass (additive)
- `src/ml/dl/forecasting.py` (new): lazy-torch GRU/TCN direct multi-step forecasters; chronological train/val/test split; scaler fit on train only; early stopping; fixed seeds + CPU thread cap; budget caps (epochs/seconds/rows/params) with clean `DLBudgetExceededError`; residual-based validation range (labeled, not confidence). Artifact save/load: `weights.pt` state_dict + `metadata.json`, strict schema validation, `torch.load(weights_only=True)`, rejects non-`.pt`/tampered/mismatched.
- `src/ml/dl/__init__.py` (new): lazy exports.
- `src/ml/traffic_predictor.py`: additive support for `model_name='gru'|'tcn'` and `artifact_dir`/`dl_budget` args; fallback to baseline with labeled reason when torch missing/fails/budget exceeded; default behavior unchanged.
- `pages/05_Prediction.py`: model choices include GRU/TCN; capped DL budget controls; Load pretrained artifact option; "Compare models (same split)" table; honest fallback/limitation labels. Fixed session-state defaults for AppTest robustness.
- `scripts/train_dl.py` (new): offline CLI training on mapped CSV; writes artifact folder.
- `requirements-dl.txt` (new): optional CPU torch (`torch==2.10.0`). Core `requirements.txt` unchanged.
- Tests added: `tests/test_dl_forecasting.py`, `tests/test_forecast_optimizer_integration.py`, `tests/test_prediction_page.py`.
- Verification: baseline `pytest -q` before changes 178 passed. After changes 186 passed, 4 failed (environment-only: real GROQ_API_KEY present causing Groq-unavailable tests to observe live AI; not caused by Slice 10). DL tests executed (torch 2.10.0+cpu installed); they skip with explicit reason when torch missing.
