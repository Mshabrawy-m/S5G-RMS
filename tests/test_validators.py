"""Tests for domain validators."""
from __future__ import annotations

import pytest

from src.core.exceptions import ValidationError
from src.core.schemas import Cell, Network, NetworkSlice, SliceSLA, SliceType
from src.core.validators import (
    validate_cell,
    validate_network,
    validate_or_raise,
    validate_slice_sla,
)
from src.data.demo_data import build_balanced_demo_network


def _sla(min_prbs=10, max_prbs=40, **kwargs):
    defaults = dict(
        min_prbs=min_prbs,
        max_prbs=max_prbs,
        target_throughput_mbps=100.0,
        max_latency_ms=50.0,
        max_packet_loss_pct=2.0,
        priority_weight=1.0,
    )
    defaults.update(kwargs)
    return SliceSLA(**defaults)


def _slice(slice_id="s1", min_prbs=10, max_prbs=40, allocated=10, devices=10):
    return NetworkSlice(
        slice_id=slice_id,
        name="Slice",
        slice_type=SliceType.EMBB,
        sla=_sla(min_prbs=min_prbs, max_prbs=max_prbs),
        active_devices=devices,
        allocated_prbs=allocated,
    )


def test_valid_sla_has_no_errors():
    assert validate_slice_sla(_sla(), "test") == []


def test_negative_min_prbs_rejected():
    errors = validate_slice_sla(_sla(min_prbs=-1), "s")
    assert any("min_prbs" in e and "non-negative" in e for e in errors)


def test_min_greater_than_max_rejected():
    errors = validate_slice_sla(_sla(min_prbs=30, max_prbs=10), "s")
    assert any("min_prbs" in e and "max_prbs" in e for e in errors)


def test_non_positive_latency_rejected():
    errors = validate_slice_sla(_sla(max_latency_ms=0), "s")
    assert any("max_latency_ms" in e for e in errors)


def test_invalid_packet_loss_rejected():
    errors = validate_slice_sla(_sla(max_packet_loss_pct=120), "s")
    assert any("max_packet_loss_pct" in e for e in errors)


def test_cell_total_prbs_must_be_positive():
    cell = Cell(cell_id="c1", name="C1", total_prbs=0, slices=[_slice()])
    errors = validate_cell(cell)
    assert any("total_prbs" in e and "positive" in e for e in errors)


def test_sum_of_min_prbs_cannot_exceed_cell_total():
    cell = Cell(
        cell_id="c1",
        name="C1",
        total_prbs=50,
        slices=[
            _slice("s1", min_prbs=30, max_prbs=40, allocated=30),
            _slice("s2", min_prbs=30, max_prbs=40, allocated=20),
        ],
    )
    errors = validate_cell(cell)
    assert any("sum of slice min_prbs" in e for e in errors)


def test_slice_max_cannot_exceed_cell_total():
    cell = Cell(
        cell_id="c1",
        name="C1",
        total_prbs=50,
        slices=[_slice("s1", min_prbs=10, max_prbs=60, allocated=10)],
    )
    errors = validate_cell(cell)
    assert any("exceeds cell total_prbs" in e for e in errors)


def test_negative_allocated_prbs_rejected():
    sl = _slice("s1", allocated=-5)
    cell = Cell(cell_id="c1", name="C1", total_prbs=100, slices=[sl])
    errors = validate_cell(cell)
    assert any("allocated_prbs" in e and "non-negative" in e for e in errors)


def test_duplicate_slice_id_rejected():
    cell = Cell(
        cell_id="c1",
        name="C1",
        total_prbs=100,
        slices=[_slice("dup"), _slice("dup")],
    )
    errors = validate_cell(cell)
    assert any("duplicate slice_id" in e for e in errors)


def test_validate_or_raise_raises():
    with pytest.raises(ValidationError) as exc:
        validate_or_raise(["bad thing"])
    assert "bad thing" in str(exc.value)


def test_validate_network_catches_empty():
    net = Network(network_id="n1", name="N", cells=[])
    errors = validate_network(net)
    assert any("at least one cell" in e for e in errors)


def test_demo_network_is_valid():
    network = build_balanced_demo_network()
    errors = validate_network(network)
    assert errors == []
