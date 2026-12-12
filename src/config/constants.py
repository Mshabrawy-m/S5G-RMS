"""Project-wide constants for S5G-RMS.

All values are simplified modeled profiles for simulation only.
They are NOT real 5G network measurements or vendor configurations.
"""

# --- Simulation limits (Streamlit Community Cloud safe) ---
MIN_PRBS_PER_CELL = 10
MAX_PRBS_PER_CELL = 200
DEFAULT_PRBS_PER_CELL = 100

MAX_CELLS = 12
MAX_SLICES_PER_CELL = 6
MAX_SIM_STEPS = 200
DEFAULT_SIM_STEPS = 20

# --- Utilization thresholds (percent of allocated PRBs used by demand) ---
UTIL_WARNING_PCT = 75.0
UTIL_CRITICAL_PCT = 90.0

# --- SLA status labels (text-first; never color-only) ---
STATUS_HEALTHY = "Healthy"
STATUS_WARNING = "Warning"
STATUS_VIOLATED = "Violated"

# --- Simplified modeled slice profiles (simulation defaults) ---
# These are illustrative teaching/demo values, not real 5G KPIs.
SLICE_PROFILE_DEFAULTS = {
    "eMBB": {
        "name": "Enhanced Mobile Broadband",
        "min_prbs": 20,
        "max_prbs": 60,
        "target_throughput_mbps": 100.0,
        "max_latency_ms": 50.0,
        "max_packet_loss_pct": 2.0,
        "priority_weight": 1.0,
        "typical_devices": 60,
    },
    "URLLC": {
        "name": "Ultra-Reliable Low Latency",
        "min_prbs": 15,
        "max_prbs": 40,
        "target_throughput_mbps": 20.0,
        "max_latency_ms": 10.0,
        "max_packet_loss_pct": 0.1,
        "priority_weight": 2.0,
        "typical_devices": 20,
    },
    "mMTC": {
        "name": "Massive Machine-Type Comms",
        "min_prbs": 10,
        "max_prbs": 30,
        "target_throughput_mbps": 5.0,
        "max_latency_ms": 100.0,
        "max_packet_loss_pct": 5.0,
        "priority_weight": 0.8,
        "typical_devices": 200,
    },
}

# --- Demo scenario ---
DEMO_SEED = 42
DEMO_SCENARIO_NAME = "Balanced Network"
