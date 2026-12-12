from __future__ import annotations

import time

from src.services.simulation_service import reset_simulator, run_steps, get_history_df
from src.ml.traffic_predictor import forecast_cell_aggregate, clear_forecast_cache
from src.services.experiment_service import run_strategy_comparison


def test_key_paths_time_budget():
    # generous budgets to catch regressions, not microbenchmarks
    t0=time.perf_counter()
    sim=reset_simulator(seed=42, steps=24, scenario='Balanced Network (Demo)')
    run_steps(24)
    hist=get_history_df()
    assert time.perf_counter()-t0 < 10.0

    clear_forecast_cache()
    cell=sorted(hist['cell_id'].unique())[0]
    t0=time.perf_counter()
    res=forecast_cell_aggregate(hist, cell_id=cell, horizon=5, model_name='random_forest')
    assert len(res.forecasts)==5
    assert time.perf_counter()-t0 < 15.0

    t0=time.perf_counter()
    comp=run_strategy_comparison(sim.cfg, horizon_steps=4, include_predictive=False)
    assert comp['results']
    assert time.perf_counter()-t0 < 15.0
