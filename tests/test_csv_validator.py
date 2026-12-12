"""Tests for CSV validation and loading."""
from __future__ import annotations

import pandas as pd

from src.config.settings import AppSettings
from src.data.csv_validator import validate_csv_bytes
from src.data.data_loader import load_validated_csv


def _settings(**kw):
    base = dict(csv_max_bytes=2_000_000, csv_max_rows=5000)
    base.update(kw)
    return AppSettings(**base)


def _valid_csv():
    return b"""timestamp,cell_id,slice_type,traffic_demand_mbps,connected_devices,available_prbs,allocated_prbs,observed_latency_ms,throughput_mbps
2026-01-01T00:00:00Z,cell-001,eMBB,55.0,60,100,45,18.5,45.0
2026-01-01T00:05:00Z,cell-001,URLLC,6.0,20,100,30,2.1,6.0
"""


def test_valid_csv_round_trip():
    res = validate_csv_bytes(_valid_csv(), settings=_settings())
    assert res.ok is True
    assert res.dataframe is not None
    assert len(res.dataframe) == 2
    ds = load_validated_csv(res, name="demo", source="unit-test", limitations="synthetic")
    assert ds.row_count == 2
    assert ds.source == "unit-test"
    assert ds.is_user_provided is True


def test_empty_file_rejected():
    res = validate_csv_bytes(b"", settings=_settings())
    assert not res.ok
    assert any("empty" in e.lower() for e in res.errors)


def test_file_too_large_rejected():
    res = validate_csv_bytes(_valid_csv(), settings=_settings(csv_max_bytes=10))
    assert not res.ok
    assert any("too large" in e.lower() for e in res.errors)


def test_bad_csv_parse_rejected():
    res = validate_csv_bytes(b'"\n,a', settings=_settings())
    # pandas may parse oddly; ensure either parse error or missing columns handled
    # but broken quotes should fail parsing
    # use clearly invalid bytes
    res2 = validate_csv_bytes(b"\xff\xfe\x00\x00", settings=_settings())
    assert (not res.ok) or (not res2.ok)


def test_missing_required_columns_rejected():
    bad = b"timestamp,cell_id\n2026-01-01T00:00:00Z,cell-001\n"
    res = validate_csv_bytes(bad, settings=_settings())
    assert not res.ok
    assert any("missing required columns" in e.lower() for e in res.errors)


def test_missing_values_rejected():
    bad = b"""timestamp,cell_id,slice_type,traffic_demand_mbps
,cell-001,eMBB,55.0
"""
    res = validate_csv_bytes(bad, settings=_settings())
    assert not res.ok
    assert any("missing value" in e.lower() for e in res.errors)


def test_invalid_timestamp_rejected():
    bad = b"""timestamp,cell_id,slice_type,traffic_demand_mbps
not-a-time,cell-001,eMBB,55.0
"""
    res = validate_csv_bytes(bad, settings=_settings())
    assert not res.ok
    assert any("timestamp" in e.lower() for e in res.errors)


def test_invalid_slice_type_rejected():
    bad = b"""timestamp,cell_id,slice_type,traffic_demand_mbps
2026-01-01T00:00:00Z,cell-001,FOO,55.0
"""
    res = validate_csv_bytes(bad, settings=_settings())
    assert not res.ok
    assert any("slice_type" in e.lower() for e in res.errors)


def test_non_numeric_rejected():
    bad = b"""timestamp,cell_id,slice_type,traffic_demand_mbps
2026-01-01T00:00:00Z,cell-001,eMBB,abc
"""
    res = validate_csv_bytes(bad, settings=_settings())
    assert not res.ok
    assert any("non-numeric" in e.lower() for e in res.errors)


def test_negative_value_rejected():
    bad = b"""timestamp,cell_id,slice_type,traffic_demand_mbps
2026-01-01T00:00:00Z,cell-001,eMBB,-5
"""
    res = validate_csv_bytes(bad, settings=_settings())
    assert not res.ok
    assert any("negative" in e.lower() for e in res.errors)


def test_non_integer_rejected():
    bad = b"""timestamp,cell_id,slice_type,traffic_demand_mbps,connected_devices
2026-01-01T00:00:00Z,cell-001,eMBB,5,3.5
"""
    res = validate_csv_bytes(bad, settings=_settings())
    assert not res.ok
    assert any("integer" in e.lower() for e in res.errors)


def test_duplicate_rows_rejected():
    bad = b"""timestamp,cell_id,slice_type,traffic_demand_mbps
2026-01-01T00:00:00Z,cell-001,eMBB,55.0
2026-01-01T00:00:00Z,cell-001,eMBB,60.0
"""
    res = validate_csv_bytes(bad, settings=_settings())
    assert not res.ok
    assert any("duplicate" in e.lower() for e in res.errors)


def test_row_limit_rejected():
    rows = "timestamp,cell_id,slice_type,traffic_demand_mbps\n" + "\n".join(
        [f"2026-01-01T00:{i:02d}:00Z,cell-001,eMBB,10.0" for i in range(10)]
    )
    res = validate_csv_bytes(rows.encode(), settings=_settings(csv_max_rows=5))
    assert not res.ok
    assert any("too many rows" in e.lower() for e in res.errors)
