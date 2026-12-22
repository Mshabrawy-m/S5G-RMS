# AGENT_HANDOFF - S5G-RMS

## 1. Project
- **Name:** S5G-RMS (Smart 5G Network Resource Management System)
- **Type:** Software-only 5G simulation graduation project (Streamlit + Python)
- **Workspace:** `E:\Graduation Projects\S5G-RMS`
- **Blueprint:** `PROJECT_BLUEPRINT.md` (present)

## 2. Current Phase
- **Phase 6 (2026-12-22): honesty correction, two baselines, p99 calibration & labeled SIMULATED benchmark complete on `dev` (additive; no optimizer/simulator or default real-data result changes).** Corrected the earlier stress-centric overclaim in `docs/OPTIMIZER_STRESS_RESULTS.md`, `pages/09_Reports.py`, `TODO.md`, `CHANGELOG.md`, `docs/AUDIT.md`, and this handoff. Supported statement: under stress Equal and Optimized both beat Static (95% CIs excluding 0); no stable difference between Optimized and Equal (most 95% CIs vs Equal cross 0); Optimized-predictive slightly worse than Equal on unserved in S3 (+0.049 pp, [0.007, 0.082]). Structural limitation: no slice labels in the recorded dataset; 50/20/30 split is an assumption, slice demands are perfectly correlated, so the recorded benchmark cannot show benefit from moving PRBs between slices. Added `Proportional-reactive` (integer demand-proportional within min/max) and `Oracle-proportional` (true next-step demand, upper-bound reference only), paired diffs vs Static/Equal; stress grid now 8 scenarios (S1–S5 max-peak + P1–P3 p99-of-train at 0.9/1.0/1.2), mean PRB util 3.72–4.94% (max-peak) vs 15.19–19.30% (p99), heavy-tail peak/mean = 31.70. Added `--simulated` (SIMULATED, not real data): 4 existing presets × 20 fixed seeds × 48 steps, causal lag-1 forecast, paired 95% CIs vs Static/Equal/Proportional-reactive; Optimized helps in all 4 presets on SLA/unserved (no non-help cases in reported metrics). Reports expander renders curated tables only. Full suite: **294 passed in 54.05s** (baseline 283 passed). No Groq key read/printed.
- **Phase 5 (2026-12-22): optimizer stress-test grid + diagnosis complete on `dev` (additive; default real-data results unchanged; overclaim corrected in Phase 6).** `scripts/benchmark_optimizer_real.py --stress` produces separate `docs/optimizer_stress_results.json` / `docs/OPTIMIZER_STRESS_RESULTS.md`. Stress = model-only rescaled recorded demand (NOT measurements). Paired diffs vs Static and vs Equal with 95% CI; diagnosis on a representative peak step with four weight profiles (no optimizer code change). Corrected key finding: Equal and Optimized both beat Static under stress; no stable difference between Optimized and Equal; see Phase 6 for structural limitation and new baselines/calibration. Reports expander updated; default calibration/real-data results untouched. No Groq key read/printed.
- **Latest (2026-12-20): end-to-end optimizer evaluation on REAL recorded demand is complete on `dev`.** Added `scripts/benchmark_optimizer_real.py` (SHA-verified bundled sample, 8 sectors, 192-step identical holdout, five strategies through existing simulator/optimizer/`evaluate_slice` code), generated `docs/optimizer_results.json` + `docs/OPTIMIZER_RESULTS.md`, added `tests/test_optimizer_benchmark_real.py`, and added a read-only Reports expander. Main scenario: SLA violations 0.09% Static vs 0.00% for Equal/Optimized; paired ΔSLA -0.087 pp (95% CI -0.195 to 0.000 pp) and Δunserved -0.294 pp (95% CI -0.620 to 0.000 pp) for both optimized strategies. Sensitivity: gains hold in 8/10 scenarios and give no benefit in 2/10 (0.60 target with 70/10/20 split, and no-calibration case); no worse cases. Model selection/forecasts use train only; no live network or field KPI is claimed. Benchmark runtime ~80 s (cap 540 s); app behavior unchanged. No Groq key read/printed. Baseline `pytest -q`: 257 passed in 63.49s. Commit/push target: `dev` only, never `main`.
- **Phase 4 (2026-12-22): P2 security/robustness slice complete on `dev`.** Added ZIP ratio/size/path guard in `src/data/remote_sources.py`, CSV formula escaping in report exports, and a friendly top-level error boundary (`run_safely`) around app page execution with redacted server-side logging. Re-measured `compare_models_on_series` 3x same process (8 cells, 4 classical models, full recorded series, 80/20, cache cleared each run): 30886.6 / 27156.0 / 28029.5 ms (median 28029.5 ms). Mapped-payload precompute remains proposal-only (not implemented). No Groq key read/printed.
- **Phase 3 (2026-12-20): test hardening complete on `dev`.** Fixed the flaky prediction smoke at the root cause (removed redundant collapsed-expander clicks; isolated forecast cache between tests) without timeout increases or skips; passed 5/5 isolated runs. Added `requirements-dev.txt` (Hypothesis/coverage), `.coveragerc` scoped to `src/`, 7 Hypothesis properties and 7 targeted critical-function contract tests. Full suite under coverage: **279 passed in 84.62s**, coverage **80%** (from 78%), 19 files complete. Runtime requirements untouched.
- **Phase 2 (2026-12-20): forecast external-validity script path is complete, numbers are NOT EVALUATED.** `prepare_dataset02_nr2100_sample.py` requires `--accept-license`, streams and caps Dataset_02 NR 2100 to 8 sectors, and writes SHA-verified provenance; `benchmark_real_forecast.py` accepts `--provenance`/`--accept-license` with an 8-cell cap; `compare_forecast_benchmarks.py` reports exact ranking/WAPE changes. `data/cache/Dataset_02.zip` is absent, so `docs/FORECAST_EXTERNAL_VALIDITY.md` lists the exact commands and no invented numbers. Script-only; app unchanged.
- **Previous (2026-12-18 follow-up): readable UI sweep and Real-workspace simulator-control cleanup are complete on `dev`.** The raw Data source dict dump became a human card with exact title/line/metrics/DOIs/expanders; all `pages/` and `src/ui/` raw dict/list UI dumps were replaced; simulator-only demo/seed/preset controls are hidden in Real across pages 01-08. Performance was measured only: 8-cell comparison median **28,161 ms** (28,253 / 28,161 / 26,990 ms), with mapped-payload precompute proposed but not implemented. Code commits: `c0175b8` (UI), `1156952` (tests); docs in `TODO.md`, `CHANGELOG.md`, `docs/AUDIT.md`, and this handoff. Full suite: **257 passed in 45.98s** (baseline: 254 passed in 47.37s). Commit/push target: `dev` only, never `main`.
- **Previous (2026-12-17): Source audit of the live app is complete in `docs/AUDIT.md`** (A leaks, B Real workspace review, C 207-function timing table, D load/resources with Cloud 2-4x estimates, E risks, F prioritized backlog). Only P0 items were changed, in three surgical commits on `dev`: `a4a3f64` (remove user-facing internals + `safe_messages.py`), `501e78f` (friendly errors; server-side logging with secret redaction), `0c288b4` (AI gated by `APP_ACCESS_CODE`, default-safe), `8cd8816` (align existing benchmark test with safe labels). Added 8 regression tests. Full suite after fixes: **248 passed in 118.16s (0:01:58)** on `dev` (baseline before changes: 240 passed in 138.16s). Pushed after docs commit; user merges via PR, never commit/push to `main`.
- **Earlier (2026-12-14): MAPE is guarded with `n/a (near-zero actuals)` cells and WAPE is the scale-safe percentage metric; seasonal naive (lag 96 = previous day) is in every comparison; `docs/results.json` was regenerated from the SHA-verified bundled sample with all 7 models, mean/spread across 8 cells and identical `n_test=269`.** Details and the benchmark table are in §3a. Commits `1876cca`, `887eadc`, `9367c21` + final docs commit (pushed). Full suite: **240 passed in 125.24s**.
- **Previous (2026-12-14): Real Data Prediction now forecasts the full recorded series, with honest offline DL reporting.** Previously Real-mode Prediction used replay progress (~10 steps) and reported `Insufficient data`, `random_forest: insufficient_train_rows`, `n_test=2`. It now builds series from the verified recorded payload (~1,344 steps/cell), uses a configurable chronological 80/20 holdout with identical split/n_test for all models, and shows source/n_test/train-test periods. Low-n tables warn prominently; fallback rows are labeled; MAPE is valid-only. Without torch, the exact offline banner plus a read-only `docs/results.json` benchmark section appear (generator: `scripts/benchmark_real_forecast.py`). Simulated mode is unchanged. Commits `95c40a4`, `baedfc4`, `fa95ded`, `dd10882` (pushed). Manual browser/Cloud review remains.
- **2026-12-13: Streamlit Cloud failures fixed and verified locally.** (1) Cross-OS bundled-sample SHA-256 mismatch fixed by committing samples LF-only with `data/samples/* -text` and regenerating provenance from final bytes. (2) The `AttributeError: 'NoneType' object has no attribute '__dict__'` dataclass crash was traced to importlib-executing a module without `sys.modules` registration (reproduces on 3.12 and 3.14, not 3.14-only) and fixed in the repo's only such loader. (3) CI now runs Python 3.12 and 3.14, both required to pass. Commits `9630be2`, `b35842a`. Remaining **manual**: redeploy Streamlit Community Cloud with Python 3.12 and confirm browser behavior.
- **Bundled real sample + out-of-the-box Real Data auto-activation completed and verified (2026-12-13)** on top of Slice 11 P1/P2. The Real Data workspace no longer shows the manual-download empty state by default: it auto-loads a committed, SHA-verified CC BY 4.0 recorded sample through the existing mapping/replay path (no synthetic generator). Source switching (Bundled/Open/Upload), visible default-calibration banner, and export/provenance attribution are in place. Browser/Streamlit Cloud visual review and live Groq/network behavior remain **unverified/manual**.
- **Published to GitHub (2026-12-12):** remote `https://github.com/Mshabrawy-m/S5G-RMS.git` (branch `main`). Initial publish commits `dfc6674`, merge `d256cc6`, docs `685dbaf`; later `9c0f5c8`, `9630be2`, `b35842a`.
- **Post-publish hardening (prior session, partial):** Task 1 done (Python 3.12 consistency). Task 3 done (CI workflow + README badge). Task 2 PARTIAL (src/ui wizard scoped; pages widget-key mechanical pass NOT completed). Tasks 4-6 not completed. Task 7 LICENSE blocked (user did not choose MIT/none).

## 3e. Follow-up - readable UI, Real-control cleanup, 8-cell re-measurement (verified 2026-12-18)

### Data source panel: exact strings
Before (raw dump): `st.write({"sample": prov.get("sample_file"), "rows": prov.get("sample_rows"), "cells": prov.get("sample_cells"), "time_range_utc": prov.get("sample_time_range_utc"), "data_descriptor_doi": src.get("data_descriptor_doi"), "zenodo_record_doi": src.get("zenodo_record_doi"), "license": src.get("license"), "citation": src.get("citation")})`.

After:
- Title: `Slovak commercial mobile network counters (Zenodo 17815388)`
- Exact line: `Recorded demand from a commercial mobile network in Slovakia, 15-min counters`
- Metrics: `Rows` = `10,749`; `Sectors` = `8`; `Period (UTC)` = `2023-10-06 21:45 UTC → 2023-10-20 21:30 UTC`
- Badge: `:blue-badge[CC BY 4.0]`; clickable DOIs `doi:10.1038/s41597-026-07723-0` and `doi:10.5281/zenodo.17815388`
- Expanders: `How to cite`, `Technical details`

Technical provenance is in `Technical details` and remains in exported reports. Validation bullets stay as actionable domain messages.

### Changes / added
- `src/ui/layout.py`: `real_workspace_active()` and `friendly_table()`.
- Swept all `pages/` and `src/ui/` raw dumps into curated tables/metrics/captions; `tests/test_no_raw_ui_dumps.py` AST guard fails on `st.json` and dict/list `st.write`/`st.code`/`st.text` first args with empty `ALLOWED_RAW_DUMPS`.
- Hid Load Demo Scenario, seed, scenario/traffic-event presets and contradictory simulation wording in Real across pages 01-08; page 03 AppTest regression in `tests/test_real_ui_clean.py`.
- `tests/test_real_data_wizard_ui.py` now checks the friendly "Quality checks" table instead of raw JSON. Exports/download/import surfaces are inside expanders.

### Performance (measurement only; no refactor)
Config: 8 cells, 1,343 steps/cell, `last_value` / `moving_average` / `random_forest` / `hist_gradient_boosting`, `window=3`, `test_fraction=0.2`, `n_test=269`, cache cleared before each run, same process. Cold runs: **28,253 / 28,161 / 26,990 ms**, median **28,161 ms**. The earlier 30.2 s check and the audit's 10.5 s baseline were not the same configuration; ~4% variance makes machine load secondary. Proposal only: precomputed mapped payload keyed by sample SHA plus provenance/settings hash, verify at load, fallback to current mapping on mismatch; would remove ~4.9 s cold mapping cost.

### Verified
- Baseline **254 passed in 47.37s**; final full suite **257 passed in 45.98s**.
- Targeted: 3 (raw-dump/UI-clean) + 3 (wizard) + 11 (label/safety/AI gate) passed; `compileall` and `git diff --check` clean (CRLF warnings only). No Groq key was read, printed, logged, or committed.
- Code commits: `c0175b8`, `1156952`; documentation updated in `TODO.md`, `CHANGELOG.md`, `docs/AUDIT.md`, and this handoff.

### Manual (remaining)
- Live Cloud/browser visual review and live Groq with a user key.

## 3d. This session - P1 label honesty, caching, AI gate hardening (verified 2026-12-18)

### Changed / added
- 49 user-facing strings in pages 01/03/04/06/07/08/09 and `src/ui/real_data_wizard.py`: "real/measured/live" claims replaced with recorded-demand vs modeled latency/SLA/capacity wording. `tests/test_real_label_honesty.py` scans all display strings in `pages/` and `src/ui` with explicit allowlists.
- `src/services/prediction_comparison.py`: `st.cache_data` keyed by `(workspace, data SHA, params)` for selected-series and all-cells comparison. Page 05 defaults to the selected cell; the 8-cell bundled run is an explicit button with spinner. Clear-cache control now clears both forecast and comparison caches.
- `src/data/bundled_sample.py`: mapped payload cached by verified sample SHA; SHA verification stays outside the cache. Spinners on Real auto-load (`src/ui/layout.py`), bundled wizard load, and `app.py` first-load message.
- `src/services/ai_access.py`: `hmac.compare_digest` retained; 3 immediate typo-tolerant attempts then 2/4/8...60 s per-session backoff, cleared on success/lock. Page 07 shows retry time without echoing the code. Two tests cover backoff and no-logging/no-echo (`tests/test_ai_access_gate.py` now 6).

### Timings (local venv, before -> after)
| Path | Before | After |
|---|---:|---:|
| Sample-load breakdown (median of 3) | SHA 2.1 ms, read 0.6 ms, recorded-series 29.3 ms, slice 20.0 ms, map 4,942.1 ms, calibration 2.4 ms | mapping is the cold bottleneck; cached repeat 5 ms end-to-end |
| Bundled payload load | 4,184 ms cold (audit original: 4,087 ms) | 5 ms warm |
| All-cells comparison | 10,547 ms audit baseline; 30,186 ms cold in the current 4-model/full-recorded-series check | 10 ms warm, identical rows |

### Verified
- Targeted: 48 passed in 20.69 s. Full suite: **254 passed in 48.49 s** (baseline before P1: 248 passed in 130.12 s).
- Commits: `f75fa6e`, `4205069`, `67f2750` + docs commit, all on `dev`. No Groq key was read, printed, logged, or committed.

### Manual (remaining at the end of that P1 session)
- Live Cloud/browser visual review and live Groq with a user key. Real-mode demo-control hiding was completed in the §3e follow-up.

## 3a. Latest session (2026-12-14) - MAPE/WAPE honesty, seasonal-naive baseline, regenerated benchmark

### What the old `docs/results.json` contained (opened before regeneration)
- `schema_version=1`, `generated_at_utc=2026-12-14T17:32:35Z`, `source=scripts/benchmark_real_forecast.py`, `torch_available=true`.
- Dataset: bundled `zenodo17815388_dataset01_nr_sample.csv`, SHA-256 `bb672f7d09d2cda03b9af8e34fe0f9522ad796fc6aad0f2253f752fd871f8494`, DOIs `10.1038/s41597-026-07723-0` / `10.5281/zenodo.17815388`, CC BY 4.0, UTC 2023-10-06T21:45Z -> 2023-10-20T21:30Z. It was a real run (not placeholders): 8 cells, `n_test=269`, chronological 80/20.
- **Stale for this task:** `models_requested` had only `last_value`, `moving_average`, `random_forest`, `hist_gradient_boosting`, `gru`, `tcn` (no `seasonal_naive`); rows had no `WAPE_%`; MAPE values were unguarded (e.g. 653.57/1190.04/4014.08/1754.57/2548.13/3110.43 %). Therefore it was regenerated, not trusted.

### Changed / added
- `src/config/settings.py`: documented MAPE guard thresholds (`prediction_mape_near_zero_fraction=0.01`, `prediction_mape_near_zero_share=0.01`) and seasonal lags (`prediction_seasonal_daily_lag=96`, `prediction_seasonal_weekly_lag=672`).
- `src/ml/evaluation.py`: guarded `mape()`, `MAPE_NA_NEAR_ZERO`, `format_mape_display()`, `wape()` and `RegressionMetrics.wape`.
- `src/ml/baselines.py`: `seasonal_naive_forecast()` with explicit errors and no silent fallback.
- `src/ml/traffic_predictor.py`: seasonal baseline in `_baseline_eval` (RMSE-based best), explicit `seasonal_naive` forecast path, and in `compare_models_on_series` (same split/`n_test`); baseline metrics carry WAPE.
- `src/ml/dl/forecasting.py`: seasonal-naive baseline on the same DL test windows, labeled fallback count, WAPE in metrics.
- `pages/05_Prediction.py`: `seasonal_naive` in the model selector and both comparison paths; MAPE cells rendered as `n/a (near-zero actuals)`; WAPE columns everywhere.
- `scripts/benchmark_real_forecast.py`: `--csv` with SHA-256 verification against `SAMPLE_PROVENANCE.json`, seasonal-naive model, WAPE and spread (population std, min..max) across cells, provenance path/hash stored.
- `docs/results.json`: regenerated; `tests/`: MAPE/WAPE known arrays, seasonal-naive guards/comparisons, results.json provenance checks.
- Docs updated: `TODO.md`, `CHANGELOG.md`, `ACCEPTANCE.md`, this handoff.

### Regenerated benchmark (`docs/results.json`, 2026-12-14T18:28:55Z)
- Source: `python scripts/benchmark_real_forecast.py --csv data/samples/zenodo17815388_dataset01_nr_sample.csv --output docs/results.json`.
- Provenance: `csv_path=data/samples/zenodo17815388_dataset01_nr_sample.csv`, `csv_sha256=sample_sha256=bb672f7d...f8494`, `torch_available=true`, 8 cells (`Site 107|S1/S2/S3`, `Site 109|S1/S2/S3`, `Site 126|S1/S2`), identical chronological 80/20 holdout and `n_test=269` for all 7 models. MAPE skipped for every cell by the guard; WAPE is the reported percentage metric. Spread = population std across cells.

| model | MAE (mean ± std) | RMSE (mean ± std) | WAPE_% (mean ± std) | n_test | status |
|---|---:|---:|---:|---:|---|
| last_value | 0.6833 ± 0.2680 | 1.2254 ± 0.4837 | 81.6547 ± 9.6715 | 269 | ok |
| moving_average | 0.6631 ± 0.2731 | 1.1351 ± 0.4823 | 78.5576 ± 10.4143 | 269 | ok |
| seasonal_naive | 0.8716 ± 0.4157 | 1.4679 ± 0.6431 | 100.1730 ± 11.9629 | 269 | ok |
| random_forest | 0.8203 ± 0.3257 | 1.2006 ± 0.4598 | 106.1697 ± 58.5852 | 269 | ok |
| hist_gradient_boosting | 0.6437 ± 0.2479 | 1.0618 ± 0.4327 | 77.9553 ± 16.6233 | 269 | ok |
| gru (GRU) | 0.6489 ± 0.2444 | 1.0421 ± 0.4151 | 78.5321 ± 14.5123 | 269 | ok |
| tcn (TCN) | 0.6876 ± 0.3116 | 1.0979 ± 0.4825 | 80.4094 ± 12.6896 | 269 | ok |

- Honest reading: on this single 14-day recorded subset, seasonal naive (previous day) is **worse** than the constant last-value/moving-average baselines and all ML/DL candidates on MAE/RMSE/WAPE; GRU has the lowest mean RMSE (1.0421) and hist_gradient_boosting the lowest mean WAPE (77.96). This is not a general superiority claim; results depend on dataset/seed/budget/split.

### Verified
- Baseline full suite before changes: **236 passed in 129.31s (0:02:09)**.
- TASK 1 targeted: `pytest -q tests/test_prediction.py tests/test_prediction_real_recorded.py` -> **18 passed in 22.57s**.
- TASK 2 targeted: `pytest -q tests/test_prediction.py tests/test_dl_forecasting.py tests/test_prediction_real_recorded.py` -> **29 passed in 24.91s**.
- TASK 3 targeted: `pytest -q tests/test_prediction_real_recorded.py` -> **7 passed in 22.15s**.
- Full suite (project venv, post-change): `pytest -q` -> **240 passed in 125.24s (0:02:05)** (0 failed, 0 skipped). Baseline before changes was 236 passed in 129.31s; +4 new tests.
- Commits pushed: `1876cca` (TASK 1), `887eadc` (TASK 2), `9367c21` (TASK 3), then final docs commit (below).

### Manual (unchanged)
- Browser/Streamlit Cloud visual check of the guarded MAPE/WAPE table, seasonal-naive rows and torch-free offline section; live Groq; real Zenodo end-to-end.

## 3. Last verified status (project venv)
- Venv: `E:\Graduation Projects\S5G-RMS\.venv\Scripts\python.exe` (Python 3.12.10, torch 2.15.0+cpu installed).
- Full suite: `E:\Graduation Projects\S5G-RMS\.venv\Scripts\python.exe -m pytest -q` -> **230 passed in 114.44s** (0 failed, 0 skipped).
- Requirements-only environments (`requirements.txt`, no torch): Python 3.14.3 -> **221 passed, 1 skipped** (101.02s); fresh remote clone `b35842a` + new Python 3.12.10 venv -> **221 passed, 1 skipped** (114.66s). The single skip is the whole `tests/test_dl_forecasting.py` module (`pytest.importorskip("torch")`).
- Bundled sample: `data/samples/zenodo17815388_dataset01_nr_sample.csv` (588,646 bytes, LF-only, 10,749 rows, 8 cells, UTC 2023-10-06T21:45Z -> 2023-10-20T21:30Z, SHA-256 `bb672f7d09d2cda03b9af8e34fe0f9522ad796fc6aad0f2253f752fd871f8494`). `SAMPLE_PROVENANCE.json` records the same SHA-256 and `sample_bytes`; `git ls-files --eol data/samples/` shows `i/lf w/lf attr/-text`.
- Clone check: fresh temp clone verified with `verify_bundled_sample()` -> same SHA, 588,646 bytes, 0 CR bytes.
- Auto-load timing: bundled payload maps the first 200 timestamps (~2 days) due to the app step cap; ~4.6s per load (full 14-day committed file remains on disk).
- Real Zenodo download/end-to-end: **unverified (needs user + internet)**.
- Streamlit Cloud / browser visual check (bundled auto-load, source switching, banner): **unverified (needs user)**.
- Live Groq API/browser behavior: **unverified (needs user key/manual)**.

## 3b. This session - Streamlit Cloud hardening (verified 2026-12-13)

### Root causes (evidence)
- **Sample hash mismatch:** `.gitattributes` had `* text=auto`, so git stored the CSV LF-only while `SAMPLE_PROVENANCE.json` held the SHA-256 of the CRLF Windows working copy. Measured: working file 599,396 B / 10,750 CR / `0952c802...7b16`; committed blob 588,646 B / 0 CR / `bb672f7d...f8494`. Cloud checks out the blob and fails verification.
- **Dataclass crash:** importlib `spec_from_file_location` + `module_from_spec` + `exec_module` without `sys.modules[spec.name] = mod`. With `from __future__ import annotations`, `dataclasses._is_type` does `sys.modules.get(cls.__module__).__dict__`; unregistered -> `None` -> `AttributeError: 'NoneType' object has no attribute '__dict__'`. Reproduced on both Python 3.12.10 and 3.14.3. The repo's only such loader was `tests/test_bundled_sample.py::_load_builder_module`.

### Changed
- `.gitattributes`: added `data/samples/* -text` (no EOL conversion; samples are hashed byte-for-byte).
- `scripts/make_real_sample.py`: `to_csv(..., lineterminator="\n")`, provenance `write_text(..., newline="\n")`, NOTICE `newline="\n"`, and provenance now records `sample_bytes`.
- `data/samples/`: CSV/provenance/NOTICE normalized to LF; provenance regenerated from final committed bytes (`bb672f7d...`, 588,646 B).
- `src/data/bundled_sample.py`: documented binary/raw-byte hashing for LF-only files.
- `tests/test_bundled_sample.py`: builder loader registers in `sys.modules` before exec and cleans up on failure; new tests for LF-only+size, committed blob SHA (skips outside a checkout), CRLF-copy rejection, and the unregistered-vs-registered dataclass mechanism.
- `tests/test_surgical_fixes.py`: AST guard rejects `exec_module` helpers without `sys.modules` registration.
- `.github/workflows/tests.yml`: matrix `["3.12", "3.14"]`, `fail-fast: false`, 15-minute timeout; both must pass.
- `README.md`: 3.12 recommended for Streamlit Cloud Advanced settings; 3.14 measured; counts updated.

### Verified
- Project venv 3.12.10 + CPU torch: **230 passed** (114.44s).
- Clean Python 3.14.3 venv (`requirements.txt` only): **221 passed, 1 skipped** (101.02s).
- Fresh remote clone `b35842a` + new Python 3.12.10 venv (`requirements.txt` only): **221 passed, 1 skipped** (114.66s).
- `AppTest` page import on 3.14.3 (`app.py`, `pages/01_Home.py`): 0 exceptions.
- Temp `git clone` + `verify_bundled_sample()`: `bb672f7d...f8494`, 588,646 B, no CR.

### Manual (remaining)
1. In Streamlit Community Cloud, open the app settings -> Advanced settings -> select **Python 3.12** and redeploy (clear cache if the option is offered).
2. Open the **Real Data** workspace; confirm the bundled sample auto-loads, the default-calibration banner is visible, and the source selector (Bundled/Open/Upload) works.
3. Check the GitHub **Actions** tab: both `pytest (Python 3.12)` and `pytest (Python 3.14)` should be green.

## 3c. This session - Real recorded-series forecasting + offline benchmark (verified 2026-12-14)

### Changed / added
- `src/data/bundled_sample.py`: `build_recorded_series_from_sample()` (fast vectorized; same UTC-step, cell id, MB/interval -> Mbps, explicit 3-slice assumptions as the mapping path). `load_bundled_sample_payload()` attaches `recorded_df` (32,247 rows; 1,344 steps; 8 cells) and provenance fields; replay `mapped_df` remains capped at 200 timestamps for fast activation.
- `src/services/simulation_service.py`: `activate_user_data_mode(..., recorded_df=...)` preserves the full frame; `get_recorded_series_df()` returns `recorded_df` (or generic upload `mapped_df`) and never replay history.
- `src/ml/traffic_predictor.py`: optional `test_fraction`/`source_label` passthrough for `predict_series` (included in cache key) and `test_fraction` for `compare_models_on_series`; Real-mode limitation text truthfully says recorded demand.
- `pages/05_Prediction.py`: Real branch uses recorded payload, shows source/n_test/train-test periods, 80/20 configurable split, no run-more warning, clear short-series message; Simulated branch unchanged. Added `prediction_min_test_points` warning (setting default 20), FALLBACK row marker, valid-only MAPE with near-zero caveat. Added torch-absent banner and read-only offline benchmark section (missing JSON -> generator command, no fabricated numbers).
- `scripts/benchmark_real_forecast.py` + `docs/results.json`: deterministic 8-cell benchmark (n_test=269 per cell) using the app evaluator; includes provenance, DOIs, SHA-256, model metrics, per-cell rows, disclaimers.
- `tests/test_prediction_real_recorded.py`: 6 new regressions (recorded source, tree training/same n_test/no run-more, torch banner/offline section, low-n warning, Simulated unchanged, helper precedence).

### Verified
- Targeted: `pytest -q tests/test_prediction_real_recorded.py` -> 6 passed; prediction/bundled/workspace/interaction subset -> 46 passed.
- Full suite: **236 passed in 119.30s (0:01:59)** (project venv, torch installed).
- Benchmark regeneration: `python scripts/benchmark_real_forecast.py --output docs/results.json --max-epochs 12 --max-seconds 6` -> `n_cells=8, n_test=269, torch=True`; RF/GRU/TCN/baselines all `status=ok`.

### Manual (remaining)
- Browser/Streamlit Cloud visual check of the Real comparison table and the offline banner on a torch-free deployment.
- Live Groq / real Zenodo end-to-end (unchanged from previous sessions).

## 4. This session - Bundled real sample + out-of-the-box Real Data (verified 2026-12-13)

### Added
- `scripts/make_real_sample.py`: deterministic builder for a CC BY 4.0 subset of Zenodo 17815388 `Dataset_01.zip` / `Dataset_01_NR_1800.csv`. Uses cached `data/cache/Dataset_01.zip` when present, else allowlisted fetch requiring `--accept-license`. Outputs sample CSV + `SAMPLE_PROVENANCE.json` + `NOTICE.md`. Selection is documented: sectors with the fewest unavailable rows (demand+RB-util missing/zero proxy), tie-break by `cell_id`; contiguous window starting at the latest per-sector min timestamp so all selected sectors have coverage.
- `src/data/bundled_sample.py`: SHA-256 verification of the committed sample vs provenance; mapping through the EXISTING `validate_and_map_upload` path with defaults (`mb_per_interval`, 900 s, sector-aware `cell_id_site_sector`, unavailable `flag_exclude`, duplicate `sum`); documented default calibration (`target_peak_utilization=0.75`, `assumed_total_prb_per_cell=100`, eta adjusted from `suggest_capacity_calibration`); replay cfg capped to `get_settings().max_sim_steps` (200).
- `tests/test_bundled_sample.py` (10 tests): SHA verification; tampered copy raises; defaults + calibration; determinism; export provenance (`workspace=real`, both DOIs, sample SHA-256, calibration note); synthetic-ZIP `build_sample` (no network); REAL-only reset; REAL resets never fall back to synthetic; visible calibration banner via AppTest.

### Changed
- `src/services/simulation_service.py`: added `auto_activate_bundled_real_data()`; `ensure_simulator`/`reset_simulator` auto-load bundled sample in REAL workspace when no replay is active; REAL reset with an active replay always replays recorded data (never a synthetic preset); on failure, explicit empty state + error. Bundled info is persisted in the replay payload so later resets keep attribution/provenance.
- `src/ui/layout.py`: `require_real_data_ready()` attempts bundled auto-load before blocking; badge shows bundled sample + CC BY 4.0 attribution-in-NOTICE suffix and a visible default-calibration warning; shows a clear error if the sample cannot be loaded.
- `src/ui/real_data_wizard.py`: added `render_data_source_selector()` (Bundled sample / Open datasets / Upload CSV) with provenance/citations and confirm-gated REAL-only reset (`reset_state()` under active REAL workspace).
- `pages/04_Traffic_Analytics.py`: calls `render_data_source_selector()` inside Real Data Mode (rest unchanged).
- `pages/10_About_Help.py`: added bundled-sample attribution/citation section.
- `tests/test_workspace_isolation.py`: no-data generation test replaced by `test_real_workspace_without_data_autoloads_bundled_sample`; all-pages AppTest renamed to `test_real_workspace_auto_loads_bundled_sample_on_pages` and asserts auto-load + `real_data_loaded True` + bundled info + untouched Simulated namespace.
- Docs: README, TODO, CHANGELOG, ACCEPTANCE updated.

### Performance note
- Mapping the full 14-day sample (32,247 mapped rows) took ~27s; `_slice_sample_to_max_steps` now maps only the first 200 unique timestamps (~4,791 mapped rows) because replay is capped at 200 steps. Auto-load ~4.6s. The committed CSV still contains the full 14-day window (1,344 unique timestamps); provenance records `replay_steps_total_in_sample=1344`, `replay_steps_used=200`, `replay_steps_capped=true`.

### Verified
- Targeted: `pytest -q tests/test_bundled_sample.py` -> 10 passed; `pytest -q tests/test_workspace_isolation.py` -> 13 passed.
- Full suite: **224 passed, 0 failed, 0 skipped** (107.18s).

### Not completed / manual
- Browser/Streamlit Cloud visual check of bundled auto-load, data-source switching, and calibration banner.
- Live Zenodo download end-to-end in a browser.
- Live Groq behavior.

## 4. This session - Slice 11 P1/P2 (verified, partial)

### P1 (done)
- P1a: Added AST scan test (`tests/test_workspace_isolation.py::test_no_direct_session_state_writes_outside_state_manager`) - confirms no direct `st.session_state` writes outside `src/core/state_manager.py` (allowlist contains only state_manager). PASS.
- P1b: Added leakage test (`test_real_workspace_actions_do_not_leak_into_sim`) - runs real actions (load fixture/map/activate replay/run/forecast/agent-run state) and asserts every sim-side namespace key/object unchanged (identity + value/DataFrame checks), and vice versa. PASS.
- Added `workspace_widget_key()` helper in `src/core/workspace.py` (namespaces widget keys by workspace) + test.

### P2 (done, with caveat)
- Added `require_real_data_ready()` guard in `src/ui/layout.py` (Real workspace no-data => actionable empty state with exact next step; no synthetic generation; `st.stop()`).
- Applied guard to pages 01,02,03,05,06,07,08,09,10. Page 04 remains usable as data-loading destination and now handles `sim is None` safely.
- Verified Slice 8/9 loading flow writes into active workspace only (state_manager namespacing) via `test_slice8_9_load_writes_into_active_workspace_only`.
- AppTest parametrized test over all pages: Real no-data => no exception, no simulator created in real workspace, sim workspace untouched, actionable next-step message shown.

### Real Data Mode UI incident (resolved this session)
- `pages/04_Traffic_Analytics.py` Real Data Mode mapping/calibration UI was accidentally mangled during P2 repair and replaced with a stub to restore compile/testability.
- Requested backup `E:\Graduation Projects\S5G-RMS-backup-v10\pages\04_Traffic_Analytics.py` did **not exist**.
- Rebuilt surgically from backend APIs/tests (no backend behavior change): added `src/ui/real_data_wizard.py` (6 small render_* functions) and replaced only the stubbed section in `pages/04_Traffic_Analytics.py` with wizard calls. Rest of page unchanged.
- Wizard includes: upload; column mapping (timestamp/cell_id incl. sector-aware `cell_id_site_sector` default when present, demand, optional slice_type + explicit slice-split assumption when absent); unit+interval; missing policy (reject/interpolate_short_gaps/drop, max gap); unavailable-row policy (`flag_exclude` default); duplicate policy (`sum` default/reject/keep_first); quality report (row counts, filled, outlier-flagged, unavailable, duplicates aggregated/dropped/conflicts, time range, SHA-256); calibration review (explicit, magnitude-vs-shape note, never silent); "Use as simulation traffic" activation into ACTIVE workspace only. Honest labels everywhere (recorded demand only; KPIs modeled).

### Not completed (P3/P4)
- P3: config JSON round-trip workspace+data-source label; 08 what-if "modified" per-step flag/export; 07 AI tool outputs/prompts carry workspace label; Reports "Imported" bucket separate; Compare workspaces panel; 02 Real-mode calibration flow.
- P4: AppTest end-to-end Real flow.

## 4b. Previous session - Slice 11 core (verified, partial)
- Added `src/core/workspace.py` (sim/real workspace model, honest labels, normalization).
- Extended `src/core/state_manager.py` additively with workspace-namespaced state (`__workspaces__`, `active_workspace`, default `sim`) and backward-compat flat-key mirroring for active workspace. `reset_state()` resets active workspace only.
- Added sidebar workspace switcher in `app.py` (Simulated | Real Data) with honest caption; switching preserves both states.
- Updated `src/ui/layout.py` to show workspace badge/honest labels; Real workspace shows "recorded demand + modeled network response (not a real network)" and next-step empty-state warning when no data loaded.
- Guarded `src/services/simulation_service.py`: Real workspace with no replay payload cannot generate synthetic traffic (`ensure_simulator`/`reset_simulator` return `None` with explicit error).
- Added workspace+data SHA to forecast cache key (`src/ml/traffic_predictor.py`) to prevent cross-workspace leakage.
- Added `workspace`/`workspace_label`/data provenance to report exports and accepted additive import fields (`src/services/report_service.py`).
- Added `tests/test_workspace_isolation.py` (8 passed).

### Deferred (not completed this session)
- Per-page Real-mode empty-state refinements for every page flow (beyond badge+guard), 02 Real-mode preset/calibration flow, 07 workspace-labeled tool outputs, 08 what-if "modified" flags exported, imported-reports separate bucket, Reports "Compare workspaces" panel, config JSON round-trip workspace field, AppTest end-to-end Real flow.

## 4b. Previous session - surgical fixes (verified)
- **Encoding/icon fix:** Removed corrupted `icon="??"` in `pages/04_Traffic_Analytics.py` and replaced raw emoji icon literals in pages/src with Material icon shortcodes (`:material/info:`, `:material/warning:`, `:material/trending_up:`, `:material/view_module:`, `:material/science:`). Scanned `.py` files for `icon="??"` (none remaining). Stripped UTF-8 BOMs from affected `.py` files. Added AST+UTF-8 test.
- **Duplicate/data-loss fix:** `src/data/data_mapping.py` now supports explicit `duplicate_policy` (`sum` default, `reject`, `keep_first`). `sum` aggregates additive demand across duplicate `(timestamp, cell_id, slice_type)` rows (safe for sector merges) and reports aggregated/conflicting counts; `reject` fails with a clear conflict message; `keep_first` is explicit/lossy and reported. `pages/04_Traffic_Analytics.py` defaults to sector-aware `cell_id_site_sector` and exposes duplicate policy. Provenance/quality includes `duplicate_rows_aggregated`, `duplicate_rows_dropped`, `duplicate_conflicts`.
- **Test isolation:** `tests/conftest.py` autouse fixture removes `GROQ_API_KEY`/`GROQ_MODEL`, masks Streamlit secrets, clears cached settings when present, and blocks real HTTP/socket network calls (localhost exempt). This prevents machine-env secret leakage and accidental real network calls.
- **Model comparison validity fix:** Added `compare_models_on_series(...)` in `src/ml/traffic_predictor.py` with IDENTICAL chronological holdout, identical `n_test`, and identical one-step walk-forward evaluation for all models (baselines included). DL is evaluated as horizon=1 walk-forward on the same test points (train-only fit). `pages/05_Prediction.py` comparison now uses this function and labels it honestly (no DL-superiority claim).
- **DL requirements:** `requirements-dl.txt` pinned to `torch==2.15.0+cpu` (project venv tested) with documented CPU index URL.

## 5. Honest model-comparison measurement (corrected, same holdout)
- Series: synthetic 40-step `cell-001/ALL_SLICES`-style demand series (seed=42, sinusoid+noise; **not real network data**). Settings: default `prediction_test_fraction` (0.25), window=3. Capped DL budget: lookback=12, max_epochs=15, max_seconds=8, max_rows=2000, max_params=50000, hidden=16, patience=5, num_threads=1, seed=42.
- Identical holdout: `n_test=10` for every model (one-step walk-forward).

| model | status | MAE | RMSE | MAPE_% | n_test | note |
|---|---:|---:|---:|---:|---:|---|
| last_value | ok | 4.2027 | 5.4443 | 3.7141 | 10 | walk-forward one-step baseline |
| moving_average | ok | 7.2034 | 8.0024 | 6.4131 | 10 | walk-forward one-step baseline |
| random_forest | ok | 5.5759 | 6.8548 | 4.9470 | 10 | walk-forward one-step (train-only fit) |
| gru | ok | 2.8163 | 3.2605 | 2.5086 | 10 | walk-forward one-step (train-only fit, horizon=1 eval) |
| tcn | ok | 4.8346 | 5.6996 | 4.2774 | 10 | walk-forward one-step (train-only fit, horizon=1 eval) |

- Interpretation (honest): mixed. GRU was best on this run; TCN was worse than last_value on MAE/RMSE. This does **not** prove DL superiority in general. Results depend on series/seed/budget/split and remain simulation-history-only.

## 6. Performance (measured after Slice 10; no pre-change baseline)
| Area | Before | After | Command | Notes |
|---|---:|---:|---|---|
| RF forecast | not captured (missed) | 1.0096s | `python -m pytest tests/test_perf_budget.py -q` | post-change only |
| GRU capped train+forecast | n/a | 3.3111s | `python -m pytest tests/test_perf_budget.py -q` | CPU, capped budget |
| Simulator 24 steps | not captured | 0.0185s | `python -m pytest tests/test_perf_budget.py -q` | post-change only |
| Optimizer (8 candidates) | not captured | 0.0246s | `python -m pytest tests/test_perf_budget.py -q` | post-change only |
| 100k-row mapping | n/a | rejected by 2MB guardrail (by design) | `python -m pytest tests/test_perf_budget.py -q` | no 100k measurement; guardrail prevents load |

## 7. What is still not verified / manual
- Real Zenodo download/end-to-end in running app (**unverified, needs user + internet**).
- Streamlit Cloud deploy / browser visual check (**unverified, needs user**).
- Live Groq API call / live LLM behavior (**unverified, needs user key**).

## 8. Important constraints / honesty
- No public live per-cell 5G feed used. "Live Replay" = replay of recorded data (not a live network feed).
- Open datasets provide recorded demand/counter inputs only. Latency/SLA/PRB capacity/KPIs remain modeled by the simulator.
- No fake dataset bundled; no invented URL; registry entries are verified.
- No free-text URL fetch; SSRF-safe allowlist + redirect/size/type checks.
- Missing demand is NOT zero-imputed. Unavailable/non-operational rows are flagged (default excluded from demand stats) and never treated as zero demand.
- Duplicate handling is explicit: default `sum` for additive demand; conflicts reported; `reject`/`keep_first` available.
- DL is a candidate, not assumed better; comparisons must be on identical split/horizon/n_test and reported honestly.
- Untrusted data rule unchanged: dataset/CSV content is data, never instructions.

## 9. Next steps (defer)
- Real Zenodo end-to-end manual check (user + internet).
- Browser/Streamlit Cloud visual smoke.
- Optional: align RF/DL internal split defaults further and add a shared "comparison report" export; only if needed.
- Live Groq manual verification with user key.

## 10. Files changed (Slice 11 P1/P2)
- `src/core/workspace.py` (added `workspace_widget_key()`)
- `src/ui/layout.py` (added `require_real_data_ready()`)
- `pages/01_Home.py`, `pages/02_Network_Configuration.py`, `pages/03_Network_Slicing.py`, `pages/05_Prediction.py`, `pages/06_Resource_Optimization.py`, `pages/07_Agentic_AI_Center.py`, `pages/08_Simulation_Lab.py`, `pages/09_Reports.py`, `pages/10_About_Help.py` (Real no-data guard)
- `pages/04_Traffic_Analytics.py` (safe when simulator is None; **Real Data Mode section stubbed after accidental mangling - needs restore**)
- `tests/test_workspace_isolation.py` (expanded to 13 tests)
- `TODO.md`, `CHANGELOG.md`, `ACCEPTANCE.md`, `AGENT_HANDOFF.md`

## 10b. Files changed (Slice 11 core)
- `src/core/workspace.py` (new)
- `src/core/state_manager.py` (workspace namespace/mirroring)
- `app.py` (workspace switcher)
- `src/ui/layout.py` (workspace badge)
- `src/services/simulation_service.py` (real-workspace no-generator guard)
- `src/ml/traffic_predictor.py` (cache key workspace+SHA)
- `src/services/report_service.py` (workspace/provenance in exports/import allowlist)
- `tests/test_workspace_isolation.py` (new)
- `TODO.md`, `CHANGELOG.md`, `ACCEPTANCE.md`, `README.md`, `AGENT_HANDOFF.md`

## 10b. Files changed in previous session (surgical)
- `pages/04_Traffic_Analytics.py` (icon fix, duplicate-policy UI, sector-aware default)
- `pages/05_Prediction.py` (comparison uses identical holdout/n_test; honest wording)
- `src/data/data_mapping.py` (duplicate policy sum/reject/keep_first, conflict reporting, provenance fields)
- `src/ml/traffic_predictor.py` (identical-split model comparison evaluator)
- `src/ml/dl/forecasting.py` (test/val fraction split support)
- `tests/conftest.py` (env isolation + network block)
- `tests/test_surgical_fixes.py` (new)
- `requirements-dl.txt` (pinned to tested torch)
- `TODO.md`, `CHANGELOG.md`, `ACCEPTANCE.md`, `AGENT_HANDOFF.md`
