"""User-provided traffic data mapping/validation (deterministic, no Streamlit).

This module maps user CSV columns to the internal simulation demand schema.
It NEVER treats uploaded data as real network measurements; it is labeled
"user-provided data" and only provides DEMAND inputs. KPIs/capacity/latency
remain modeled by the simulator.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
import hashlib
import io
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from src.config.settings import AppSettings, get_settings

ALLOWED_SLICE_TYPES = {"eMBB", "URLLC", "mMTC"}
SUPPORTED_UNITS = {
    "mbps": "Mbps (rate)",
    "kbps": "kbps (rate)",
    "gbps": "Gbps (rate)",
    "bytes_per_interval": "Bytes per interval (volume)",
    "mb_per_interval": "MB per interval (volume)",
    "gb_per_interval": "GB per interval (volume)",
}
MISSING_POLICIES = {"reject", "interpolate_short_gaps", "drop"}
UNAVAILABLE_POLICIES = {"flag_exclude", "flag_keep", "reject"}  # for rows detected as unavailable/non-operational
DUPLICATE_POLICIES = {"reject", "sum", "keep_first"}  # sum is safe for additive demand; reject on true conflicts
RESAMPLE_AGGS = {"mean", "sum"}


@dataclass
class ColumnMapping:
    timestamp_col: str
    cell_id_col: str
    demand_col: str
    slice_type_col: Optional[str] = None
    demand_unit: str = "mbps"  # key in SUPPORTED_UNITS
    interval_seconds: Optional[float] = None  # required for volume units; optional for rate units
    timestamp_timezone: str = "UTC"  # "UTC" or "naive"
    resample_seconds: Optional[int] = None  # if set, resample to fixed step
    resample_agg: str = "mean"  # mean for rates, sum for volumes (user chooses)
    missing_policy: str = "reject"  # reject|interpolate_short_gaps|drop
    max_gap_steps: int = 2
    unavailable_policy: str = "flag_exclude"  # flag_exclude|flag_keep|reject (rows detected unavailable/non-operational)
    duplicate_policy: str = "sum"  # reject|sum|keep_first for duplicate timestamp/cell_id/slice_type rows
    slice_split: Dict[str, float] = field(default_factory=lambda: {"eMBB": 0.5, "URLLC": 0.2, "mMTC": 0.3})
    source_name: str = "user_upload"
    source_note: str = ""
    license_note: str = ""


@dataclass
class DataQualityReport:
    row_count_raw: int = 0
    row_count_mapped: int = 0
    duplicate_rows_dropped: int = 0
    duplicate_rows_aggregated: int = 0
    duplicate_conflicts: int = 0
    missing_values_found: int = 0
    missing_values_filled: int = 0
    missing_values_dropped: int = 0
    gaps_detected: int = 0
    outlier_rows_flagged: int = 0
    outlier_examples: List[Dict[str, Any]] = field(default_factory=list)
    unavailable_rows_flagged: int = 0
    unavailable_rows_excluded: int = 0
    formula_cells_sanitized: int = 0
    time_range_start: Optional[str] = None
    time_range_end: Optional[str] = None
    cells: List[str] = field(default_factory=list)
    slice_types: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)


@dataclass
class MappingResult:
    ok: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    dataframe: Optional[pd.DataFrame] = None  # columns: step, cell_id, slice_type, demand_mbps, demand_mbps_filled_flag, outlier_flag
    quality: DataQualityReport = field(default_factory=DataQualityReport)
    provenance: Dict[str, Any] = field(default_factory=dict)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sanitize_formula_strings(df: pd.DataFrame) -> Tuple[pd.DataFrame, int]:
    """Neutralize spreadsheet formula injection in string cells.

    Cells starting with =, +, -, @ are prefixed with a single quote for safety
    when displayed/exported. We count them and also treat them as plain strings.
    """
    count = 0
    out = df.copy()
    for col in out.columns:
        if pd.api.types.is_object_dtype(out[col]) or pd.api.types.is_string_dtype(out[col]):
            s = out[col]
            mask = s.apply(lambda v: isinstance(v, str) and v.startswith(("=", "+", "-", "@")))
            n = int(mask.sum())
            if n:
                count += n
                out.loc[mask, col] = s[mask].apply(lambda v: "'" + v)
    return out, count


def _coerce_numeric(series: pd.Series, col_name: str) -> Tuple[pd.Series, List[str]]:
    errs: List[str] = []
    coerced = pd.to_numeric(series, errors="coerce")
    bad = coerced.isna() & series.notna()
    if bad.any():
        idxs = series.index[bad].tolist()[:5]
        errs.append(f"Column '{col_name}' has non-numeric value(s) at row indexes {idxs}.")
    return coerced, errs


def _parse_timestamps(series: pd.Series, timezone_mode: str) -> Tuple[pd.Series, List[str]]:
    errs: List[str] = []
    # Handle mixed timezones safely by parsing as UTC when requested.
    if timezone_mode == "UTC":
        parsed = pd.to_datetime(series, errors="coerce", utc=True)
        bad = parsed.isna() & series.notna()
        if bad.any():
            idxs = series.index[bad].tolist()[:5]
            errs.append(f"Timestamp column has invalid value(s) at row indexes {idxs}. Use ISO-like timestamps (e.g. 2026-01-01T00:00:00Z).")
            return parsed, errs
        return parsed, errs

    # naive mode: parse without forcing UTC; if tz-aware, convert to UTC then drop tz (explicit assumption)
    parsed = pd.to_datetime(series, errors="coerce", utc=False)
    bad = parsed.isna() & series.notna()
    if bad.any():
        idxs = series.index[bad].tolist()[:5]
        errs.append(f"Timestamp column has invalid value(s) at row indexes {idxs}. Use ISO-like timestamps (e.g. 2026-01-01T00:00:00Z).")
        return parsed, errs
    try:
        if getattr(parsed.dt, "tz", None) is not None:
            parsed = parsed.dt.tz_convert("UTC").dt.tz_localize(None)
    except Exception:
        # mixed tz-aware values
        parsed = pd.to_datetime(series, errors="coerce", utc=True).dt.tz_localize(None)
        bad = parsed.isna() & series.notna()
        if bad.any():
            errs.append("Timestamp column contains mixed/invalid timezone values; cannot parse reliably.")
    return parsed, errs


def _unit_to_mbps(values: pd.Series, unit: str, interval_seconds: Optional[float]) -> Tuple[pd.Series, List[str]]:
    errs: List[str] = []
    unit = unit.lower().strip()
    if unit not in SUPPORTED_UNITS:
        return values, [f"Unsupported demand unit '{unit}'. Supported: {sorted(SUPPORTED_UNITS)}"]
    v = pd.to_numeric(values, errors="coerce").astype(float)
    if unit == "mbps":
        return v, errs
    if unit == "kbps":
        return v / 1000.0, errs
    if unit == "gbps":
        return v * 1000.0, errs
    # volume units require interval
    if interval_seconds is None or float(interval_seconds) <= 0:
        return v, [f"Unit '{unit}' requires a positive interval_seconds (seconds per row interval) to convert volume to Mbps."]
    sec = float(interval_seconds)
    if unit == "bytes_per_interval":
        return (v * 8.0) / (sec * 1_000_000.0), errs
    if unit == "mb_per_interval":
        # MB (decimal) to Mbps
        return (v * 8.0) / sec, errs
    if unit == "gb_per_interval":
        return (v * 8000.0) / sec, errs
    return v, [f"Unhandled unit '{unit}'."]


def _robust_outlier_flags(values: pd.Series, threshold: float = 3.5) -> pd.Series:
    """Robust z-score outlier flag (median/MAD). Flags only, never removes."""
    x = pd.to_numeric(values, errors="coerce").astype(float)
    med = float(np.nanmedian(x))
    mad = float(np.nanmedian(np.abs(x - med)))
    if not np.isfinite(mad) or mad <= 1e-12:
        # fallback to IQR
        q1 = float(np.nanquantile(x, 0.25))
        q3 = float(np.nanquantile(x, 0.75))
        iqr = q3 - q1
        if iqr <= 1e-12:
            return pd.Series([False] * len(x), index=x.index)
        score = np.abs(x - med) / (iqr / 1.349)
    else:
        score = 0.6745 * np.abs(x - med) / mad
    return pd.Series(score > threshold, index=x.index).fillna(False)


def _normalize_split(split: Dict[str, float]) -> Tuple[Dict[str, float], List[str]]:
    errs: List[str] = []
    keys = ["eMBB", "URLLC", "mMTC"]
    out = {k: float(split.get(k, 0.0)) for k in keys}
    if any(v < 0 for v in out.values()):
        errs.append("Slice split ratios must be non-negative.")
    total = sum(out.values())
    if total <= 0:
        errs.append("Slice split ratios must sum to a positive value.")
    else:
        out = {k: v / total for k, v in out.items()}
    return out, errs


def _infer_interval_seconds(ts: pd.Series) -> Optional[float]:
    s = pd.Series(ts).dropna().sort_values()
    if len(s) < 2:
        return None
    diffs = s.diff().dropna().dt.total_seconds()
    diffs = diffs[diffs > 0]
    if diffs.empty:
        return None
    # median interval
    return float(diffs.median())


def validate_and_map_upload(
    data: bytes,
    mapping: ColumnMapping,
    *,
    settings: Optional[AppSettings] = None,
) -> MappingResult:
    s = settings or get_settings()
    errors: List[str] = []
    warnings: List[str] = []
    quality = DataQualityReport()

    if not data:
        return MappingResult(False, errors=["Uploaded file is empty."])
    max_bytes = getattr(s, "csv_max_bytes", 2_000_000)
    max_rows = getattr(s, "csv_max_rows", 20000)
    if len(data) > max_bytes:
        return MappingResult(False, errors=[f"File too large ({len(data)} bytes). Maximum is {max_bytes} bytes."])
    if mapping.demand_unit not in SUPPORTED_UNITS:
        return MappingResult(False, errors=[f"Unsupported unit '{mapping.demand_unit}'."])
    if mapping.missing_policy not in MISSING_POLICIES:
        return MappingResult(False, errors=[f"Unsupported missing-data policy '{mapping.missing_policy}'."])
    if mapping.duplicate_policy not in DUPLICATE_POLICIES:
        return MappingResult(False, errors=[f"Unsupported duplicate policy '{mapping.duplicate_policy}'."])
    if mapping.unavailable_policy not in UNAVAILABLE_POLICIES:
        return MappingResult(False, errors=[f"Unsupported unavailable-row policy '{mapping.unavailable_policy}'."])
    if mapping.resample_agg not in RESAMPLE_AGGS:
        return MappingResult(False, errors=[f"Unsupported resample aggregation '{mapping.resample_agg}'."])

    try:
        df = pd.read_csv(io.BytesIO(data))
    except Exception as e:
        return MappingResult(False, errors=[f"Could not parse CSV: {e}"])

    if df.empty:
        return MappingResult(False, errors=["CSV has no data rows."])
    if len(df) > max_rows:
        return MappingResult(False, errors=[f"Too many rows ({len(df)}). Maximum is {max_rows}."])

    quality.row_count_raw = len(df)
    df.columns = [str(c).strip() for c in df.columns]
    df, sanitized = _sanitize_formula_strings(df)
    quality.formula_cells_sanitized = sanitized
    if sanitized:
        warnings.append(f"Sanitized {sanitized} formula-like cell(s) (prefixed with quote) for safety.")

    # required mapping columns
    needed = {
        "timestamp_col": mapping.timestamp_col,
        "cell_id_col": mapping.cell_id_col,
        "demand_col": mapping.demand_col,
    }
    for label, col in needed.items():
        if not col or col not in df.columns:
            errors.append(f"Mapped column for {label} ('{col}') not found in CSV columns.")
    if mapping.slice_type_col and mapping.slice_type_col not in df.columns:
        errors.append(f"Mapped slice_type column ('{mapping.slice_type_col}') not found in CSV columns.")
    if errors:
        return MappingResult(False, errors=errors, warnings=warnings, quality=quality)

    # extract
    out = pd.DataFrame()
    ts, ts_errs = _parse_timestamps(df[mapping.timestamp_col], mapping.timestamp_timezone)
    errors.extend(ts_errs)
    out["timestamp"] = ts
    out["cell_id"] = df[mapping.cell_id_col].astype(str).str.strip()
    # sanitize cell ids too (already formula-sanitized)
    demand_raw, demand_errs = _coerce_numeric(df[mapping.demand_col], mapping.demand_col)
    errors.extend(demand_errs)
    out["demand_raw"] = demand_raw

    # Unavailable/non-operational detection (PM-counter style): energy and nearly all other KPIs
    # missing/zero AND demand missing/zero => flag unavailable. Never impute demand as zero.
    out["is_unavailable"] = False
    try:
        meta_cols = {mapping.timestamp_col, mapping.cell_id_col, mapping.demand_col}
        if mapping.slice_type_col:
            meta_cols.add(mapping.slice_type_col)
        numeric_other = []
        for c in [c for c in df.columns if c not in meta_cols]:
            coerced = pd.to_numeric(df[c], errors="coerce")
            if coerced.notna().any():
                numeric_other.append((c, coerced))
        if len(numeric_other) >= 3:
            miss_or_zero_counts = None
            energy_flags = None
            for c, coerced in numeric_other:
                moz = coerced.isna() | (coerced.fillna(0).abs() <= 1e-12)
                miss_or_zero_counts = moz.astype(int) if miss_or_zero_counts is None else (miss_or_zero_counts + moz.astype(int))
                if "energy" in str(c).lower():
                    eflag = moz
                    energy_flags = eflag if energy_flags is None else (energy_flags & eflag)
            ratio = miss_or_zero_counts / float(len(numeric_other))
            mostly_missing = ratio >= 0.8
            if energy_flags is None:
                energy_flags = pd.Series([True] * len(df), index=df.index)
            demand_missing_or_zero = out["demand_raw"].isna() | (pd.to_numeric(out["demand_raw"], errors="coerce").fillna(0).abs() <= 1e-12)
            out["is_unavailable"] = (mostly_missing & energy_flags & demand_missing_or_zero).values
    except Exception:
        out["is_unavailable"] = False

    if mapping.slice_type_col:
        out["slice_type"] = df[mapping.slice_type_col].astype(str).str.strip()
        bad = ~out["slice_type"].isin(ALLOWED_SLICE_TYPES)
        if bad.any():
            bad_vals = sorted(out.loc[bad, "slice_type"].unique().tolist())[:8]
            errors.append(f"slice_type has invalid values {bad_vals}. Allowed: {sorted(ALLOWED_SLICE_TYPES)}.")
    else:
        # explicit split assumption
        split, split_errs = _normalize_split(mapping.slice_split)
        errors.extend(split_errs)
        if not split_errs:
            warnings.append(
                "No slice_type column provided: demand split across eMBB/URLLC/mMTC uses an explicit user assumption "
                f"({split}) and is NOT measured real slice traffic."
            )
            # expand rows into 3 slices
            rows = []
            for _, r in out.iterrows():
                for stype, frac in split.items():
                    rr = r.copy()
                    rr["slice_type"] = stype
                    rr["demand_raw"] = float(r["demand_raw"]) * float(frac) if pd.notna(r["demand_raw"]) else np.nan
                    rr["slice_split_assumed"] = True
                    rows.append(rr)
            out = pd.DataFrame(rows)
    if "slice_split_assumed" not in out.columns:
        out["slice_split_assumed"] = False

    # Apply unavailable/non-operational policy (detected earlier; carried through slice split).
    if "is_unavailable" not in out.columns:
        out["is_unavailable"] = False
    n_unavail = int(pd.Series(out["is_unavailable"]).fillna(False).sum())
    if n_unavail:
        quality.unavailable_rows_flagged = n_unavail
        pol = mapping.unavailable_policy if mapping.unavailable_policy in UNAVAILABLE_POLICIES else "flag_exclude"
        if pol == "reject":
            errors.append(f"{n_unavail} row(s) flagged as unavailable/possibly non-operational (energy+most KPIs missing/zero). Policy=reject.")
            return MappingResult(False, errors=errors, warnings=warnings, quality=quality)
        if pol == "flag_exclude":
            out = out.loc[~out["is_unavailable"].fillna(False)].copy()
            quality.unavailable_rows_excluded = n_unavail
            warnings.append(f"Flagged and excluded {n_unavail} unavailable/possibly non-operational row(s) (energy+most KPIs missing/zero). Not treated as zero demand.")
        else:
            warnings.append(f"Flagged {n_unavail} unavailable/possibly non-operational row(s) (energy+most KPIs missing/zero); kept per policy (user-selected). Not treated as zero demand.")

    # missing values
    missing_before = int(out[["timestamp", "cell_id", "demand_raw"]].isna().any(axis=1).sum())
    quality.missing_values_found = missing_before
    if missing_before and mapping.missing_policy == "reject":
        errors.append(
            f"Missing values detected in required mapped fields ({missing_before} row(s)). "
            "Choose interpolate_short_gaps or drop, or fix the source file."
        )
    if errors:
        return MappingResult(False, errors=errors, warnings=warnings, quality=quality)

    # drop rows missing timestamp/cell_id always (can't interpolate keys)
    key_missing = out["timestamp"].isna() | out["cell_id"].isna() | (out["cell_id"].astype(str).str.len() == 0)
    if key_missing.any():
        n = int(key_missing.sum())
        if mapping.missing_policy == "reject":
            errors.append(f"{n} row(s) missing timestamp/cell_id; cannot map.")
            return MappingResult(False, errors=errors, warnings=warnings, quality=quality)
        out = out.loc[~key_missing].copy()
        quality.missing_values_dropped += n
        warnings.append(f"Dropped {n} row(s) with missing timestamp/cell_id.")

    # parse/convert demand
    # determine interval for volume conversion
    interval_seconds = mapping.interval_seconds
    if interval_seconds is None:
        interval_seconds = _infer_interval_seconds(out["timestamp"])
    if mapping.demand_unit in {"bytes_per_interval", "mb_per_interval", "gb_per_interval"} and not interval_seconds:
        errors.append("Volume unit selected but interval_seconds could not be inferred; provide interval_seconds explicitly.")
        return MappingResult(False, errors=errors, warnings=warnings, quality=quality)

    # sort
    out = out.sort_values(["cell_id", "slice_type", "timestamp"]).reset_index(drop=True)

    # duplicates / sector-merge aggregation
    dup_keys = ["timestamp", "cell_id", "slice_type"]
    dup_mask = out.duplicated(subset=dup_keys, keep=False)
    dup_n = int(dup_mask.sum())
    if dup_n:
        dup_groups = out.loc[dup_mask].groupby(dup_keys, dropna=False)
        n_groups = int(dup_groups.ngroups)
        # conflicting values = same key but different demand_raw values (not just repeated identical row)
        conflict_groups = 0
        for _, g in dup_groups:
            vals = pd.to_numeric(g["demand_raw"], errors="coerce")
            nunique = int(vals.dropna().nunique())
            if nunique > 1:
                conflict_groups += 1
        quality.duplicate_conflicts = conflict_groups
        policy = mapping.duplicate_policy if mapping.duplicate_policy in DUPLICATE_POLICIES else "sum"
        if policy == "reject":
            errors.append(
                f"Found {dup_n} row(s) in {n_groups} duplicate timestamp/cell_id/slice_type group(s) "
                f"({conflict_groups} group(s) with conflicting demand values). "
                "Choose duplicate_policy='sum' to aggregate additive demand (e.g. sector merge) or 'keep_first' only if you accept loss."
            )
            return MappingResult(False, errors=errors, warnings=warnings, quality=quality)
        if policy == "keep_first":
            out = out.loc[~out.duplicated(subset=dup_keys, keep="first")].copy()
            quality.duplicate_rows_dropped = dup_n - n_groups
            warnings.append(f"Dropped {quality.duplicate_rows_dropped} duplicate row(s) (kept first). Conflicting-value groups: {conflict_groups}.")
        else:
            # sum aggregate (additive demand). Keeps deterministic first non-null for metadata columns.
            agg_rows = []
            aggregated = 0
            for _, g in out.groupby(dup_keys, dropna=False, sort=True):
                if len(g) == 1:
                    agg_rows.append(g.iloc[0])
                    continue
                aggregated += len(g) - 1
                base = g.iloc[0].copy()
                raw = pd.to_numeric(g["demand_raw"], errors="coerce")
                base["demand_raw"] = float(raw.sum(min_count=1)) if raw.notna().any() else np.nan
                # if any row unavailable, mark unavailable
                if "is_unavailable" in g.columns:
                    base["is_unavailable"] = bool(g["is_unavailable"].fillna(False).any())
                agg_rows.append(base)
            out = pd.DataFrame(agg_rows).reset_index(drop=True)
            quality.duplicate_rows_aggregated = aggregated
            warnings.append(
                f"Aggregated {aggregated} duplicate row(s) by sum across {n_groups} duplicate group(s) (same timestamp/cell_id/slice_type). "
                f"Conflicting-value groups: {conflict_groups}. Use sector-aware cell_id to avoid unintended sector merges."
            )

    # resample to fixed steps per cell/slice if requested
    out["demand_mbps_filled_flag"] = False
    out["is_filled"] = False
    out["outlier_flag"] = False

    def _resample_group(g: pd.DataFrame) -> pd.DataFrame:
        g = g.sort_values("timestamp").set_index("timestamp")
        if mapping.resample_seconds and mapping.resample_seconds > 0:
            rule = f"{int(mapping.resample_seconds)}s"
            # for rates mean, for volumes sum then convert after; but we've not converted yet.
            # we'll resample raw then convert.
            agg = "mean" if mapping.resample_agg == "mean" else "sum"
            g2 = g[["demand_raw"]].resample(rule).agg(agg)
            g2["cell_id"] = g["cell_id"].iloc[0]
            g2["slice_type"] = g["slice_type"].iloc[0]
            g2["slice_split_assumed"] = bool(g["slice_split_assumed"].iloc[0])
            g2 = g2.reset_index()
            return g2
        return g.reset_index()

    if mapping.resample_seconds:
        parts = []
        for (_, _), g in out.groupby(["cell_id", "slice_type"], sort=True):
            parts.append(_resample_group(g))
        out = pd.concat(parts, ignore_index=True) if parts else out
        warnings.append(f"Resampled to {int(mapping.resample_seconds)}s intervals using {mapping.resample_agg} (explicit user choice).")

    # ensure provenance flag columns survive resample/rebuilds
    if "is_filled" not in out.columns:
        out["is_filled"] = False
    if "outlier_flag" not in out.columns:
        out["outlier_flag"] = False
    if "demand_mbps_filled_flag" not in out.columns:
        out["demand_mbps_filled_flag"] = False

    # handle missing demand after resample/grouping
    out["is_filled"] = False
    miss = out["demand_raw"].isna()
    if miss.any():
        n = int(miss.sum())
        quality.gaps_detected += n
        if mapping.missing_policy == "reject":
            errors.append(f"Missing demand values/gaps detected ({n}). Policy=reject.")
            return MappingResult(False, errors=errors, warnings=warnings, quality=quality)
        if mapping.missing_policy == "drop":
            out = out.loc[~miss].copy()
            quality.missing_values_dropped += n
            warnings.append(f"Dropped {n} row(s) with missing demand (policy=drop).")
        else:
            # interpolate short gaps per cell/slice (row-level flags preserved)
            filled_total = 0
            dropped_total = 0
            parts = []
            for (_, _), g in out.groupby(["cell_id", "slice_type"], sort=True):
                g = g.sort_values("timestamp").copy()
                was_na = g["demand_raw"].isna()
                if was_na.any():
                    # identify gap lengths
                    grp = (was_na != was_na.shift()).cumsum()
                    gap_sizes = was_na.groupby(grp).transform("sum")
                    too_long = was_na & (gap_sizes > int(mapping.max_gap_steps))
                    if too_long.any():
                        dropped_total += int(too_long.sum())
                        g = g.loc[~too_long].copy()
                        was_na = g["demand_raw"].isna()
                    if was_na.any():
                        before = g["demand_raw"].copy()
                        g["demand_raw"] = g["demand_raw"].interpolate(method="linear", limit=int(mapping.max_gap_steps), limit_area="inside")
                        now_filled = before.isna() & g["demand_raw"].notna()
                        g.loc[now_filled, "is_filled"] = True
                        filled_total += int(now_filled.sum())
                        still = g["demand_raw"].isna()
                        # leading/trailing NaNs remain; drop them
                        if still.any():
                            dropped_total += int(still.sum())
                            g = g.loc[~still].copy()
                parts.append(g)
            out = pd.concat(parts, ignore_index=True) if parts else out
            quality.missing_values_filled = int(filled_total)
            quality.missing_values_dropped += int(dropped_total)
            if quality.missing_values_filled:
                warnings.append(
                    f"Interpolated {quality.missing_values_filled} missing demand value(s) "
                    f"(short gaps only, max_gap_steps={int(mapping.max_gap_steps)}); "
                    "each interpolated row is flagged (is_filled=true) and values remain assumptions."
                )
            if dropped_total:
                warnings.append(f"Dropped {dropped_total} missing/gap value(s) outside interpolation policy.")

    # convert units to Mbps
    demand_mbps, conv_errs = _unit_to_mbps(out["demand_raw"], mapping.demand_unit, interval_seconds)
    errors.extend(conv_errs)
    if errors:
        return MappingResult(False, errors=errors, warnings=warnings, quality=quality)
    out["demand_mbps"] = pd.to_numeric(demand_mbps, errors="coerce").astype(float)
    bad = out["demand_mbps"].isna() | (out["demand_mbps"] < 0) | (~np.isfinite(out["demand_mbps"]))
    if bad.any():
        errors.append(f"Converted demand contains invalid/negative values ({int(bad.sum())} row(s)).")
        return MappingResult(False, errors=errors, warnings=warnings, quality=quality)

    # outlier flags (reported only)
    out["outlier_flag"] = False
    for (_, _), idx in out.groupby(["cell_id", "slice_type"]).groups.items():
        flags = _robust_outlier_flags(out.loc[idx, "demand_mbps"])
        out.loc[idx, "outlier_flag"] = flags.values
    outlier_n = int(out["outlier_flag"].sum())
    quality.outlier_rows_flagged = outlier_n
    if outlier_n:
        examples = out.loc[out["outlier_flag"], ["timestamp", "cell_id", "slice_type", "demand_mbps"]].head(5)
        quality.outlier_examples = [
            {
                "timestamp": str(r["timestamp"]),
                "cell_id": str(r["cell_id"]),
                "slice_type": str(r["slice_type"]),
                "demand_mbps": float(r["demand_mbps"]),
            }
            for _, r in examples.iterrows()
        ]
        warnings.append(f"Flagged {outlier_n} outlier demand row(s) (robust z-score). Not removed automatically.")

    # build step index per global timeline
    out = out.sort_values(["timestamp", "cell_id", "slice_type"]).reset_index(drop=True)
    unique_ts = pd.Series(out["timestamp"].unique()).sort_values().reset_index(drop=True)
    ts_to_step = {ts: i for i, ts in enumerate(unique_ts.tolist())}
    out["step"] = out["timestamp"].map(ts_to_step).astype(int)

    # final columns (row-level provenance flags kept per mapped row)
    out["is_outlier_flagged"] = out["outlier_flag"].astype(bool)
    out["is_filled"] = out["is_filled"].astype(bool)
    out["demand_mbps_filled_flag"] = out["is_filled"]  # backward-compat alias
    if "is_unavailable" not in out.columns:
        out["is_unavailable"] = False
    out["is_unavailable"] = out["is_unavailable"].fillna(False).astype(bool)
    final = out[[
        "step", "timestamp", "cell_id", "slice_type", "demand_mbps",
        "is_filled", "is_outlier_flagged", "demand_mbps_filled_flag", "outlier_flag", "slice_split_assumed", "is_unavailable",
    ]].copy()

    quality.row_count_mapped = len(final)
    quality.time_range_start = str(final["timestamp"].min()) if not final.empty else None
    quality.time_range_end = str(final["timestamp"].max()) if not final.empty else None
    quality.cells = sorted(final["cell_id"].astype(str).unique().tolist())
    quality.slice_types = sorted(final["slice_type"].astype(str).unique().tolist())
    quality.warnings = list(warnings)

    provenance = {
        "data_source_type": "user_provided_csv",
        "source_name": mapping.source_name or "user_upload",
        "source_note": mapping.source_note or "",
        "license_note": mapping.license_note or "",
        "sha256": _sha256(data),
        "row_count_raw": quality.row_count_raw,
        "row_count_mapped": quality.row_count_mapped,
        "time_range_start": quality.time_range_start,
        "time_range_end": quality.time_range_end,
        "column_mapping": asdict(mapping),
        "unit_conversion": {
            "from_unit": mapping.demand_unit,
            "to_unit": "mbps",
            "interval_seconds_used": interval_seconds,
        },
        "resampling": {
            "resample_seconds": mapping.resample_seconds,
            "resample_agg": mapping.resample_agg if mapping.resample_seconds else None,
        },
        "missing_data_policy": {
            "policy": mapping.missing_policy,
            "max_gap_steps": mapping.max_gap_steps,
            "missing_values_found": quality.missing_values_found,
            "missing_values_filled": quality.missing_values_filled,
            "missing_values_dropped": quality.missing_values_dropped,
            "gaps_detected": quality.gaps_detected,
        },
        "duplicate_policy": {
            "policy": mapping.duplicate_policy,
            "rows_aggregated": quality.duplicate_rows_aggregated,
            "rows_dropped": quality.duplicate_rows_dropped,
            "conflicting_groups": quality.duplicate_conflicts,
        },
        "unavailable_rows_policy": {
            "policy": mapping.unavailable_policy,
            "flagged": quality.unavailable_rows_flagged,
            "excluded": quality.unavailable_rows_excluded,
            "rule": "energy+nearly_all_other_kpis_missing_or_zero_and_demand_missing_or_zero => unavailable/non-operational; never imputed as zero demand",
        },
        "outliers": {
            "flagged_count": quality.outlier_rows_flagged,
            "method": "robust_zscore_median_mad (flag only, not removed)",
            "examples": quality.outlier_examples,
        },
        "row_level_flags": {
            "is_filled_column": "is_filled",
            "is_outlier_flagged_column": "is_outlier_flagged",
            "filled_row_count": int(final["is_filled"].sum()) if "is_filled" in final.columns else 0,
            "outlier_row_count": int(final["is_outlier_flagged"].sum()) if "is_outlier_flagged" in final.columns else 0,
            "note": "Per-row flags are carried in mapped data and replay history; flagged values are never removed or altered silently.",
        },
        "assumptions": [
            "User-provided data supplies DEMAND only; simulator KPIs/latency/capacity remain modeled.",
            "No claim of real operator measurements or real network control.",
            "Calibration rescales demand; results show demand shape, not real congestion levels.",
            "PRB count / subcarrier spacing are user assumptions, not in the dataset.",
        ] + (["Slice split across eMBB/URLLC/mMTC is an explicit user assumption (not measured)."] if (not mapping.slice_type_col) else []),
        "formula_cells_sanitized": quality.formula_cells_sanitized,
    }

    # enforce no empty
    if final.empty:
        errors.append("No valid rows remain after mapping/cleaning.")
        return MappingResult(False, errors=errors, warnings=warnings, quality=quality)

    return MappingResult(True, errors=[], warnings=warnings, dataframe=final, quality=quality, provenance=provenance)


def suggest_capacity_calibration(
    mapped_df: pd.DataFrame,
    *,
    total_prb: int,
    eta_mbps_per_prb: float,
    n_slices: int = 3,
    target_utilization: float = 0.75,
) -> Dict[str, Any]:
    """Suggest capacity calibration from user-provided demand (explicit assumption).

    User-provided data supplies DEMAND only. This suggests modeled capacity
    parameters so peak mapped demand maps to a chosen target utilization.
    Never apply silently; user must confirm.
    """
    if mapped_df is None or mapped_df.empty:
        return {"ok": False, "error": "No mapped demand data available."}
    if total_prb <= 0 or eta_mbps_per_prb <= 0 or n_slices <= 0:
        return {"ok": False, "error": "total_prb, eta_mbps_per_prb, and n_slices must be positive."}
    target_utilization = float(target_utilization)
    if not (0.05 <= target_utilization <= 0.99):
        return {"ok": False, "error": "target_utilization must be between 0.05 and 0.99."}

    # Peak aggregate demand per cell per step (sum across slices)
    per_cell_step = (
        mapped_df.groupby(["cell_id", "step"], as_index=False)["demand_mbps"].sum()
    )
    peak_by_cell = per_cell_step.groupby("cell_id")["demand_mbps"].max()
    overall_peak = float(peak_by_cell.max()) if not peak_by_cell.empty else 0.0

    current_capacity = float(total_prb) * float(eta_mbps_per_prb)
    current_peak_util = (overall_peak / current_capacity) if current_capacity > 0 else None

    # Option A: adjust eta (keep PRBs)
    suggested_eta = overall_peak / (float(total_prb) * target_utilization) if total_prb > 0 and target_utilization > 0 else None
    # Option B: adjust PRBs (keep eta)
    suggested_prb = int(np.ceil(overall_peak / (float(eta_mbps_per_prb) * target_utilization))) if eta_mbps_per_prb > 0 and target_utilization > 0 else None

    return {
        "ok": True,
        "label": "assumption/calibration suggestion (not real network measurement)",
        "target_utilization": target_utilization,
        "observed_peak_demand_mbps": overall_peak,
        "peak_demand_by_cell_mbps": {str(k): float(v) for k, v in peak_by_cell.to_dict().items()},
        "current_total_prb": int(total_prb),
        "current_eta_mbps_per_prb": float(eta_mbps_per_prb),
        "current_modeled_capacity_mbps": current_capacity,
        "current_peak_utilization_estimate": current_peak_util,
        "suggested_eta_mbps_per_prb": float(suggested_eta) if suggested_eta is not None else None,
        "suggested_total_prb": int(suggested_prb) if suggested_prb is not None else None,
        "notes": [
            "User-provided data supplies demand only; capacity/eta/PRB are simulation model parameters.",
            "Suggestion maps observed peak demand to target utilization (assumption).",
            "User must confirm before applying; do not apply silently.",
        ],
    }
