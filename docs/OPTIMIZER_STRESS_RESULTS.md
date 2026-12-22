# Optimizer stress test on rescaled recorded demand (offline, model-only)

Generated: 2026-12-22T11:25:35.510814+00:00 · status: **complete**

> STRESS TEST (model-only): scenarios use the same recorded demand shape but rescale modeled capacity so recorded train peak demand (or p99 for the p99 variants) hits the stated load ratio. These are NOT field measurements, NOT observed congestion, and NOT real-network overload events.

> STRUCTURAL LIMITATION: the recorded dataset has no slice labels; the 50/20/30 split is an assumption, so the three slice demand series are perfectly correlated (fixed multiples of one aggregate series). Consequently this recorded-demand benchmark cannot show benefit from moving PRBs between slices; slice-differentiated value must be studied on the labeled SIMULATED presets.

## Key finding

Diagnosis uses the peak-demand test step (same recorded demand shape; capacity rescaled by eta). At low load (aggregate peak demand/capacity=0.077; per-cell peak is calibrated to 0.75 by construction) the Equal split is feasible with near-zero unserved/latency penalty; the MILP can only trade small imbalance/reconfig terms, so Equal and Optimized are effectively equivalent (and CIs cross 0 in the main results). At stress (aggregate peak demand/capacity=0.124; per-cell peak calibrated to 1.20) capacity becomes binding at peaks; the optimizer moves PRBs away from Equal on some slices and weight profiles produce different objectives (True), showing weight sensitivity when binding. SUPPORTED RESULT: under stress, Equal and Optimized both beat Static with 95% CIs excluding 0; there is no stable difference between Optimized and Equal (most 95% CIs vs Equal cross 0), and Optimized-predictive is slightly worse than Equal on unserved in S3 (peak load 1.20 / PRB100). Oracle-proportional is an upper-bound reference using true next-step demand, not a deployable baseline. STRUCTURAL LIMITATION: the recorded dataset has no slice labels; the 50/20/30 split is an assumption, so the three slice demand series are perfectly correlated (fixed multiples of one aggregate series). Consequently this recorded-demand benchmark cannot show benefit from moving PRBs between slices; slice-differentiated value must be studied on the labeled SIMULATED presets.

## Calibration and heavy tail

Max-peak calibration sets eta from the train peak; p99-of-train calibration sets eta from the 99th percentile of per-(cell, step) train aggregate demand so p99 hits the requested load ratio. The recorded aggregate series is heavy-tailed:
Train peak/mean = 31.70, p99/mean = 7.14, peak/p99 = 4.44 (mean 0.89 Mbps, p99 6.34 Mbps, peak 28.17 Mbps). Because p99 < peak, p99 calibration produces a smaller eta (higher capacity) than max-peak calibration at the same load ratio, so mean PRB utilization is higher under p99 calibration; this is a modeled rescaling artifact, not measured congestion.

| Scenario | Basis | Load ratio to capacity | PRB/cell | Eta (Mbps/PRB) | Mean PRB util. % |
|---|---|---|---|---|---|
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | max-peak | 0.90 | 100 | 0.31300 | 3.72 |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | max-peak | 1.00 | 100 | 0.28170 | 4.12 |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | max-peak | 1.20 | 100 | 0.23475 | 4.94 |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | max-peak | 1.00 | 50 | 0.56340 | 4.12 |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | max-peak | 1.20 | 50 | 0.46950 | 4.92 |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | p99 | 0.90 | 100 | 0.07047 | 15.19 |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | p99 | 1.00 | 100 | 0.06343 | 16.61 |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | p99 | 1.20 | 100 | 0.05285 | 19.30 |

## Stress scenarios (paired differences)

### Differences vs Static (strategy - Static)

| Scenario | Strategy | Metric | Delta | 95% CI |
|---|---|---|---|---|
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Equal | sla_violation_rate | -0.13pp | [-0.239, -0.022] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Equal | unserved_demand_pct | -0.47pp | [-0.862, -0.017] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Rule-Based | sla_violation_rate | 0.26pp | [0.022, 0.477] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Rule-Based | unserved_demand_pct | -0.28pp | [-0.441, -0.017] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-reactive | sla_violation_rate | -0.17pp | [-0.304, -0.043] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -0.47pp | [-0.810, -0.017] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-predictive | sla_violation_rate | -0.13pp | [-0.239, -0.022] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-predictive | unserved_demand_pct | -0.45pp | [-0.768, -0.008] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Proportional-reactive | sla_violation_rate | -0.13pp | [-0.239, -0.022] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Proportional-reactive | unserved_demand_pct | -0.40pp | [-0.685, -0.025] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Oracle-proportional | sla_violation_rate | -0.13pp | [-0.260, -0.022] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Oracle-proportional | unserved_demand_pct | -0.40pp | [-0.732, -0.008] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Equal | sla_violation_rate | -0.20pp | [-0.369, -0.065] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Equal | unserved_demand_pct | -0.58pp | [-0.945, -0.051] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Rule-Based | sla_violation_rate | 0.22pp | [0.065, 0.369] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Rule-Based | unserved_demand_pct | -0.32pp | [-0.477, -0.029] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-reactive | sla_violation_rate | -0.26pp | [-0.477, -0.087] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -0.61pp | [-1.088, -0.077] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-predictive | sla_violation_rate | -0.22pp | [-0.391, -0.065] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-predictive | unserved_demand_pct | -0.51pp | [-0.813, -0.030] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Proportional-reactive | sla_violation_rate | -0.20pp | [-0.369, -0.065] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Proportional-reactive | unserved_demand_pct | -0.47pp | [-0.735, -0.053] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Oracle-proportional | sla_violation_rate | -0.20pp | [-0.347, -0.043] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Oracle-proportional | unserved_demand_pct | -0.47pp | [-0.759, -0.051] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Equal | sla_violation_rate | -0.41pp | [-0.738, -0.152] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Equal | unserved_demand_pct | -0.83pp | [-1.149, -0.196] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Rule-Based | sla_violation_rate | 0.20pp | [-0.022, 0.456] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Rule-Based | unserved_demand_pct | -0.52pp | [-0.691, -0.110] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-reactive | sla_violation_rate | -0.48pp | [-0.803, -0.195] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -0.95pp | [-1.483, -0.165] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-predictive | sla_violation_rate | -0.43pp | [-0.717, -0.174] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-predictive | unserved_demand_pct | -0.78pp | [-1.029, -0.134] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Proportional-reactive | sla_violation_rate | -0.43pp | [-0.738, -0.152] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Proportional-reactive | unserved_demand_pct | -0.72pp | [-0.977, -0.139] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Oracle-proportional | sla_violation_rate | -0.43pp | [-0.738, -0.174] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Oracle-proportional | unserved_demand_pct | -0.72pp | [-1.003, -0.176] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Equal | sla_violation_rate | -0.72pp | [-1.302, -0.282] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Equal | unserved_demand_pct | -1.65pp | [-2.368, -0.433] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Rule-Based | sla_violation_rate | -0.35pp | [-0.694, -0.065] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Rule-Based | unserved_demand_pct | -1.58pp | [-2.160, -0.349] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Optimized-reactive | sla_violation_rate | -0.78pp | [-1.368, -0.326] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -1.70pp | [-2.439, -0.321] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Optimized-predictive | sla_violation_rate | -0.74pp | [-1.259, -0.347] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Optimized-predictive | unserved_demand_pct | -1.60pp | [-2.358, -0.408] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Proportional-reactive | sla_violation_rate | -0.72pp | [-1.194, -0.347] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Proportional-reactive | unserved_demand_pct | -1.51pp | [-1.965, -0.386] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Oracle-proportional | sla_violation_rate | -0.72pp | [-1.172, -0.238] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Oracle-proportional | unserved_demand_pct | -1.51pp | [-1.967, -0.337] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Equal | sla_violation_rate | -1.09pp | [-1.715, -0.499] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Equal | unserved_demand_pct | -2.37pp | [-2.816, -0.734] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Rule-Based | sla_violation_rate | -0.61pp | [-1.216, -0.174] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Rule-Based | unserved_demand_pct | -2.17pp | [-2.622, -0.640] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Optimized-reactive | sla_violation_rate | -1.13pp | [-1.867, -0.456] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -2.55pp | [-3.464, -0.631] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Optimized-predictive | sla_violation_rate | -1.11pp | [-1.780, -0.520] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Optimized-predictive | unserved_demand_pct | -2.34pp | [-2.965, -0.669] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Proportional-reactive | sla_violation_rate | -1.09pp | [-1.801, -0.499] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Proportional-reactive | unserved_demand_pct | -2.22pp | [-2.742, -0.678] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Oracle-proportional | sla_violation_rate | -1.09pp | [-1.737, -0.455] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Oracle-proportional | unserved_demand_pct | -2.22pp | [-2.717, -0.652] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Equal | sla_violation_rate | -2.34pp | [-3.299, -1.476] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Equal | unserved_demand_pct | -4.06pp | [-4.221, -2.484] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Rule-Based | sla_violation_rate | -0.95pp | [-1.801, -0.325] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Rule-Based | unserved_demand_pct | -2.44pp | [-2.582, -1.485] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-reactive | sla_violation_rate | -3.10pp | [-4.428, -1.974] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -5.43pp | [-5.633, -3.226] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-predictive | sla_violation_rate | -2.28pp | [-3.234, -1.453] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-predictive | unserved_demand_pct | -4.81pp | [-4.954, -2.748] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Proportional-reactive | sla_violation_rate | -2.11pp | [-3.039, -1.279] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Proportional-reactive | unserved_demand_pct | -4.64pp | [-4.750, -2.443] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Oracle-proportional | sla_violation_rate | -2.11pp | [-3.234, -1.323] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Oracle-proportional | unserved_demand_pct | -4.64pp | [-4.713, -2.596] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Equal | sla_violation_rate | -2.89pp | [-4.036, -1.866] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Equal | unserved_demand_pct | -4.29pp | [-4.599, -2.864] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Rule-Based | sla_violation_rate | -1.61pp | [-2.540, -0.781] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Rule-Based | unserved_demand_pct | -2.54pp | [-2.629, -1.595] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-reactive | sla_violation_rate | -3.75pp | [-5.556, -2.560] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -5.75pp | [-6.007, -3.497] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-predictive | sla_violation_rate | -2.67pp | [-3.776, -1.823] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-predictive | unserved_demand_pct | -5.16pp | [-5.404, -3.170] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Proportional-reactive | sla_violation_rate | -2.73pp | [-3.930, -1.736] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Proportional-reactive | unserved_demand_pct | -4.95pp | [-5.052, -2.964] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Oracle-proportional | sla_violation_rate | -2.73pp | [-3.928, -1.736] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Oracle-proportional | unserved_demand_pct | -4.95pp | [-5.114, -2.840] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Equal | sla_violation_rate | -3.82pp | [-5.015, -2.756] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Equal | unserved_demand_pct | -4.62pp | [-4.863, -3.188] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Rule-Based | sla_violation_rate | -2.67pp | [-3.711, -1.670] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Rule-Based | unserved_demand_pct | -2.69pp | [-2.796, -1.773] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-reactive | sla_violation_rate | -4.90pp | [-6.598, -3.536] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -6.30pp | [-6.544, -4.278] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-predictive | sla_violation_rate | -3.71pp | [-5.058, -2.582] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-predictive | unserved_demand_pct | -5.65pp | [-5.867, -3.739] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Proportional-reactive | sla_violation_rate | -3.60pp | [-4.732, -2.603] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Proportional-reactive | unserved_demand_pct | -5.48pp | [-5.725, -3.575] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Oracle-proportional | sla_violation_rate | -3.60pp | [-4.883, -2.669] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Oracle-proportional | unserved_demand_pct | -5.48pp | [-5.735, -3.553] |

### Differences vs Equal (strategy - Equal)

| Scenario | Strategy | Metric | Delta | 95% CI |
|---|---|---|---|---|
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Static | sla_violation_rate | 0.13pp | [0.022, 0.260] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Static | unserved_demand_pct | 0.47pp | [0.038, 0.825] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Rule-Based | sla_violation_rate | 0.39pp | [0.239, 0.586] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Rule-Based | unserved_demand_pct | 0.19pp | [0.000, 0.437] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-reactive | sla_violation_rate | -0.04pp | [-0.109, 0.000] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-reactive | unserved_demand_pct | 0.00pp | [0.000, 0.000] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-predictive | sla_violation_rate | 0.00pp | [0.000, 0.000] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-predictive | unserved_demand_pct | 0.02pp | [0.000, 0.076] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Proportional-reactive | sla_violation_rate | 0.00pp | [0.000, 0.000] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Proportional-reactive | unserved_demand_pct | 0.07pp | [0.000, 0.166] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Oracle-proportional | sla_violation_rate | 0.00pp | [0.000, 0.000] |
| S1 stress max-peak load_ratio=0.90 / PRB=100 / 50/20/30 | Oracle-proportional | unserved_demand_pct | 0.07pp | [0.000, 0.187] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Static | sla_violation_rate | 0.20pp | [0.065, 0.369] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Static | unserved_demand_pct | 0.58pp | [0.051, 1.066] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Rule-Based | sla_violation_rate | 0.41pp | [0.282, 0.586] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Rule-Based | unserved_demand_pct | 0.26pp | [0.000, 0.584] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-reactive | sla_violation_rate | -0.07pp | [-0.152, 0.000] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -0.03pp | [-0.082, 0.000] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-predictive | sla_violation_rate | -0.02pp | [-0.066, 0.000] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-predictive | unserved_demand_pct | 0.06pp | [0.000, 0.155] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Proportional-reactive | sla_violation_rate | 0.00pp | [-0.065, 0.043] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Proportional-reactive | unserved_demand_pct | 0.11pp | [0.000, 0.246] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Oracle-proportional | sla_violation_rate | 0.00pp | [-0.065, 0.065] |
| S2 stress max-peak load_ratio=1.00 / PRB=100 / 50/20/30 | Oracle-proportional | unserved_demand_pct | 0.11pp | [0.000, 0.247] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Static | sla_violation_rate | 0.41pp | [0.151, 0.694] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Static | unserved_demand_pct | 0.83pp | [0.172, 1.074] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Rule-Based | sla_violation_rate | 0.61pp | [0.412, 0.825] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Rule-Based | unserved_demand_pct | 0.31pp | [0.020, 0.488] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-reactive | sla_violation_rate | -0.07pp | [-0.130, 0.000] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -0.12pp | [-0.304, 0.000] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-predictive | sla_violation_rate | -0.02pp | [-0.065, 0.000] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-predictive | unserved_demand_pct | 0.05pp | [0.007, 0.082] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Proportional-reactive | sla_violation_rate | -0.02pp | [-0.065, 0.000] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Proportional-reactive | unserved_demand_pct | 0.10pp | [0.000, 0.155] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Oracle-proportional | sla_violation_rate | -0.02pp | [-0.065, 0.000] |
| S3 stress max-peak load_ratio=1.20 / PRB=100 / 50/20/30 | Oracle-proportional | unserved_demand_pct | 0.10pp | [0.000, 0.154] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Static | sla_violation_rate | 0.72pp | [0.239, 1.238] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Static | unserved_demand_pct | 1.65pp | [0.349, 2.331] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Rule-Based | sla_violation_rate | 0.37pp | [0.108, 0.673] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Rule-Based | unserved_demand_pct | 0.06pp | [0.000, 0.163] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Optimized-reactive | sla_violation_rate | -0.07pp | [-0.174, 0.000] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -0.05pp | [-0.141, 0.000] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Optimized-predictive | sla_violation_rate | -0.02pp | [-0.065, 0.000] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Optimized-predictive | unserved_demand_pct | 0.04pp | [0.000, 0.094] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Proportional-reactive | sla_violation_rate | 0.00pp | [-0.065, 0.065] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Proportional-reactive | unserved_demand_pct | 0.13pp | [0.000, 0.285] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Oracle-proportional | sla_violation_rate | 0.00pp | [-0.065, 0.065] |
| S4 stress max-peak load_ratio=1.00 / PRB=50 / 50/20/30 | Oracle-proportional | unserved_demand_pct | 0.13pp | [0.000, 0.284] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Static | sla_violation_rate | 1.09pp | [0.499, 1.717] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Static | unserved_demand_pct | 2.37pp | [0.799, 2.910] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Rule-Based | sla_violation_rate | 0.48pp | [0.174, 0.803] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Rule-Based | unserved_demand_pct | 0.21pp | [0.000, 0.355] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Optimized-reactive | sla_violation_rate | -0.04pp | [-0.109, 0.000] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -0.18pp | [-0.471, 0.000] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Optimized-predictive | sla_violation_rate | -0.02pp | [-0.065, 0.000] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Optimized-predictive | unserved_demand_pct | 0.03pp | [-0.001, 0.044] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Proportional-reactive | sla_violation_rate | 0.00pp | [-0.065, 0.044] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Proportional-reactive | unserved_demand_pct | 0.15pp | [0.023, 0.246] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Oracle-proportional | sla_violation_rate | 0.00pp | [-0.065, 0.065] |
| S5 stress max-peak load_ratio=1.20 / PRB=50 / 50/20/30 | Oracle-proportional | unserved_demand_pct | 0.15pp | [0.000, 0.222] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Static | sla_violation_rate | 2.34pp | [1.540, 3.278] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Static | unserved_demand_pct | 4.06pp | [2.518, 4.228] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Rule-Based | sla_violation_rate | 1.39pp | [1.041, 1.693] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Rule-Based | unserved_demand_pct | 1.62pp | [0.963, 1.747] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-reactive | sla_violation_rate | -0.76pp | [-1.432, -0.304] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -1.37pp | [-1.486, -0.555] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-predictive | sla_violation_rate | 0.07pp | [-0.174, 0.326] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Optimized-predictive | unserved_demand_pct | -0.75pp | [-0.881, -0.141] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Proportional-reactive | sla_violation_rate | 0.24pp | [-0.022, 0.521] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Proportional-reactive | unserved_demand_pct | -0.59pp | [-0.688, 0.057] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Oracle-proportional | sla_violation_rate | 0.24pp | [-0.022, 0.521] |
| P1 stress p99 load_ratio=0.90 / PRB=100 / 50/20/30 | Oracle-proportional | unserved_demand_pct | -0.59pp | [-0.721, 0.031] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Static | sla_violation_rate | 2.89pp | [1.801, 4.037] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Static | unserved_demand_pct | 4.29pp | [2.634, 4.580] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Rule-Based | sla_violation_rate | 1.28pp | [0.868, 1.715] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Rule-Based | unserved_demand_pct | 1.75pp | [1.105, 1.868] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-reactive | sla_violation_rate | -0.87pp | [-1.564, -0.347] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -1.47pp | [-1.545, -0.653] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-predictive | sla_violation_rate | 0.22pp | [-0.043, 0.477] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Optimized-predictive | unserved_demand_pct | -0.88pp | [-0.999, -0.210] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Proportional-reactive | sla_violation_rate | 0.15pp | [-0.304, 0.564] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Proportional-reactive | unserved_demand_pct | -0.66pp | [-0.782, 0.026] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Oracle-proportional | sla_violation_rate | 0.15pp | [-0.326, 0.564] |
| P2 stress p99 load_ratio=1.00 / PRB=100 / 50/20/30 | Oracle-proportional | unserved_demand_pct | -0.66pp | [-0.803, -0.024] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Static | sla_violation_rate | 3.82pp | [2.734, 4.862] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Static | unserved_demand_pct | 4.62pp | [3.137, 4.808] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Rule-Based | sla_violation_rate | 1.15pp | [0.802, 1.541] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Rule-Based | unserved_demand_pct | 1.93pp | [1.330, 2.134] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-reactive | sla_violation_rate | -1.09pp | [-1.758, -0.455] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-reactive | unserved_demand_pct | -1.68pp | [-1.767, -0.961] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-predictive | sla_violation_rate | 0.11pp | [-0.304, 0.651] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Optimized-predictive | unserved_demand_pct | -1.04pp | [-1.151, -0.357] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Proportional-reactive | sla_violation_rate | 0.22pp | [-0.217, 0.694] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Proportional-reactive | unserved_demand_pct | -0.87pp | [-0.988, -0.095] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Oracle-proportional | sla_violation_rate | 0.22pp | [-0.217, 0.673] |
| P3 stress p99 load_ratio=1.20 / PRB=100 / 50/20/30 | Oracle-proportional | unserved_demand_pct | -0.87pp | [-1.025, -0.063] |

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
