"""Demo scenario data for S5G-RMS.

Provides small, valid, deterministic demo scenarios for first-run demonstration.
All values are simplified modeled profiles for simulation only.
"""
from __future__ import annotations

from src.config.constants import DEMO_SCENARIO_NAME, DEMO_SEED, SLICE_PROFILE_DEFAULTS
from src.core.schemas import Cell, Network, NetworkSlice, SliceSLA, SliceType
from src.core.validators import validate_network, validate_or_raise


def _make_slice(cell_prefix: str, slice_type: SliceType, allocated_prbs: int, active_devices: int) -> NetworkSlice:
    profile = SLICE_PROFILE_DEFAULTS[slice_type.value]
    sla = SliceSLA(
        min_prbs=profile["min_prbs"],
        max_prbs=profile["max_prbs"],
        target_throughput_mbps=profile["target_throughput_mbps"],
        max_latency_ms=profile["max_latency_ms"],
        max_packet_loss_pct=profile["max_packet_loss_pct"],
        priority_weight=profile["priority_weight"],
    )
    return NetworkSlice(
        slice_id=f"{cell_prefix}-{slice_type.value.lower()}",
        name=f"{slice_type.value} - {profile['name']}",
        slice_type=slice_type,
        sla=sla,
        active_devices=active_devices,
        device_count=active_devices,
        allocated_prbs=allocated_prbs,
        minimum_prbs=sla.min_prbs,
        maximum_prbs=sla.max_prbs,
        latency_target_ms=sla.max_latency_ms,
        throughput_target_mbps=sla.target_throughput_mbps,
        priority_weight=sla.priority_weight,
    )


def build_balanced_demo_network() -> Network:
    """Build the default 'Balanced Network' demo scenario.

    3 cells x 3 slices (eMBB, URLLC, mMTC). Total PRBs per cell = 100.
    Allocations sum to 100 and respect each slice's min/max.
    Fixed seed is exposed via DEMO_SEED for deterministic simulation use.
    """
    cells = [
        Cell(
            cell_id="cell-001",
            label="Downtown Macro Cell",
            total_prbs=100,
            available_bandwidth_mbps=100.0,
            location="Urban Center",
            slices=[
                _make_slice("cell-001", SliceType.EMBB, allocated_prbs=45, active_devices=55),
                _make_slice("cell-001", SliceType.URLLC, allocated_prbs=30, active_devices=18),
                _make_slice("cell-001", SliceType.MMTC, allocated_prbs=25, active_devices=180),
            ],
        ),
        Cell(
            cell_id="cell-002",
            label="Campus Small Cell",
            total_prbs=100,
            available_bandwidth_mbps=100.0,
            location="University Campus",
            slices=[
                _make_slice("cell-002", SliceType.EMBB, allocated_prbs=50, active_devices=70),
                _make_slice("cell-002", SliceType.URLLC, allocated_prbs=25, active_devices=12),
                _make_slice("cell-002", SliceType.MMTC, allocated_prbs=25, active_devices=150),
            ],
        ),
        Cell(
            cell_id="cell-003",
            label="Industrial Edge Cell",
            total_prbs=100,
            available_bandwidth_mbps=100.0,
            location="Industrial Park",
            slices=[
                _make_slice("cell-003", SliceType.EMBB, allocated_prbs=35, active_devices=30),
                _make_slice("cell-003", SliceType.URLLC, allocated_prbs=35, active_devices=25),
                _make_slice("cell-003", SliceType.MMTC, allocated_prbs=30, active_devices=220),
            ],
        ),
    ]

    network = Network(
        network_id="net-demo-001",
        name=DEMO_SCENARIO_NAME,
        description=(
            "A balanced 3-cell, 3-slice demo scenario with simplified modeled profiles. "
            "Used for simulation demonstration only."
        ),
        cells=cells,
        random_seed=DEMO_SEED,
        total_simulation_steps=0,
        current_step=0,
    )
    validate_or_raise(validate_network(network))
    return network


def get_demo_metadata() -> dict:
    """Return metadata describing the demo scenario."""
    return {
        "name": DEMO_SCENARIO_NAME,
        "seed": DEMO_SEED,
        "cells": 3,
        "slices_per_cell": 3,
        "total_prbs_per_cell": 100,
        "profile": "Simplified modeled profiles (simulation only)",
    }
