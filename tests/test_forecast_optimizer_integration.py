from __future__ import annotations

from src.services.simulation_service import reset_simulator, run_steps, get_history_df
from src.ml.traffic_predictor import forecast_cell_aggregate
from src.optimization.allocation_solver import optimize_allocation
from src.optimization.allocation_validator import validate_allocation_for_config


def test_forecast_to_optimizer_to_validate_integration():
    sim = reset_simulator(seed=42, steps=24, scenario="Balanced Network (Demo)")
    run_steps(30)
    hist = get_history_df()
    assert not hist.empty
    cell_id = sorted(hist["cell_id"].unique())[0]

    res = forecast_cell_aggregate(hist, cell_id=cell_id, horizon=5, model_name="random_forest")
    assert len(res.forecasts) == 5
    assert res.forecast_steps == list(range(max(hist["step"]) + 1, max(hist["step"]) + 6))

    pred_val = float(sum(res.forecasts) / len(res.forecasts))
    cfg = sim.cfg
    # use forecast to bias one cell's demand (same interface the optimizer uses)
    demands = {c.cell_id: {s.slice_type: float(s.base_demand_mbps) for s in c.slices} for c in cfg.cells}
    if cell_id in demands:
        for stype in list(demands[cell_id].keys()):
            demands[cell_id][stype] = pred_val / max(1, len(demands[cell_id]))
    prev = {cid: dict(a) for cid, a in sim.allocations.items()}
    opt = optimize_allocation(cfg, demands_by_cell=demands, previous_allocations=prev)
    rep = validate_allocation_for_config(cfg, opt.allocation_by_cell, previous_allocations=prev)
    assert rep.ok is True
    for cid, alloc in opt.allocation_by_cell.items():
        sim.apply_allocation(cid, alloc)
