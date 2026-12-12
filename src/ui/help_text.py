"""Contextual help text for S5G-RMS UI (simulation-only)."""

METRICS = {
    "avg_latency_ms": "Average end-to-end latency proxy across selected simulated observations (ms). Lower is better. Simulation proxy, not real radio latency.",
    "p95_latency_ms": "95th-percentile latency proxy (ms). Shows tail latency under simulated load.",
    "throughput_mbps": "Served throughput (Mbps) after PRB capacity and demand limits. Simulation output.",
    "sla_violation_rate": "Share of slice observations where simulated SLA status is Violated (0-1).",
    "unserved_demand_mbps": "Demand that could not be served due to PRB/capacity limits (Mbps).",
    "utilization_pct": "Used PRB capacity / available PRB capacity (%), from simulation.",
    "fairness_jain": "Jain's fairness index over slice served rates (1.0 = perfectly fair).",
}

SETTINGS = {
    "seed": "Random seed for deterministic simulation. Same seed + same config => identical results.",
    "steps": "Number of simulation time steps. Higher = longer run (capped for safety).",
    "prb": "Physical Resource Block (PRB): simplified radio resource unit allocated to slices.",
    "min_prb": "Minimum PRBs reserved for a slice. Hard constraint in optimizer/validator.",
    "max_prb": "Maximum PRBs a slice may receive. Hard constraint.",
    "horizon": "Forecast horizon (future steps). Capped to limit compute and uncertainty.",
}

GLOSSARY = {
    "PRB": "Physical Resource Block — simplified radio resource unit used as the allocation budget.",
    "SLA": "Service Level Agreement/target — simulated latency/throughput/loss targets per slice.",
    "eMBB": "Enhanced Mobile Broadband — high-throughput slice profile (simplified model).",
    "URLLC": "Ultra-Reliable Low-Latency Communications — low-latency priority slice profile (simplified model).",
    "mMTC": "Massive Machine-Type Communications — many-device/IoT-like slice profile (simplified model).",
    "MILP": "Mixed-Integer Linear Programming — optimizer formulation used for integer PRB allocation.",
    "QoS": "Quality of Service — measured/target service quality (latency, throughput, etc.).",
}

ASSUMPTIONS = [
    "Software-only simulation with simplified modeled profiles (not real 5G, not 3GPP-compliant).",
    "Traffic, capacity, latency, energy, and loss are transparent proxy models.",
    "All allocations are validated by deterministic Python rules before apply.",
    "Same seed + same config + same actions => repeatable results.",
]

LIMITATIONS = [
    "No real RAN/O-RAN/5G Core, no live operator data, no RF propagation model.",
    "ML forecasts are trained on simulated history only; may be inaccurate.",
    "LLM (Groq) is optional and used only for explanation/orchestration summaries; it never computes/applies KPIs or allocations.",
    "Results are for education/demo/research prototyping, not deployment decisions.",
]
