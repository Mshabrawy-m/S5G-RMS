"""Build deterministic bundled real-data sample from Zenodo 17815388 Dataset_01 NR.

Usage:
  python scripts/make_real_sample.py --accept-license
  python scripts/make_real_sample.py --zip data/cache/Dataset_01.zip --accept-license
  python scripts/make_real_sample.py --accept-license --max-sectors 8 --days 14

Downloads only the allowlisted Zenodo Dataset_01.zip (CC BY 4.0) when no local zip is
provided. Caches zip in gitignored data/cache/. Writes a small deterministic sample and
provenance files under data/samples/.

This script does NOT claim a live network. It extracts recorded demand counters only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data.remote_sources import (  # noqa: E402
    fetch_remote_bytes,
    get_remote_dataset,
)

DATASET_ID = "slovak_pm_counters_dataset01_nr1800"
INNER_CSV = "Dataset_01_NR_1800.csv"
SOURCE_URL = "https://zenodo.org/api/records/17815388/files/Dataset_01.zip/content"
LICENSE_NAME = "CC BY 4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
CANONICAL_CITATION = (
    "Lehoczky P., Turcsany M., Krajcovicova L., Zatroch F., Kajan M., Galinski M. "
    "Performance Management Counters from Live 5G, 4G and 2G Radio Access Network. "
    "Scientific Data (2026). https://doi.org/10.1038/s41597-026-07723-0. "
    "Dataset: Zenodo record 17815388, version v1. https://doi.org/10.5281/zenodo.17815388. CC BY 4.0."
)

KEEP_COLS = [
    "Base station",
    "Sector",
    "Timestamp",
    "5G data volume DL",
    "5G RB utilization",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def is_unavailable_row(row: pd.Series) -> bool:
    """Conservative proxy for unavailable-row detection used for sector selection.

    Full unavailable rule is applied again by data_mapping when the app loads the sample.
    """
    dv = pd.to_numeric(row.get("5G data volume DL"), errors="coerce")
    rb = pd.to_numeric(row.get("5G RB utilization"), errors="coerce")
    dv_bad = pd.isna(dv) or abs(float(dv)) <= 1e-12
    rb_bad = pd.isna(rb) or abs(float(rb)) <= 1e-12
    return bool(dv_bad and rb_bad)


def build_sample(df: pd.DataFrame, *, max_sectors: int = 8, days: int = 14) -> tuple[pd.DataFrame, dict]:
    missing = [c for c in KEEP_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"Source CSV missing required columns: {missing}")

    out = df[KEEP_COLS].copy()
    out.columns = [str(c).strip() for c in out.columns]
    out["Timestamp"] = pd.to_datetime(out["Timestamp"], utc=True, errors="coerce")
    out = out.dropna(subset=["Timestamp", "Base station", "Sector"]).copy()
    out["Base station"] = out["Base station"].astype(str).str.strip()
    out["Sector"] = out["Sector"].astype(str).str.strip()
    out["cell_id_site_sector"] = out["Base station"] + "|S" + out["Sector"]

    scores = []
    for cell_id, g in out.groupby("cell_id_site_sector", sort=True):
        unavail = int(g.apply(is_unavailable_row, axis=1).sum())
        scores.append((unavail, str(cell_id), len(g)))
    scores.sort(key=lambda x: (x[0], x[1]))
    selected = [cell_id for _, cell_id, _ in scores[:max_sectors]]
    if not selected:
        raise ValueError("No sectors found in source CSV.")

    sel = out[out["cell_id_site_sector"].isin(selected)].copy()
    sel = sel.sort_values(["Timestamp", "cell_id_site_sector"]).reset_index(drop=True)

    # Deterministic contiguous window: start at the latest per-sector min timestamp among
    # selected sectors so all selected sectors have coverage (when possible).
    per_min = sel.groupby("cell_id_site_sector")["Timestamp"].min()
    t_min = pd.to_datetime(per_min.max(), utc=True) if not per_min.empty else pd.to_datetime(sel["Timestamp"].min(), utc=True)
    t_end = t_min + pd.Timedelta(days=int(days))
    window = sel[(sel["Timestamp"] >= t_min) & (sel["Timestamp"] < t_end)].copy()
    if window.empty:
        window = sel.copy()

    window = window[KEEP_COLS + ["cell_id_site_sector"]].sort_values(
        ["Timestamp", "cell_id_site_sector"]
    ).reset_index(drop=True)
    window["Timestamp"] = pd.to_datetime(window["Timestamp"], utc=True).dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    meta = {
        "selected_sectors": selected,
        "sector_unavailable_counts": [
            {"cell_id_site_sector": cell_id, "unavailable_rows": unavail, "rows_considered": rows}
            for unavail, cell_id, rows in scores[:max_sectors]
        ],
        "dropped_sector_count": max(0, len(scores) - len(selected)),
        "window_start_utc": str(window["Timestamp"].min()) if not window.empty else None,
        "window_end_utc": str(window["Timestamp"].max()) if not window.empty else None,
        "days_requested": int(days),
        "rows": int(len(window)),
        "cells": int(window["cell_id_site_sector"].nunique()) if not window.empty else 0,
    }
    return window, meta


def write_notice(path: Path) -> None:
    text = f"""# Bundled sample notice (CC BY 4.0)

This folder contains a **small deterministic subset** derived from the public Zenodo
record below. It is bundled for offline/demo use in S5G-RMS.

## Source (cite both)

- Data Descriptor: Lehoczky P., Turcsany M., Krajcovicova L., Zatroch F., Kajan M., Galinski M.
  Performance Management Counters from Live 5G, 4G and 2G Radio Access Network. Scientific Data (2026).
  https://doi.org/10.1038/s41597-026-07723-0
- Dataset: Zenodo record 17815388, version v1. https://doi.org/10.5281/zenodo.17815388
- License: Creative Commons Attribution 4.0 International (CC BY 4.0) - https://creativecommons.org/licenses/by/4.0/

## What changed (modified subset)

- Selected a deterministic subset of sectors and a contiguous time window from
  `Dataset_01.zip` / `{INNER_CSV}`.
- Kept only columns needed for S5G-RMS demand replay mapping: {', '.join(KEEP_COLS)} plus derived `cell_id_site_sector`.
- Anonymised identifiers (Base station / Sector) are preserved as provided in the source; no de-anonymisation attempted.
- Timestamps kept as UTC.
- No synthetic traffic values were added. Rows were not imputed.

## Honest use statement

This is **recorded demand input only** for a software simulation. It is **not** a live
network feed and **not** real operator control. Latency/SLA/PRB capacity/KPIs in S5G-RMS
remain modeled.

If you redistribute this sample, keep this notice and the citations/license.
"""
    path.write_text(text, encoding="utf-8", newline="\n")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--accept-license", action="store_true", help="Confirm CC BY 4.0 license/citation for Zenodo 17815388 before download/use.")
    ap.add_argument("--zip", dest="zip_path", default="", help="Local path to Dataset_01.zip (optional).")
    ap.add_argument("--out", default="data/samples/zenodo17815388_dataset01_nr_sample.csv", help="Output sample CSV path.")
    ap.add_argument("--max-sectors", type=int, default=8, help="Deterministic number of sectors to keep (default 8).")
    ap.add_argument("--days", type=int, default=14, help="Contiguous window length in days (default 14).")
    ap.add_argument("--cache-dir", default="data/cache", help="Cache dir for downloaded zip (gitignored).")
    args = ap.parse_args()

    if not args.accept_license:
        print("LICENSE CONFIRMATION REQUIRED")
        print(f"Dataset: Zenodo 17815388 Dataset_01 / {INNER_CSV}")
        print(f"License: {LICENSE_NAME} ({LICENSE_URL})")
        print("Citations:")
        print(" - Data Descriptor DOI: https://doi.org/10.1038/s41597-026-07723-0")
        print(" - Dataset DOI: https://doi.org/10.5281/zenodo.17815388")
        print("Re-run with --accept-license to confirm you will respect CC BY 4.0 attribution/citation.")
        return 2

    out_path = (ROOT / args.out).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cache_dir = (ROOT / args.cache_dir).resolve()
    cache_dir.mkdir(parents=True, exist_ok=True)

    zip_path = Path(args.zip_path).resolve() if args.zip_path else None
    source_sha = None
    source_bytes_len = None
    if zip_path and zip_path.exists():
        source_sha = sha256_file(zip_path)
        source_bytes_len = zip_path.stat().st_size
        print(f"Using local zip: {zip_path}")
    else:
        cached = cache_dir / "Dataset_01.zip"
        if cached.exists():
            zip_path = cached
            source_sha = sha256_file(zip_path)
            source_bytes_len = zip_path.stat().st_size
            print(f"Using cached zip: {zip_path}")
        else:
            print(f"Downloading allowlisted source: {SOURCE_URL}")
            spec = get_remote_dataset(DATASET_ID)
            data, meta = fetch_remote_bytes(spec.url)
            cached.write_bytes(data)
            zip_path = cached
            source_sha = meta.get("sha256") or sha256_bytes(data)
            source_bytes_len = len(data)
            print(f"Downloaded {source_bytes_len} bytes to {cached}")

    with zipfile.ZipFile(zip_path) as z:
        names = [n for n in z.namelist() if n.lower().endswith('.csv')]
        chosen = None
        for n in names:
            if n.endswith(INNER_CSV) or INNER_CSV in n:
                chosen = n
                break
        if chosen is None:
            raise SystemExit(f"Could not find {INNER_CSV} in zip. Available CSVs: {names[:10]}")
        with z.open(chosen) as f:
            df = pd.read_csv(f)

    sample, meta = build_sample(df, max_sectors=int(args.max_sectors), days=int(args.days))
    # Canonical stored form is LF-only on every OS. pandas' default line terminator is
    # os.linesep (CRLF on Windows), which would change the SHA-256 across platforms.
    sample.to_csv(out_path, index=False, lineterminator="\n")
    sample_sha = sha256_file(out_path)

    provenance = {
        "sample_file": out_path.name,
        "sample_sha256": sample_sha,
        "sample_bytes": out_path.stat().st_size,
        "sample_rows": meta["rows"],
        "sample_cells": meta["cells"],
        "sample_time_range_utc": {
            "start": meta["window_start_utc"],
            "end": meta["window_end_utc"],
        },
        "source": {
            "provider": "Zenodo",
            "record": "17815388",
            "dataset_id": DATASET_ID,
            "url": SOURCE_URL,
            "zip_filename": "Dataset_01.zip",
            "inner_csv": chosen,
            "source_zip_sha256": source_sha,
            "source_zip_bytes": source_bytes_len,
            "dataset_version": "v1 (Zenodo record 17815388)",
            "data_descriptor_doi": "10.1038/s41597-026-07723-0",
            "zenodo_record_doi": "10.5281/zenodo.17815388",
            "license": LICENSE_NAME,
            "license_url": LICENSE_URL,
            "citation": CANONICAL_CITATION,
        },
        "selection": {
            "method": "deterministic: sectors with fewest unavailable rows (demand+RB-util missing/zero proxy), tie-break by cell_id; contiguous window from first selected timestamp",
            "max_sectors": int(args.max_sectors),
            "days": int(args.days),
            "selected_sectors": meta["selected_sectors"],
            "sector_unavailable_counts": meta["sector_unavailable_counts"],
            "dropped_sector_count": meta["dropped_sector_count"],
        },
        "columns_kept": KEEP_COLS + ["cell_id_site_sector"],
        "changes": [
            "Subset of sectors and contiguous time window only.",
            "Kept only mapping-needed columns plus derived cell_id_site_sector.",
            "No imputation, no synthetic values added.",
            "Timestamps normalized to UTC ISO-8601 strings.",
            "Anonymised identifiers preserved as provided by source.",
        ],
        "mapping_defaults": {
            "timestamp_col": "Timestamp",
            "cell_id_col": "cell_id_site_sector",
            "demand_col": "5G data volume DL",
            "slice_type_col": None,
            "demand_unit": "mb_per_interval",
            "interval_seconds": 900,
            "timezone": "UTC",
            "missing_policy": "interpolate_short_gaps",
            "max_gap_steps": 2,
            "unavailable_policy": "flag_exclude",
            "duplicate_policy": "sum",
        },
        "honest_note": "Recorded demand input only. Not a live network feed. KPIs/latency/capacity remain modeled in S5G-RMS.",
    }

    prov_path = out_path.parent / "SAMPLE_PROVENANCE.json"
    prov_path.write_text(json.dumps(provenance, indent=2), encoding="utf-8", newline="\n")
    write_notice(out_path.parent / "NOTICE.md")

    print(f"Wrote sample: {out_path} ({out_path.stat().st_size} bytes)")
    print(f"Rows: {meta['rows']} Cells: {meta['cells']}")
    print(f"Time range UTC: {meta['window_start_utc']} -> {meta['window_end_utc']}")
    print(f"Sample SHA-256: {sample_sha}")
    print(f"Wrote provenance: {prov_path}")
    print(f"Wrote notice: {out_path.parent / 'NOTICE.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
