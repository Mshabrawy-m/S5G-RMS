"""Core domain schemas for S5G-RMS (simulation-only).

Aligned to PROJECT_BLUEPRINT.md §7 (extended, not rewritten from scratch).
All values represent simulated/modelled data, not real 5G measurements.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


class SliceType(str, Enum):
    """Supported network slice types (simplified modeled profiles)."""

    EMBB = "eMBB"
    URLLC = "URLLC"
    MMTC = "mMTC"


@dataclass
class SliceSLA:
    """Service-level targets for a slice (simplified modeled profile)."""

    min_prbs: int
    max_prbs: int
    target_throughput_mbps: float
    max_latency_ms: float
    max_packet_loss_pct: float
    priority_weight: float = 1.0


@dataclass
class NetworkSlice:
    """A logical network slice within a cell (Blueprint §7.3)."""

    slice_id: str
    slice_type: SliceType
    device_count: int = 0
    traffic_demand_mbps: float = 0.0
    allocated_prbs: int = 0
    minimum_prbs: int = 0
    maximum_prbs: int = 0
    latency_target_ms: float = 0.0
    throughput_target_mbps: float = 0.0
    priority_weight: float = 1.0
    # Convenience/display fields (kept for compatibility)
    name: str = ""
    sla: Optional[SliceSLA] = None
    active_devices: int = 0  # alias for device_count

    def __post_init__(self) -> None:
        # sync device_count/active_devices
        if self.active_devices and not self.device_count:
            self.device_count = self.active_devices
        if self.device_count and not self.active_devices:
            self.active_devices = self.device_count
        if self.sla is None:
            self.sla = SliceSLA(
                min_prbs=self.minimum_prbs,
                max_prbs=self.maximum_prbs,
                target_throughput_mbps=self.throughput_target_mbps,
                max_latency_ms=self.latency_target_ms,
                max_packet_loss_pct=5.0,
                priority_weight=self.priority_weight,
            )
        # Keep mirrored fields consistent when SLA is the source of truth
        if self.minimum_prbs == 0 and self.sla.min_prbs:
            self.minimum_prbs = self.sla.min_prbs
        if self.maximum_prbs == 0 and self.sla.max_prbs:
            self.maximum_prbs = self.sla.max_prbs
        if self.latency_target_ms == 0 and self.sla.max_latency_ms:
            self.latency_target_ms = self.sla.max_latency_ms
        if self.throughput_target_mbps == 0 and self.sla.target_throughput_mbps:
            self.throughput_target_mbps = self.sla.target_throughput_mbps
        if self.priority_weight == 1.0 and self.sla.priority_weight != 1.0:
            self.priority_weight = self.sla.priority_weight
        if not self.name:
            self.name = f"{self.slice_type.value} Slice"


@dataclass
class Cell:
    """A simulated radio cell (Blueprint §7.2)."""

    cell_id: str
    label: str = ""
    total_prbs: int = 0
    available_bandwidth_mbps: float = 100.0
    slice_states: List[NetworkSlice] = field(default_factory=list)
    current_load: float = 0.0
    status: str = "Healthy"
    # Compatibility aliases
    location: str = ""
    name: str = ""
    slices: List[NetworkSlice] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.label and self.name:
            self.label = self.name
        if not self.name and self.label:
            self.name = self.label
        if self.slices and not self.slice_states:
            self.slice_states = self.slices
        if self.slice_states and not self.slices:
            self.slices = self.slice_states


@dataclass
class Network:
    """Top-level network containing simulated cells (Blueprint §7.1)."""

    network_id: str
    name: str
    cells: List[Cell] = field(default_factory=list)
    total_simulation_steps: int = 0
    current_step: int = 0
    random_seed: int = 42
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    description: str = ""


@dataclass
class TrafficObservation:
    """A single traffic/load observation (Blueprint §7.4)."""

    timestamp: str = ""
    cell_id: str = ""
    slice_type: SliceType = SliceType.EMBB
    traffic_demand_mbps: float = 0.0
    served_traffic_mbps: float = 0.0
    connected_devices: int = 0
    allocated_prbs: int = 0
    observed_latency_ms: float = 0.0
    # Simulation-step convenience fields
    step: int = 0
    slice_id: str = ""
    demand_prbs: int = 0
    requested_throughput_mbps: float = 0.0
    requested_latency_ms: float = 0.0


@dataclass
class AllocationResult:
    """Allocation outcome (Blueprint §7.5)."""

    allocation_id: str = ""
    cell_id: str = ""
    strategy: str = ""
    allocation_by_slice: Dict[str, int] = field(default_factory=dict)
    objective_value: Optional[float] = None
    solver_status: str = ""
    is_feasible: bool = True
    validation_messages: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    # Per-slice convenience fields
    step: int = 0
    slice_id: str = ""
    slice_type: Optional[SliceType] = None
    allocated_prbs: int = 0
    demand_prbs: int = 0
    sla_met: bool = True
    utilization_pct: float = 0.0
    throughput_mbps: float = 0.0
    latency_ms: float = 0.0
    packet_loss_pct: float = 0.0
    notes: str = ""


@dataclass
class AgentRun:
    """Record of an agent workflow run (Blueprint §7.6)."""

    run_id: str = ""
    user_request: str = ""
    workflow_steps: List[Dict[str, Any]] = field(default_factory=list)
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    agent_outputs: List[Dict[str, Any]] = field(default_factory=list)
    validation_status: str = "pending"
    final_summary: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    # Compatibility
    timestamp: str = ""
    scenario_name: str = ""
    mode: str = "manual"
    summary: str = ""
    recommendations: List[str] = field(default_factory=list)
    metrics: Dict[str, float] = field(default_factory=dict)
