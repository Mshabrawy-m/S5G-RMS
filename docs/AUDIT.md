# S5G-RMS Audit (2026-12-17)

Scope: live Streamlit Community Cloud app `https://s5g-rms.streamlit.app/`, audited from source on branch `dev`. Baseline suite: **240 passed** before changes. Method: AST/string scan of all pages and `src/`, page-by-page review, `time.perf_counter` medians (5 runs), AppTest first render, tracemalloc, repo-size survey. No Groq key was read, printed, or committed.

Severity: **P0** fixed in this session; **P1/P2** reported only.

## A. User-visible internal leaks

Scan of every `st.*` display call. Exact strings (pre-fix) and disposition:

| File:line | Exact string | Verdict |
|---|---|---|
| `pages/07_Agentic_AI_Center.py:228` | `"Manual test checklist (live Groq / requires user key)"` + lines 230-236 naming `.streamlit/secrets.toml`, `GROQ_API_KEY`, `GROQ_MODEL`, agent task names, "debug output" | **P0 fixed** — expander removed |
| `pages/05_Prediction.py:102-105` | `"No precomputed benchmark found at \`docs/results.json\`..."`, `st.code("python scripts/benchmark_real_forecast.py --output docs/results.json")` | **P0 fixed** — friendly message, no path/command |
| `pages/05_Prediction.py:117` | `"Benchmark file: docs/results.json. Source: ..."` | **P0 fixed** — path removed |
| `pages/05_Prediction.py:389` | `"Forecasts use real simulator history only"` (shown in Real workspace too) | **P0 fixed** — source-agnostic wording |
| `src/services/groq_service.py:70-74` | `"Groq SDK is not installed..."`, `"AI unavailable: GROQ_API_KEY not configured..."`, `"GROQ_MODEL not configured in secrets/env..."` | **P0 fixed** — uniform friendly message |
| `src/services/groq_service.py:90` | `"AI unavailable: authentication failed. Check GROQ_API_KEY."` | **P0 fixed** |
| `pages/10_About_Help.py:48` | `"...integer MILP (\`scipy.optimize.milp\`, HiGHS) over PRB variables."` | **P0 fixed** — library/function name removed |
| `pages/10_About_Help.py:54` | `"Set \`GROQ_API_KEY\` and \`GROQ_MODEL\` in Streamlit secrets or environment..."` | **P0 fixed** |
| `pages/10_About_Help.py:85` | `"See \`data/samples/NOTICE.md\` and \`data/samples/SAMPLE_PROVENANCE.json\`..."` | **P0 fixed** — repo paths removed; dataset source filename kept for CC BY attribution |
| `src/ui/layout.py:72,119` | `f"Bundled real sample could not be loaded automatically: {err}"` | **P0 fixed** |
| `src/ui/real_data_wizard.py:66,351`; `pages/02:283,312,326`; `pages/04:216,218,220,222,235,265,267`; `pages/05:111`; `pages/06:232`; `pages/09:187`; `pages/07:75` | raw `str(e)` / `f"...{e}"` / `f"...{msg}"` in widgets | **P0 fixed** — friendly messages; `report_internal()` logs type + redacted detail server-side only |
| `src/ui/layout.py:29-37` | `"...current build slice..."`, `"**Planned scope (Blueprint):**"`, `"Status: not implemented. Tracked in TODO.md."` | P2 — `not_implemented()` is dead code (never called); remove on next cleanup |
| `pages/01:49,59`; `03:25,26`; `05:229`; `06:68,69`; `07:140,141` | `"Load Demo Scenario"` / `"demo scenario"` | P2 report — all are in simulated-only branches; see B for Real-mode caveat |
| `pages/07:62,164,169,181` | `"Agent"`, `"Run an agent workflow"`, `"Run Agent"` | Not a leak — product feature name |
| `pages/09:174` | `"Agent summaries are labeled AI-generated explanation..."` | Not a leak — honest attribution |

Validation-error bullets (`for e in ve.errors: st.write(f"- {e}")`) were deliberately **kept**: they are actionable domain validation messages (e.g. invalid slice values), not exceptions, paths, or internals.

## B. Real Data workspace review

All pages call `require_real_data_ready()`; the bundled CC BY sample auto-loads with SHA verification. Honest labels are centralized in `src/core/workspace.py` (`"Real recorded demand + modeled network response"`; badge `"REAL RECORDED DEMAND"`) and `src/ui/layout.py` warns about default calibration and "Not a real network". About page carries both DOIs (`10.1038/s41597-026-07723-0`, `10.5281/zenodo.17815388`) and CC BY 4.0.

| Page | With bundled sample | Misleading / issues | Attribution | Fixes |
|---|---|---|---|---|
| `01_Home` | Sim KPIs/charts; Real guard active | "generate real KPI results" (:101), "real charts" (:214) in sim context; "PRB Utilization" has no calibration caveat | badge + About | P1: reword "real" → "simulated"; P0 label fix already applied for forecast page only |
| `02_Network_Configuration` | Validated sim scenario builder | Header "no real 5G data" (:147) is clear; raw exception leaks fixed | badge | none P0 |
| `03_Network_Slicing` | Per-slice modeled KPIs | "real per-slice metrics" (:48); "Utilization" (:82) without calibration caveat; caption (:119) says modeled | badge | P1 reword |
| `04_Traffic_Analytics` | Recorded sample, mapping, calibration, replay, allowlisted open datasets | "real traffic analytics" (:97) in sim context; open-dataset captions are honest; "Load Demo" not shown in Real; some developer-ish text (:297, :365) | badge + license checkbox + both DOIs via About | P1 reword; P2 shorten internal notes |
| `05_Prediction` | Full recorded series (~1,344 steps/cell), 80/20 holdout, benchmark table | Fixed misleading "real simulator history only" (:389); benchmark path/command removed | badge + provenance caption + SHA | P0 done |
| `06_Resource_Optimization` | MILP from simulator/replayed state | "uses real simulator state" (:68) ambiguous; raw exceptions fixed | badge | P1 reword |
| `07_Agentic_AI_Center` | Deterministic tools + optional AI | `Load Demo Scenario` (:141) could appear when sim missing in Real; AI gate now off by default | badge | P1 hide demo control applied; P0 gate applied |
| `08_Simulation_Lab` | Replay of recorded demand | "KPI Trends (Real Simulation Output)" (:132), "measured per-seed simulator KPIs" (:255) — "measured" is simulator sampling, not network measurement | badge + replay caption | P1 reword |
| `09_Reports` | Exports stored results only | "real simulation results" (:38,:87), "real results only" — ambiguous phrase | badge + report provenance | P1 reword |
| `10_About_Help` | Attribution, glossary, help | Secret names and library name removed; attribution is accurate | both DOIs + CC BY + sample provenance | P0 done |
| Real Data wizard (`src/ui/real_data_wizard.py`) | Upload → map → clean → calibrate → activate | Raw exception displays and raw provenance dict fixed; calibration caveat present | human dataset card + expanders + provenance in exports | none P0 |
| Open datasets (`04`, `remote_sources.py`) | Allowlisted Zenodo sample, license confirmation | No free-text URL; SHA recorded; raw errors fixed | license name + DOI | P2: add explicit zip-ratio guard |

No chart is titled as a live/real network feed; every Real-mode banner states demand is recorded and KPIs are modeled. P0 label items were limited to the prediction page and the internal strings in A. P1 follow-up: simulator-only demo/seed/preset controls are now hidden in the Real workspace across pages 01-08 (AppTest regression on page 03).

## C. Function review

207 public functions found; 22 exceed 80 lines; 179 have no *direct* test by name (many are covered indirectly). Static name scan suggests unused: `state_manager.update_state`, `validators.validate_sim_config`, `bundled_sample.bundled_notice_path`, `remote_sources.list_zip_csv_members`, `simulation_service.get_data_source_info`, `data_replay.step_count`, `ui.layout.not_implemented` (verify before deletion). Duplicated logic: allocation solver imported by both experiment service and tool registry; scenario setup repeated in page 07; validation-error rendering repeated in pages 02/04/06. Silent `except: pass`-style handlers: 10 bare/`pass` handlers (mostly defensive fallbacks). No `st.cache_data`/`st.cache_resource` decorators.

Measured medians (5 runs, local venv, ms; "capped" DL = 1 epoch/5 steps):

| # | Function / operation | Median ms | Note |
|---|---|---:|---|
| 1 | `compare_models_on_series` on 8 cells | 10,547 | 4 models/cell; dominant cost; 2-4x on Cloud |
| 2 | `verify_bundled_sample` + `load_bundled_sample_payload` | 4,087 | SHA + CSV parse + mapping + calibration |
| 3 | `import torch` (first import) | 1,484 | absent on Cloud → DL fallback path |
| 4 | `run_multi_seed_experiment` (10 seeds) | 839 | non-predictive; predictive adds more |
| 5 | `import sklearn` (first import) | 832 | cold-start contributor |
| 6 | `predict_series` random_forest (199 rows) | 198 | per call, uncached across reruns |
| 7 | `import groq` (first import) | 143 | optional SDK |
| 8 | `run_strategy_comparison` (24 steps) | 106 | non-predictive |
| 9 | `predict_series` hist_gradient_boosting | 74 | |
| 10 | `detect_congestion_alerts` (96 steps) | 43 | rule-based; ML adds more |

Other measured: simulator 96 steps 37.5; replay 96 steps 36.1; `build_recorded_series_from_sample` 21.7; report build 40.7; report JSON/MD export 4.3/1.8; 2 MB CSV validation 8.0; MILP all cells 3.2 / single cell 1.1; baselines 0.9-1.9; GRU/TCN capped 16.7/15.4 (local torch present); synthetic zip build 0.1. Forecast cache is in-process with a key including series hash/data SHA, target, horizon, model, settings, window (`src/ml/traffic_predictor.py:208`).

## D. Load time and resources

| Metric | Local | Cloud Free estimate (2-4x) |
|---|---:|---|
| Cold `import app` (subprocess) | 1,067 ms | 2-4 s |
| First AppTest render, page 01 | 845 ms | 1.7-3.4 s |
| First render, pages 02-10 | 172-210 ms each | 0.35-0.85 s each |
| First switch to Real (auto-load sample) | ~4.1 s (sample verify/load/map) | 8-17 s |
| tracemalloc peak after load + replay + forecast | 0.8 MB Python heap (library RSS not captured; no psutil installed) | plan for 150-300 MB process RSS |
| Session state pickle (history + source info) | 28 KB | negligible |
| Rerun sites / cache decorators / fragments | 42 `st.rerun()` / 0 caches / 1 `st.fragment` (`08:330`) | each rerun recomputes history, KPIs, charts |
| Deploy footprint | ~10 MB repo; `data/cache/Dataset_01.zip` 8.3 MB, sample CSV 0.59 MB | well under Cloud limits but bloats deploy |
| Requirements | 8 pinned packages (Streamlit, pandas, numpy, plotly, scipy, scikit-learn, groq, pytest) | pytest unnecessary at runtime |

Risks: Real-mode first switch and page 05's 8-cell comparison are the slowest user paths and can approach Cloud's soft resource budget; no caching means repeated reruns re-read/re-hash the sample and refit models. Cloud log hints: watch for `MemoryError`/`Killed` or "Out of memory" (OOM), repeated "Starting..." / container restarts, and long `ScriptRunner` execution times after Real activation. No friendly loading spinner is shown for the ~4 s local / 8-17 s Cloud sample auto-load (P1 UX item). `st.fragment(run_every)` on page 08 adds periodic CPU even when idle (P2).

## E. Public-deployment risks

| # | Risk | Status |
|---|---|---|
| E1 | Groq quota abuse by anonymous visitors | **P0 fixed** — `ai_access_required=True` default in `AppSettings`; AI/LLM disabled unless `APP_ACCESS_CODE` secret is configured and entered in-session (`src/services/ai_access.py`, page 07 passes `groq=None` while locked). Deployer can opt out explicitly. Documented here and in About. AppTest verified: with a code configured the page shows one password input and "Unlock AI"; after the correct code the AI status appears with no exceptions. Per-session cap (20) and 12k prompt/8k response limits remain. |
| E2 | Upload/download surfaces | 2 MB / 5,000-row CSV cap; HTTPS + `zenodo.org` allowlist with redirect re-check; 12 MB remote download cap; SHA recorded. **P2**: no explicit zip decompression-ratio guard; CSV formula-injection escaping absent on export. |
| E3 | Cross-user forecast cache | Key includes data identity (series hash / data SHA) plus target/horizon/model/settings/window; no cross-user data seen. In-process only, reset on restart. |
| E4 | Error pages leaking paths | Raw exception/path displays fixed in A; Streamlit default exception traceback can still show source paths in the browser on an unhandled error — P2: add a top-level friendly error boundary. |
| E5 | Cold start / sleeping UX | App sleeps on free tier; first render shows no loading message — P1. |

## F. Deliverables and backlog

P0 commits (all on `dev`):
- `a4a3f64` remove user-facing internal text; add `src/ui/safe_messages.py`
- `501e78f` sanitize raw exception displays with server-side logging
- `0c288b4` gate AI features behind optional access code (safe default)
- `8cd8816` align existing benchmark test with safe provenance labels

Tests added: `tests/test_user_facing_safety.py` (4), `tests/test_ai_access_gate.py` (4). One existing assertion in `tests/test_prediction_real_recorded.py` was updated to check provenance labels instead of the now-removed `docs/results.json` path. Full suite after fixes: **248 passed in 118.16s** (baseline 240 passed in 138.16s). Docs updated: `TODO.md`, `CHANGELOG.md`, `AGENT_HANDOFF.md`.

| Priority | Item | Effort |
|---|---|---|
| P0 | Done: internal strings, raw exceptions, misleading prediction label, AI access gate | done |
| P1 | Done: label sweep (pages 01/03/04/06/07/08/09 + wizard), friendly first-load/sample progress, SHA-keyed sample cache, comparison cache keyed by workspace/data SHA/params, AI gate backoff. Real demo-control hiding also completed in §H for pages 01-08. | done |
| P1 | Add top-level error boundary; move pytest out of runtime requirements | 0.25 day |
| P2 | Remove dead `not_implemented` and other unused functions; split >80-line render functions; add zip-ratio guard and CSV injection escaping; review `st.fragment(run_every)` cost | 1-2 days |
| P2 | Add direct tests for the 179 untested-by-name functions; eliminate duplicated validation rendering | 1 day |

## G. P1 fixes verified on `dev` (2026-12-18)

Original audit measurements above are unchanged. New measurements below are local venv, `time.perf_counter`, same process/cache state noted explicitly.

| Path | Before | After | Notes |
|---|---:|---:|---|
| Sample-load breakdown (median of 3) | verify SHA 2.1 ms, read 0.6 ms, recorded-series 29.3 ms, slice-to-cap 20.0 ms, map 4,942.1 ms, calibration 2.4 ms | mapping unchanged on a cache miss; cached repeat 5 ms end-to-end | SHA verification stays outside the cache (~2 ms) so tampering is still detected. Mapping is ~99% of cold cost. |
| Bundled payload load (end-to-end) | 4,184 ms cold (audit's original 5-run median: 4,087 ms) | 5 ms warm repeat | `st.cache_data` keyed by verified sample SHA + seed + step cap. |
| All-cells comparison (8 cells) | 10,547 ms in the audit's original configuration; 30,186 ms cold with the current 4-model/full-recorded-series check | 10 ms warm repeat, identical rows | `st.cache_data` keyed by `(workspace, data SHA, params)`. Selected-cell comparison remains the default; full run requires an explicit button. |

Changes: 49 ambiguous Real-facing strings replaced with recorded-demand/modeled-output wording (`f75fa6e`); explicit progress for sample auto-load/wizard and a friendly first-load message plus caching (`4205069`); AI gate now combines constant-time compare with per-session failure/backoff state and never logs/echoes the code (`67f2750`). Tests: targeted 48 passed in 20.69 s; full suite **254 passed in 48.49 s** (baseline before P1: 248 passed in 130.12 s). No Groq key was read, printed, logged, or committed. Live Cloud/browser visual review remains manual.

## H. UI readability and 8-cell re-measurement (2026-12-18 follow-up)

### Data source card: exact before/after
Before, the Real "Data source" panel rendered a raw dict:

`st.write({"sample": prov.get("sample_file"), "rows": prov.get("sample_rows"), "cells": prov.get("sample_cells"), "time_range_utc": prov.get("sample_time_range_utc"), "data_descriptor_doi": src.get("data_descriptor_doi"), "zenodo_record_doi": src.get("zenodo_record_doi"), "license": src.get("license"), "citation": src.get("citation")})`

After, it renders:
- Title: `Slovak commercial mobile network counters (Zenodo 17815388)`
- Exact line: `Recorded demand from a commercial mobile network in Slovakia, 15-min counters`
- Metrics: `Rows` = `10,749`, `Sectors` = `8`, `Period (UTC)` = `2023-10-06 21:45 UTC → 2023-10-20 21:30 UTC`
- Badge: `:blue-badge[CC BY 4.0]`; clickable `doi:10.1038/s41597-026-07723-0` and `doi:10.5281/zenodo.17815388`
- Expanders: `How to cite`, `Technical details`

The full technical provenance (SHA-256, sample file, demand mapping, missing/unavailable/duplicate policies, timezone) is in `Technical details` and remains in the exported report unchanged.

### Raw UI dump sweep
All `pages/` and `src/ui/` `st.json` and dict/list `st.write`/`st.code` dumps were replaced with labeled tables, metrics, captions and curated preview rows. `tests/test_no_raw_ui_dumps.py` parses the AST of those directories and fails on `st.json` or dict/list first arguments to `st.write`/`st.code`/`st.text`; `ALLOWED_RAW_DUMPS` is deliberately empty. Validation-error bullets remain because they are actionable domain messages. Export/download buttons and import surfaces are inside expanders; full machine-readable data is available via download, not inline dumps.

### Real workspace controls
`real_workspace_active()` gates pages 01-08: Load Demo Scenario, seed, scenario presets, traffic-event presets and seed/simulation-only captions are hidden or replaced with recorded-demand/modeled-output wording in Real. The Simulated workspace keeps its original controls. `tests/test_real_ui_clean.py` verifies the Data source strings and the page 03 demo-control hiding; `tests/test_no_raw_ui_dumps.py`, `tests/test_real_ui_clean.py`, and `tests/test_real_data_wizard_ui.py` pass (3 + 3 tests; wizard suite 3 tests).

### Performance: measured, not refactored
Local venv, same process, `_FORECAST_CACHE` cleared before each run. Configuration: 8 cells; 1,343 steps/cell; models `last_value`, `moving_average`, `random_forest`, `hist_gradient_boosting`; `window=3`; `test_fraction=0.2`; `n_test=269`.

| Run | Cold ms |
|---|---:|
| 1 | 28,253 |
| 2 | 28,161 |
| 3 | 26,990 |
| Median | **28,161** |

The earlier 30.2 s check and this audit's original 10.5 s row are not identical configurations; the current check uses the full recorded series with tree models. Spread across the three runs is about 4%, so machine load is secondary to configuration. Proposal only: ship a precomputed mapped payload keyed by sample SHA plus provenance/settings hash, verify SHA and metadata at load, and fall back to current mapping on mismatch; this would remove roughly 4.9 s of cold mapping cost.

### Verification
Baseline was **254 passed in 47.37s** after the earlier flaky prediction smoke passed in isolation and did not recur. After UI/test changes: **257 passed in 45.98s**; `compileall` and `git diff --check` clean (CRLF warnings only). Code commits: `c0175b8` (UI), `1156952` (tests), plus docs. No Groq key was read, printed, logged, or committed.

## I. End-to-end optimizer evaluation on recorded demand (2026-12-20)

Scope: additive offline script only. The app's simulator, `evaluate_slice`, baselines and MILP optimizer were imported unchanged. Source is the SHA-256 verified bundled Zenodo 17815388 Dataset_01 NR sample (8 sectors); the full recorded series is used for forecasting, while the benchmark replays an identical held-out chronological tail for all five strategies.

Provenance in `docs/optimizer_results.json`: descriptor DOI `10.1038/s41597-026-07723-0`, record DOI `10.5281/zenodo.17815388`, sample SHA-256 `bb672f7d09d2cda03b9af8e34fe0f9522ad796fc6aad0f2253f752fd871f8494`, Python 3.12.10, numpy 2.4.3, pandas 3.1.1, scipy 1.17.1, scikit-learn 1.9.0, streamlit 1.67.0.

Protocol: 1,075 train steps and the last 192 holdout steps (recorded steps 1,152-1,343). Models are selected by validation within the train split only and refit on full train only; recursive forecasts append predictions, never test actuals. All paired differences are `strategy - Static` on the same day×sector clusters with a fixed seed and 400 bootstrap resamples.

Result honesty: gains are relative to the modeled simulator response on one operator's recorded demand. No live network was contacted; these are not field measurements. Details and every scenario are in `docs/OPTIMIZER_RESULTS.md`.

Verification for this phase: synthetic-fixture tests cover paired differences, bootstrap determinism and identical windows; the generated results schema is checked when present. Full suite after Phase 1: **261 passed in 47.51s** (baseline 257 passed in 63.49s). Outstanding P2 items from section F remain open: zip ratio/bomb guard, CSV export formula escaping, top-level error boundary, and Hypothesis/coverage hardening. A mapped-payload precompute remains proposal-only.

## J. Forecast external validity path (2026-12-20)

`data/cache/` contains only `Dataset_01.zip`; Dataset_02 NR 2100 is not cached. No second-dataset numbers were produced. The script path is complete and additive: `prepare_dataset02_nr2100_sample.py` requires `--accept-license`, streams CSV chunks, selects at most 8 sectors deterministically and writes a provenance file with the actual sample/ZIP SHA-256; `benchmark_real_forecast.py` verifies that SHA and caps evaluation at 8 cells; `compare_forecast_benchmarks.py` reports exact ranking changes and mean WAPE delta with an explicit ±5 pp reporting threshold. `docs/FORECAST_EXTERNAL_VALIDITY.md` is `NOT EVALUATED` and prints the exact preparation and benchmark commands. This is script-only; no app behavior changed.

## K. Test hardening (2026-12-20)

The flaky `test_prediction_page_smoke_and_forecast_interaction` was traced to redundant `Run 10 Steps` clicks on buttons inside a collapsed expander plus forecast-cache state leaking between tests. Both were fixed in test code only; no timeout was increased and no test was skipped. The smoke passed 5/5 isolated runs.

`requirements-dev.txt` adds Hypothesis and coverage.py without changing `requirements.txt`; `.coveragerc` scopes measurement to `src/`. Hypothesis properties verify allocator/config validator contracts, solver determinism and dominance, and formula escaping. Targeted tests exercise validators, ZIP helpers, agent tool comparison, infeasible solver fallback and prediction helpers with explicit contract assertions. Full suite under coverage: **279 passed in 84.62s**, total coverage **80%** (baseline 78%), 19 files complete. No coverage gaming or production-module rewrites were used.

## L. P2 security/robustness (2026-12-22)

- ZIP guard: `src/data/remote_sources.py` now validates ZIP members before reading (unsafe paths, >32 members, >64 MB declared uncompressed total/member, compression ratio >200). This is a guardrail for hostile archives; normal allowlisted samples remain readable.
- CSV formula injection: `src/services/report_service.py` prefixes spreadsheet-formula-leading string cells (`=`, `+`, `-`, `@`, tab, CR) before CSV export.
- Top-level error boundary: `src/ui/safe_messages.run_safely()` wraps `app.py` page execution, shows a generic user message, and logs redacted type/detail server-side only; Streamlit control-flow exceptions are re-raised.
- `compare_models_on_series` re-measured 3x in one process (8 cells, last_value/moving_average/random_forest/hist_gradient_boosting, full recorded series, 80/20, forecast cache cleared each run): **30886.6 / 27156.0 / 28029.5 ms** (median **28029.5 ms**). Same order as the 2026-12-18 measurement; no refactor performed.
- Proposal only (not implemented): precompute mapped payload keyed by sample SHA + provenance/settings hash, verify SHA/metadata at load, and fall back to current mapping on mismatch.

## M. Optimizer stress test (model-only, 2026-12-22)

- Added `--stress` mode to `scripts/benchmark_optimizer_real.py` (separate outputs `docs/optimizer_stress_results.json` / `docs/OPTIMIZER_STRESS_RESULTS.md`; default real-data outputs unchanged).
- Scenarios: recorded demand shape kept, eta rescaled so recorded peak demand hits 0.9/1.0/1.2 of capacity (PRB=100) and tighter PRB=50 at 1.0/1.2. Labeled as model stress on rescaled recorded demand, NOT measurements/observed congestion.
- Paired differences reported vs Static and vs Equal (95% bootstrap day×sector CIs). Main real-data result unchanged: near-idle default (~3.1% util), Static/Equal/Optimized equivalent within CIs; Rule-Based worse.
- Stress result (model-only): Static degrades as load rises (SLA ~0.17%→1.19%, unserved ~0.47%→2.55% across reported scenarios); Equal remains much lower. Optimized is slightly better than Equal on some SLA/unserved deltas but several 95% CIs cross 0; predictive can be marginally worse than Equal on unserved in some cases.
- Diagnosis (no optimizer code change): peak-demand representative decision evaluated under balanced/latency-heavy/reconfig-heavy/fairness-heavy profiles. At low load Equal is feasible and MILP objective changes are mainly imbalance/reconfig terms; under peak-binding stress allocations/objectives diverge and weights are sensitive. **Corrected claim (see §N):** under stress Equal and Optimized both beat Static with 95% CIs excluding 0, there is no stable difference between Optimized and Equal, and Optimized-predictive is slightly worse than Equal on unserved in S3; the earlier stress-centric claim was an overclaim.

## N. Optimizer honesty correction, baselines, p99 calibration & SIMULATED benchmark (2026-12-22)

- Code scope: additive changes only to `scripts/benchmark_optimizer_real.py`, `pages/09_Reports.py`, and `tests/`; no optimizer/simulator code, default calibration, or default real-data outputs (`docs/OPTIMIZER_RESULTS.md`, `docs/optimizer_results.json`) changed.
- Corrected overclaim in `docs/OPTIMIZER_STRESS_RESULTS.md` and the Reports offline expander: Supported result = Equal and Optimized both beat Static under stress (95% CIs excluding 0); no stable difference between Optimized and Equal (most 95% CIs vs Equal cross 0); Optimized-predictive slightly worse than Equal on unserved in S3 (+0.049 pp, 95% CI [0.007, 0.082]). Oracle-proportional is an upper-bound reference using true next-step demand, not deployable.
- Structural limitation: the recorded dataset has no slice labels; the 50/20/30 split is an assumption, so slice demands are perfectly correlated (fixed multiples of one aggregate series). The recorded benchmark cannot show benefit from moving PRBs between slices; slice-differentiated value must be studied on labeled SIMULATED presets.
- New baselines: `Proportional-reactive` (integer PRBs proportional to current demand within min/max) and `Oracle-proportional` (true next-step demand, upper bound) in `EXTENDED_STRATEGIES`; paired diffs vs Static and vs Equal reported for all 8 stress scenarios and 4 simulated scenarios.
- p99 calibration: S1–S5 max-peak (0.9/1.0/1.2 PRB100; 1.0/1.2 PRB50) mean PRB utilization 3.72/4.12/4.94/4.12/4.92%; P1–P3 p99-of-train (0.9/1.0/1.2 PRB100) 15.19/16.61/19.30%. Heavy-tail train per-(cell, step) aggregate demand: mean 0.89 Mbps, p99 6.34 Mbps, peak 28.17 Mbps; peak/mean = 31.70, p99/mean = 7.14, peak/p99 = 4.44.
- `SIMULATED (not real data)` benchmark (`--simulated`): 4 existing presets (mixed, eMBB surge, hotspot, URLLC spikes), 20 fixed seeds × 48 steps, causal one-step-lagged forecast for Optimized-predictive (no lookahead), paired 95% CIs vs Static/Equal/Proportional-reactive. Optimized helps in all 4 presets on SLA/unserved; "where Optimized does NOT help": none in these preset metrics. Results are modeled preset behavior only.
- Reports expander renders curated tables only (no raw dict dumps); tests added in `tests/test_optimizer_benchmark_real.py` (+9) and `tests/test_reports_offline_expander.py` (+2). Full suite: **294 passed in 54.05s** (baseline 283 passed).

Remaining P2 items: remove dead `not_implemented`/unused functions, move pytest out of runtime requirements, and split >80-line render functions. No Groq key was read, printed, logged, or committed.
