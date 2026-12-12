"""Integration tests for simulator + domain adapter (Slice 1)."""
from __future__ import annotations

import pytest

from src.data.demo_data import build_balanced_demo_network
from src.simulation.adapter import allocation_from_network, network_to_sim_config
from src.simulation.kpi_calculator import compute_kpis
from src.simulation.models import SimulationError
from src.simulation.simulator import Simulator


def test_adapter_builds_valid_config_from_demo_network():
    net = build_balanced_demo_network()
    cfg = network_to_sim_config(net, seed=42, steps=10)
    assert len(cfg.cells) == 3
    assert cfg.seed == 42
    assert cfg.steps == 10
    for cell in cfg.cells:
        assert cell.total_prb == 100
        assert {s.slice_type for s in cell.slices} == {"eMBB", "URLLC", "mMTC"}


def test_full_step_with_demo_allocations():
    net = build_balanced_demo_network()
    cfg = network_to_sim_config(net, seed=42, steps=5)
    sim = Simulator(cfg)
    for cid, alloc in allocation_from_network(net).items():
        sim.apply_allocation(cid, alloc)
    df = sim.run()
    assert len(df) == 5 * 3 * 3  # steps * cells * slices
    kpis = compute_kpis(df)
    assert 0 <= kpis["prb_utilization"] <= 1
    assert kpis["p95_latency_ms"] >= kpis["avg_latency_ms"] >= 0
    assert 0 <= kpis["sla_violation_rate"] <= 1


def test_reset_reproducibility_via_adapter():
    net = build_balanced_demo_network()
    cfg = network_to_sim_config(net, seed=123, steps=8)
    sim = Simulator(cfg)
    for cid, alloc in allocation_from_network(net).items():
        sim.apply_allocation(cid, alloc)
    first = sim.run()
    sim.reset()
    for cid, alloc in allocation_from_network(net).items():
        sim.apply_allocation(cid, alloc)
    second = sim.run()
    assert first.equals(second)


def test_invalid_allocation_rejected_integration():
    net = build_balanced_demo_network()
    cfg = network_to_sim_config(net, seed=1, steps=2)
    sim = Simulator(cfg)
    before = dict(sim.allocations["cell-001"])
    with pytest.raises(SimulationError):
        sim.apply_allocation("cell-001", {"eMBB": 999, "URLLC": 1, "mMTC": 1})
    assert sim.allocations["cell-001"] == before


def test_same_seed_same_results_via_adapter():
    net = build_balanced_demo_network()
    cfg1 = network_to_sim_config(net, seed=77, steps=6)
    cfg2 = network_to_sim_config(net, seed=77, steps=6)
    df1 = Simulator(cfg1).run()
    df2 = Simulator(cfg2).run()
    assert df1.equals(df2)
