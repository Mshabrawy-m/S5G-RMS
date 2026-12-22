# Simulated-workspace optimizer benchmark (SIMULATED, not real data)

Generated: 2026-12-22T11:33:04.526416+00:00 · status: **complete**

> SIMULATED WORKSPACE BENCHMARK (NOT REAL DATA): uses the app's existing simplified modeled preset scenarios and deterministic TrafficGenerator/Simulator only. No recorded operator demand, no field measurements, and no changes to the simulator.

> Oracle-proportional uses true next-step demand (upper-bound reference only, not deployable).

## Scenario means and mean PRB utilization

| Scenario | Seed count | Steps | Mean PRB util. % |
|---|---|---|---|
| SIMULATED mixed traffic (periodic eMBB + constant URLLC + growth mMTC + URLLC event) | 20 | 48 | 58.61 |
| SIMULATED eMBB surge (cell C02 eMBB 2.5x event) | 20 | 48 | 59.97 |
| SIMULATED cell hotspot (cell C03 all-slice 2.0x event) | 20 | 48 | 59.50 |
| SIMULATED URLLC protection / spikes (higher URLLC demand, priority 4.0, event) | 20 | 48 | 74.29 |

| Scenario | Strategy | SLA viol. % | Unserved % | PRB util. % | Reconfig/dec. |
|---|---|---|---|---|---|
| SIMULATED mixed traffic (periodic eMBB + constant URLLC + growth mMTC + URLLC event) | Static | 19.120 | 8.218 | 56.32 | 0.000 |
| SIMULATED mixed traffic (periodic eMBB + constant URLLC + growth mMTC + URLLC event) | Equal | 25.613 | 15.258 | 52.86 | 0.083 |
| SIMULATED mixed traffic (periodic eMBB + constant URLLC + growth mMTC + URLLC event) | Rule-Based | 4.826 | 0.022 | 60.32 | 3.148 |
| SIMULATED mixed traffic (periodic eMBB + constant URLLC + growth mMTC + URLLC event) | Optimized-reactive | 0.012 | 0.000 | 60.35 | 2.600 |
| SIMULATED mixed traffic (periodic eMBB + constant URLLC + growth mMTC + URLLC event) | Optimized-predictive | 0.718 | 0.055 | 60.30 | 2.551 |
| SIMULATED mixed traffic (periodic eMBB + constant URLLC + growth mMTC + URLLC event) | Proportional-reactive | 16.678 | 0.170 | 60.10 | 2.795 |
| SIMULATED mixed traffic (periodic eMBB + constant URLLC + growth mMTC + URLLC event) | Oracle-proportional | 16.609 | 0.237 | 60.03 | 2.725 |
| SIMULATED eMBB surge (cell C02 eMBB 2.5x event) | Static | 21.968 | 14.281 | 55.67 | 0.000 |
| SIMULATED eMBB surge (cell C02 eMBB 2.5x event) | Equal | 27.789 | 21.806 | 51.71 | 0.083 |
| SIMULATED eMBB surge (cell C02 eMBB 2.5x event) | Rule-Based | 9.884 | 0.954 | 62.60 | 3.092 |
| SIMULATED eMBB surge (cell C02 eMBB 2.5x event) | Optimized-reactive | 2.176 | 0.885 | 62.71 | 2.597 |
| SIMULATED eMBB surge (cell C02 eMBB 2.5x event) | Optimized-predictive | 2.755 | 0.907 | 62.70 | 2.548 |
| SIMULATED eMBB surge (cell C02 eMBB 2.5x event) | Proportional-reactive | 18.148 | 1.201 | 62.21 | 2.498 |
| SIMULATED eMBB surge (cell C02 eMBB 2.5x event) | Oracle-proportional | 18.021 | 1.215 | 62.20 | 2.428 |
| SIMULATED cell hotspot (cell C03 all-slice 2.0x event) | Static | 21.829 | 15.324 | 56.36 | 0.000 |
| SIMULATED cell hotspot (cell C03 all-slice 2.0x event) | Equal | 25.231 | 21.880 | 52.94 | 0.083 |
| SIMULATED cell hotspot (cell C03 all-slice 2.0x event) | Rule-Based | 11.852 | 4.658 | 61.42 | 3.235 |
| SIMULATED cell hotspot (cell C03 all-slice 2.0x event) | Optimized-reactive | 8.738 | 3.862 | 61.69 | 2.677 |
| SIMULATED cell hotspot (cell C03 all-slice 2.0x event) | Optimized-predictive | 9.051 | 3.991 | 61.59 | 2.626 |
| SIMULATED cell hotspot (cell C03 all-slice 2.0x event) | Proportional-reactive | 22.118 | 4.342 | 61.25 | 2.744 |
| SIMULATED cell hotspot (cell C03 all-slice 2.0x event) | Oracle-proportional | 22.072 | 4.402 | 61.22 | 2.677 |
| SIMULATED URLLC protection / spikes (higher URLLC demand, priority 4.0, event) | Static | 21.806 | 6.803 | 73.08 | 0.000 |
| SIMULATED URLLC protection / spikes (higher URLLC demand, priority 4.0, event) | Equal | 27.639 | 12.794 | 69.39 | 0.062 |
| SIMULATED URLLC protection / spikes (higher URLLC demand, priority 4.0, event) | Rule-Based | 41.858 | 2.575 | 74.49 | 1.108 |
| SIMULATED URLLC protection / spikes (higher URLLC demand, priority 4.0, event) | Optimized-reactive | 7.396 | 1.604 | 76.07 | 2.719 |
| SIMULATED URLLC protection / spikes (higher URLLC demand, priority 4.0, event) | Optimized-predictive | 9.479 | 1.683 | 75.98 | 2.658 |
| SIMULATED URLLC protection / spikes (higher URLLC demand, priority 4.0, event) | Proportional-reactive | 36.701 | 1.926 | 75.54 | 2.532 |
| SIMULATED URLLC protection / spikes (higher URLLC demand, priority 4.0, event) | Oracle-proportional | 35.990 | 1.986 | 75.47 | 2.477 |

## Paired differences (Optimized vs references, 95% CI over seeds)

### vs Static

| Scenario | Strategy | Metric | Delta | 95% CI |
|---|---|---|---|---|
| SIMULATED mixed traffic (periodic eMBB + constant URLLC + growth mMTC + URLLC event) | Optimized-reactive | SLA viol. (pp) | -19.109 | [-19.271, -18.924] |
| SIMULATED mixed traffic (periodic eMBB + constant URLLC + growth mMTC + URLLC event) | Optimized-reactive | Unserved (pp) | -8.218 | [-8.321, -8.127] |
| SIMULATED mixed traffic (periodic eMBB + constant URLLC + growth mMTC + URLLC event) | Optimized-predictive | SLA viol. (pp) | -18.403 | [-18.600, -18.206] |
| SIMULATED mixed traffic (periodic eMBB + constant URLLC + growth mMTC + URLLC event) | Optimized-predictive | Unserved (pp) | -8.163 | [-8.261, -8.072] |
| SIMULATED eMBB surge (cell C02 eMBB 2.5x event) | Optimized-reactive | SLA viol. (pp) | -19.792 | [-19.954, -19.641] |
| SIMULATED eMBB surge (cell C02 eMBB 2.5x event) | Optimized-reactive | Unserved (pp) | -13.395 | [-13.454, -13.331] |
| SIMULATED eMBB surge (cell C02 eMBB 2.5x event) | Optimized-predictive | SLA viol. (pp) | -19.213 | [-19.456, -18.958] |
| SIMULATED eMBB surge (cell C02 eMBB 2.5x event) | Optimized-predictive | Unserved (pp) | -13.374 | [-13.431, -13.310] |
| SIMULATED cell hotspot (cell C03 all-slice 2.0x event) | Optimized-reactive | SLA viol. (pp) | -13.090 | [-13.345, -12.824] |
| SIMULATED cell hotspot (cell C03 all-slice 2.0x event) | Optimized-reactive | Unserved (pp) | -11.462 | [-11.551, -11.366] |
| SIMULATED cell hotspot (cell C03 all-slice 2.0x event) | Optimized-predictive | SLA viol. (pp) | -12.778 | [-13.183, -12.361] |
| SIMULATED cell hotspot (cell C03 all-slice 2.0x event) | Optimized-predictive | Unserved (pp) | -11.334 | [-11.429, -11.231] |
| SIMULATED URLLC protection / spikes (higher URLLC demand, priority 4.0, event) | Optimized-reactive | SLA viol. (pp) | -14.410 | [-15.000, -13.802] |
| SIMULATED URLLC protection / spikes (higher URLLC demand, priority 4.0, event) | Optimized-reactive | Unserved (pp) | -5.199 | [-5.314, -5.077] |
| SIMULATED URLLC protection / spikes (higher URLLC demand, priority 4.0, event) | Optimized-predictive | SLA viol. (pp) | -12.326 | [-13.022, -11.613] |
| SIMULATED URLLC protection / spikes (higher URLLC demand, priority 4.0, event) | Optimized-predictive | Unserved (pp) | -5.120 | [-5.231, -5.001] |

### vs Equal

| Scenario | Strategy | Metric | Delta | 95% CI |
|---|---|---|---|---|
| SIMULATED mixed traffic (periodic eMBB + constant URLLC + growth mMTC + URLLC event) | Optimized-reactive | SLA viol. (pp) | -25.602 | [-25.845, -25.359] |
| SIMULATED mixed traffic (periodic eMBB + constant URLLC + growth mMTC + URLLC event) | Optimized-reactive | Unserved (pp) | -15.258 | [-15.362, -15.154] |
| SIMULATED mixed traffic (periodic eMBB + constant URLLC + growth mMTC + URLLC event) | Optimized-predictive | SLA viol. (pp) | -24.896 | [-25.185, -24.595] |
| SIMULATED mixed traffic (periodic eMBB + constant URLLC + growth mMTC + URLLC event) | Optimized-predictive | Unserved (pp) | -15.203 | [-15.308, -15.101] |
| SIMULATED eMBB surge (cell C02 eMBB 2.5x event) | Optimized-reactive | SLA viol. (pp) | -25.613 | [-25.856, -25.370] |
| SIMULATED eMBB surge (cell C02 eMBB 2.5x event) | Optimized-reactive | Unserved (pp) | -20.921 | [-20.998, -20.830] |
| SIMULATED eMBB surge (cell C02 eMBB 2.5x event) | Optimized-predictive | SLA viol. (pp) | -25.035 | [-25.394, -24.676] |
| SIMULATED eMBB surge (cell C02 eMBB 2.5x event) | Optimized-predictive | Unserved (pp) | -20.899 | [-20.973, -20.806] |
| SIMULATED cell hotspot (cell C03 all-slice 2.0x event) | Optimized-reactive | SLA viol. (pp) | -16.493 | [-16.759, -16.181] |
| SIMULATED cell hotspot (cell C03 all-slice 2.0x event) | Optimized-reactive | Unserved (pp) | -18.017 | [-18.139, -17.903] |
| SIMULATED cell hotspot (cell C03 all-slice 2.0x event) | Optimized-predictive | SLA viol. (pp) | -16.181 | [-16.551, -15.752] |
| SIMULATED cell hotspot (cell C03 all-slice 2.0x event) | Optimized-predictive | Unserved (pp) | -17.889 | [-18.017, -17.773] |
| SIMULATED URLLC protection / spikes (higher URLLC demand, priority 4.0, event) | Optimized-reactive | SLA viol. (pp) | -20.243 | [-20.833, -19.669] |
| SIMULATED URLLC protection / spikes (higher URLLC demand, priority 4.0, event) | Optimized-reactive | Unserved (pp) | -11.190 | [-11.314, -11.058] |
| SIMULATED URLLC protection / spikes (higher URLLC demand, priority 4.0, event) | Optimized-predictive | SLA viol. (pp) | -18.160 | [-19.010, -17.465] |
| SIMULATED URLLC protection / spikes (higher URLLC demand, priority 4.0, event) | Optimized-predictive | Unserved (pp) | -11.111 | [-11.228, -10.980] |

### vs Proportional-reactive

| Scenario | Strategy | Metric | Delta | 95% CI |
|---|---|---|---|---|
| SIMULATED mixed traffic (periodic eMBB + constant URLLC + growth mMTC + URLLC event) | Optimized-reactive | SLA viol. (pp) | -16.667 | [-17.072, -16.284] |
| SIMULATED mixed traffic (periodic eMBB + constant URLLC + growth mMTC + URLLC event) | Optimized-reactive | Unserved (pp) | -0.170 | [-0.176, -0.164] |
| SIMULATED mixed traffic (periodic eMBB + constant URLLC + growth mMTC + URLLC event) | Optimized-predictive | SLA viol. (pp) | -15.961 | [-16.378, -15.544] |
| SIMULATED mixed traffic (periodic eMBB + constant URLLC + growth mMTC + URLLC event) | Optimized-predictive | Unserved (pp) | -0.115 | [-0.122, -0.107] |
| SIMULATED eMBB surge (cell C02 eMBB 2.5x event) | Optimized-reactive | SLA viol. (pp) | -15.972 | [-16.204, -15.694] |
| SIMULATED eMBB surge (cell C02 eMBB 2.5x event) | Optimized-reactive | Unserved (pp) | -0.316 | [-0.322, -0.310] |
| SIMULATED eMBB surge (cell C02 eMBB 2.5x event) | Optimized-predictive | SLA viol. (pp) | -15.394 | [-15.683, -15.081] |
| SIMULATED eMBB surge (cell C02 eMBB 2.5x event) | Optimized-predictive | Unserved (pp) | -0.294 | [-0.303, -0.285] |
| SIMULATED cell hotspot (cell C03 all-slice 2.0x event) | Optimized-reactive | SLA viol. (pp) | -13.380 | [-13.565, -13.206] |
| SIMULATED cell hotspot (cell C03 all-slice 2.0x event) | Optimized-reactive | Unserved (pp) | -0.479 | [-0.491, -0.466] |
| SIMULATED cell hotspot (cell C03 all-slice 2.0x event) | Optimized-predictive | SLA viol. (pp) | -13.067 | [-13.356, -12.766] |
| SIMULATED cell hotspot (cell C03 all-slice 2.0x event) | Optimized-predictive | Unserved (pp) | -0.351 | [-0.371, -0.330] |
| SIMULATED URLLC protection / spikes (higher URLLC demand, priority 4.0, event) | Optimized-reactive | SLA viol. (pp) | -29.306 | [-29.827, -28.767] |
| SIMULATED URLLC protection / spikes (higher URLLC demand, priority 4.0, event) | Optimized-reactive | Unserved (pp) | -0.322 | [-0.333, -0.311] |
| SIMULATED URLLC protection / spikes (higher URLLC demand, priority 4.0, event) | Optimized-predictive | SLA viol. (pp) | -27.222 | [-27.952, -26.527] |
| SIMULATED URLLC protection / spikes (higher URLLC demand, priority 4.0, event) | Optimized-predictive | Unserved (pp) | -0.243 | [-0.256, -0.230] |

## Where Optimized does NOT help

_None with CI including/crossing 0 in reported key metrics._

## Provenance

| Field | Value |
|---|---|
| Data kind | simulated presets only (no recorded operator data) |
| Preset builders | mixed_traffic_config, embb_surge_config, hotspot_config, scenario_c_urllc_protection |
| Seeds per scenario | 20 |
| Base seed | 20261220 |
| Steps | 48 |
| Bootstrap resamples | 400 |
| Libraries | {"numpy": "2.4.3", "pandas": "3.1.1", "python": "3.12.10", "scikit-learn": "1.9.0", "scipy": "1.17.1", "streamlit": "1.67.0"} |
