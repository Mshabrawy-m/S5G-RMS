"""Trusted open-dataset registry + safe fetch/sampling (deterministic, no Streamlit).

HONESTY: This module provides access to OPEN, RECORDED datasets only.
It never claims a live network feed or real operator control. Real data
supplies DEMAND inputs only; latency/SLA/capacity KPIs remain modeled.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
import hashlib
import io
import ipaddress
import socket
import zipfile
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import urlparse

import pandas as pd

from .data_mapping import _sanitize_formula_strings

# --- Safety limits (Streamlit Cloud friendly) ---
MAX_DOWNLOAD_BYTES = 12 * 1024 * 1024  # 12 MB hard cap for remote fetch
MAX_SAMPLE_ROWS = 20000
MAX_SAMPLE_CELLS = 10
DEFAULT_TIMEOUT_SECONDS = 20
ALLOWED_DOWNLOAD_DOMAINS = {"zenodo.org"}  # zenodo.org and *.zenodo.org allowed by _host_allowed()
# ZIP hardening: a 12 MB compressed archive can still expand far beyond memory limits.
MAX_ZIP_MEMBERS = 32
MAX_UNCOMPRESSED_BYTES = 64 * 1024 * 1024
MAX_COMPRESSION_RATIO = 200


@dataclass(frozen=True)
class RemoteDatasetSpec:
    """Verified allowlisted dataset entry (no free-text URLs at runtime)."""

    dataset_id: str
    name: str
    source_name: str
    url: str  # HTTPS, allowlisted domain
    license_name: str
    license_url: str
    citation: str
    expected_format: str  # csv|zip_csv
    expected_columns: Tuple[str, ...]
    timestamp_column: str
    cell_id_column: str  # raw CSV column used for sampling/filtering
    demand_column_default: str
    optional_prb_column: Optional[str]
    unit_note: str
    interval_note: str
    size_note: str
    schema_note: str
    verified: bool = True
    # for zip datasets
    inner_csv_hint: Optional[str] = None
    mapping_cell_id_default: Optional[str] = None  # derived/default mapping column (if present)


# Verified from Zenodo record 17815388 (CC BY 4.0) and README/descriptor.
# Zenodo record: https://zenodo.org/records/17815388
# DOI: 10.5281/zenodo.17815388
# Files (verified): Dataset_01.zip (8333223 bytes, md5 cba4e8c2887c0d9382c6a63736fe5ad5),
# Dataset_02.zip (49441996 bytes), Dataset_03.zip (709421773 bytes), README.md (2312 bytes).
# Only Dataset_01 is enabled for in-app fetch due Streamlit Cloud-safe size cap.
REMOTE_DATASETS: Dict[str, RemoteDatasetSpec] = {
    "slovak_pm_counters_dataset01_lte2100": RemoteDatasetSpec(
        dataset_id="slovak_pm_counters_dataset01_lte2100",
        name="Slovak live-network PM counters (Dataset_01, LTE 2100 MHz) - sampleable",
        source_name="CETIN/Slovakia live RAN PM counters (Zenodo record 17815388)",
        url="https://zenodo.org/api/records/17815388/files/Dataset_01.zip/content",
        license_name="CC BY 4.0",
        license_url="https://creativecommons.org/licenses/by/4.0/",
        citation=(
            "Lehoczk? P., Turcs?ny M., Kraj?ovi?ov? L., Zatroch F., Kajan M., Galinski M. "
            "Performance Management Counters from Live 5G, 4G and 2G Radio Access Network. "
            "Scientific Data (2026). Data Descriptor DOI: 10.1038/s41597-026-07723-0. "
            "Dataset: Zenodo record 17815388 (v1), DOI: 10.5281/zenodo.17815388 (CC BY 4.0). "
            "File used: Dataset_01.zip / Dataset_01_LTE_2100.csv."
        ),
        expected_format="zip_csv",
        expected_columns=(
            "Base station", "Sector", "Timestamp", "4G data volume DL", "4G data volume UL",
        ),
        timestamp_column="Timestamp",
        cell_id_column="Base station",
        demand_column_default="4G data volume DL",
        optional_prb_column="4G RB utilization",
        unit_note=(
            "PM counters are recorded at 15-minute intervals (per README/descriptor). "
            "Data volume columns are used as demand input via explicit unit conversion selected by user; "
            "the README does not state data-volume units, so unit/interval are explicit user choices (no guessed unit). "
            "RB utilization is an optional load indicator (not treated as Mbps demand unless explicitly chosen)."
        ),
        interval_note="15-minute measurement interval (recorded).",
        size_note="Dataset_01.zip is 8,333,223 bytes (verified Zenodo metadata). In-app fetch is capped and sampled before full processing.",
        schema_note="CSV columns include Base station, Sector, Timestamp, 4G data volume DL/UL, 4G RB utilization, etc. (verified from Dataset_01 sample/README schema).",
        verified=True,
        inner_csv_hint="Dataset_01_LTE_2100.csv",
        mapping_cell_id_default="cell_id_site_sector",
    ),
    "slovak_pm_counters_dataset01_nr1800": RemoteDatasetSpec(
        dataset_id="slovak_pm_counters_dataset01_nr1800",
        name="Slovak live-network PM counters (Dataset_01, NR 1800 MHz) - sampleable",
        source_name="CETIN/Slovakia live RAN PM counters (Zenodo record 17815388)",
        url="https://zenodo.org/api/records/17815388/files/Dataset_01.zip/content",
        license_name="CC BY 4.0",
        license_url="https://creativecommons.org/licenses/by/4.0/",
        citation=(
            "Lehoczk? P., Turcs?ny M., Kraj?ovi?ov? L., Zatroch F., Kajan M., Galinski M. "
            "Performance Management Counters from Live 5G, 4G and 2G Radio Access Network. "
            "Scientific Data (2026). Data Descriptor DOI: 10.1038/s41597-026-07723-0. "
            "Dataset: Zenodo record 17815388 (v1), DOI: 10.5281/zenodo.17815388 (CC BY 4.0). "
            "File used: Dataset_01.zip / Dataset_01_NR_1800.csv."
        ),
        expected_format="zip_csv",
        expected_columns=(
            "Base station", "Sector", "Timestamp", "5G data volume DL", "5G data volume UL",
        ),
        timestamp_column="Timestamp",
        cell_id_column="Base station",
        demand_column_default="5G data volume DL",
        optional_prb_column="5G RB utilization",
        unit_note=(
            "PM counters are recorded at 15-minute intervals (per Zenodo README/descriptor). "
            "Default demand column is '5G data volume DL' (DL data-volume counter; verified column name in NR CSV). "
            "The README does not specify the data-volume unit; therefore unit/interval are explicit user choices in the UI "
            "(no guessed unit). Conversion to Mbps is performed only by the mapping layer using the user-selected unit+interval. "
            "'5G RB utilization' is available as optional load indicator (not treated as Mbps demand unless explicitly chosen)."
        ),
        interval_note="15-minute measurement interval (recorded).",
        size_note="Dataset_01.zip is 8,333,223 bytes (verified Zenodo metadata). In-app fetch is capped and sampled before full processing.",
        schema_note=(
            "NR CSV columns verified from Dataset_01_NR_1800.csv: Base station, Sector, Timestamp, "
            "5G data volume DL/UL, 5G RB utilization, CQI/RRC/active-users/MIMO/energy counters. "
            "Loader adds derived 'cell_id_site_sector' = '<Base station>|S<Sector>' for sector-granular replay identity."
        ),
        verified=True,
        inner_csv_hint="Dataset_01_NR_1800.csv",
        mapping_cell_id_default="cell_id_site_sector",
    ),
}


class RemoteSourceError(ValueError):
    """Safe, user-actionable remote source error."""


def list_remote_datasets() -> List[RemoteDatasetSpec]:
    return [REMOTE_DATASETS[k] for k in sorted(REMOTE_DATASETS.keys())]


def get_remote_dataset(dataset_id: str) -> RemoteDatasetSpec:
    spec = REMOTE_DATASETS.get(dataset_id)
    if spec is None:
        raise RemoteSourceError(f"Unknown dataset_id '{dataset_id}'. Choose an allowlisted dataset.")
    return spec


def _is_private_ip(ip: str) -> bool:
    try:
        obj = ipaddress.ip_address(ip)
    except Exception:
        return True
    return bool(
        obj.is_private or obj.is_loopback or obj.is_link_local or obj.is_reserved
        or obj.is_multicast or obj.is_unspecified
    )


def _host_allowed(host: str) -> bool:
    host = (host or "").lower().strip('.')
    return any(host == d or host.endswith('.' + d) for d in ALLOWED_DOWNLOAD_DOMAINS)


def _validate_url(url: str) -> None:
    p = urlparse(url)
    if p.scheme.lower() != "https":
        raise RemoteSourceError("Only HTTPS dataset URLs are allowed.")
    host = (p.hostname or "").lower()
    if not _host_allowed(host):
        raise RemoteSourceError(f"Domain '{host}' is not in the allowlist.")
    if p.username or p.password:
        raise RemoteSourceError("URLs with embedded credentials are not allowed.")
    # DNS resolve and block private/loopback targets (SSRF safety)
    try:
        infos = socket.getaddrinfo(host, p.port or 443, type=socket.SOCK_STREAM)
    except Exception as e:
        raise RemoteSourceError(f"Could not resolve dataset host '{host}': {e}") from e
    for info in infos:
        ip = info[4][0]
        if _is_private_ip(ip):
            raise RemoteSourceError("Dataset host resolves to a private/reserved IP (blocked).")


def _check_redirects(resp, allowed_domains: set[str]) -> None:
    # requests follows redirects; ensure every hop stayed on allowlisted domain + https
    for r in list(resp.history) + [resp]:
        p = urlparse(r.url)
        if p.scheme.lower() != "https":
            raise RemoteSourceError("Redirect to non-HTTPS URL blocked.")
        host = (p.hostname or "").lower()
        if not _host_allowed(host):
            raise RemoteSourceError(f"Redirect to non-allowlisted domain '{host}' blocked.")


def fetch_remote_bytes(url: str, *, timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS, max_bytes: int = MAX_DOWNLOAD_BYTES) -> Tuple[bytes, Dict[str, Any]]:
    """Fetch URL with strict SSRF/size checks. Returns (bytes, metadata)."""
    _validate_url(url)
    try:
        import requests  # type: ignore
    except Exception as e:
        raise RemoteSourceError(f"requests library unavailable: {e}") from e

    try:
        resp = requests.get(url, stream=True, timeout=timeout_seconds, allow_redirects=True,
                            headers={"User-Agent": "S5G-RMS/1.0 (educational; dataset fetch)"})
    except Exception as e:
        raise RemoteSourceError(f"Download failed (network/timeout): {e}") from e

    try:
        _check_redirects(resp, ALLOWED_DOWNLOAD_DOMAINS)
        if resp.status_code != 200:
            raise RemoteSourceError(f"Download failed with HTTP status {resp.status_code}.")
        ctype = str(resp.headers.get("Content-Type", "")).lower()
        # allow common zip/csv/octet types; block obvious HTML error pages
        if "text/html" in ctype:
            raise RemoteSourceError("Download returned HTML content (blocked); expected dataset file.")
        clen = resp.headers.get("Content-Length")
        if clen:
            try:
                if int(clen) > max_bytes:
                    raise RemoteSourceError(f"Remote file too large ({int(clen)} bytes). Max allowed is {max_bytes} bytes.")
            except ValueError:
                pass
        chunks: List[bytes] = []
        total = 0
        for chunk in resp.iter_content(chunk_size=65536):
            if not chunk:
                continue
            total += len(chunk)
            if total > max_bytes:
                raise RemoteSourceError(f"Download exceeded max size ({max_bytes} bytes). Aborted safely.")
            chunks.append(chunk)
        data = b"".join(chunks)
    finally:
        try:
            resp.close()
        except Exception:
            pass

    meta = {
        "url": url,
        "final_url": str(getattr(resp, "url", url)),
        "status_code": int(getattr(resp, "status_code", 0)),
        "content_type": str(resp.headers.get("Content-Type", "")),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    return data, meta


def _is_unsafe_zip_name(name: str) -> bool:
    n = str(name).replace("\\", "/")
    if not n or n.startswith("/") or n.startswith("../") or "/../" in n or n.endswith("/.."):
        return True
    if ":" in n.split("/")[0]:
        return True
    return any(part in {"", ".", ".."} for part in n.split("/") if part == "..")


def _validate_zip_archive(z: "zipfile.ZipFile") -> List[str]:
    infos = [i for i in z.infolist() if not i.is_dir()]
    if len(infos) > MAX_ZIP_MEMBERS:
        raise RemoteSourceError(f"ZIP archive has too many files ({len(infos)}). Max allowed is {MAX_ZIP_MEMBERS}.")
    total_uncompressed = 0
    csv_members: List[str] = []
    for info in infos:
        name = info.filename
        if _is_unsafe_zip_name(name):
            raise RemoteSourceError("ZIP archive contains an unsafe file path and was rejected.")
        size = int(getattr(info, "file_size", 0) or 0)
        comp = int(getattr(info, "compress_size", 0) or 0)
        if size < 0 or comp < 0:
            raise RemoteSourceError("ZIP archive metadata is invalid and was rejected.")
        if size > MAX_UNCOMPRESSED_BYTES:
            raise RemoteSourceError("ZIP file is too large when uncompressed and was rejected.")
        ratio = size / max(comp, 1)
        if comp > 0 and ratio > MAX_COMPRESSION_RATIO:
            raise RemoteSourceError("ZIP archive compression ratio is unsafe and was rejected.")
        total_uncompressed += size
        if total_uncompressed > MAX_UNCOMPRESSED_BYTES:
            raise RemoteSourceError("ZIP archive expands beyond the safe size limit and was rejected.")
        if name.lower().endswith(".csv"):
            csv_members.append(name)
    return csv_members


def _select_zip_csv_member(z: "zipfile.ZipFile", inner_csv_hint: Optional[str]) -> str:
    members = _validate_zip_archive(z)
    if not members:
        raise RemoteSourceError("ZIP archive contains no CSV files.")
    if inner_csv_hint:
        for name in members:
            if name.endswith(inner_csv_hint) or inner_csv_hint in name:
                return name
    return members[0]


def list_cells_from_zip_bytes(data: bytes, *, inner_csv_hint: Optional[str], cell_column: str, max_cells_scan: int = 500000) -> List[str]:
    """Return unique cell IDs from a zipped CSV (bounded scan)."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            chosen = _select_zip_csv_member(z, inner_csv_hint)
            seen: List[str] = []
            total = 0
            with z.open(chosen) as f:
                for chunk in pd.read_csv(f, usecols=lambda c: str(c).strip() in {cell_column}, chunksize=10000):
                    chunk.columns = [str(c).strip() for c in chunk.columns]
                    if cell_column not in chunk.columns:
                        raise RemoteSourceError(f"CSV '{chosen}' missing required cell column '{cell_column}'.")
                    for v in chunk[cell_column].astype(str).dropna().tolist():
                        if v not in seen:
                            seen.append(v)
                    total += len(chunk)
                    if total >= max_cells_scan:
                        break
            return seen
    except RemoteSourceError:
        raise
    except Exception as e:
        raise RemoteSourceError(f"Could not read cells from ZIP: {e}") from e


def list_zip_csv_members(data: bytes) -> List[str]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            return _validate_zip_archive(z)
    except RemoteSourceError:
        raise
    except Exception as e:
        raise RemoteSourceError(f"Could not read ZIP archive: {e}") from e


def _read_csv_from_zip_sample(data: bytes, *, inner_csv_hint: Optional[str], max_cells: int, max_rows: int,
                              cell_column: str, timestamp_column: str,
                              selected_cells: Optional[List[str]] = None,
                              time_start: Optional[str] = None,
                              time_end: Optional[str] = None) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            chosen = _select_zip_csv_member(z, inner_csv_hint)
            with z.open(chosen) as f:
                # chunked read; keep only selected/first max_cells and bounded rows (deterministic)
                kept_cells: List[str] = [str(c) for c in (selected_cells or []) if str(c).strip()][:max_cells]
                parts: List[pd.DataFrame] = []
                total = 0
                t_start = pd.to_datetime(time_start, utc=True, errors='coerce') if time_start else None
                t_end = pd.to_datetime(time_end, utc=True, errors='coerce') if time_end else None
                for chunk in pd.read_csv(f, chunksize=5000):
                    chunk.columns = [str(c).strip() for c in chunk.columns]
                    if cell_column not in chunk.columns or timestamp_column not in chunk.columns:
                        raise RemoteSourceError(
                            f"Schema mismatch: CSV '{chosen}' missing required columns '{cell_column}'/'{timestamp_column}'.")
                    # determine allowed cells (first-seen if user did not specify)
                    if not kept_cells:
                        for v in chunk[cell_column].astype(str).dropna().tolist():
                            if v not in kept_cells:
                                kept_cells.append(v)
                                if len(kept_cells) >= max_cells:
                                    break
                    sub = chunk[chunk[cell_column].astype(str).isin(kept_cells)].copy()
                    if sub.empty:
                        continue
                    if t_start is not None or t_end is not None:
                        ts = pd.to_datetime(sub[timestamp_column], utc=True, errors='coerce')
                        mask = pd.Series([True] * len(sub), index=sub.index)
                        if t_start is not None and pd.notna(t_start):
                            mask = mask & (ts >= t_start)
                        if t_end is not None and pd.notna(t_end):
                            mask = mask & (ts <= t_end)
                        sub = sub.loc[mask].copy()
                    if sub.empty:
                        continue
                    remaining = max_rows - total
                    if remaining <= 0:
                        break
                    if len(sub) > remaining:
                        sub = sub.head(remaining)
                    parts.append(sub)
                    total += len(sub)
                    if total >= max_rows:
                        break
            df = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
            info = {"inner_csv": chosen, "selected_cells": kept_cells, "sample_rows": int(len(df)),
                    "time_start": time_start, "time_end": time_end}
            return df, info
    except RemoteSourceError:
        raise
    except Exception as e:
        raise RemoteSourceError(f"Could not sample CSV from ZIP: {e}") from e


def load_remote_dataset_sample(spec: RemoteDatasetSpec, *, max_cells: int = 3, max_rows: int = 5000,
                               selected_cells: Optional[List[str]] = None,
                               time_start: Optional[str] = None,
                               time_end: Optional[str] = None,
                               timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
                               max_download_bytes: int = MAX_DOWNLOAD_BYTES) -> Dict[str, Any]:
    """Download an allowlisted dataset and return a bounded sample dataframe.

    No free-text URL. License confirmation must be handled by UI before calling.
    """
    if not spec.verified:
        raise RemoteSourceError("Dataset entry is not verified.")
    if max_cells < 1 or max_cells > MAX_SAMPLE_CELLS:
        raise RemoteSourceError(f"max_cells must be between 1 and {MAX_SAMPLE_CELLS}.")
    if max_rows < 1 or max_rows > MAX_SAMPLE_ROWS:
        raise RemoteSourceError(f"max_rows must be between 1 and {MAX_SAMPLE_ROWS}.")
    if selected_cells is not None:
        selected_cells = [str(c).strip() for c in selected_cells if str(c).strip()][:max_cells]
    data, fetch_meta = fetch_remote_bytes(spec.url, timeout_seconds=timeout_seconds, max_bytes=max_download_bytes)

    if spec.expected_format == "zip_csv":
        df, sample_info = _read_csv_from_zip_sample(
            data, inner_csv_hint=spec.inner_csv_hint, max_cells=max_cells, max_rows=max_rows,
            cell_column=spec.cell_id_column, timestamp_column=spec.timestamp_column,
            selected_cells=selected_cells, time_start=time_start, time_end=time_end,
        )
    elif spec.expected_format == "csv":
        try:
            df = pd.read_csv(io.BytesIO(data))
        except Exception as e:
            raise RemoteSourceError(f"Could not parse CSV: {e}") from e
        sample_info = {"inner_csv": None, "selected_cells": [], "sample_rows": int(len(df))}
    else:
        raise RemoteSourceError(f"Unsupported dataset format '{spec.expected_format}'.")

    if df.empty:
        raise RemoteSourceError("No rows selected from dataset sample. Adjust sample settings.")

    df.columns = [str(c).strip() for c in df.columns]
    missing_expected = [c for c in spec.expected_columns if c not in df.columns]
    if missing_expected:
        raise RemoteSourceError(
            f"Dataset schema mismatch. Missing expected columns: {missing_expected}. "
            f"Available columns: {list(df.columns)[:30]}"
        )

    # Derived sector-granular cell id (documented): avoids merging sectors of same base station.
    if "Base station" in df.columns and "Sector" in df.columns:
        bs = df["Base station"].astype(str).str.strip()
        sec = df["Sector"].astype(str).str.strip()
        df["cell_id_site_sector"] = bs + "|S" + sec

    df, sanitized = _sanitize_formula_strings(df)
    provenance = {
        "data_source_type": "open_recorded_dataset",
        "dataset_id": spec.dataset_id,
        "source_name": spec.source_name,
        "source_url": spec.url,
        "license_name": spec.license_name,
        "license_url": spec.license_url,
        "citation": spec.citation,
        "data_descriptor_doi": "10.1038/s41597-026-07723-0",
        "zenodo_record_doi": "10.5281/zenodo.17815388",
        "dataset_version": "v1 (Zenodo record 17815388)",
        "dataset_file_used": sample_info.get("inner_csv") or spec.inner_csv_hint,
        "sha256": fetch_meta.get("sha256"),
        "download_bytes": fetch_meta.get("bytes"),
        "content_type": fetch_meta.get("content_type"),
        "fetched_final_url": fetch_meta.get("final_url"),
        "sample_selection": {
            "max_cells": max_cells,
            "max_rows": max_rows,
            "selected_cells": sample_info.get("selected_cells", []),
            "sample_rows": sample_info.get("sample_rows", len(df)),
            "inner_csv": sample_info.get("inner_csv"),
        },
        "processing_steps": [
            "allowlisted HTTPS fetch with domain/redirect/size checks",
            "bounded sample selection (cells/rows) before full processing",
            "formula-cell sanitization",
            "user mapping to simulation demand schema (demand only)",
        ],
        "honesty_note": "Recorded open dataset replay input (not a live network feed). Demand only; KPIs/capacity/latency remain modeled.",
    }

    return {
        "spec": asdict(spec),
        "dataframe": df,
        "fetch_meta": fetch_meta,
        "sample_info": sample_info,
        "provenance": provenance,
        "sanitized_formula_cells": int(sanitized),
    }
