"""Hypothesis property tests for validator, solver and data-mapping contracts.

These tests are additive; runtime requirements are unchanged (Hypothesis lives
in requirements-dev.txt). Generated inputs are bounded so each example is cheap.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
from hypothesis import given, settings
from hypothesis import strategies as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config.settings import AppSettings  # noqa: E402
from src.data.data_mapping import ColumnMapping, validate_and_map_upload  # noqa: E402
from src.optimization.allocation_solver import (  # noqa: E402
    objective_value_for_allocation,
    optimize_allocation,
)
from src.optimization.allocation_validator import (  # noqa: E402
    validate_allocation_for_config,
    validate_cell_allocation,
)
from src.optimization.models import ObjectiveProfile  # noqa: E402
from src.simulation.models import CellSpec, SimConfig, SliceSpec  # noqa: E402
from src.simulation.simulator import check_allocation  # noqa: E402

SLICES = ("eMBB", "URLLC", "mMTC")
_STYPES = st.sampled_from(SLICES)


@st.composite
def small_cell(draw):
    """A valid 3-slice cell with a feasible budget."""
    mins = draw(st.tuples(*[st.integers(min_value=0, max_value=4) for _ in SLICES]))
    maxs = tuple(int(m) + draw(st.integers(min_value=1, max_value=5)) for m in mins)
    budget = draw(
        st.integers(min_value=max(1, int(sum(mins))), max_value=int(sum(maxs)))
    )
    specs = tuple(
        SliceSpec(
            slice_type=stype,
            base_demand_mbps=1.0,
            eta_mbps_per_prb=0.5,
            min_prb=int(mins[i]),
            max_prb=int(maxs[i]),
            latency_target_ms=10.0,
            throughput_target_mbps=1.0,
            base_latency_ms=1.0,
            congestion_k=1.0,
        )
        for i, stype in enumerate(SLICES)
    )
    return CellSpec(cell_id="c0", total_prb=int(budget), slices=specs)


@st.composite
def feasible_alloc(draw, cell: CellSpec):
    return {
        s.slice_type: draw(st.integers(min_value=int(s.min_prb), max_value=int(s.max_prb)))
        for s in cell.slices
    }


def _cfg(cells):
    return SimConfig(cells=tuple(cells), seed=1, steps=2, noise_sigma=0.0)


@settings(max_examples=60, deadline=None)
@given(small_cell(), st.booleans())
def test_validator_ok_matches_error_list(cell, with_prev):
    alloc = {s.slice_type: s.min_prb for s in cell.slices}
    prev = alloc if with_prev else None
    report = validate_cell_allocation(cell, alloc, previous_alloc=prev)
    assert report.ok == (not report.errors)


@settings(max_examples=60, deadline=None)
@given(small_cell())
def test_validator_rejects_bool_and_unknown_key(cell):
    alloc = {s.slice_type: s.min_prb for s in cell.slices}
    first = SLICES[0]
    alloc[first] = True  # bool must never count as an int PRB
    report = validate_cell_allocation(cell, alloc)
    assert not report.ok

    valid = {s.slice_type: s.min_prb for s in cell.slices}
    valid["not_a_slice"] = 1
    assert not validate_cell_allocation(cell, valid).ok


@settings(max_examples=60, deadline=None)
@given(small_cell())
def test_valid_allocation_survives_simulator_hard_checks(cell):
    alloc = {s.slice_type: s.min_prb for s in cell.slices}
    assert not check_allocation(cell, alloc)
    assert check_allocation(cell, {**alloc, SLICES[0]: cell.slices[0].max_prb + 1})


@settings(max_examples=40, deadline=None)
@given(small_cell(), st.booleans())
def test_config_validator_reports_unknown_and_missing_cells(cell, extra):
    alloc = {cell.cell_id: {s.slice_type: s.min_prb for s in cell.slices}}
    if extra:
        alloc["C_UNKNOWN"] = {s: 0 for s in SLICES}
        assert not validate_allocation_for_config(_cfg([cell]), alloc).ok
    else:
        assert validate_allocation_for_config(_cfg([cell]), alloc).ok
        assert not validate_allocation_for_config(_cfg([cell]), {}).ok


@settings(max_examples=40, deadline=None)
@given(small_cell(), st.integers(min_value=0, max_value=30))
def test_optimizer_result_is_deterministic_and_valid(cell, demand):
    cfg = _cfg([cell])
    demands = {cell.cell_id: {s: float(demand) for s in SLICES}}
    previous = {cell.cell_id: {s.slice_type: s.min_prb for s in cell.slices}}
    kw = dict(
        demands_by_cell=demands,
        previous_allocations=previous,
        profile=ObjectiveProfile(),
        cell_ids=[cell.cell_id],
    )
    a = optimize_allocation(cfg, **kw)
    b = optimize_allocation(cfg, **kw)
    assert a.allocation_by_cell == b.allocation_by_cell
    assert a.solver_status == b.solver_status
    assert a.feasible == b.feasible
    if a.feasible:
        assert validate_allocation_for_config(cfg, a.allocation_by_cell).ok
    else:
        assert a.allocation_by_cell == previous
    assert objective_value_for_allocation(cfg, a.allocation_by_cell, **kw) >= 0.0


@settings(max_examples=40, deadline=None)
@given(
    small_cell(),
    st.integers(min_value=1, max_value=50),
    st.floats(min_value=0.05, max_value=0.95),
)
def test_optimizer_beats_static_on_its_own_objective(cell, demand, load):
    cfg = _cfg([cell])
    demands = {cell.cell_id: {s: float(demand) for s in SLICES}}
    alloc = {cell.cell_id: {s.slice_type: s.min_prb for s in cell.slices}}
    profile = ObjectiveProfile(latency_safe_load=float(load))
    kw = dict(demands_by_cell=demands, profile=profile, cell_ids=[cell.cell_id])
    optimized = optimize_allocation(cfg, **kw)
    if optimized.feasible:
        obj_opt = objective_value_for_allocation(
            cfg, optimized.allocation_by_cell, **kw
        )
        obj_static = objective_value_for_allocation(cfg, alloc, **kw)
        assert obj_opt <= obj_static + 1e-6


@settings(max_examples=50, deadline=None)
@given(
    st.text(min_size=1, max_size=8, alphabet=st.characters(whitelist_categories=("L", "N"))),
    st.booleans(),
)
def test_formula_like_text_is_escaped_by_mapping(city, attack):
    value = ("=1+1" if attack else "cell") + str(city)
    csv = (
        "Timestamp,cell_id,slice_type,demand_mbps\n"
        f"2023-10-06T00:00:00Z,{value},eMBB,1.0\n"
    ).encode("utf-8")
    mapping = ColumnMapping(
        timestamp_col="Timestamp",
        cell_id_col="cell_id",
        demand_col="demand_mbps",
        slice_type_col="slice_type",
        demand_unit="mbps",
        source_name="property_test",
    )
    result = validate_and_map_upload(csv, mapping, settings=AppSettings())
    assert result.ok, result.errors
    stored = str(result.dataframe.loc[0, "cell_id"])
    if attack:
        assert stored.startswith("'")
        assert result.quality.formula_cells_sanitized >= 1
    else:
        assert stored == value
