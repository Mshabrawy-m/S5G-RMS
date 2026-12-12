# Traffic CSV Schema (User-Provided / Simulation Input)

This schema is for optional CSV uploads in S5G-RMS. Uploaded data is treated as **user-provided/simulated input**, not real operator data.

## Required columns
- `timestamp` — ISO-like datetime (e.g., `2026-01-01T00:00:00Z`)
- `cell_id` — cell identifier (string)
- `slice_type` — one of `eMBB`, `URLLC`, `mMTC`
- `traffic_demand_mbps` — requested traffic (number, >= 0)

## Optional columns (validated if present)
- `connected_devices` — integer >= 0
- `available_prbs` — integer >= 0
- `allocated_prbs` — integer >= 0
- `observed_latency_ms` — number >= 0
- `throughput_mbps` — number >= 0

## Validation rules
- Required columns must exist and have no missing values.
- Timestamps must parse as datetimes.
- `slice_type` values must be valid.
- Numeric columns must be numeric and non-negative; integer columns must be integers.
- Duplicate rows for (`timestamp`, `cell_id`, `slice_type`) are rejected.
- File/row limits apply (see app settings).

## Example
See `data/examples/example_traffic.csv`.
