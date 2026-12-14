# S5G-RMS - Smart 5G Network Resource Management System (Simulation)

[![Tests](https://github.com/Mshabrawy-m/S5G-RMS/actions/workflows/tests.yml/badge.svg)](https://github.com/Mshabrawy-m/S5G-RMS/actions/workflows/tests.yml)

Software-only graduation project that simulates 5G-inspired network slicing and PRB (Physical Resource Block) allocation decisions. **No real 5G network, no hardware, no live operator data.**

## What it does
- Configurable 5G-inspired simulator (cells/slices/traffic/events, deterministic seed).
- Monitoring with rule-based congestion/SLA alerts (optional ML anomaly when enough history).
- Traffic demand forecasting: Simulated workspace uses simulator history; Real Data workspace uses the **full recorded series** (chronological holdout, baselines + ML/DL, no leakage).
- Constraint-aware PRB optimization (Static/Equal/Rule-Based/MILP) with deterministic validation.
- Optional Groq agentic workflow (explanation/orchestration only; no KPI/allocation invention; human approval before apply).
- Strategy comparison and multi-seed experiments (same conditions) with CSV/JSON/Markdown reports.

## Requirements
- **Python 3.12 is the recommended runtime** (measured in the project venv with Python 3.12.10 and optional CPU torch installed: full suite **236 passed, 0 failed, 0 skipped (119.30s)**).
- **Python 3.14 is also supported** by the pinned dependencies. Measured on CPython 3.14.3 with `requirements.txt` only: **221 passed, 1 skipped** (the optional torch DL test module is skipped because `requirements.txt` intentionally excludes torch). A fresh remote clone on Python 3.12.10 with `requirements.txt` only measured the same **221 passed, 1 skipped**. CI runs both 3.12 and 3.14, and both must pass.
- `runtime.txt` is informational (`python-3.12`). For **Streamlit Community Cloud, select Python 3.12 in Advanced settings** (recommended). If you choose 3.14, keep the pinned `requirements.txt`.
- See `requirements.txt` for pinned compatible dependencies.

## Install
```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## Run
```bash
streamlit run app.py
```

## Test
```bash
python -m pytest -q
```

## Project structure
```text
app.py                  # Streamlit entry/navigation
pages/                  # UI pages (Overview, Config, Slices, Analytics, Prediction, Optimizer, AI, Lab, Reports, About)
src/
  config/               # settings, presets, config import/export
  core/                 # schemas, validators, exceptions, state manager
  simulation/           # deterministic simulator, traffic, KPIs, presets, adapter
  data/                 # demo data, CSV validator/loader
  ml/                   # baselines, predictor, evaluation, congestion detector
  optimization/         # baselines, MILP solver, validator, models
  agents/               # tool registry + workflows (Groq optional)
  services/             # simulation/experiment/report/groq services
  ui/                   # layout/theme/help text
tests/                  # pytest + Streamlit AppTest tests
docs/results.json       # precomputed offline forecast benchmark (read-only UI display)
scripts/benchmark_real_forecast.py  # regenerates docs/results.json locally
data/examples/          # example CSV schema
```

## Configuration / secrets (names only)
No secrets required for core simulation/optimization/prediction/reporting.

Optional Groq AI (AI Control Center):
- `GROQ_API_KEY` — Groq API key (secret)
- `GROQ_MODEL` — supported Groq model ID

Local: copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill values (file is gitignored). Do not commit secrets.

## Streamlit Community Cloud deployment (when you decide)
1. Push the repo to GitHub (no secrets committed).
2. In Streamlit Community Cloud, create app from `app.py`.
3. In **Advanced settings**, choose **Python 3.12** (recommended). Do not rely on the platform default.
4. Set app secrets (names only): `GROQ_API_KEY`, `GROQ_MODEL` (optional; core works without them).
5. Deploy. If Groq is unavailable, the app should still run in deterministic fallback mode.

## Limitations
- Simulation-only; simplified modeled profiles; not real 5G/3GPP/RF/operator data.
- ML/optimization results depend on model assumptions and simulated data.
- Groq LLM is optional and cannot compute/apply allocations or KPIs.

## Troubleshooting
- **AI unavailable:** set valid `GROQ_API_KEY` and `GROQ_MODEL`, or use deterministic mode (core features still work).
- **Invalid config/import:** read the actionable validation message; fix the field or use a preset.
- **Empty charts/tables:** run simulation steps / generate comparison first.
- **Tests fail after env change:** reinstall with `pip install -r requirements.txt` in a clean venv.

## Real Data Mode (Slice 8)

S5G-RMS can run its pipeline on **recorded traffic-demand data** in addition to synthetic traffic.

### Bundled real recorded sample (works out of the box)
The **Real Data** workspace auto-loads a small deterministic bundled sample on first use (no manual download/mapping). It is recorded demand input only.

- **File:** `data/samples/zenodo17815388_dataset01_nr_sample.csv` (SHA-256 verified before load).
- **Source:** Zenodo record 17815388 / DOI `10.5281/zenodo.17815388`, file `Dataset_01.zip` / `Dataset_01_NR_1800.csv` (Dataset_01 NR 1800 MHz, 15-minute counters).
- **Data Descriptor:** Lehoczky et al., *Performance Management Counters from Live 5G, 4G and 2G Radio Access Network*, Scientific Data (2026), DOI `10.1038/s41597-026-07723-0`.
- **License:** CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Attribution required. The bundled file is a **modified subset** (selected sectors + contiguous time window; mapping-needed columns only; UTC timestamps; anonymised IDs preserved as provided; no imputation/synthetic values). See `data/samples/NOTICE.md` and `data/samples/SAMPLE_PROVENANCE.json`.
- **Default calibration (explicit, visible in UI):** target peak utilization 0.75, assumed 100 PRBs/cell, spectral efficiency adjusted; demand **magnitude rescaled**, demand **shape preserved**. Not a real congestion measurement. Change it in Network Configuration / Real Data Mode.
- The **full dataset** can still be downloaded from **Traffic Analytics -> Open datasets (recorded)** (allowlisted, license confirmation required).

S5G-RMS can also run its pipeline on **user-provided traffic-demand CSVs**.

**Honesty / limits (non-negotiable):**
- User-provided data supplies **DEMAND only**.
- Latency, SLA status, PRB capacity, throughput service, and KPIs remain **simulated/modeled** by the deterministic simulator (C = x * eta / modeled latency model).
- The system **does not** claim real 5G network measurements and **does not** control a real network.
- Uploaded/downloaded data is used **session-only** (not persisted). Only the small attributed bundled sample above is committed. No secrets or raw rows are sent to the LLM; only aggregated/capped/labeled summaries may be used by agent tools.

**How to use:**
1. Open **Traffic Analytics** → *Real Data Mode (User-Provided Demand)*.
2. Upload a CSV and map columns (timestamp, cell_id, demand; slice_type optional).
3. Choose unit conversion (Mbps or volume-per-interval → Mbps), timezone handling, resampling, and missing-data policy (
eject / interpolate_short_gaps / drop).
4. Review the quality report (gaps, duplicates, outliers flagged but not removed, formula-cell sanitization).
5. Review capacity calibration suggestion (explicit assumption) and confirm before applying.
6. Click **Use as simulation traffic**. The Overview/Prediction/Optimizer/Agents/Reports pages show a visible **User-provided data** badge.

**Supported mapping options:** timestamp/cell_id/demand required; optional slice_type. If slice_type is missing, you must set an explicit split ratio across eMBB/URLLC/mMTC (labeled assumption, not measured). Missing-data policies are explicit; interpolated values are counted/flagged in provenance. Outliers are flagged (robust z-score), never silently removed. Hostile/formula CSV cells (=, +, -, @) are sanitized.

**Provenance recorded/exported:** dataset name/source/license (user-declared), SHA-256, row count, time range, column mapping, unit conversion, resampling, missing-data policy/counts, outlier count, assumptions (slice split/calibration), replay policy. Included in JSON/Markdown report exports and shown in UI.

### Prediction on the full recorded series (Real Data workspace)
- **Prediction no longer depends on replay progress.** In Real mode, `pages/05_Prediction.py` builds each cell/aggregate series from the full recorded data payload (bundled sample: 1,344 timestamps per sector) instead of the ~10 replayed steps. Simulated mode is unchanged (history-based, with its original "Run more simulation steps" guidance).
- User picks a cell / slice / ALL SLICES aggregate. The UI shows the series source (`recorded data`), `n_test`, train/test step periods and the selected chronological split.
- Backtest uses a chronological train/test split (**default 80/20**, configurable on the page). All models share the same split, `n_test`, and one-step walk-forward evaluation via `compare_models_on_series`; scalers/models are fit on the train part only. Forecast horizon is capped by settings.
- Comparisons with `n_test < prediction_min_test_points` (default **20**, documented in `src/config/settings.py`) are still shown but carry a prominent **"Too few test points ... not meaningful"** warning. Fallback rows are labeled. MAPE is skipped and shown as `n/a (near-zero actuals)` when actuals are zero/tiny relative to the series median; **WAPE** (`sum|err| / sum|actual|`) is the scale-safe percentage metric reported for every evaluated model (prefer WAPE/MAE/RMSE).
- Baselines include `last_value`, `moving_average` and `seasonal_naive` (same time previous day = lag 96 at 15-min steps; optional lag 672 documented in settings). Seasonal naive is compared on the same holdout and `n_test` as every other model; no silent fallback.
- If the recorded series is genuinely too short, a clear insufficient-data message is shown and no synthetic traffic is generated.

### Offline benchmark for deployments without PyTorch
- When PyTorch is unavailable, the Prediction page shows: *"Deep-learning models are not available in this deployment (PyTorch not installed). Results below marked 'offline' were computed locally."*
- A clearly labeled **read-only** section displays `docs/results.json` when present: source, generation date, dataset provenance (Zenodo DOIs, sample SHA-256, CSV path/hash), `n_cells`, `n_test`, model table (MAE/RMSE/WAPE with mean and spread across cells), and disclaimers: one operator/dataset, recorded demand only (KPIs/latency/capacity modeled), no claim of DL superiority. MAPE is `null` where the near-zero guard skips it.
- If the file is absent, the page says so and prints `python scripts/benchmark_real_forecast.py --csv data/samples/zenodo17815388_dataset01_nr_sample.csv --output docs/results.json`. No numbers are fabricated. The `--csv` path is SHA-256 verified against `SAMPLE_PROVENANCE.json` before any metric is computed.

## Open Datasets + Live Replay (Slice 9)

**Honesty / limits (non-negotiable):**
- "Live Replay" means **replay of recorded data (not a live network feed)**. No public live per-cell 5G feed is used.
- Open dataset values are **recorded demand/counter inputs only**. Latency/SLA/PRB capacity/KPIs remain **simulated/modeled**.
- The app does **not** claim real operator-network measurements and does **not** control a real network.

**Verified allowlisted source (registry, no free-text URLs):**
- Dataset: *Performance Management Counters from Live 5G, 4G and 2G Radio Access Network* (Lehoczk? et al., Scientific Data, 2026). Data Descriptor DOI: 10.1038/s41597-026-07723-0.
- Zenodo record: 17815388 / DOI: 10.5281/zenodo.17815388. License: CC BY 4.0 (user must confirm before use).
- In-app enabled file (size-capped): `Dataset_01.zip` (8,333,223 bytes, verified) containing `Dataset_01_LTE_2100.csv` and `Dataset_01_NR_1800.csv` (15-minute PM counters). Dataset_02/03 are not enabled for in-app fetch due size caps.

**Safety controls:** HTTPS-only; allowlisted domain (`zenodo.org`); DNS private/reserved IP block; redirect-to-non-allowlisted-domain block; timeout; max download bytes (12 MB); streamed/chunked read; max rows/cells caps; content-type check; no auth/secrets; SHA-256 recorded; session/temp cache only (not committed). CSV formula cells sanitized.

**How to use:**
1. Open **Traffic Analytics** -> **Open datasets (recorded)**.
2. Review dataset/license/citation/columns and confirm license/citation.
3. Download allowlisted dataset (bounded). Select sample cells (max 10) and row/time window before processing.
4. Map columns into the existing demand pipeline (explicit unit conversion). PRB/load counters are not treated as Mbps demand unless explicitly chosen.
5. Review quality report/calibration, then activate Real Data Mode.
6. Open **Simulation Lab** -> **Live Replay (Recorded Data)**: Play/Pause/Step, speed, hard auto-step cap.

**Manual verification checklist (unverified in this environment):**
- [ ] Real Zenodo download works with internet access (unverified, needs user + internet).
- [ ] License confirmation gate blocks download until checked.
- [ ] Sampled load/mapping/quality report displays for selected cells/window.
- [ ] Replay controls step deterministically and auto-step cap stops playback.
- [ ] Export includes dataset URL/license/citation/SHA-256/sample selection/provenance.
- [ ] Offline/blocked-domain/oversize/schema-mismatch errors are shown safely.

## Deep Learning (Slice 10, optional)

DL forecasters (GRU/TCN) are **candidates, not assumed better** than baselines/tree (including seasonal naive). They are compared on the same chronological split/horizon/metrics (MAE/RMSE/WAPE; MAPE only when actuals are safely scaled).

- Core app works without PyTorch.
- Optional install: `pip install -r requirements-dl.txt` (CPU torch; tested with `torch==2.10.0` on Python 3.12/Windows).
- UI: Prediction page -> select GRU/TCN, optional capped "Train now" budget, "Load pretrained" artifact directory, "Compare models (same split)".
- Offline training CLI: `python scripts/train_dl.py --mapped-csv <mapped.csv> --cell-id <CELL> --model gru --out artifacts/gru_example`
- Artifact safety: saves `weights.pt` (state_dict) + `metadata.json` (arch/hparams/seeds/versions/data SHA-256/split/metrics). Loads with `torch.load(..., weights_only=True)`; strict schema/shape validation; non-`.pt`/tampered/mismatched artifacts rejected. No arbitrary pickle objects.
- Limits: CPU-only, capped epochs/seconds/rows/params; residual-based validation range (not confidence); no tuning on test period; if torch missing/fails, app falls back to baseline with a labeled reason.

## Two Workspaces (Slice 11, core)

The app has two isolated workspaces (sidebar switcher):

- **Simulated**: fully simulated (synthetic demand + modeled network response). Default behavior unchanged.
- **Real Data**: real **recorded** demand only (user upload / allowlisted open dataset) + modeled network response. **Not a real network.** Latency/SLA/PRB capacity/KPIs remain modeled. No synthetic traffic is generated in this workspace when no recorded data is loaded.

Switching workspaces preserves both states. Reports/exports carry workspace + honest label + data provenance.
