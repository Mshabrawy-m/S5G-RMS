# Optimizer stress test on rescaled recorded demand (offline, model-only)

Generated: 2026-12-22T11:03:59.383760+00:00 · status: **complete**

> STRESS TEST (model-only): scenarios use the same recorded demand shape but rescale modeled capacity so recorded peak demand hits the stated load ratio. These are NOT field measurements, NOT observed congestion, and NOT real-network overload events.

## Key finding

Diagnosis uses the peak-demand test step (same recorded demand shape; capacity rescaled by eta). At low load (aggregate peak demand/capacity=0.077; per-cell peak is calibrated to 0.75 by construction) the Equal split is feasible with near-zero unserved/latency penalty; the MILP can only trade small imbalance/reconfig terms, so Equal and Optimized are effectively equivalent (and CIs cross 0 in the main results). At stress (aggregate peak demand/capacity=0.124; per-cell peak calibrated to 1.20) capacity becomes binding at peaks; the optimizer moves PRBs away from Equal on some slices and weight profiles produce different objectives (True), showing weight sensitivity when binding. Scenario-level results show Static degrades under stress while Equal/Optimized remain close; Optimized is slightly better than Equal on some SLA/unserved deltas but several 95% CIs cross 0. Honest claim: under low load a simple equal split suffices; optimizer matters mainly under stress/overload (model-only rescaled recorded demand, not a field measurement).

## Stress scenarios (paired differences)

### Differences vs Static (strategy - Static)

| Scenario | Strategy | Metric | Delta | 95% CI |
|---|---|---|---|---|
| stress load_ratio=0.90 / PRB=100 / 50/20/30 | Equal | sla_violation_rate | -0.13pp | [-0.239, -0.022] |
| stress load_ratio=0.90 / PRB=100 / 50/20/30 | Equal | unserved_demand_pct | -0.47pp | [-0.862, -0.017] |
| stress load_ratio=0.90 / PRB=100 / 50/20/30 | Rule-Based | sla_violation_rate | 0.26pp | [0.022, 0.477] |
| stress load_ratio=0.90 / PRB=100 / 50/20/30 | Rule-Based | unserved_demand_pct | -0.28pp | [-0.441, -0.017] |
| stress load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-reactive | sla_violation_rate | -0.17pp | [-0.304, -0.043] |
| stress load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -0.47pp | [-0.810, -0.017] |
| stress load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-predictive | sla_violation_rate | -0.13pp | [-0.239, -0.022] |
| stress load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-predictive | unserved_demand_pct | -0.45pp | [-0.768, -0.008] |
| stress load_ratio=1.00 / PRB=100 / 50/20/30 | Equal | sla_violation_rate | -0.20pp | [-0.369, -0.065] |
| stress load_ratio=1.00 / PRB=100 / 50/20/30 | Equal | unserved_demand_pct | -0.58pp | [-0.945, -0.051] |
| stress load_ratio=1.00 / PRB=100 / 50/20/30 | Rule-Based | sla_violation_rate | 0.22pp | [0.065, 0.369] |
| stress load_ratio=1.00 / PRB=100 / 50/20/30 | Rule-Based | unserved_demand_pct | -0.32pp | [-0.477, -0.029] |
| stress load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-reactive | sla_violation_rate | -0.26pp | [-0.477, -0.087] |
| stress load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -0.61pp | [-1.088, -0.077] |
| stress load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-predictive | sla_violation_rate | -0.22pp | [-0.391, -0.065] |
| stress load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-predictive | unserved_demand_pct | -0.51pp | [-0.813, -0.030] |
| stress load_ratio=1.20 / PRB=100 / 50/20/30 | Equal | sla_violation_rate | -0.41pp | [-0.738, -0.152] |
| stress load_ratio=1.20 / PRB=100 / 50/20/30 | Equal | unserved_demand_pct | -0.83pp | [-1.149, -0.196] |
| stress load_ratio=1.20 / PRB=100 / 50/20/30 | Rule-Based | sla_violation_rate | 0.20pp | [-0.022, 0.456] |
| stress load_ratio=1.20 / PRB=100 / 50/20/30 | Rule-Based | unserved_demand_pct | -0.52pp | [-0.691, -0.110] |
| stress load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-reactive | sla_violation_rate | -0.48pp | [-0.803, -0.195] |
| stress load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -0.95pp | [-1.483, -0.165] |
| stress load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-predictive | sla_violation_rate | -0.43pp | [-0.717, -0.174] |
| stress load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-predictive | unserved_demand_pct | -0.78pp | [-1.029, -0.134] |
| stress load_ratio=1.00 / PRB=50 / 50/20/30 | Equal | sla_violation_rate | -0.72pp | [-1.302, -0.282] |
| stress load_ratio=1.00 / PRB=50 / 50/20/30 | Equal | unserved_demand_pct | -1.65pp | [-2.368, -0.433] |
| stress load_ratio=1.00 / PRB=50 / 50/20/30 | Rule-Based | sla_violation_rate | -0.35pp | [-0.694, -0.065] |
| stress load_ratio=1.00 / PRB=50 / 50/20/30 | Rule-Based | unserved_demand_pct | -1.58pp | [-2.160, -0.349] |
| stress load_ratio=1.00 / PRB=50 / 50/20/30 | Optimized-reactive | sla_violation_rate | -0.78pp | [-1.368, -0.326] |
| stress load_ratio=1.00 / PRB=50 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -1.70pp | [-2.439, -0.321] |
| stress load_ratio=1.00 / PRB=50 / 50/20/30 | Optimized-predictive | sla_violation_rate | -0.74pp | [-1.259, -0.347] |
| stress load_ratio=1.00 / PRB=50 / 50/20/30 | Optimized-predictive | unserved_demand_pct | -1.60pp | [-2.358, -0.408] |
| stress load_ratio=1.20 / PRB=50 / 50/20/30 | Equal | sla_violation_rate | -1.09pp | [-1.715, -0.499] |
| stress load_ratio=1.20 / PRB=50 / 50/20/30 | Equal | unserved_demand_pct | -2.37pp | [-2.816, -0.734] |
| stress load_ratio=1.20 / PRB=50 / 50/20/30 | Rule-Based | sla_violation_rate | -0.61pp | [-1.216, -0.174] |
| stress load_ratio=1.20 / PRB=50 / 50/20/30 | Rule-Based | unserved_demand_pct | -2.17pp | [-2.622, -0.640] |
| stress load_ratio=1.20 / PRB=50 / 50/20/30 | Optimized-reactive | sla_violation_rate | -1.13pp | [-1.867, -0.456] |
| stress load_ratio=1.20 / PRB=50 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -2.55pp | [-3.464, -0.631] |
| stress load_ratio=1.20 / PRB=50 / 50/20/30 | Optimized-predictive | sla_violation_rate | -1.11pp | [-1.780, -0.520] |
| stress load_ratio=1.20 / PRB=50 / 50/20/30 | Optimized-predictive | unserved_demand_pct | -2.34pp | [-2.965, -0.669] |

### Differences vs Equal (strategy - Equal)

| Scenario | Strategy | Metric | Delta | 95% CI |
|---|---|---|---|---|
| stress load_ratio=0.90 / PRB=100 / 50/20/30 | Static | sla_violation_rate | 0.13pp | [0.022, 0.260] |
| stress load_ratio=0.90 / PRB=100 / 50/20/30 | Static | unserved_demand_pct | 0.47pp | [0.038, 0.825] |
| stress load_ratio=0.90 / PRB=100 / 50/20/30 | Rule-Based | sla_violation_rate | 0.39pp | [0.239, 0.586] |
| stress load_ratio=0.90 / PRB=100 / 50/20/30 | Rule-Based | unserved_demand_pct | 0.19pp | [0.000, 0.437] |
| stress load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-reactive | sla_violation_rate | -0.04pp | [-0.109, 0.000] |
| stress load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-reactive | unserved_demand_pct | 0.00pp | [0.000, 0.000] |
| stress load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-predictive | sla_violation_rate | 0.00pp | [0.000, 0.000] |
| stress load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-predictive | unserved_demand_pct | 0.02pp | [0.000, 0.076] |
| stress load_ratio=1.00 / PRB=100 / 50/20/30 | Static | sla_violation_rate | 0.20pp | [0.065, 0.369] |
| stress load_ratio=1.00 / PRB=100 / 50/20/30 | Static | unserved_demand_pct | 0.58pp | [0.051, 1.066] |
| stress load_ratio=1.00 / PRB=100 / 50/20/30 | Rule-Based | sla_violation_rate | 0.41pp | [0.282, 0.586] |
| stress load_ratio=1.00 / PRB=100 / 50/20/30 | Rule-Based | unserved_demand_pct | 0.26pp | [0.000, 0.584] |
| stress load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-reactive | sla_violation_rate | -0.07pp | [-0.152, 0.000] |
| stress load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -0.03pp | [-0.082, 0.000] |
| stress load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-predictive | sla_violation_rate | -0.02pp | [-0.066, 0.000] |
| stress load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-predictive | unserved_demand_pct | 0.06pp | [0.000, 0.155] |
| stress load_ratio=1.20 / PRB=100 / 50/20/30 | Static | sla_violation_rate | 0.41pp | [0.151, 0.694] |
| stress load_ratio=1.20 / PRB=100 / 50/20/30 | Static | unserved_demand_pct | 0.83pp | [0.172, 1.074] |
| stress load_ratio=1.20 / PRB=100 / 50/20/30 | Rule-Based | sla_violation_rate | 0.61pp | [0.412, 0.825] |
| stress load_ratio=1.20 / PRB=100 / 50/20/30 | Rule-Based | unserved_demand_pct | 0.31pp | [0.020, 0.488] |
| stress load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-reactive | sla_violation_rate | -0.07pp | [-0.130, 0.000] |
| stress load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -0.12pp | [-0.304, 0.000] |
| stress load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-predictive | sla_violation_rate | -0.02pp | [-0.065, 0.000] |
| stress load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-predictive | unserved_demand_pct | 0.05pp | [0.007, 0.082] |
| stress load_ratio=1.00 / PRB=50 / 50/20/30 | Static | sla_violation_rate | 0.72pp | [0.239, 1.238] |
| stress load_ratio=1.00 / PRB=50 / 50/20/30 | Static | unserved_demand_pct | 1.65pp | [0.349, 2.331] |
| stress load_ratio=1.00 / PRB=50 / 50/20/30 | Rule-Based | sla_violation_rate | 0.37pp | [0.108, 0.673] |
| stress load_ratio=1.00 / PRB=50 / 50/20/30 | Rule-Based | unserved_demand_pct | 0.06pp | [0.000, 0.163] |
| stress load_ratio=1.00 / PRB=50 / 50/20/30 | Optimized-reactive | sla_violation_rate | -0.07pp | [-0.174, 0.000] |
| stress load_ratio=1.00 / PRB=50 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -0.05pp | [-0.141, 0.000] |
| stress load_ratio=1.00 / PRB=50 / 50/20/30 | Optimized-predictive | sla_violation_rate | -0.02pp | [-0.065, 0.000] |
| stress load_ratio=1.00 / PRB=50 / 50/20/30 | Optimized-predictive | unserved_demand_pct | 0.04pp | [0.000, 0.094] |
| stress load_ratio=1.20 / PRB=50 / 50/20/30 | Static | sla_violation_rate | 1.09pp | [0.499, 1.717] |
| stress load_ratio=1.20 / PRB=50 / 50/20/30 | Static | unserved_demand_pct | 2.37pp | [0.799, 2.910] |
| stress load_ratio=1.20 / PRB=50 / 50/20/30 | Rule-Based | sla_violation_rate | 0.48pp | [0.174, 0.803] |
| stress load_ratio=1.20 / PRB=50 / 50/20/30 | Rule-Based | unserved_demand_pct | 0.21pp | [0.000, 0.355] |
| stress load_ratio=1.20 / PRB=50 / 50/20/30 | Optimized-reactive | sla_violation_rate | -0.04pp | [-0.109, 0.000] |
| stress load_ratio=1.20 / PRB=50 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -0.18pp | [-0.471, 0.000] |
| stress load_ratio=1.20 / PRB=50 / 50/20/30 | Optimized-predictive | sla_violation_rate | -0.02pp | [-0.065, 0.000] |
| stress load_ratio=1.20 / PRB=50 / 50/20/30 | Optimized-predictive | unserved_demand_pct | 0.03pp | [-0.001, 0.044] |

## Weight sensitivity / low-load diagnosis

Single representative PEAK-demand test step; objective_value_for_allocation evaluates Equal and Optimized under the same profile/demands. No optimizer code changed.

| Case | Weights | Peak dem/cap | Obj(Equal) | Obj(Opt) | Delta Opt-Equal | Slices same as Equal | At min | At max | Solver |
|---|---|---|---|---|---|---|---|---|---|
| low_load_target_0.75_prb100 | balanced | 0.077 | 128.000 | 51.800 | -76.200 | 0/24 | 0 | 0 | ok |
| low_load_target_0.75_prb100 | latency_heavy | 0.077 | 25.600 | 29.800 | 4.200 | 10/24 | 0 | 0 | ok |
| low_load_target_0.75_prb100 | reconfig_heavy | 0.077 | 25.600 | 25.600 | 0.000 | 24/24 | 0 | 0 | ok |
| low_load_target_0.75_prb100 | fairness_heavy | 0.077 | 5120.000 | 26.600 | -5093.400 | 0/24 | 0 | 0 | ok |
| stress_peak_load_1.20_prb100 | balanced | 0.124 | 216.037 | 101.047 | -114.990 | 0/24 | 0 | 0 | ok |
| stress_peak_load_1.20_prb100 | latency_heavy | 0.124 | 526.904 | 291.192 | -235.712 | 7/24 | 0 | 0 | ok |
| stress_peak_load_1.20_prb100 | reconfig_heavy | 0.124 | 51.904 | 51.904 | 0.000 | 24/24 | 0 | 0 | ok |
| stress_peak_load_1.20_prb100 | fairness_heavy | 0.124 | 5146.304 | 48.013 | -5098.290 | 0/24 | 0 | 0 | ok |

## Provenance

| Field | Value |
|---|---|
| Data descriptor DOI | 10.1038/s41597-026-07723-0 |
| Zenodo record DOI | 10.5281/zenodo.17815388 |
| Sample SHA-256 | bb672f7d09d2cda03b9af8e34fe0f9522ad796fc6aad0f2253f752fd871f8494 |
| Test window | [1152, 1343] |
| Bootstrap resamples | 400 |
| Libraries | {"numpy": "2.4.3", "pandas": "3.1.1", "python": "3.12.10", "scikit-learn": "1.9.0", "scipy": "1.17.1", "streamlit": "1.67.0"} |
