"""Simulation specs and observation record (self-contained, no Streamlit)."""
from __future__ import annotations

from dataclasses import dataclass, field

SLICE_TYPES = ("eMBB", "URLLC", "mMTC")
PATTERNS = ("constant", "periodic", "growth", "burst")
MAX_CELLS, MAX_STEPS = 20, 1000


class SimulationError(ValueError):
    """Invalid configuration or allocation (message is user-actionable)."""


@dataclass(frozen=True)
class SliceSpec:
    slice_type: str
    base_demand_mbps: float
    eta_mbps_per_prb: float      # effective capacity per PRB (simulation parameter)
    min_prb: int
    max_prb: int
    latency_target_ms: float
    throughput_target_mbps: float
    base_latency_ms: float       # L0
    congestion_k: float          # latency sensitivity to load
    priority: float = 1.0
    devices: int = 0
    pattern: str = "constant"
    pattern_params: dict = field(default_factory=dict)

    def __post_init__(self):
        e = []
        if self.slice_type not in SLICE_TYPES:
            e.append(f"slice_type must be one of {SLICE_TYPES}")
        if self.pattern not in PATTERNS:
            e.append(f"pattern must be one of {PATTERNS}")
        if self.base_demand_mbps < 0:
            e.append("base_demand_mbps must be >= 0")
        for n in ("eta_mbps_per_prb", "latency_target_ms", "priority"):
            if getattr(self, n) <= 0:
                e.append(f"{n} must be > 0")
        if self.min_prb < 0 or self.max_prb < self.min_prb:
            e.append("require 0 <= min_prb <= max_prb")
        if self.devices < 0:
            e.append("devices must be >= 0")
        if e:
            raise SimulationError(f"{self.slice_type}: " + "; ".join(e))


@dataclass(frozen=True)
class CellSpec:
    cell_id: str
    total_prb: int
    slices: tuple[SliceSpec, ...]
    idle_energy: float = 10.0
    energy_per_prb: float = 0.5

    def __post_init__(self):
        types = [s.slice_type for s in self.slices]
        e = []
        if self.total_prb <= 0:
            e.append("total_prb must be positive")
        if not self.slices or len(set(types)) != len(types):
            e.append("needs at least one slice, each slice type only once")
        need = sum(s.min_prb for s in self.slices)
        if need > self.total_prb:
            e.append(f"slice minimums ({need} PRB) exceed the cell budget ({self.total_prb} PRB); "
                     "lower a minimum or raise total_prb")
        if e:
            raise SimulationError(f"{self.cell_id}: " + "; ".join(e))


@dataclass(frozen=True)
class TrafficEvent:
    """Multiplies demand in [start, start+duration); None = all cells/slices."""
    start: int
    duration: int
    multiplier: float
    cell_id: str | None = None
    slice_type: str | None = None


@dataclass(frozen=True)
class SimConfig:
    cells: tuple[CellSpec, ...]
    seed: int = 42
    steps: int = 96
    noise_sigma: float = 0.05
    events: tuple[TrafficEvent, ...] = ()
    util_warning: float = 0.85       # utilization warning threshold
    latency_warning_frac: float = 0.8  # fraction of latency target
    # Optional real/user-provided data mode (additive; default keeps synthetic behavior)
    data_source: str = "simulated"  # "simulated" | "user_provided"
    data_source_label: str = "Synthetic traffic generator"

    def __post_init__(self):
        ids = [c.cell_id for c in self.cells]
        e = []
        if not 1 <= len(self.cells) <= MAX_CELLS or len(set(ids)) != len(ids):
            e.append(f"1..{MAX_CELLS} cells with unique ids required")
        if not 1 <= self.steps <= MAX_STEPS:
            e.append(f"steps must be within 1..{MAX_STEPS}")
        if self.noise_sigma < 0:
            e.append("noise_sigma must be >= 0")
        if e:
            raise SimulationError("; ".join(e))


@dataclass
class Observation:
    step: int
    cell_id: str
    slice_type: str
    devices: int
    demand_mbps: float
    capacity_mbps: float
    served_mbps: float
    unserved_mbps: float
    allocated_prb: int
    used_prb: float
    utilization: float      # offered load clipped to [0, 1]
    load_ratio: float       # demand/capacity, capped at 10 (>1 means overload)
    latency_ms: float       # illustrative proxy, capped
    packet_loss: float      # modeled proxy = unserved/demand
    energy_proxy: float
    sla_status: str         # Healthy | Warning | Violated
    # Row-level provenance (user-provided replay data only; defaults keep synthetic mode unchanged)
    is_filled: bool = False
    is_outlier_flagged: bool = False
