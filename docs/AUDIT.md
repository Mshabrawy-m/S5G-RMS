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
| `07_Agentic_AI_Center` | Deterministic tools + optional AI | `Load Demo Scenario` (:141) can appear when sim missing in Real; AI gate now off by default | badge | P1: hide demo control in Real; P0 gate applied |
| `08_Simulation_Lab` | Replay of recorded demand | "KPI Trends (Real Simulation Output)" (:132), "measured per-seed simulator KPIs" (:255) — "measured" is simulator sampling, not network measurement | badge + replay caption | P1 reword |
| `09_Reports` | Exports stored results only | "real simulation results" (:38,:87), "real results only" — ambiguous phrase | badge + report provenance | P1 reword |
| `10_About_Help` | Attribution, glossary, help | Secret names and library name removed; attribution is accurate | both DOIs + CC BY + sample provenance | P0 done |
| Real Data wizard (`src/ui/real_data_wizard.py`) | Upload → map → clean → calibrate → activate | Raw exception displays fixed; calibration caveat present | provenance in UI | none P0 |
| Open datasets (`04`, `remote_sources.py`) | Allowlisted Zenodo sample, license confirmation | No free-text URL; SHA recorded; raw errors fixed | license name + DOI | P2: add explicit zip-ratio guard |

No chart is titled as a live/real network feed; every Real-mode banner states demand is recorded and KPIs are modeled. P0 label items were limited to the prediction page and the internal strings in A.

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
| P1 | Done: label sweep (pages 01/03/04/06/07/08/09 + wizard), friendly first-load/sample progress, SHA-keyed sample cache, comparison cache keyed by workspace/data SHA/params, AI gate backoff. Still open: hide demo control in Real AI Center (outside this session's scope). | done / 1 item open |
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

Changes: 49 ambiguous Real-facing strings replaced with recorded-demand/modeled-output wording (`f75fa6e`); explicit progress for sample auto-load/wizard and a friendly first-load message plus caching (`4205069`); AI gate now combines constant-time compare with per-session failure/backoff state and never logs/echoes the code (`67f2750`). Tests: targeted 48 passed in 20.69 s; full suite **254 passed in 48.49 s** (baseline before P1: 248 passed in 130.12 s). No Groq key was read, printed, logged, or committed. Still manual/unverified: Real AI Center demo-control hiding and live Cloud/browser visual review.
