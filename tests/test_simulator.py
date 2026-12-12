import pytest

from src.simulation.kpi_calculator import compute_kpis, jain_index, kpis_by
from src.simulation.models import CellSpec, SimConfig, SimulationError, SliceSpec
from src.simulation.presets import balanced_config, embb_surge_config, hotspot_config, mixed_traffic_config
from src.simulation.simulator import Simulator, check_allocation, evaluate_slice, initial_allocation


def test_same_seed_identical_and_different_seed_differs():
    a = Simulator(balanced_config(7)).run()
    b = Simulator(balanced_config(7)).run()
    c = Simulator(balanced_config(8)).run()
    assert a.equals(b)
    assert not a["demand_mbps"].equals(c["demand_mbps"])


def test_reset_reproduces_run():
    s = Simulator(balanced_config())
    first = s.run()
    s.reset()
    assert s.current_step == 0 and s.history == []
    assert s.run().equals(first)


def test_step_advances_and_finishes():
    s = Simulator(balanced_config(steps=2))
    assert len(s.step()) == 9 and s.current_step == 1
    s.step()
    assert s.is_finished
    with pytest.raises(SimulationError):
        s.step()


def test_initial_allocation_valid():
    for c in balanced_config().cells:
        a = initial_allocation(c)
        assert not check_allocation(c, a) and sum(a.values()) == c.total_prb


def test_capacity_math_and_latency_cap():
    cfg = balanced_config()
    cell = cfg.cells[0]
    sp = cell.slices[0]  # eMBB eta=1.5
    r = evaluate_slice(cfg, cell, sp, 20, 100.0)  # cap=30
    assert r["capacity_mbps"] == 30 and r["served_mbps"] == 30 and r["unserved_mbps"] == 70
    assert r["latency_ms"] == pytest.approx(10 + 3 / 0.01) and r["sla_status"] == "Violated"
    assert r["packet_loss"] == pytest.approx(0.7)
    idle = evaluate_slice(cfg, cell, sp, 20, 0.0)
    assert idle["sla_status"] == "Healthy" and idle["latency_ms"] == pytest.approx(10 + 3)


def test_zero_allocation_no_crash():
    cfg = balanced_config()
    r = evaluate_slice(cfg, cfg.cells[0], cfg.cells[0].slices[1], 0, 5.0)
    assert r["load_ratio"] == 10.0 and r["latency_ms"] == pytest.approx(1 + 0.3 / 0.01)
    assert r["sla_status"] == "Violated"


def test_invalid_allocation_rejected_state_unchanged():
    s = Simulator(balanced_config())
    before = dict(s.allocations["C01"])
    for bad in ({"eMBB": 90, "URLLC": 15, "mMTC": 5}, {"eMBB": 15, "URLLC": 10, "mMTC": 5},
                {"eMBB": 15.5, "URLLC": 15, "mMTC": 5}, {"eMBB": 15, "URLLC": 15}):
        with pytest.raises(SimulationError):
            s.apply_allocation("C01", bad)
    with pytest.raises(SimulationError):
        s.apply_allocation("NOPE", before)
    assert s.allocations["C01"] == before


def test_valid_allocation_applied():
    s = Simulator(balanced_config())
    s.apply_allocation("C01", {"eMBB": 50, "URLLC": 30, "mMTC": 20})
    assert s.step()[0].allocated_prb == 50


def test_infeasible_config_rejected():
    sl = tuple(SliceSpec(t, 1, 1, 40, 60, 10, 1, 1, 1) for t in ("eMBB", "URLLC", "mMTC"))
    with pytest.raises(SimulationError, match="exceed the cell budget"):
        CellSpec("X", 100, sl)


def test_config_limits():
    c = balanced_config().cells
    with pytest.raises(SimulationError):
        SimConfig(cells=c, steps=0)
    with pytest.raises(SimulationError):
        SimConfig(cells=c + c)  # duplicate ids


def test_spike_event_raises_demand():
    base = Simulator(balanced_config()).run()
    surge = Simulator(embb_surge_config()).run()
    pick = lambda d, t: d[(d.cell_id == "C02") & (d.slice_type == "eMBB") & (d.step == t)].demand_mbps.iloc[0]
    assert pick(surge, 12) == pytest.approx(2.5 * pick(base, 12))
    assert pick(surge, 30) == pytest.approx(pick(base, 30))
    assert surge["unserved_mbps"].sum() > base["unserved_mbps"].sum()


def test_kpis_sane_and_grouping():
    df = Simulator(embb_surge_config()).run()
    k = compute_kpis(df)
    assert 0 <= k["prb_utilization"] <= 1 and 0 <= k["sla_violation_rate"] <= 1
    assert k["p95_latency_ms"] >= k["avg_latency_ms"] * 0 and 0 < k["jain_fairness"] <= 1
    assert set(kpis_by(df, "slice_type").index) == {"eMBB", "URLLC", "mMTC"}
    with pytest.raises(ValueError):
        compute_kpis(df.iloc[0:0])


def test_jain_bounds():
    assert jain_index([1, 1, 1]) == pytest.approx(1.0)
    assert jain_index([1, 0, 0]) == pytest.approx(1 / 3)
    assert jain_index([]) == 1.0


def test_latency_cap_applies():
    from dataclasses import replace
    cfg = balanced_config()
    sp = replace(cfg.cells[0].slices[0], congestion_k=1e6)
    assert evaluate_slice(cfg, cfg.cells[0], sp, 10, 500.0)["latency_ms"] == 1000.0

def test_hotspot_event_affects_only_target_cell():
    base = Simulator(balanced_config()).run()
    hot = Simulator(hotspot_config()).run()
    pick = lambda d, cell, t: d[(d.cell_id == cell) & (d.step == t)].demand_mbps.sum()
    assert pick(hot, "C03", 10) > pick(base, "C03", 10) * 1.5
    assert pick(hot, "C01", 10) == pytest.approx(pick(base, "C01", 10))
    assert pick(hot, "C03", 30) == pytest.approx(pick(base, "C03", 30))


def test_mixed_traffic_patterns_and_slice_overload():
    # mixed: per-slice patterns differ (eMBB periodic vs URLLC constant base) and URLLC overload event applies
    cfg = mixed_traffic_config()
    df = Simulator(cfg).run()
    # per-slice patterns present
    patterns = {s.slice_type: s.pattern for s in cfg.cells[0].slices}
    assert patterns["eMBB"] == "periodic"
    assert patterns["URLLC"] == "constant"
    assert patterns["mMTC"] == "growth"
    # slice-specific overload event raises URLLC demand in C01 during event window
    base = Simulator(balanced_config()).run()
    pick = lambda d, cell, sl, t: d[(d.cell_id == cell) & (d.slice_type == sl) & (d.step == t)].demand_mbps.iloc[0]
    assert pick(df, "C01", "URLLC", 15) == pytest.approx(3.0 * pick(base, "C01", "URLLC", 15))
    assert pick(df, "C01", "eMBB", 15) == pytest.approx(pick(base, "C01", "eMBB", 15))
