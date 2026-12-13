from __future__ import annotations

import ast
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


def _py_files() -> list[Path]:
    files = []
    for base in ("src", "pages", "tests", "scripts"):
        d = ROOT / base
        if d.exists():
            files.extend(sorted(d.rglob("*.py")))
    return files


def test_python_files_are_utf8():
    bad = []
    for p in _py_files():
        try:
            p.read_bytes().decode("utf-8")
        except UnicodeDecodeError as e:
            bad.append(f"{p.relative_to(ROOT)}: {e}")
    assert bad == []


def test_no_invalid_icon_literals_in_pages_or_src():
    """Catches corrupted icon strings like '??' and non-material/emoji-safe misuse."""
    bad: list[str] = []
    for base in ("src", "pages"):
        for p in sorted((ROOT / base).rglob("*.py")):
            source = p.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(p))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                for kw in node.keywords:
                    if kw.arg != "icon":
                        continue
                    if isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                        val = kw.value.value
                        # Invalid/corrupted cases seen in bug.
                        if "??" in val or "\ufffd" in val:
                            bad.append(f"{p.relative_to(ROOT)}:{kw.value.lineno} icon={val!r}")
                        # Allow Material icon shortcodes or empty/None-like handled elsewhere.
                        # Raw emoji are discouraged; flag obvious non-ascii that is not a material shortcode.
                        elif val and not val.startswith(":material/") and any(ord(ch) > 127 for ch in val):
                            bad.append(f"{p.relative_to(ROOT)}:{kw.value.lineno} non-material/non-ascii icon={val!r}")
    assert bad == []


def test_duplicate_policy_sum_aggregates_real_sector_columns():
    """Real open-dataset style columns: same Base station+time duplicated when sector ignored."""
    from src.data.data_mapping import ColumnMapping, validate_and_map_upload

    df = pd.DataFrame({
        "Time": ["2025-10-28 00:00:00", "2025-10-28 00:00:00", "2025-10-28 00:15:00", "2025-10-28 00:15:00"],
        "Base station": ["BS1", "BS1", "BS1", "BS1"],
        "Sector": ["A", "B", "A", "B"],
        "5G data volume DL": [10.0, 20.0, 30.0, 40.0],
    })
    mapping = ColumnMapping(
        timestamp_col="Time",
        cell_id_col="Base station",  # coarse id merges sectors
        demand_col="5G data volume DL",
        slice_type_col=None,
        demand_unit="mb_per_interval",
        interval_seconds=900,
        missing_policy="interpolate_short_gaps",
        duplicate_policy="sum",
        unavailable_policy="flag_exclude",
    )
    res = validate_and_map_upload(df.to_csv(index=False).encode("utf-8"), mapping)
    assert res.ok, res.errors
    out = res.dataframe
    # Two timestamps * 3 default slices = 6 rows; sector demands summed per timestamp
    assert res.quality.duplicate_rows_aggregated > 0
    embb = out[out["slice_type"] == "eMBB"].sort_values("step")["demand_mbps"].tolist()
    # 10+20 = 30 MB over 900s => 30*8/900 = 0.2666... Mbps, split 50% eMBB
    assert len(embb) == 2
    assert embb[0] == pytest.approx((30.0 * 8.0 / 900.0) * 0.5, rel=1e-6)
    assert embb[1] == pytest.approx((70.0 * 8.0 / 900.0) * 0.5, rel=1e-6)


def test_duplicate_policy_reject_reports_conflicts_real_columns():
    from src.data.data_mapping import ColumnMapping, validate_and_map_upload

    df = pd.DataFrame({
        "Time": ["2025-10-28 00:00:00", "2025-10-28 00:00:00"],
        "Base station": ["BS1", "BS1"],
        "Sector": ["A", "A"],  # true duplicate key
        "5G data volume DL": [10.0, 99.0],  # conflicting
    })
    mapping = ColumnMapping(
        timestamp_col="Time",
        cell_id_col="cell_id_site_sector",
        demand_col="5G data volume DL",
        slice_type_col=None,
        demand_unit="mb_per_interval",
        interval_seconds=900,
        missing_policy="interpolate_short_gaps",
        duplicate_policy="reject",
        unavailable_policy="flag_exclude",
    )
    # build the same cell_id_site_sector the loader would create
    df2 = df.copy()
    df2["cell_id_site_sector"] = df2["Base station"].astype(str) + "|S" + df2["Sector"].astype(str)
    res = validate_and_map_upload(df2.to_csv(index=False).encode("utf-8"), mapping)
    assert not res.ok
    assert any("conflicting" in e.lower() or "duplicate" in e.lower() for e in res.errors)


def test_duplicate_policy_keep_first_drops_but_reports():
    from src.data.data_mapping import ColumnMapping, validate_and_map_upload

    df = pd.DataFrame({
        "Time": ["2025-10-28 00:00:00", "2025-10-28 00:00:00"],
        "Base station": ["BS1", "BS1"],
        "Sector": ["A", "B"],
        "5G data volume DL": [10.0, 20.0],
    })
    mapping = ColumnMapping(
        timestamp_col="Time",
        cell_id_col="Base station",
        demand_col="5G data volume DL",
        slice_type_col=None,
        demand_unit="mb_per_interval",
        interval_seconds=900,
        missing_policy="interpolate_short_gaps",
        duplicate_policy="keep_first",
        unavailable_policy="flag_exclude",
    )
    res = validate_and_map_upload(df.to_csv(index=False).encode("utf-8"), mapping)
    assert res.ok, res.errors
    assert res.quality.duplicate_rows_dropped > 0
    embb = res.dataframe[res.dataframe["slice_type"] == "eMBB"]["demand_mbps"].tolist()
    assert embb[0] == pytest.approx((10.0 * 8.0 / 900.0) * 0.5, rel=1e-6)


def test_sector_aware_cell_id_avoids_unintended_merge():
    from src.data.data_mapping import ColumnMapping, validate_and_map_upload

    df = pd.DataFrame({
        "Time": ["2025-10-28 00:00:00", "2025-10-28 00:00:00"],
        "Base station": ["BS1", "BS1"],
        "Sector": ["A", "B"],
        "5G data volume DL": [10.0, 20.0],
        "cell_id_site_sector": ["BS1|SA", "BS1|SB"],
    })
    mapping = ColumnMapping(
        timestamp_col="Time",
        cell_id_col="cell_id_site_sector",
        demand_col="5G data volume DL",
        slice_type_col=None,
        demand_unit="mb_per_interval",
        interval_seconds=900,
        missing_policy="interpolate_short_gaps",
        duplicate_policy="reject",  # would fail if merged
        unavailable_policy="flag_exclude",
    )
    res = validate_and_map_upload(df.to_csv(index=False).encode("utf-8"), mapping)
    assert res.ok, res.errors
    assert res.quality.duplicate_rows_aggregated == 0
    assert res.quality.duplicate_rows_dropped == 0
    assert set(res.dataframe["cell_id"].unique()) == {"BS1|SA", "BS1|SB"}


def test_dynamic_module_loaders_register_in_sys_modules():
    """Any spec_from_file_location/exec_module helper must register the module first.

    Otherwise a module using `from __future__ import annotations` + @dataclass crashes
    inside dataclasses._is_type on both Python 3.12 and 3.14.
    """
    bad: list[str] = []
    for p in _py_files():
        tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            calls = [n for n in ast.walk(fn) if isinstance(n, ast.Call)]
            executes = any(
                isinstance(c.func, ast.Attribute) and c.func.attr == "exec_module"
                for c in calls
            )
            if not executes:
                continue
            registers = any(
                isinstance(n, ast.Assign)
                and any(
                    isinstance(t, ast.Subscript)
                    and isinstance(t.value, ast.Attribute)
                    and isinstance(t.value.value, ast.Name)
                    and t.value.value.id == "sys"
                    and t.value.attr == "modules"
                    for t in n.targets
                )
                for n in ast.walk(fn)
            )
            if not registers:
                bad.append(f"{p.relative_to(ROOT)}:{fn.lineno} {fn.name}()")
    assert bad == [], f"exec_module without sys.modules registration: {bad}"


def test_network_guard_blocks_real_http():
    import requests

    with pytest.raises(RuntimeError, match="Real HTTP call blocked"):
        requests.get("https://example.invalid/should-not-run", timeout=1)
