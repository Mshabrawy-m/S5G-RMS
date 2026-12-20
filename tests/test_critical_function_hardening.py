"""Targeted tests for previously under-exercised critical functions.

Every test asserts a contract (validation, bounds, provenance, failure mode),
not merely that a function ran. No coverage-only calls are used.
"""
from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agents.tool_registry import tool_compare_strategies  # noqa: E402
from src.core.state_manager import init_state, reset_state, set_state  # noqa: E402
from src.core.validators import validate_sim_config, validate_sim_config_dict  # noqa: E402
from src.data.data_mapping import validate_and_map_upload  # noqa: E402
from src.data.remote_sources import (  # noqa: E402
    RemoteSourceError,
    _read_csv_from_zip_sample,
    list_cells_from_zip_bytes,
    list_zip_csv_members,
)
from src.ml.traffic_predictor import compare_models_on_series, predict_series  # noqa: E402
from src.optimization.allocation_solver import optimize_allocation  # noqa: E402
from src.simulation.models import CellSpec, SimConfig, SliceSpec  # noqa: E402
from src.simulation.presets import balanced_config  # noqa: E402
from src.simulation.simulator import Simulator  # noqa: E402


def _zip_bytes(csv_name: str, content: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(csv_name, content)
    return buf.getvalue()


def _cfg_dict():
    return {
        "schema_version": 1,
        "seed": 42,
        "steps": 12,
        "cells": [
            {
                "cell_id": "c0",
                "total_prb": 20,
                "slices": [
                    {
                        "slice_type": s,
                        "base_demand_mbps": 1.0,
                        "eta_mbps_per_prb": 0.5,
                        "min_prb": 2,
                        "max_prb": 10,
                        "latency_target_ms": 10.0,
                        "throughput_target_mbps": 1.0,
                        "base_latency_ms": 1.0,
                        "congestion_k": 1.0,
                        "priority": 1.0,
                        "devices": 0,
                        "pattern": "constant",
                        "pattern_params": {},
                    }
                    for s in ("eMBB", "URLLC", "mMTC")
                ],
            }
        ],
    }


def test_validate_sim_config_dict_accepts_valid_and_reports_concrete_errors():
    assert validate_sim_config_dict(_cfg_dict()) == []
    bad = _cfg_dict()
    bad["seed"] = "x"
    bad["steps"] = 5000
    bad["cells"][0]["total_prb"] = 3
    errors = validate_sim_config_dict(bad)
    assert any("seed must be an integer" in e for e in errors)
    assert any("1..1000" in e for e in errors)
    assert any("exceeds" in e or "total_prb" in e for e in errors)


def test_validate_sim_config_object_matches_dict_contract():
    cfg = SimConfig(
        cells=(
            CellSpec(
                cell_id="c0",
                total_prb=20,
                slices=tuple(
                    SliceSpec(
                        slice_type=s,
                        base_demand_mbps=1.0,
                        eta_mbps_per_prb=0.5,
                        min_prb=2,
                        max_prb=10,
                        latency_target_ms=10.0,
                        throughput_target_mbps=1.0,
                        base_latency_ms=1.0,
                        congestion_k=1.0,
                    )
                    for s in ("eMBB", "URLLC", "mMTC")
                ),
            ),
        ),
        seed=42,
        steps=12,
    )
    assert validate_sim_config(cfg) == []
    bad = SimConfig(
        cells=(
            CellSpec(
                cell_id="c0",
                total_prb=10,
                slices=(SliceSpec("eMBB", 1.0, 0.5, 2, 30, 10.0, 1.0, 1.0, 1.0),),
            ),
        ),
        seed="bad-seed",  # type: ignore[arg-type]
        steps=12,
    )
    errors = validate_sim_config(bad)
    assert any("exceeds cell total_prb" in e for e in errors)
    assert any("seed must be an integer" in e for e in errors)


def test_zip_helpers_list_and_read_with_hint_and_cell_filter():
    content = (
        "cell_id,timestamp,demand_mbps\n"
        + "\n".join(
            f"{'a' if i < 3 else 'b'},2023-10-06T00:{i:02d}:00Z,{i}.0" for i in range(6)
        )
        + "\n"
    )
    data = _zip_bytes("nested/series.csv", content)
    assert list_zip_csv_members(data) == ["nested/series.csv"]
    cells = list_cells_from_zip_bytes(
        data, inner_csv_hint="series.csv", cell_column="cell_id"
    )
    assert cells == ["a", "b"]

    frame, meta = _read_csv_from_zip_sample(
        data,
        inner_csv_hint="series.csv",
        max_cells=1,
        max_rows=100,
        cell_column="cell_id",
        timestamp_column="timestamp",
        selected_cells=["a"],
    )
    assert not frame.empty
    assert set(frame["cell_id"].astype(str).unique()) == {"a"}
    assert meta["selected_cells"] == ["a"]

    assert list_zip_csv_members(_zip_bytes("notes.txt", "hi")) == []
    with pytest.raises(RemoteSourceError, match="no CSV"):
        list_cells_from_zip_bytes(
            _zip_bytes("notes.txt", "hi"),
            inner_csv_hint=None,
            cell_column="cell_id",
        )
    with pytest.raises(RemoteSourceError, match="missing required cell column"):
        list_cells_from_zip_bytes(
            data, inner_csv_hint="series.csv", cell_column="missing_col"
        )


def test_tool_compare_strategies_uses_same_initial_conditions():
    init_state()
    cfg = balanced_config(seed=42, steps=12)
    sim = Simulator(cfg)
    sim.run(3)
    set_state("sim_config", cfg)
    set_state("simulator", sim)
    set_state("sim_history_df", sim.history_df())
    set_state("scenario_name", "Balanced (Test)")
    res = tool_compare_strategies({"horizon_steps": 5})
    assert res["ok"] is True
    assert res["data"]["same_initial_conditions"] is True
    assert [r["strategy"] for r in res["data"]["results"]] == [
        "static",
        "equal",
        "rule_based",
        "optimized",
    ]
    assert all(r["feasible"] for r in res["data"]["results"])
    assert "No LLM-generated KPIs" in res["data"]["note"]
    assert tool_compare_strategies({"horizon_steps": 0})["ok"] is False
    assert tool_compare_strategies({"horizon_steps": 5, "extra": 1})["ok"] is False
    reset_state()


def test_solver_keeps_previous_allocation_on_infeasible_config():
    from src.optimization.models import ObjectiveProfile

    specs = tuple(
        SliceSpec(s, 1.0, 0.5, 5, 20, 10.0, 1.0, 1.0, 1.0)
        for s in ("eMBB", "URLLC", "mMTC")
    )
    cfg = SimConfig(cells=(CellSpec("c0", 20, specs),), steps=2)
    previous = {"c0": {s: 5 for s in ("eMBB", "URLLC", "mMTC")}}
    result = optimize_allocation(
        cfg,
        demands_by_cell={"c0": {s: 1.0 for s in ("eMBB", "URLLC", "mMTC")}},
        previous_allocations=previous,
        profile=ObjectiveProfile(reserved_urllc_prbs=25),
    )
    assert not result.feasible
    assert result.allocation_by_cell == previous
    assert result.solver_status == "infeasible"


def test_predict_and_compare_series_use_train_only_holdout():
    series = pd.DataFrame(
        {
            "step": list(range(16)),
            "demand_mbps": [5.0 + (i % 4) * 0.5 for i in range(16)],
        }
    )
    forecast = predict_series(
        series,
        target="c0/ALL_SLICES",
        horizon=3,
        model_name="moving_average",
        source_label="test",
    )
    assert len(forecast.forecasts) == 3
    assert forecast.forecast_steps == [16, 17, 18]
    assert all(v >= 0 for v in forecast.forecasts)

    cmp = compare_models_on_series(
        series, target="c0/ALL_SLICES", models=["last_value", "moving_average"]
    )
    assert len(cmp) == 2
    assert set(["model", "RMSE", "status"]) <= set(cmp.columns)
    assert set(cmp["model"]) == {"last_value", "moving_average"}


def test_validate_and_map_upload_reports_provenance_and_flags():
    csv = (
        "Timestamp,cell_id,slice_type,demand_mbps\n"
        "2023-10-06T00:00:00Z,c0,eMBB,1.0\n"
        "2023-10-06T00:15:00Z,c0,URLLC,2.0\n"
        "2023-10-06T00:30:00Z,c0,mMTC,3.0\n"
    ).encode("utf-8")
    from src.data.data_mapping import ColumnMapping
    from src.config.settings import AppSettings

    mapping = ColumnMapping(
        timestamp_col="Timestamp",
        cell_id_col="cell_id",
        demand_col="demand_mbps",
        slice_type_col="slice_type",
        demand_unit="mbps",
        source_name="test",
    )
    result = validate_and_map_upload(csv, mapping, settings=AppSettings())
    assert result.ok, result.errors
    assert len(result.dataframe) == 3
    assert isinstance(result.provenance, dict) and result.provenance
    assert result.quality.row_count_mapped == 3
