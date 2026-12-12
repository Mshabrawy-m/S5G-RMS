"""Tests for Slice 3 optimization (deterministic, constraint-aware)."""
from __future__ import annotations

import copy

import pandas as pd

from src.optimization.allocation_solver import objective_value_for_allocation, optimize_allocation
from src.optimization.allocation_validator import validate_allocation_for_config, validate_cell_allocation
from src.optimization.baseline_strategies import equal_allocation, rule_based_allocation, static_allocation
from src.optimization.models import ObjectiveProfile
from src.simulation.presets import balanced_config, embb_surge_config, hotspot_config, mixed_traffic_config
from src.simulation.simulator import Simulator


def _initial_prev(cfg):
    sim = Simulator(cfg)
    return {cid: dict(a) for cid, a in sim.allocations.items()}


def _demands_from_cfg(cfg, factor=1.0):
    return {c.cell_id: {s.slice_type: s.base_demand_mbps * factor for s in c.slices} for c in cfg.cells}


def test_optimizer_constraints_respected_property_style():
    cfgs = [balanced_config(), embb_surge_config(), hotspot_config(), mixed_traffic_config()]
    profile = ObjectiveProfile()
    for cfg in cfgs:
        prev = _initial_prev(cfg)
        for factor in [0.5, 1.0, 1.5, 2.5]:
            demands = _demands_from_cfg(cfg, factor)
            res = optimize_allocation(cfg, demands_by_cell=demands, previous_allocations=prev, profile=profile)
            assert res.solver_status == "ok"
            assert res.feasible
            assert res.constraint_status == "valid"
            report = validate_allocation_for_config(cfg, res.allocation_by_cell, previous_allocations=prev)
            assert report.ok, report.errors
            # integer and bounds/budget
            for cell in cfg.cells:
                alloc = res.allocation_by_cell[cell.cell_id]
                assert set(alloc.keys()) == {s.slice_type for s in cell.slices}
                total = 0
                for s in cell.slices:
                    x = alloc[s.slice_type]
                    assert isinstance(x, int)
                    assert s.min_prb <= x <= s.max_prb
                    total += x
                assert total <= cell.total_prb


def test_optimizer_same_input_same_output():
    cfg = embb_surge_config(seed=42, steps=48)
    prev = _initial_prev(cfg)
    demands = _demands_from_cfg(cfg, 1.2)
    profile = ObjectiveProfile(w_unserved=9, w_latency=4, w_imbalance=0.3, w_reconfig=0.1)
    r1 = optimize_allocation(cfg, demands_by_cell=demands, previous_allocations=prev, profile=profile)
    r2 = optimize_allocation(cfg, demands_by_cell=demands, previous_allocations=prev, profile=profile)
    assert r1.allocation_by_cell == r2.allocation_by_cell
    assert r1.objective_value == r2.objective_value
    assert r1.solver_status == r2.solver_status


def test_optimizer_never_worse_than_static_on_its_objective():
    cfg = embb_surge_config(seed=42, steps=48)
    prev = _initial_prev(cfg)
    demands = _demands_from_cfg(cfg, 1.3)
    profile = ObjectiveProfile()
    static = static_allocation(cfg, previous_allocations=prev, demands_by_cell=demands)
    opt = optimize_allocation(cfg, demands_by_cell=demands, previous_allocations=prev, profile=profile)
    static_obj = objective_value_for_allocation(cfg, static.allocation_by_cell, demands_by_cell=demands, previous_allocations=prev, profile=profile)
    opt_obj = objective_value_for_allocation(cfg, opt.allocation_by_cell, demands_by_cell=demands, previous_allocations=prev, profile=profile)
    assert opt.solver_status == "ok"
    assert opt_obj <= static_obj + 1e-9


def test_infeasible_keeps_previous_and_reports_conflict():
    cfg = balanced_config()
    prev = _initial_prev(cfg)
    # impossible reservation: exceeds budget
    profile = ObjectiveProfile(reserved_urllc_prbs=999)
    res = optimize_allocation(cfg, demands_by_cell=_demands_from_cfg(cfg), previous_allocations=prev, profile=profile)
    assert res.solver_status == "infeasible"
    assert res.feasible is False
    assert res.allocation_by_cell == prev  # unchanged
    assert any("infeasible" in e.lower() for e in res.errors + res.warnings)


def test_validator_rejects_invalid_allocations():
    cfg = balanced_config()
    cell = cfg.cells[0]
    # missing key
    bad = {"eMBB": 10, "URLLC": 10}
    rep = validate_cell_allocation(cell, bad)
    assert not rep.ok
    assert any("missing" in e.lower() for e in rep.errors)

    # unexpected key
    bad2 = {"eMBB": 10, "URLLC": 10, "mMTC": 10, "XYZ": 1}
    rep2 = validate_cell_allocation(cell, bad2)
    assert not rep2.ok
    assert any("unexpected" in e.lower() for e in rep2.errors)

    # non-integer
    bad3 = {"eMBB": 10.5, "URLLC": 10, "mMTC": 10}
    rep3 = validate_cell_allocation(cell, bad3)
    assert not rep3.ok

    # budget exceeded
    bad4 = {"eMBB": 70, "URLLC": 40, "mMTC": 30}  # sum 140 > 100
    rep4 = validate_cell_allocation(cell, bad4)
    assert not rep4.ok
    assert any("budget" in e.lower() or "exceeds" in e.lower() for e in rep4.errors)

    # wrong cell / scenario mismatch
    report = validate_allocation_for_config(cfg, {cell.cell_id: {"eMBB": 50, "URLLC": 30, "mMTC": 20}, "C99": {"eMBB": 1}})
    assert not report.ok
    assert any("unknown cell" in e.lower() or "not selected" in e.lower() for e in report.errors)


def test_integration_optimize_validate_apply_step():
    cfg = balanced_config(seed=42, steps=10)
    sim = Simulator(cfg)
    prev = {cid: dict(a) for cid, a in sim.allocations.items()}
    demands = {c.cell_id: {s.slice_type: s.base_demand_mbps * 1.4 for s in c.slices} for c in cfg.cells}
    res = optimize_allocation(cfg, demands_by_cell=demands, previous_allocations=prev, profile=ObjectiveProfile())
    assert res.feasible
    report = validate_allocation_for_config(cfg, res.allocation_by_cell, previous_allocations=prev)
    assert report.ok
    # apply then step
    for cid, alloc in res.allocation_by_cell.items():
        sim.apply_allocation(cid, alloc)
    obs = sim.step()
    assert len(obs) > 0
    df = sim.history_df()
    assert not df.empty
    assert (df["allocated_prb"] >= 0).all()


def test_baselines_return_structured_results_and_respect_constraints():
    cfg = mixed_traffic_config(seed=7, steps=24)
    prev = _initial_prev(cfg)
    demands = _demands_from_cfg(cfg, 1.1)
    for res in [
        static_allocation(cfg, previous_allocations=prev, demands_by_cell=demands),
        equal_allocation(cfg, previous_allocations=prev, demands_by_cell=demands),
        rule_based_allocation(cfg, previous_allocations=prev, demands_by_cell=demands),
    ]:
        assert res.constraint_status == "valid"
        assert res.feasible
        report = validate_allocation_for_config(cfg, res.allocation_by_cell)
        assert report.ok, (res.strategy, report.errors)
        assert isinstance(res.expected_kpis, dict)
        assert "expected_unserved_mbps" in res.expected_kpis
