"""Prepare a capped, deterministic sample from Zenodo 17815388 Dataset_02 NR 2100.

SCRIPT ONLY. It never changes the app. The large ZIP is not bundled and is not
downloaded automatically: the user must download it after accepting CC BY 4.0,
then pass --accept-license. This script streams the inner CSV and keeps at most
8 sectors, using the same mapping conventions as the bundled Dataset_01 sample.

Usage (after the user downloads data/cache/Dataset_02.zip):
  python scripts/prepare_dataset02_nr2100_sample.py --accept-license
"""
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from dataclasses import fields
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data.bundled_sample import DEFAULT_BUNDLED_MAPPING  # noqa: E402

KEEP_COLS = [
    "Base station",
    "Sector",
    "Timestamp",
    "5G data volume DL",
    "5G RB utilization",
]
DATASET_ID = "slovak_pm_counters_dataset02_nr2100"
INNER_CSV_HINT = "Dataset_02_NR_2100.csv"
SOURCE_URL = "https://zenodo.org/api/records/17815388/files/Dataset_02.zip/content"
ZIP_NAME = "Dataset_02.zip"
LICENSE_NAME = "CC BY 4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
CANONICAL_CITATION = (
    "Lehoczky P., Turcsany M., Krajcovicova L., Zatroch F., Kajan M., Galinski M. "
    "Performance Management Counters from Live 5G, 4G and 2G Radio Access Network. "
    "Scientific Data (2026). https://doi.org/10.1038/s41597-026-07723-0. "
    "Dataset: Zenodo record 17815388, version v1. https://doi.org/10.5281/zenodo.17815388. CC BY 4.0."
)
DEFAULT_OUT = "data/samples/zenodo17815388_dataset02_nr2100_sample.csv"
DEFAULT_PROV = "data/samples/DATASET02_PROVENANCE.json"
CHUNK_ROWS = 100_000


def download_command(zip_path: Path) -> str:
    return f'curl.exe -L --fail --output "{zip_path}" "{SOURCE_URL}"'


def license_notice() -> str:
    return "\n".join(
        [
            "LICENSE CONFIRMATION REQUIRED",
            f"Dataset: Zenodo 17815388 {ZIP_NAME} / {INNER_CSV_HINT}",
            f"License: {LICENSE_NAME} ({LICENSE_URL})",
            "Citations:",
            " - Data Descriptor DOI: https://doi.org/10.1038/s41597-026-07723-0",
            " - Dataset DOI: https://doi.org/10.5281/zenodo.17815388",
            "Re-run with --accept-license to confirm CC BY 4.0 attribution/citation.",
        ]
    )


def _cell_id(frame: pd.DataFrame) -> pd.Series:
    return (
        frame["Base station"].astype(str).str.strip()
        + "|S"
        + frame["Sector"].astype(str).str.strip()
    )


def _chunk_frame(raw: pd.DataFrame) -> pd.DataFrame:
    missing = [c for c in KEEP_COLS if c not in raw.columns]
    if missing:
        raise ValueError(f"Dataset_02 CSV missing required columns: {missing}")
    out = raw[KEEP_COLS].copy()
    out["Timestamp"] = pd.to_datetime(out["Timestamp"], utc=True, errors="coerce")
    out = out.dropna(subset=["Timestamp", "Base station", "Sector"]).copy()
    out["cell_id_site_sector"] = _cell_id(out)
    return out


def _unavailable_counts(frame: pd.DataFrame) -> pd.Series:
    demand = pd.to_numeric(frame["5G data volume DL"], errors="coerce")
    rb = pd.to_numeric(frame["5G RB utilization"], errors="coerce")
    demand_bad = demand.isna() | (demand.abs() <= 1e-12)
    rb_bad = rb.isna() | (rb.abs() <= 1e-12)
    return (demand_bad & rb_bad).groupby(frame["cell_id_site_sector"]).sum().astype(int)


def select_sectors(
    chunks: Iterable[pd.DataFrame], *, max_sectors: int
) -> Tuple[List[str], Dict[str, Any]]:
    """Two-pass deterministic selection; only selected rows are retained."""
    scores: Dict[str, int] = {}
    first: Dict[str, pd.Timestamp] = {}
    last: Dict[str, pd.Timestamp] = {}
    rows_seen = 0
    for raw in chunks:
        d = _chunk_frame(raw)
        if d.empty:
            continue
        rows_seen += len(d)
        counts = _unavailable_counts(d)
        for cid, value in counts.items():
            scores[str(cid)] = scores.get(str(cid), 0) + int(value)
        gmin = d.groupby("cell_id_site_sector")["Timestamp"].min()
        gmax = d.groupby("cell_id_site_sector")["Timestamp"].max()
        for cid, value in gmin.items():
            cid = str(cid)
            first[cid] = min(first.get(cid, value), value)
        for cid, value in gmax.items():
            cid = str(cid)
            last[cid] = max(last.get(cid, value), value)
    if not scores:
        raise ValueError("No sectors found in Dataset_02 CSV.")
    ordered = sorted(scores.items(), key=lambda kv: (kv[1], kv[0]))
    selected = [cid for cid, _ in ordered[: max(2, min(int(max_sectors), 8))]]
    return (
        selected,
        {
            "scores": ordered,
            "rows_seen": rows_seen,
            "first": first,
            "last": last,
        },
    )


def build_sample_streamed(
    chunks: Iterable[pd.DataFrame], *, max_sectors: int = 8, days: int = 14
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    selected, scan = select_sectors(chunks, max_sectors=max_sectors)
    t_min = max(scan["first"].get(cid) for cid in selected)
    t_end = pd.Timestamp(t_min) + pd.Timedelta(days=int(days))
    kept: list[pd.DataFrame] = []
    for raw in chunks:
        d = _chunk_frame(raw)
        if d.empty:
            continue
        mask = (
            d["cell_id_site_sector"].isin(selected)
            & (d["Timestamp"] >= t_min)
            & (d["Timestamp"] < t_end)
        )
        if mask.any():
            kept.append(d.loc[mask])
    if not kept:
        raise ValueError("Selected sectors have no rows in the requested window.")
    window = pd.concat(kept, ignore_index=True).sort_values(
        ["Timestamp", "cell_id_site_sector"]
    )
    window = window[KEEP_COLS + ["cell_id_site_sector"]].reset_index(drop=True)
    window["Timestamp"] = pd.to_datetime(window["Timestamp"], utc=True).dt.strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    meta = {
        "selected_sectors": selected,
        "sector_unavailable_counts": [
            {"cell_id_site_sector": cid, "unavailable_rows": count}
            for cid, count in scan["scores"][: len(selected)]
        ],
        "dropped_sector_count": max(0, len(scan["scores"]) - len(selected)),
        "window_start_utc": str(window["Timestamp"].min()),
        "window_end_utc": str(window["Timestamp"].max()),
        "days_requested": int(days),
        "rows": int(len(window)),
        "cells": int(window["cell_id_site_sector"].nunique()),
        "rows_scanned": int(scan["rows_seen"]),
    }
    return window, meta


def _mapping_defaults() -> Dict[str, Any]:
    raw = dict(DEFAULT_BUNDLED_MAPPING.__dict__)
    raw["timezone"] = raw.pop("timestamp_timezone", "UTC")
    allowed = {f.name for f in fields(type(DEFAULT_BUNDLED_MAPPING))}
    return {k: v for k, v in raw.items() if k in allowed}


def _read_chunks_from_zip(zip_path: Path) -> Iterable[pd.DataFrame]:
    with zipfile.ZipFile(zip_path) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".csv")]
        chosen = next(
            (n for n in names if n.endswith(INNER_CSV_HINT) or INNER_CSV_HINT in n),
            None,
        )
        if chosen is None:
            raise SystemExit(
                f"Could not find {INNER_CSV_HINT} in zip. Available CSVs: {names[:10]}"
            )
        with z.open(chosen) as f:
            for chunk in pd.read_csv(
                f, usecols=lambda c: c in KEEP_COLS, chunksize=CHUNK_ROWS, low_memory=False
            ):
                yield chunk


def _sha256_file(path: Path) -> str:
    import hashlib

    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--accept-license", action="store_true")
    ap.add_argument("--zip", dest="zip_path", default=str(ROOT / "data" / "cache" / ZIP_NAME))
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--provenance", default=DEFAULT_PROV)
    ap.add_argument("--max-sectors", type=int, default=8)
    ap.add_argument("--days", type=int, default=14)
    args = ap.parse_args(argv)

    if not args.accept_license:
        print(license_notice())
        print("Exact download command (user confirmation required):")
        print(download_command(Path(args.zip_path)))
        return 2
    zip_path = Path(args.zip_path).resolve()
    if not zip_path.exists():
        print(f"Cached ZIP not found: {zip_path}")
        print("Exact download command:")
        print(download_command(zip_path))
        return 3

    # Materialize bounded chunks so the deterministic two-pass selector can replay them.
    chunks = list(_read_chunks_from_zip(zip_path))
    sample, meta = build_sample_streamed(
        chunks,
        max_sectors=int(args.max_sectors),
        days=int(args.days),
    )
    out = (ROOT / args.out).resolve()
    prov_path = (ROOT / args.provenance).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    sample.to_csv(out, index=False, lineterminator="\n")
    sample_sha = _sha256_file(out)
    provenance = {
        "sample_file": out.name,
        "sample_sha256": sample_sha,
        "sample_bytes": out.stat().st_size,
        "sample_rows": meta["rows"],
        "sample_cells": meta["cells"],
        "sample_time_range_utc": {
            "start": meta["window_start_utc"],
            "end": meta["window_end_utc"],
        },
        "dataset_name": "Zenodo 17815388 Dataset_02 NR 2100 streamed sample (8 sectors, 14 days)",
        "source": {
            "provider": "Zenodo",
            "record": "17815388",
            "dataset_id": DATASET_ID,
            "url": SOURCE_URL,
            "zip_filename": ZIP_NAME,
            "inner_csv": INNER_CSV_HINT,
            "source_zip_sha256": _sha256_file(zip_path),
            "source_zip_bytes": zip_path.stat().st_size,
            "dataset_version": "v1 (Zenodo record 17815388)",
            "data_descriptor_doi": "10.1038/s41597-026-07723-0",
            "zenodo_record_doi": "10.5281/zenodo.17815388",
            "license": LICENSE_NAME,
            "license_url": LICENSE_URL,
            "citation": CANONICAL_CITATION,
        },
        "selection": {
            "method": "deterministic two-pass streamed: fewest unavailable rows (demand+RB-util missing/zero proxy), tie-break by cell_id; contiguous window from latest selected-sector minimum",
            "max_sectors": min(int(args.max_sectors), 8),
            "days": int(args.days),
            "selected_sectors": meta["selected_sectors"],
            "sector_unavailable_counts": meta["sector_unavailable_counts"],
            "dropped_sector_count": meta["dropped_sector_count"],
            "rows_scanned": meta["rows_scanned"],
        },
        "columns_kept": KEEP_COLS + ["cell_id_site_sector"],
        "changes": [
            "Streamed subset of sectors and contiguous time window only.",
            "Kept only mapping-needed columns plus derived cell_id_site_sector.",
            "No imputation, no synthetic values added.",
            "Timestamps normalized to UTC ISO-8601 strings.",
        ],
        "mapping_defaults": _mapping_defaults(),
        "honest_note": "Recorded demand input only. Not a live network feed. KPIs/latency/capacity remain modeled in S5G-RMS.",
    }
    prov_path.write_text(
        json.dumps(provenance, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"wrote {out.name} ({meta['rows']} rows, {meta['cells']} sectors) and {prov_path.name}")
    print(f"sample_sha256={sample_sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
