"""About & Help page - S5G-RMS."""
from __future__ import annotations

import streamlit as st

from src.ui.help_text import ASSUMPTIONS, GLOSSARY, LIMITATIONS
from src.ui.layout import page_header, require_real_data_ready, setup_page

setup_page("About & Help")
if not require_real_data_ready():
    st.stop()
page_header("About & Help", "Project purpose, simulation boundaries, and key terms.")

st.markdown(
    """
### What this application is
**S5G-RMS** (Smart 5G Network Resource Management System) is a software-only, Streamlit-based
simulation platform for studying 5G-inspired resource allocation. It models cells, slices,
traffic demand, PRB allocation, and KPI outcomes inside a deterministic Python simulator.

### What this application is not
- Not a real 5G network.
- Not connected to live RAN/O-RAN, 5G Core, base stations, SIM cards, or IoT hardware.
- Not a source of real operator measurements.
- Not a claim of 3GPP compliance or production telecom performance.

### Simulated service slices (simplified modeled profiles)
- **eMBB (Enhanced Mobile Broadband):** high data-rate services (e.g., video/fast internet). Emphasizes throughput.
- **URLLC (Ultra-Reliable Low-Latency Communications):** time-critical services. Emphasizes low latency/reliability.
- **mMTC (Massive Machine-Type Communications):** many IoT-like devices with modest per-device demand. Emphasizes scale/efficiency.

### How it works (workflow)
1. **Configure** a scenario (cells/slices/PRBs/traffic/seed) or load a preset.
2. **Simulate** traffic and compute KPIs (deterministic).
3. **Monitor** alerts and SLA status (rule-based; optional ML anomaly when enough history).
4. **Predict** near-term demand (baselines/ML) from simulation history only.
5. **Optimize** PRB allocation (Static/Equal/Rule-Based/MILP) with deterministic validation.
6. **Agentic AI (optional)** orchestrates tool calls via Groq; LLM explains tool results only and cannot apply changes without human approval.
7. **Compare/Report** strategies on same conditions and export CSV/JSON/Markdown.

### How to run a reproducible experiment
- Use a named preset/scenario and record the **seed** and **steps**.
- Compare strategies on the **same scenario/seed/initial conditions**.
- For robustness, run the multi-seed experiment (capped) and report mean/std/min/max.
- Export the report JSON/CSV/Markdown; it includes reproducibility metadata, assumptions, and limitations.

### Optimizer assumptions (simulation-only)
- The optimizer uses a constraint-aware integer MILP (`scipy.optimize.milp`, HiGHS) over PRB variables.
- Hard constraints: integer PRBs, per-slice min/max, per-cell budget, optional URLLC reservation, optional max change. Infeasible proposals are rejected; previous allocation is kept.
- Objective is a weighted linearized sum (unserved demand + latency/load proxy + imbalance + reconfiguration). Latency is a PRB-sufficiency proxy.
- Same inputs/config/seed/demands => same optimizer result.

### Safety & Groq (optional)
- Set `GROQ_API_KEY` and `GROQ_MODEL` in Streamlit secrets or environment (names only; never commit values).
- Core app works with no Groq key (AI unavailable/fallback shown as text).
- LLM never invents/computes/applies allocations or KPIs; mutating apply requires human approval + deterministic validation.
"""
)

st.subheader("Glossary")
for k, v in GLOSSARY.items():
    st.markdown(f"- **{k}:** {v}")

st.subheader("Assumptions")
for a in ASSUMPTIONS:
    st.markdown(f"- {a}")

st.subheader("Limitations")
for a in LIMITATIONS:
    st.markdown(f"- {a}")

st.subheader("Bundled real recorded-demand sample (attribution)")
st.markdown(
    """
The Real Data workspace includes a small deterministic bundled sample derived from:

- **Data Descriptor:** Lehoczky P., Turcsany M., Krajcovicova L., Zatroch F., Kajan M., Galinski M.
  *Performance Management Counters from Live 5G, 4G and 2G Radio Access Network.* Scientific Data (2026).
  https://doi.org/10.1038/s41597-026-07723-0
- **Dataset:** Zenodo record 17815388, version v1. https://doi.org/10.5281/zenodo.17815388
- **License:** CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/). Attribution required.

**What the sample is:** a modified subset (selected sectors/time window; mapping-needed columns only) of
`Dataset_01.zip / Dataset_01_NR_1800.csv`. Anonymised IDs preserved as provided; timestamps UTC; no imputation/synthetic values added.
See `data/samples/NOTICE.md` and `data/samples/SAMPLE_PROVENANCE.json` for exact provenance/SHA-256.

**Honest use:** recorded demand input only. Not a live network feed, not real operator control.
Latency/SLA/PRB capacity/KPIs in S5G-RMS remain modeled. The full dataset can still be downloaded
from Traffic Analytics -> Open datasets (allowlisted, license confirmation required).
"""
)

st.caption("Simulation-only. No real network actions are performed.")
