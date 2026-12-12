"""CSV validation for traffic/imported datasets (simulation tool).

Validates structure and values before any data is accepted.
No Streamlit imports.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from io import BytesIO
from typing import Dict, List, Optional, Tuple

import pandas as pd

from src.config.settings import AppSettings, get_settings

REQUIRED_COLUMNS = ["timestamp", "cell_id", "slice_type", "traffic_demand_mbps"]
OPTIONAL_COLUMNS = [
    "connected_devices",
    "available_prbs",
    "allocated_prbs",
    "observed_latency_ms",
    "throughput_mbps",
]
ALLOWED_SLICE_TYPES = {"eMBB", "URLLC", "mMTC"}

NUMERIC_COLUMNS = [
    "traffic_demand_mbps",
    "connected_devices",
    "available_prbs",
    "allocated_prbs",
    "observed_latency_ms",
    "throughput_mbps",
]
INTEGER_COLUMNS = ["connected_devices", "available_prbs", "allocated_prbs"]


@dataclass
class ValidationResult:
    ok: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    dataframe: Optional[pd.DataFrame] = None
    row_count: int = 0


def schema_description() -> Dict[str, object]:
    return {
        "required_columns": REQUIRED_COLUMNS,
        "optional_columns": OPTIONAL_COLUMNS,
        "allowed_slice_types": sorted(ALLOWED_SLICE_TYPES),
        "notes": [
            "timestamp must be parseable as datetime.",
            "traffic_demand_mbps must be numeric and >= 0.",
            "connected_devices/available_prbs/allocated_prbs must be integers >= 0 when provided.",
            "observed_latency_ms/throughput_mbps must be numeric >= 0 when provided.",
            "Duplicate rows (same timestamp, cell_id, slice_type) are rejected.",
            "Data is treated as user-provided/simulated input, not real operator data.",
        ],
    }


def validate_csv_bytes(data: bytes, *, settings: Optional[AppSettings] = None) -> ValidationResult:
    s = settings or get_settings()
    errors: List[str] = []
    warnings: List[str] = []

    if data is None or len(data) == 0:
        return ValidationResult(False, ["Uploaded file is empty. Provide a CSV with the required columns."])
    if len(data) > s.csv_max_bytes:
        return ValidationResult(False, [
            f"File is too large ({len(data)} bytes). Maximum allowed is {s.csv_max_bytes} bytes. "
            "Reduce the file size or upload a smaller sample."
        ])

    try:
        df = pd.read_csv(BytesIO(data))
    except Exception as e:
        return ValidationResult(False, [f"Could not parse CSV: {e}. Ensure the file is a valid comma-separated CSV."])

    if df.empty:
        return ValidationResult(False, ["CSV has no data rows. Add at least one valid observation row."])

    if len(df) > s.csv_max_rows:
        errors.append(f"Too many rows ({len(df)}). Maximum allowed is {s.csv_max_rows} rows.")

    # Normalize column names
    df.columns = [str(c).strip() for c in df.columns]

    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        errors.append(
            f"Missing required columns: {missing}. Required columns are {REQUIRED_COLUMNS}. "
            "Download the example CSV for the expected format."
        )

    unknown = [c for c in df.columns if c not in REQUIRED_COLUMNS + OPTIONAL_COLUMNS]
    if unknown:
        warnings.append(f"Unknown columns will be ignored: {unknown}.")

    if errors:
        return ValidationResult(False, errors=errors, warnings=warnings, row_count=len(df))

    # Keep only known columns
    keep = [c for c in REQUIRED_COLUMNS + OPTIONAL_COLUMNS if c in df.columns]
    df = df[keep].copy()

    # Missing values in required columns
    for col in REQUIRED_COLUMNS:
        if df[col].isna().any():
            n = int(df[col].isna().sum())
            errors.append(f"Column '{col}' has {n} missing value(s). Fill all required fields.")

    # Timestamps
    if "timestamp" in df.columns and not df["timestamp"].isna().any():
        parsed = pd.to_datetime(df["timestamp"], errors="coerce", utc=True)
        bad_ts = parsed.isna()
        if bad_ts.any():
            idxs = df.index[bad_ts].tolist()[:5]
            errors.append(
                f"Column 'timestamp' has invalid datetime value(s) at row indexes {idxs}. "
                "Use ISO-like timestamps, e.g. 2026-01-01T00:00:00Z."
            )
        else:
            df["timestamp"] = parsed

    # slice_type values
    if "slice_type" in df.columns:
        bad_slice = ~df["slice_type"].astype(str).isin(ALLOWED_SLICE_TYPES)
        if bad_slice.any():
            bad_vals = sorted(df.loc[bad_slice, "slice_type"].astype(str).unique().tolist())[:5]
            errors.append(
                f"Column 'slice_type' has invalid value(s): {bad_vals}. Allowed values: {sorted(ALLOWED_SLICE_TYPES)}."
            )

    # Numeric columns
    for col in NUMERIC_COLUMNS:
        if col not in df.columns:
            continue
        coerced = pd.to_numeric(df[col], errors="coerce")
        bad = coerced.isna() & df[col].notna()
        if bad.any():
            idxs = df.index[bad].tolist()[:5]
            errors.append(f"Column '{col}' has non-numeric value(s) at row indexes {idxs}.")
            continue
        df[col] = coerced
        if (df[col].dropna() < 0).any():
            errors.append(f"Column '{col}' contains negative value(s). Values must be >= 0.")
        if col in INTEGER_COLUMNS:
            non_int = df[col].dropna().apply(lambda x: float(x).is_integer())
            if not non_int.all():
                errors.append(f"Column '{col}' must contain integer values.")

    # Duplicates
    dup_cols = [c for c in ["timestamp", "cell_id", "slice_type"] if c in df.columns]
    if dup_cols and df.duplicated(subset=dup_cols).any():
        n = int(df.duplicated(subset=dup_cols).sum())
        errors.append(
            f"Found {n} duplicate row(s) for {dup_cols}. Remove duplicates before upload."
        )

    if errors:
        return ValidationResult(False, errors=errors, warnings=warnings, dataframe=None, row_count=len(df))

    return ValidationResult(True, errors=[], warnings=warnings, dataframe=df, row_count=len(df))
