# S5G-RMS TODO / Task Board

Status legend: `[ ]` not started, `[~]` in progress, `[x]` done (verified), `[!]` blocked, `[?]` needs decision

## Audit + P0 fixes (2026-12-17 session)
- [x] AUDIT-001 - Full source audit written to `docs/AUDIT.md`: A user-visible leaks, B Real Data workspace review (pages 01-10 + wizard + open datasets), C 207 public functions with 5-run median timings (top: 8-cell comparison 10.5 s, bundled sample load 4.1 s), D load/resources with Cloud 2-4x estimates, E public-deployment risks, F deliverables and P0/P1/P2 backlog.
- [x] AUDIT-P0-001 - Removed user-facing internals: AI manual-test checklist/secrets instructions, benchmark command and `docs/results.json` path, secret-variable and `scipy.optimize.milp` names in About, misleading "real simulator history" label, and friendly Groq status messages. Added `src/ui/safe_messages.py`. (Commit `a4a3f64`)
- [x] AUDIT-P0-002 - Replaced all raw exception/path displays in pages and `src/ui` with friendly messages; details logged server-side with secret redaction via `report_internal()`. Added AST regression test. (Commit `501e78f`)
- [x] AUDIT-P0-003 - Safe AI default for public deployment: `AppSettings.ai_access_required=True`; AI/LLM calls off until `APP_ACCESS_CODE` is configured and entered in-session (`src/services/ai_access.py`, page 07 passes `groq=None` while locked); explicit opt-out available. (Commit `0c288b4`)
- [x] AUDIT-P1-A - Reworded 49 ambiguous "real/measured" strings across pages 01/03/04/06/07/08/09 and the Real wizard; added `tests/test_real_label_honesty.py` (AST scan of `pages/` + `src/ui`, allowlist for honest negations/"recorded"/dataset citation). Baseline 248 -> 249 tests. (Commit `f75fa6e`)
- [x] AUDIT-P1-B - Performance: selected-cell comparison is the default; explicit all-cells (8-cell bundled sample) button with spinner; `st.cache_data` keyed by (workspace, data SHA, settings/params) in `src/services/prediction_comparison.py`. Bundled payload cached by verified sample SHA with SHA check kept outside the cache; spinners on auto-load/wizard; friendly first-load message in `app.py`. Same-input=>same-output tests added (`tests/test_performance_caching.py`, 3 tests).
- [x] AUDIT-P1-C - AI gate hardened: explicit `hmac.compare_digest`, per-session failure counter with 3 typo-tolerant attempts then 2/4/8...60 s backoff, counters cleared on success/lock, retry message without echoing the code. Tests in `tests/test_ai_access_gate.py` now 6.
- [x] AUDIT-P1-D - Hide simulator-only demo controls (Load Demo Scenario, seed, scenario/traffic-event presets, contradictory "simulation" wording) in the Real workspace across pages 01-08 via `real_workspace_active()`; AppTest regression covers page 03.
- [ ] AUDIT-P2 - Remove dead `not_implemented` (and other unused functions); zip decompression-ratio guard; CSV injection escaping; top-level error boundary; move pytest out of runtime requirements; split >80-line render functions.

## UI cleanup + performance measurement (2026-12-18 follow-up)
- [x] UI-CLEAN-001 - Real "Data source" panel replaced the raw provenance dict with a human card: dataset title, exact one-line source description, compact rows/sectors/period/license, clickable DOIs, "How to cite" and "Technical details" expanders. Technical provenance remains in the exported report.
- [x] UI-CLEAN-002 - Swept all `pages/` and `src/ui/` raw dumps (`st.json`, dict/list `st.write`/`st.code`, JSON-in-table args) into friendly metrics/tables/captions. Added `tests/test_no_raw_ui_dumps.py` AST guard with an explicit empty allowlist.
- [x] PERF-MEASURE-001 - Re-measured `compare_models_on_series` for 8 cells three times in one process with the forecast cache cleared before each run; config + median recorded in `docs/AUDIT.md` and `CHANGELOG.md`. No refactor implemented; mapped-payload precompute proposal is report-only.

## Honest percentage metrics + seasonal baseline + regenerated benchmark (2026-12-14 session)
- [x] METRIC-001 - Fixed the misleading Real-comparison MAPE (723%/1281%/9930%/3545% for `Site 107|S1`). `mape()` now skips when any `|actual| <= 1e-9`, when any `|actual| < 1%` of the median `|actual|`, or when more than 1% of actuals are below 5% of that median (documented in `AppSettings`). UI cells show `n/a (near-zero actuals)` via `format_mape_display()`; added scale-safe WAPE (`sum|err| / sum|actual|`) to metrics, comparison rows, DL results and the offline table. Known-array tests cover zeros, tiny values and normal values. (Commit `1876cca`)
- [x] BASELINE-001 - Added `seasonal_naive_forecast()` (same time previous day = lag 96 at 15-min steps; optional lag 672 recorded in settings) with explicit errors for insufficient history / `horizon > lag`. It now appears in the model selector, in `_baseline_eval` (walk-forward, best baseline chosen by RMSE), in `compare_models_on_series`, in the real comparison, in the DL baseline comparison and in the per-result baseline table. Same split and `n_test` everywhere; fallbacks labeled, never silent. (Commit `887eadc`)
- [x] BENCH-001 - Opened and verified the old `docs/results.json`: it was a real 8-cell/`n_test=269` run with SHA-256/DOIs/timestamp, but stale for this task (no `seasonal_naive`, no WAPE, unguarded MAPE). Added `--csv` with SHA-256 verification against `SAMPLE_PROVENANCE.json`, and regenerated from the bundled sample with all 7 models. Reports WAPE/MAE/RMSE mean + spread (population std, min..max) across cells, identical `n_test=269`, all 8 sectors; MAPE is skipped for every cell by the guard. (Commit `9367c21`)
- [ ] Manual: browser/Streamlit Cloud review of the guarded MAPE/WAPE cells, the seasonal-naive rows, and the torch-free offline benchmark section.

## Real recorded-series prediction + offline benchmark (2026-12-14 session)
- [x] PREDICT-REAL-001 - Real workspace Prediction now uses the full recorded series (bundled: 1,344 steps/cell) from the verified payload, not replay progress. Added a fast vectorized recorded-series builder (same mapping conventions) and preserved `recorded_df` through activation; generic uploads fall back to `mapped_df`. User chooses cell/slice/aggregate; UI shows `recorded data`, `n_test`, train/test periods, and configurable chronological 80/20 split. Real mode never shows "Run more simulation steps"; Simulated mode unchanged. Genuinely short series still show a clear insufficient-data message. (Commit `95c40a4`)
- [x] PREDICT-REAL-002 - Honest metrics: added `prediction_min_test_points=20` setting; comparison/metric tables carry a prominent "Too few test points ... NOT meaningful" warning below the minimum; fallback rows marked; MAPE shown only when valid (skip reason retained) with a near-zero-demand caveat. (Commit `baedfc4`)
- [x] PREDICT-REAL-003 - Deployments without torch show the exact offline banner and a read-only benchmark section sourced from `docs/results.json` (provenance, date, n_cells, n_test, model table, standard disclaimers). Added `scripts/benchmark_real_forecast.py`; generated a real 8-cell/269-test-point benchmark (no fabricated numbers). If the file is missing, the page says so and prints the generator command. (Commit `fa95ded`)
- [x] PREDICT-REAL-004 - Tests: 6 new AppTest/unit regressions covering recorded-series usage, same n_test/tree training, no run-more warning in Real, torch-absent banner/offline section, too-few-test warning, Simulated behavior unchanged. Full suite re-run after docs. (Commit `dd10882`)
- [ ] PREDICT-REAL-005 - Manual: browser/Streamlit Cloud review of the Real Prediction comparison table and the offline banner on a torch-free deployment.

## Streamlit Cloud failure hardening (2026-12-13 session)
- [x] CLOUD-001 - Cross-OS bundled-sample SHA-256 fix. Root cause: `.gitattributes` `* text=auto` normalized the committed CSV to LF while the recorded SHA-256 was computed on the CRLF Windows working copy (599,396 B, 10,750 CR, `0952c802...7b16`). Streamlit Cloud checks out the LF blob (`bb672f7d...f8494`, 588,646 B), so verification failed. Fix: `data/samples/* -text` (no EOL conversion); `scripts/make_real_sample.py` writes LF (`lineterminator="\n"`, `newline="\n"`) and records `sample_bytes`; sample/provenance/NOTICE normalized to LF; provenance regenerated with the final committed SHA-256. Tests added: binary SHA + LF/size assertion, committed `git show HEAD:<path>` blob hash (skips outside a checkout), CRLF-copy rejection with a clear mismatch message. Verified in a fresh temp `git clone` with the app's own `verify_bundled_sample()`: `bb672f7d...f8494`, 588,646 B, no CR. (Commit `9630be2`; Ran: full suite, targeted tests, clone verification)
- [x] CLOUD-002 - Python 3.14 dataclass crash root cause + CI matrix. Root cause: importlib `spec_from_file_location` + `module_from_spec` + `exec_module` WITHOUT `sys.modules` registration; with `from __future__ import annotations`, `dataclasses._is_type` resolves string annotations via `sys.modules.get(cls.__module__)`, which is `None` -> `AttributeError: 'NoneType' object has no attribute '__dict__'`. Reproduced on BOTH Python 3.12.10 and 3.14.3 (not a 3.14-only regression). The repo's only such loader (`tests/test_bundled_sample.py::_load_builder_module`) now registers before exec and cleans up on failure; added regression tests + an AST guard that rejects `exec_module` helpers without registration. CI matrix now runs Python `3.12` and `3.14`, both required to pass (15-min timeout). README states 3.12 recommended for Streamlit Cloud, 3.14 measured. (Commit `b35842a`; Ran: full suite on 3.12 and 3.14, page import via AppTest)
- [x] CLOUD-003 - Fresh remote clone (`b35842a`) + brand-new Python 3.12.10 venv + `pip install -r requirements.txt` + full `pytest -q` -> **221 passed, 1 skipped in 114.66s** (torch DL module skipped as expected; no torch in requirements). Project venv (torch installed) full suite -> **230 passed in 114.44s**. (Ran: temp clone under `%TEMP%\opencode\task3_clone`)
- [ ] CLOUD-004 - Manual: redeploy the Streamlit Community Cloud app with **Python 3.12** selected in Advanced settings, then confirm the Real Data workspace auto-loads the bundled sample and the calibration banner appears in a browser (unverified/needs user).

## Bundled real sample + auto-activation (VERIFIED 2026-12-13)
- [x] REAL-SAMPLE-001 - `scripts/make_real_sample.py`: deterministic subset builder from Zenodo 17815388 Dataset_01 NR (cached zip or allowlisted fetch with `--accept-license`). Outputs `data/samples/zenodo17815388_dataset01_nr_sample.csv` (586 KB, 10,749 rows, 8 cells, UTC 2023-10-06T21:45Z -> 2023-10-20T21:30Z), `SAMPLE_PROVENANCE.json` (both DOIs, source ZIP + sample SHA-256, selection rule, row counts, changes), `NOTICE.md` (CC BY 4.0 attribution + citations + modified-subset statement). Committed (not secrets). (Ran: `python scripts/make_real_sample.py --zip data/cache/Dataset_01.zip --accept-license`)
- [x] REAL-SAMPLE-002 - `src/data/bundled_sample.py`: verifies sample SHA-256 against provenance, maps through the EXISTING upload/mapping path with defaults (mb_per_interval, 900 s, sector-aware id, unavailable flag+exclude, duplicate sum), applies documented default calibration (target peak utilization 0.75, 100 PRBs/cell, eta adjusted), builds replay cfg capped to `max_sim_steps` (200) while the committed CSV keeps the full 14-day window.
- [x] REAL-SAMPLE-003 - Auto-activation: `auto_activate_bundled_real_data()` wired into `ensure_simulator`/`reset_simulator` and `require_real_data_ready()`; loads into REAL namespace only; never calls the synthetic generator (even if a preset scenario label is passed after replay is active); falls back to explicit empty state with error message on missing/corrupt sample.
- [x] REAL-SAMPLE-004 - UI: real-workspace data source selector (Bundled sample / Open datasets / Upload CSV) with bundled provenance/citations, confirm+reset of REAL-only derived state; visible default-calibration banner; badge says bundled sample + CC BY 4.0 + attribution in NOTICE; attribution added to About & Help.
- [x] REAL-SAMPLE-005 - Tests: `tests/test_bundled_sample.py` (10) covers SHA verify, tamper fallback, defaults+calibration, determinism, export provenance (workspace=real + both DOIs + sample SHA + calibration note), synthetic-ZIP builder (no network), REAL-only reset, no-synthetic reset guard, visible banner. `tests/test_workspace_isolation.py` auto-load tests updated. Full suite **224 passed, 0 failed, 0 skipped**.
- [ ] REAL-SAMPLE-006 - Browser/Streamlit Cloud visual check of bundled auto-load and data-source switching (unverified/manual; needs browser).

## Realignment (Blueprint now available)
- [x] REALIGN-001 â€” Copy blueprint to `PROJECT_BLUEPRINT.md` (repo root)
- [x] REALIGN-002 â€” Rename/replace pages to match Blueprint Â§6.3/Â§10.1 (01 Overview, 02 Network Setup, 03 Network Slices, 04 Traffic Analytics, 05 Demand Prediction, 06 Resource Optimizer, 07 AI Control Center, 08 Simulation Lab, 09 Reports, 10 About & Help)
- [x] REALIGN-003 â€” Extend schemas to include Blueprint Â§7 fields (Network/Cell/Slice/TrafficObservation/AllocationResult/AgentRun) with compatibility
- [x] REALIGN-004 â€” Rebuild TODO on Blueprint roadmap (Â§16) and priority order (Â§21)

## Priority Order (Blueprint Â§21)
Simulator â†’ Monitoring â†’ Optimization â†’ Prediction â†’ Agentic AI â†’ Reporting â†’ UX polish â†’ Deployment

## Phase 1 â€” Project Foundation (Blueprint Â§16 Phase 1) â€” VERIFIED BASELINE
- [x] FOUND-001 â€” Repo structure (src packages, pages, tests, data, .streamlit)
- [x] FOUND-002 â€” Theme/config (`.streamlit/config.toml`, `src/ui/theme.py`, `src/ui/layout.py`)
- [x] FOUND-003 â€” Core schemas + validators + exceptions (`src/core/*`)
- [x] FOUND-004 â€” Config constants/settings (`src/config/*`)
- [x] FOUND-005 â€” Session state manager (`src/core/state_manager.py`)
- [x] FOUND-006 â€” Demo scenario data (`src/data/demo_data.py`, Balanced Network, seed=42)
- [x] FOUND-007 â€” App entry + sidebar nav + Simulation badge/disclaimer (`app.py`)
- [x] FOUND-008 â€” Smoke/unit baseline tests passing (`pytest`)

## Slice 1 â€” Simulator + KPIs (Blueprint Â§8, Â§16 Phase 2) â€” NEXT
- [x] SIM-001 â€” Network/cell/slice domain models aligned to simulator needs (extend existing schemas; no rewrite)
- [x] SIM-002 â€” Seeded traffic generator (constant, periodic, spike, growth, burst, hotspot, slice overload, mixed) (`src/simulation/traffic_generator.py`)
- [x] SIM-003 â€” Step-based simulation engine (`src/simulation/simulator.py`) with deterministic seed behavior
- [x] SIM-004 â€” Capacity/served/unserved calculations (C=x*eta), latency proxy (capped, epsilon-safe), loss/energy proxies (`src/simulation/kpi_calculator.py`)
- [x] SIM-005 â€” KPI outputs: avg & p95 latency, throughput, utilization, SLA violation rate, unserved demand, efficiency, Jain's fairness index
- [x] SIM-006 â€” Unit tests: same seed => identical results; KPI/latency edge cases; no divide-by-zero
- [x] SIM-007 â€” Wire minimal simulator service/state hooks for UI (no fake charts)

## Slice 2 â€” Monitoring + Congestion Detection (Blueprint Module 5, Â§16 Phase 3)
- [x] MON-001 â€” Configurable warning/critical thresholds + SLA warning/violation rules (`src/simulation`/`src/core` as appropriate)
- [x] MON-002 â€” Congestion detection outputs (clear rule-based alerts; ML anomaly optional later, clearly labeled)
- [x] MON-003 â€” Overview page (01) fully working: KPI cards, trends, cell health, alerts, simulation label
- [x] MON-004 â€” Network Slices page (03) fully working: slice cards/details, text status labels
- [x] MON-005 — Traffic Analytics page (04) working: Plotly time/cell/slice/distribution charts, spike/hotspot/slice-overload event controls, CSV upload validation (schema/types/missing/duplicates/size limit). Note: no global filter widget yet.
- [x] MON-006 â€” CSV validator + example schema (`src/data/csv_validator.py`, `data/examples/`)
- [x] MON-007 â€” Tests for thresholds, alerts, CSV validation

## Slice 3 â€” Optimization (Blueprint Module 7, Â§9.3, Â§16 Phase 5 priority per Â§21)
- [x] OPT-001 — Deterministic baseline strategies: Static, Equal, Rule-Based (`src/optimization/baseline_strategies.py`)
- [x] OPT-002 — SciPy MILP optimizer with constraints/objective (`allocation_solver.py`; formulation/weights in code + `models.py`; PKG-001: scipy.optimize.milp/HiGHS, Streamlit Cloud compatible)
- [x] OPT-003 — Allocation validator (`allocation_validator.py`) + structured result (`models.py` AllocationResult: allocation, objective, solver status, constraint status, unserved estimate, active constraints, warnings)
- [x] OPT-004 — Infeasible handling: keep previous allocation + explain conflict (no hard-constraint weakening)
- [x] OPT-005 — Resource Optimizer page (06) working: scope/profile/constraints, run optimizer, previous vs proposed, validation, expected KPI change, Apply via validator+Simulator.apply_allocation, strategy comparison (Static/Equal/Rule-Based/Optimized) on same conditions
- [x] OPT-006 — Tests: constraints/property-style seeds+scenarios, infeasible rejection+unchanged state, optimizer not worse than Static on objective, integer/same-input-same-output, validator rejection, integration optimize->validate->apply->step

## Slice 4 — Prediction (Blueprint Module 6, §10.6, §15.1, §17.1) — VERIFIED
- [x] PRED-001 — Baselines: last-value, moving-average (`src/ml/baselines.py`) (verified by `tests/test_prediction.py`)
- [x] PRED-002 — ML model: RandomForestRegressor (+ HistGradientBoosting option) with lag/rolling/step-of-period past-only features; multi-step recursive horizon capped by settings (`src/ml/traffic_predictor.py`)
- [x] PRED-003 — Chronological split only; no shuffle; scaler fit on train only; MAE/RMSE; MAPE only when valid (skipped with reason on zeros/near-zeros) (`src/ml/evaluation.py`, `src/ml/traffic_predictor.py`)
- [x] PRED-004 — Baseline fallback on short history / training failure with explicit `is_fallback` + reason; insufficient-data warning on page
- [x] PRED-005 — Demand Prediction page (`pages/05_Prediction.py`) real simulator history only: forecast chart (history+prediction+residual range), horizon selector, model selector, baseline comparison, metrics, training-data summary, warning/empty state
- [x] PRED-006 — Tests: no leakage (future rows don't change earlier features), chronological split, preprocessing fit on train only, fallback short history/training failure labeled, MAE/RMSE known arrays, MAPE zero-skip, horizon cap, determinism, model-vs-baseline comparison, forecast->optimizer->validate integration (`tests/test_prediction.py`)
- [x] PRED-007 — Optional off-by-default predictive optimizer integration on `pages/06_Resource_Optimization.py` (uses existing `demands_by_cell` arg); measured reactive vs predictive vs Static comparison on same scenario/seed/initial conditions via real simulator (Blueprint §17.1 Q1), reports when prediction gives no benefit
- [x] PRED-008 — Replaced deprecated `use_container_width` with `width="stretch"/"width="content"` across pages; AppTest smoke/interaction for page 05 added (`tests/test_app_interactions.py`)

## Network Configuration (Blueprint Module 2, §10.3, §13.1-13.2, §13.5, §15.1) — VERIFIED
- [x] CONFIG-001 — Five Blueprint presets: Small Network, Urban High-Demand, IoT-Dense, Critical Services, Mixed Traffic (`src/config/presets.py`); deterministic same-seed output; documented as simplified modeled profiles
- [x] CONFIG-002 — Blueprint demo scenarios A-F: A-E selectable via shared `PRESET_BUILDERS`; F reproducible on Network Configuration page with exact conflict and creation refusal
- [x] CONFIG-003 — Full config validator (`src/core/validators.py`): positive PRB budget, slice min <= budget, min <= max, non-negative integer devices, MAX_CELLS/MAX_STEPS limits, seed type; actionable messages; reuses SimConfig/CellSpec checks
- [x] CONFIG-004 — Strict JSON config round-trip (`src/config/config_io.py`): schema version, unknown-key rejection, size limit (200 KB), malformed JSON rejection, no pickle/object deserialization, no secrets
- [x] CONFIG-005 — Network Configuration page (`pages/02_Network_Configuration.py`): grouped guided form, preset selector, live summary before create, advanced expander, inline validator errors, Static/Equal/Rule-Based initial allocation, Create scenario via `simulation_service.load_sim_config` (resets history), JSON export/import, history-clear warning + confirmation
- [x] CONFIG-006 — Tests: every validation rule valid/invalid, preset determinism, A-E selectable, JSON round-trip, unknown/oversized/malformed rejection, infeasible refusal, confirmation gating, AppTest page 02 interactions (`tests/test_network_config.py`)

## Slice 5 — Agentic AI (Blueprint Module 8, §9) — VERIFIED (mocked Groq; live key unverified)
- [x] AI-001 — `src/services/groq_service.py` (secrets via st.secrets/env only; timeout/bounded retries/backoff; 429/network/auth/malformed handling; call/prompt/response caps; structured errors; no secrets in code/log/session state/export)
- [x] AI-002 — `src/agents/tool_registry.py` strict allowlist + arg schema validation (unknown tool/extra args rejected, IDs/types/enums checked, output capped). `apply_allocation` NOT LLM-callable (pending proposal + explicit human approval in UI + validator + Simulator.apply_allocation).
- [x] AI-003 — Monitoring/Prediction/Optimization/SLA-validation/Orchestrator agents (`src/agents/workflows.py`); pure-Python logic/tools; optional LLM summary only.
- [x] AI-004 — Bounded workflow monitor->(predict)->optimize->validate->propose; tool-call audit + structured run record; human approval required before mutating apply.
- [x] AI-005 — Core works with no Groq key/model; AI status shows unavailable/fallback clearly; deterministic agents still run.
- [x] AI-006 — `pages/07_Agentic_AI_Center.py` real workflow UI (no mocked replies): availability, run controls, timeline/audit table, recommendation + validator result, Approve/Reject, session-only run history (no secrets), simulation label.
- [x] AI-007 — Tests (`tests/test_agents.py`, mocked Groq only): allowlist/arg validation, no-approval apply gate, invalid allocation rejected, no-key/429/timeout/malformed handling, call cap, secrets absent, prompt-injection treated as untrusted data, deterministic fallback labeling, orchestrator e2e fake client, AppTest smoke/interaction for page 07 with AI unavailable.

**Live Groq verification (NOT run here):** requires user real `GROQ_API_KEY` + supported `GROQ_MODEL` in local `.streamlit/secrets.toml`/env (gitignored). Marked unverified (needs user key). Manual checklist in AGENT_HANDOFF.

## Slice 6 — Simulation Lab + Reports (Blueprint Modules 9-10) — VERIFIED
- [x] LAB-001 — Simulation Lab page (08): preserved Slice 1 controls (start/pause/step/reset with confirmation, scenario/seed/steps, event on initialize) and extended additively with event presets (spike/hotspot/slice overload), same-conditions strategy comparison (Static/Equal/Rule-Based/Optimized/Predictive when available), multi-seed experiment (capped) with mean/std/min/max and no-benefit/worse cases reported.
- [x] REP-001 — Reports page (09): real-result report builder with section selector; CSV/JSON/Markdown exports via `st.download_button`; reproducibility metadata (schema/app version, timestamp, scenario, seed(s), config snapshot, strategies, assumptions, limitations, simulation label); no secrets/raw prompts/internal paths; strict JSON import (schema/unknown-key/size/malformed rejection); imported reports labeled/separated.
- [x] REP-002 — `src/services/experiment_service.py` + `src/services/report_service.py` (deterministic, no Streamlit).
- [x] REP-003 — Tests: same-seed identical results, same initial conditions, multi-seed aggregation math, seed cap, no-benefit reported, metadata present, no-secrets export, JSON round-trip, import rejection, sanitize raw prompt/path, AppTest pages 08/09.

## Slice 7 — UX Polish + Deployment (Blueprint §4, §10, §13-15) — PARTIAL/VERIFIED (local)
- [~] UX-001 — Empty/loading/error states across pages; text-first status (never color-only). Existing pages mostly have text statuses/empty states/simulation labels; not every long op has spinner and no full visual polish pass (manual browser review still recommended).
- [x] UX-002 — Contextual help (`src/ui/help_text.py`) + About/Help completeness (how it works, assumptions, limitations, glossary, reproducibility, Groq safety).
- [x] UX-003 — Performance guardrails confirmed: MAX_CELLS/MAX_STEPS/CSV size/rows/forecast horizon/LLM call caps/multi-seed cap enforced in code; measured typical local run (sim24=0.02s, forecast=1.01s, comparison=0.09s, report=0.41s, total=1.53s).
- [x] UX-004 — Pinned exact tested requirements (`requirements.txt` = main env versions: streamlit==1.67.0 pandas==3.1.1 numpy==2.4.3 plotly==7.1.0 scipy==1.17.1 scikit-learn==1.9.0 groq==1.7.0 pytest==9.1.1), `runtime.txt` python-3.11, README updated, `.streamlit/secrets.toml.example` added (names only), security grep check (no real key hardcoded).
- [x] UX-005 — Final acceptance tests added (`tests/test_acceptance_flow.py`): §15.3 end-to-end no-Groq flow + all 10 pages AppTest load. Live Groq/browser/Cloud deploy remain manual/unverified.
- [x] UX-006 — Fresh-venv forecast timeout fix (reproducible): root cause = loose requirements resolved to pandas 2.3.3/numpy 2.5.5/sklearn 1.9.1/scipy 1.18.1/streamlit 1.68.0 (Py3.12) with cold sklearn first-call overhead (StandardScaler ~3s, RF fit ~0.9s on 15x10) making full-suite AppTest prediction click exceed 60s; fixed by pinning exact tested versions + reducing RF n_estimators 200->100 + adding bounded deterministic hashable-input forecast cache + HistGB max_iter 100. Added guard test `test_default_forecast_time_budget` (<15s). No AppTest timeout change, no skip.

Remaining manual: live Groq with real key/model, browser click-through, Streamlit Community Cloud deploy (user decision).

## Slice 8 - Real Data Mode (Blueprint Module 4, §7, §9, §11, §21) - VERIFIED (local, synthetic fixtures)
- [x] DATA-001 - src/data/data_mapping.py: deterministic CSV mapping/validation (timestamp/cell_id/demand + optional slice_type), explicit unit conversion, timezone handling, resampling, missing-data policies (reject/interpolate_short_gaps/drop) with flagged/counted values, robust z-score outlier flagging (no silent removal), hostile/formula-cell sanitization, optional explicit slice-split assumption (labeled not measured), SHA-256 provenance, size/row limits.
- [x] DATA-002 - src/simulation/data_replay.py: deterministic replay traffic source with same demand(cell_idx,slice_idx,t) interface as generator; supports events on top; explicit shorter-than-steps stop/loop; missing-value policy zero/hold_last. Simulator accepts optional traffic_source (additive). SimConfig carries optional data_source/data_source_label (defaults unchanged).
- [x] DATA-003 - Capacity calibration helper: explicit user-confirmed suggestion (eta/PRB) mapping observed peak demand to target utilization; labeled assumption, never applied silently.
- [x] DATA-004 - Real mapped demand can run through same pipeline: simulator/monitoring/KPIs, prediction (chronological backtest on real-format series), optimizer/comparison, agents, reports. pages/04_Traffic_Analytics.py extended with mapping wizard + calibration + "Use as simulation traffic"; visible data-source badge on pages 01/03/05/06/07/08/09.
- [x] DATA-005 - Provenance in exports/UI: dataset name/source/license (user-declared), SHA-256, rows/time range, mapping, unit, resample, missing policy/counts, outliers, assumptions (slice split/calibration), replay policy. Included in JSON/Markdown report exports (extra_metadata/
eproducibility.data_provenance) and shown in UI. Session-only; no raw rows/secrets to LLM.
- [x] DATA-006 - Tests (tests/test_real_data_mode.py, 20 passed): mapping/unit conversion, timezone handling, resampling, missing policies+counts, outlier flagging, slice-split assumption labeling, replay determinism+events+shorter-than-steps, calibration math, SHA-256/provenance in export, size/row limits, hostile CSV formula injection sanitized/rejected, prompt-injection string not executed by agent tool path, chronological backtest no-leakage on real-format series, AppTest end-to-end upload->map->run->predict->export with provenance.
- [x] DATA-007 - Row-level provenance hardening (verified 2026-12-08): `is_filled`/`is_outlier_flagged` boolean columns kept per mapped row after resample, carried through replay/simulator history, shown as chart markers+legend text (not color only), per-step flags + counts included in JSON/Markdown exports; flagged values never removed/altered silently. Tests added for exact-row gap flagging, resample+replay flag survival, export per-step flags/counts, hostile CSV still sanitized.
- [ ] DATA-MANUAL - Live Groq with real key/model still unverified (needs user). Browser visual review / Streamlit Cloud deploy still manual.

## Blocked / Needs Decision
- [!] SPEC-001 â€” `PROJECT_BLUEPRINT.md` is now present, but earlier implementation was done without it; all future work must follow it. (Resolved for process; keep note.)
- [x] PKG-001 — Decided: use `scipy.optimize.milp` (SciPy 1.17.1 installed; HiGHS; compatible with Streamlit Cloud). OR-Tools not needed for current linearized integer formulation.

## Notes
- Built-in demo scenarios Aâ€“F are required final-product features (not stubs) but will be implemented in relevant slices.
- Pages 02-09 currently exist as blueprint-aligned placeholders labeled "not implemented" (no fake actions/charts). They must be replaced by real implementations per slice.
- No Groq/LLM code exists yet.

## Slice 9 - Load from URL (Open Datasets) + Live Replay (VERIFIED - local mock tests)
- [x] DATA-URL-001 - `src/data/remote_sources.py`: allowlisted verified registry (Slovak live-network PM counters, Zenodo record 17815388 / DOI 10.5281/zenodo.17815388, CC BY 4.0). Only Dataset_01.zip enabled for in-app fetch (8,333,223 bytes, verified). Dataset_02/03 documented but not enabled due size cap.
- [x] DATA-URL-002 - Fetch safety: HTTPS only, domain allowlist (`zenodo.org` / `*.zenodo.org`), DNS private/reserved IP block, redirect-to-non-allowlisted-domain block, timeout, max download bytes, streamed read with hard cap, content-type HTML block, no auth/secrets, SHA-256 recorded.
- [x] DATA-URL-003 - Bounded sample selection before full processing: user picks max cells (cap 10) and max rows (cap 20000) + optional selected cells/time window; chunked ZIP CSV read.
- [x] DATA-URL-004 - Per-dataset adapter maps into existing `data_mapping` pipeline (timestamp/cell_id/demand volume column with explicit unit conversion; PRB-load column kept as optional extra, not used as demand by default). Reuses missing-data policy, row flags, calibration review, provenance.
- [x] DATA-URL-005 - `pages/04_Traffic_Analytics.py` "Open datasets (recorded)" tab: allowlisted pick, license/citation/size/columns shown, license confirmation gate, download/load/mapping/quality/calibration handoff; manual CSV upload preserved; clear offline/blocked/too-large/schema-mismatch errors.
- [x] DATA-URL-006 - `pages/08_Simulation_Lab.py` Live Replay controls (additive): play/pause/step, speed selector, hard auto-step cap, recorded-data badge/label. Rerun-based `st.fragment(run_every=1.0)` when available; fallback disables auto-play (no tight rerun loop) and instructs manual step. No background threads.
- [x] DATA-URL-007 - Provenance: dataset name/source URL/license/citation/SHA-256/sample selection/processing steps included in mapping result provenance (flows into existing export/report paths that include provenance).
- [x] DATA-URL-008 - Tests (mock HTTP only, no real network): allowlist/HTTPS/redirect/oversize/timeout rejection, size+row caps, schema mismatch, chunked sample selection, SHA-256+license+citation provenance, adapter mapping on synthetic Slovak-shaped fixture, replay determinism, step/pause/cap logic, AppTest open-datasets offline error + license gate, AppTest Simulation Lab replay controls smoke.
- [x] DATA-URL-011 - NR adapter verified against real column names + descriptor-confirmed rules (per user/Data Descriptor Table 4): `5G data volume DL` default demand column; unit documented as MB per 15-min interval default (explicit user-selectable, not guessed); unavailable/non-operational rows (energy+most KPIs missing/zero, demand missing/zero) flagged+excluded by default (never imputed as zero demand); citation/provenance includes both DOIs (descriptor 10.1038/s41597-026-07723-0 + Zenodo 10.5281/zenodo.17815388) and dataset version/file; calibration note added (demand shape, not real congestion; 5G utilisation low per descriptor; PRB/subcarrier spacing user assumptions).

## Post-publish hardening (2026-12-12 session)
- [x] TASK 1 - Python version consistency: `runtime.txt` -> `python-3.12`, README updated (Python 3.12.10 tested; Streamlit Cloud select Python 3.12; runtime.txt informational), `.python-version` added (`3.12`). Full suite pass.
- [~] TASK 2 - Widget isolation (PARTIAL): behavioral workspace-state isolation already verified by state_manager tests; `src/ui/real_data_wizard.py` uses workspace-scoped keys via `workspace_widget_key()/_k()`. **Remaining (not completed):** 115+ stateful widget calls across `pages/*.py` still missing workspace-scoped keys (mechanical pass attempted but reverted to avoid unsafe partial refactor). Needs a careful mechanical keying pass + AST guard test across pages.
- [x] TASK 3 - CI added: `.github/workflows/tests.yml` (Python 3.12, pip cache, `pip install -r requirements.txt`, `pytest -q`, no secrets, no network; conftest blocks network). README badge added. Full suite pass.
- [ ] TASK 4 - Real-data forecasting benchmark script/docs (`docs/RESULTS.md`, `results.json`) not completed (context limit). No numbers invented.
- [~] TASK 5 - Slice 11 P3 not completed (context limit).
- [ ] TASK 6 - Performance measurements not completed (context limit).
- [!] TASK 7 - LICENSE not added: user left placeholder (`MIT` or `none`) unanswered; no license invented.

## Slice 11 - Two workspaces (PARTIAL, verified core)
- [x] WS-001 - `src/core/workspace.py` added (sim/real keys, honest labels, normalization). No Streamlit UI logic besides thin access pattern.
- [x] WS-002 - `src/core/state_manager.py` extended additively: workspace-namespaced state (`__workspaces__`), `active_workspace` global default `sim`, `get/set_active_workspace()`, backward-compat flat-key mirror for active workspace. Default `sim` keeps existing behavior.
- [x] WS-003 - `app.py` sidebar workspace switcher (Simulated | Real Data) + honest caption; persisted in session; switching preserves both workspaces.
- [x] WS-004 - `src/ui/layout.py` workspace badge on pages (honest labels). Real workspace shows "recorded demand + modeled network response / not a real network" and empty-state next step when no data loaded.
- [x] WS-005 - `src/services/simulation_service.py` blocks synthetic generator in Real workspace when no replay payload loaded (`ensure_simulator`/`reset_simulator` return None, set explicit error). Sim workspace unchanged.
- [x] WS-006 - Forecast cache key includes workspace + data SHA (`src/ml/traffic_predictor.py`).
- [x] WS-007 - Report exports include `workspace`, `workspace_label`, and data provenance; import accepts additive workspace fields (`src/services/report_service.py`). 
- [x] WS-TEST - `tests/test_workspace_isolation.py` (13 tests): default sim, isolation, no-generator, sim generates, switching preserves both, cache key includes workspace/SHA, exports contain workspace+label+provenance, AST scan (no direct st.session_state writes outside state_manager), leakage test (real actions leave sim unchanged and vice versa), widget-key namespacing helper, Slice 8/9 load writes into active workspace only, AppTest all-pages Real-no-data guard (no exception, no generated traffic, actionable next step).
- [x] WS-P1a - AST scan confirms no direct `st.session_state` writes outside `src/core/state_manager.py` (allowlist). (Ran: `pytest tests/test_workspace_isolation.py -q`)
- [x] WS-P1b - Leakage test: real actions do not mutate sim namespace objects/values and vice versa. Widget-key helper `workspace_widget_key()` added. (Ran: `pytest tests/test_workspace_isolation.py -q`)
- [x] WS-P2 - Real workspace no-data: pages 01,02,03,05,06,07,08,09,10 show actionable empty state via `require_real_data_ready()` guard and stop (no exception, no generated traffic). Page 04 remains usable as data-loading destination and handles missing simulator safely. (Ran: AppTest parametrized test in `tests/test_workspace_isolation.py`)
- [x] WS-UI-01 - Real Data Mode wizard rebuilt (no backup existed; rebuilt from backend APIs/tests, no backend behavior change). `src/ui/real_data_wizard.py` added (6 small render_* functions; workspace-aware state_manager + workspace_widget_key; Material icons). `pages/04_Traffic_Analytics.py` stubbed section replaced by wizard calls only (rest of page unchanged). Verified by `tests/test_real_data_wizard_ui.py` and full suite.
- [ ] WS-P3 - Config JSON round-trip workspace+data-source label; 08 what-if "modified" per step/exported; 07 AI tool outputs/prompts carry workspace label; Reports "Imported" bucket separate; Compare workspaces panel (descriptive); 02 Real-mode calibration flow. NOT completed.
- [ ] WS-P4 - AppTest end-to-end Real empty->load fixture->map->calibrate->run->predict->optimize->export->switch to Sim untouched. NOT completed.
- [x] INCIDENT (recorded): `pages/04_Traffic_Analytics.py` Real Data Mode UI was mangled during P2 repair and stubbed. Backup `E:\Graduation Projects\S5G-RMS-backup-v10\pages\04_Traffic_Analytics.py` did not exist; wizard rebuilt from existing backend/tests. Open-datasets/manual upload tabs preserved.

## Surgical Fixes - post-Slice-10 (VERIFIED LOCAL, project venv)
- [x] FIX-ICON-001 - Removed corrupted `icon="??"` in `pages/04_Traffic_Analytics.py` and replaced raw emoji icon literals in pages/src with Material icon shortcodes. Added AST/UTF-8 scan test (`tests/test_surgical_fixes.py`); BOMs stripped from affected .py files.
- [x] FIX-DUP-001 - Fixed real-data mapping duplicate/data-loss bug in `src/data/data_mapping.py`. Default duplicate policy is now `sum` (aggregate additive demand; safe for sector merges). Policies: `sum` / `reject` / `keep_first` (explicit). Conflicting duplicate groups are counted/reported; `reject` blocks with clear message. Sector-aware `cell_id_site_sector` is the default in UI mapping controls. Provenance/quality now records `duplicate_rows_aggregated`, `duplicate_rows_dropped`, `duplicate_conflicts`. Tests added with real open-dataset-style column names.
- [x] FIX-TEST-001 - Added autouse test isolation in `tests/conftest.py`: removes `GROQ_API_KEY`/`GROQ_MODEL` from env, masks Streamlit secrets for tests, clears cached settings when present, and blocks real HTTP/socket network calls (localhost allowed). Re-ran the 4 previously env-failing Groq tests in project venv: all passed.
- [x] FIX-CMP-001 - Added `compare_models_on_series(...)` in `src/ml/traffic_predictor.py` for IDENTICAL chronological holdout + identical `n_test` + one-step walk-forward evaluation across baselines/tree/DL. `pages/05_Prediction.py` comparison table now uses it and states same holdout/n_test; no DL-superiority claim. Re-measured honestly (synthetic 40-step series, seed=42, window=3, capped DL budget): n_test=10 for all models; last_value MAE/RMSE=4.2027/5.4443, moving_average=7.2034/8.0024, random_forest=5.5759/6.8548, GRU=2.8163/3.2605, TCN=4.8346/5.6996. Mixed result (GRU best on this run; TCN worse than last_value on MAE/RMSE). Not a real-network claim.
- [x] FIX-DLREQ-001 - Pinned `requirements-dl.txt` to project-venv tested `torch==2.15.0+cpu` and documented CPU index URL (`--index-url https://download.pytorch.org/whl/cpu`).
- [x] FIX-TEST-002 - Full project-venv suite re-run: `E:\Graduation Projects\S5G-RMS\.venv\Scripts\python.exe -m pytest -q` -> `198 passed in 25.95s` (0 failed, 0 skipped). DL tests executed (torch 2.15.0+cpu installed).

## Slice 10 (DL forecasters + performance pass)
- [x] DL-001 - Add `src/ml/dl/` (lazy torch import) with GRU/TCN direct multi-step forecasters, chronological train/val/test split, scaler fit on train only, early stopping, fixed seeds/CPU thread cap, budget caps (epochs/seconds/rows/params), residual-based validation range (not confidence). Fallback to baseline when torch missing/fails/budget exceeded.
- [x] DL-002 - Integrate GRU/TCN behind existing `ForecastResult`/`predict_series` interface (additive; default behavior unchanged). Optimizer predictive mode can use any model result through same interface (uses `last_forecast_result`).
- [x] DL-003 - `pages/05_Prediction.py`: model choices include GRU/TCN, Load pretrained artifact option, capped DL budget controls, "Compare models (same split)" table, honest fallback labels.
- [x] DL-004 - `scripts/train_dl.py` CLI: trains on mapped CSV, saves `weights.pt` (state_dict) + `metadata.json` (schema/arch/hparams/seeds/versions/data SHA-256/split/metrics). Loads with `torch.load(weights_only=True)`; strict schema/shape validation; no arbitrary pickle.
- [x] DL-005 - `requirements-dl.txt` added (CPU torch). Core `requirements.txt` unchanged.
- [x] DL-006 - Tests added: DL GRU/TCN run, determinism same seed CPU, horizon cap, budget abort, artifact save/load roundtrip + weights_only load, schema validation rejects tampered/mismatched/non-pt, no-leakage/chronological split, fallback when torch missing (simulated), model-vs-baseline comparison, forecast->optimizer->validate integration, page 05 AppTest smoke. (DL tests ran here because torch is installed; they skip via `pytest.importorskip('torch')` when torch missing.)
- [ ] DL-007 - Performance pass "measure first" pre-change baseline was NOT captured before this session's code edits (missed). Post-change measurements captured (see handoff). No numerical-result-changing optimization applied.
- [ ] DL-008 - Live manual browser/Streamlit Cloud check for page 05 DL controls (unverified).
- [ ] DATA-URL-009 - Real dataset download/end-to-end manual verification (**unverified, needs user + internet**). See manual checklist in `ACCEPTANCE.md` / `README.md`.
- [ ] DATA-URL-010 - Streamlit Cloud deploy/live-browser visual check for open-datasets tab and live replay (**unverified, needs user**).
