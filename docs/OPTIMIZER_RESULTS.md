# Optimizer evaluation on recorded demand (offline)

Generated: 2026-12-20T13:04:39.387263+00:00 · status: **complete**

> This is an offline model study on recorded demand from ONE operator sample. No live network was contacted and no field KPI was measured. Gains are relative to the simulator/optimizer model, not field results.

## Protocol

- Identical chronological holdout and replay frame for every strategy.
- Existing `Simulator`, `evaluate_slice`, `optimize_allocation` and baseline functions only; no new network model.
- Optimized-predictive uses the best model chosen by validation **inside the train split only**, refit on full train only; recursive forecasts never see test actuals.
- 95% CIs bootstrap day×sector clusters with a fixed seed; paired differences are `strategy - Static` on the same resampled clusters.
- Lower SLA/unserved is better; Δ values are percentage points unless noted.

### Main scenario: target_0.75 / 50/20/30

| Strategy | SLA viol. | Unserved Mbps | Unserved % | PRB util. | Jain | Reconfig/dec. | Infeasible | ms/dec. | ΔSLA vs Static (95% CI) | ΔUnserved % vs Static (95% CI) |
|---|---|---|---|---|---|---|---|---|---|---|
| Static | 0.09% | 0.02 | 0.29% | 3.1% | 1.000 | 0.00 | 0 | 0.2 | - | - |
| Equal | 0.00% | 0.00 | 0.00% | 3.1% | 1.000 | 0.05 | 0 | 0.2 | -0.09pp [-0.195pp, 0.000pp] | -0.29pp [-0.620%, 0.000%] |
| Rule-Based | 0.33% | 0.00 | 0.05% | 3.1% | 1.000 | 3.06 | 0 | 1.2 | 0.24pp [0.065pp, 0.435pp] | -0.25pp [-0.499%, 0.000%] |
| Optimized-reactive | 0.00% | 0.00 | 0.00% | 3.1% | 1.000 | 0.43 | 0 | 12.3 | -0.09pp [-0.195pp, 0.000pp] | -0.29pp [-0.620%, 0.000%] |
| Optimized-predictive | 0.00% | 0.00 | 0.00% | 3.1% | 1.000 | 0.11 | 0 | 10.8 | -0.09pp [-0.195pp, 0.000pp] | -0.29pp [-0.620%, 0.000%] |

## Sensitivity verdict

| Strategy | Scenario | ΔSLA | ΔUnserved % | Better on both vs Static |
|---|---|---|---|---|
| Optimized-reactive | target_0.60 / 50/20/30 | -0.07pp | -0.13pp | yes |
| Optimized-reactive | target_0.60 / 70/10/20 | 0.00pp | 0.00pp | no clear benefit |
| Optimized-reactive | target_0.60 / 34/33/33 | -0.07pp | -0.21pp | yes |
| Optimized-reactive | target_0.75 / 50/20/30 | -0.09pp | -0.29pp | yes |
| Optimized-reactive | target_0.75 / 70/10/20 | -0.09pp | -0.01pp | yes |
| Optimized-reactive | target_0.75 / 34/33/33 | -0.13pp | -0.42pp | yes |
| Optimized-reactive | target_0.90 / 50/20/30 | -0.17pp | -0.47pp | yes |
| Optimized-reactive | target_0.90 / 70/10/20 | -0.11pp | -0.24pp | yes |
| Optimized-reactive | target_0.90 / 34/33/33 | -0.22pp | -0.65pp | yes |
| Optimized-reactive | no calibration beyond unit conversion / 50/20/30 | 0.00pp | 0.00pp | no clear benefit |
| Optimized-predictive | target_0.60 / 50/20/30 | -0.07pp | -0.13pp | yes |
| Optimized-predictive | target_0.60 / 70/10/20 | 0.00pp | 0.00pp | no clear benefit |
| Optimized-predictive | target_0.60 / 34/33/33 | -0.07pp | -0.21pp | yes |
| Optimized-predictive | target_0.75 / 50/20/30 | -0.09pp | -0.29pp | yes |
| Optimized-predictive | target_0.75 / 70/10/20 | -0.09pp | -0.01pp | yes |
| Optimized-predictive | target_0.75 / 34/33/33 | -0.13pp | -0.42pp | yes |
| Optimized-predictive | target_0.90 / 50/20/30 | -0.13pp | -0.45pp | yes |
| Optimized-predictive | target_0.90 / 70/10/20 | -0.07pp | -0.22pp | yes |
| Optimized-predictive | target_0.90 / 34/33/33 | -0.17pp | -0.62pp | yes |
| Optimized-predictive | no calibration beyond unit conversion / 50/20/30 | 0.00pp | 0.00pp | no clear benefit |

Across the grid: Optimized-reactive: 8/10 scenarios better on both SLA and unserved share (does not hold); Optimized-predictive: 8/10 scenarios better on both SLA and unserved share (does not hold)

## Cases with no benefit or worse

| Scenario | Strategy | Metric | Difference | 95% CI | Verdict |
|---|---|---|---|---|---|
| target_0.60 / 70/10/20 | Optimized-reactive | sla_violation_rate | 0.000 | [0.000, 0.000] | no benefit |
| target_0.60 / 70/10/20 | Optimized-reactive | unserved_demand_pct | 0.000 | [0.000, 0.000] | no benefit |
| target_0.60 / 70/10/20 | Optimized-predictive | sla_violation_rate | 0.000 | [0.000, 0.000] | no benefit |
| target_0.60 / 70/10/20 | Optimized-predictive | unserved_demand_pct | 0.000 | [0.000, 0.000] | no benefit |
| no calibration beyond unit conversion / 50/20/30 | Optimized-reactive | sla_violation_rate | 0.000 | [0.000, 0.000] | no benefit |
| no calibration beyond unit conversion / 50/20/30 | Optimized-reactive | unserved_demand_pct | 0.000 | [0.000, 0.000] | no benefit |
| no calibration beyond unit conversion / 50/20/30 | Optimized-predictive | sla_violation_rate | 0.000 | [0.000, 0.000] | no benefit |
| no calibration beyond unit conversion / 50/20/30 | Optimized-predictive | unserved_demand_pct | 0.000 | [0.000, 0.000] | no benefit |

## Calibration assumptions

- Target peak utilization grid: 0.60, 0.75, 0.90; slice split grid: 50/20/30, 70/10/20, 34/33/33.
- Calibration adjusts the modeled eta (Mbps per PRB) from the TRAIN split peak to a target utilization. It is an assumption, not a network measurement. The 'no calibration beyond unit conversion' case keeps eta=1.0; only the documented MB/900s -> Mbps unit conversion is applied.
- No calibration beyond unit conversion: eta=1.0; only the documented MB/900s -> Mbps conversion is applied.

## Provenance

| Field | Value |
|---|---|
| Data descriptor DOI | 10.1038/s41597-026-07723-0 |
| Zenodo record DOI | 10.5281/zenodo.17815388 |
| Sample SHA-256 | bb672f7d09d2cda03b9af8e34fe0f9522ad796fc6aad0f2253f752fd871f8494 |
| SHA verified | bb672f7d09d2cda03b9af8e34fe0f9522ad796fc6aad0f2253f752fd871f8494 |
| License | CC BY 4.0 |
| Test window | [1152, 1343] |
| Train steps | 1075 |
| Test steps used | 192 |
| Bootstrap resamples | 400 |
| Library versions | {"numpy": "2.4.3", "pandas": "3.1.1", "python": "3.12.10", "scikit-learn": "1.9.0", "scipy": "1.17.1", "streamlit": "1.67.0"} |

Model selection: {"Site 107|S1": "hist_gradient_boosting", "Site 107|S2": "hist_gradient_boosting", "Site 107|S3": "last_value", "Site 109|S1": "moving_average", "Site 109|S2": "hist_gradient_boosting", "Site 109|S3": "moving_average", "Site 126|S1": "last_value", "Site 126|S2": "hist_gradient_boosting"}

If a candidate model or scenario failed, it is reported in the machine-readable JSON; no values were estimated or invented.
