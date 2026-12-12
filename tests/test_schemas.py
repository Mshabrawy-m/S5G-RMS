"""Tests for core schemas."""
from __future__ import annotations

from src.core.schemas import (
    AgentRun,
    AllocationResult,
    Cell,
    Network,
    NetworkSlice,
    SliceSLA,
    SliceType,
    TrafficObservation,
)


def test_slice_type_enum_values():
    assert SliceType.EMBB.value == "eMBB"
    assert SliceType.URLLC.value == "URLLC"
    assert SliceType.MMTC.value == "mMTC"


def test_slice_sla_creation():
    sla = SliceSLA(
        min_prbs=10,
        max_prbs=40,
        target_throughput_mbps=100.0,
        max_latency_ms=50.0,
        max_packet_loss_pct=2.0,
        priority_weight=1.5,
    )
    assert sla.min_prbs == 10
    assert sla.max_prbs == 40
    assert sla.priority_weight == 1.5


def test_network_slice_creation():
    sl = NetworkSlice(
        slice_id="s1",
        name="eMBB Slice",
        slice_type=SliceType.EMBB,
        sla=SliceSLA(10, 50, 100.0, 50.0, 2.0),
        active_devices=30,
        allocated_prbs=20,
    )
    assert sl.slice_type == SliceType.EMBB
    assert sl.allocated_prbs == 20


def test_cell_and_network_creation():
    sl = NetworkSlice(
        slice_id="c1-embb",
        name="eMBB",
        slice_type=SliceType.EMBB,
        sla=SliceSLA(10, 60, 100.0, 50.0, 2.0),
    )
    cell = Cell(cell_id="c1", name="Cell 1", total_prbs=100, slices=[sl], location="Test")
    net = Network(network_id="n1", name="Net", cells=[cell], description="desc")
    assert net.cells[0].slices[0].slice_id == "c1-embb"
    assert net.name == "Net"


def test_traffic_observation_creation():
    obs = TrafficObservation(
        timestamp="2026-01-01T00:00:00Z",
        step=1,
        cell_id="c1",
        slice_id="s1",
        slice_type=SliceType.URLLC,
        demand_prbs=20,
        connected_devices=10,
        traffic_demand_mbps=15.0,
        observed_latency_ms=8.0,
    )
    assert obs.step == 1
    assert obs.slice_type == SliceType.URLLC
    assert obs.connected_devices == 10


def test_allocation_result_creation():
    res = AllocationResult(
        step=1,
        cell_id="c1",
        slice_id="s1",
        slice_type=SliceType.MMTC,
        allocated_prbs=15,
        demand_prbs=12,
        sla_met=True,
        utilization_pct=80.0,
    )
    assert res.sla_met is True
    assert res.allocated_prbs == 15


def test_agent_run_creation():
    run = AgentRun(
        run_id="r1",
        timestamp="2026-01-01T00:00:00Z",
        scenario_name="Demo",
        mode="rule_based",
        summary="ok",
        recommendations=["Increase URLLC PRBs"],
        metrics={"sla_violations": 0},
    )
    assert run.mode == "rule_based"
    assert run.recommendations[0].startswith("Increase")
