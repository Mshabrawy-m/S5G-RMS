"""Generate docs/results.json: real recorded-demand forecast benchmark.

Deterministic, offline, and honest:
- Source is the SHA-256-verified bundled Zenodo 17815388 NR sample (recorded demand only).
- Chronological holdout (default 80/20), identical split/n_test for every model/cell.
- One-step walk-forward evaluation via compare_models_on_series (same code as the app).
- No synthetic traffic. No network access. No fabricated numbers.

Usage:
    python scripts/benchmark_real_forecast.py \
        --csv data/samples/zenodo17815388_dataset01_nr_sample.csv \
        --output docs/results.json

The output is read-only reference data for deployments without PyTorch; it makes no claim
that deep learning is superior.

Second dataset (script-only, after the user downloads and accepts CC BY 4.0):
    python scripts/prepare_dataset02_nr2100_sample.py --accept-license
    python scripts/benchmark_real_forecast.py --csv <sample.csv> --provenance <provenance.json> --accept-license --output docs/dataset02_results.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import fields
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config.settings import get_settings
from src.data.bundled_sample import (
    BUNDLED_SAMPLE_REL,
    DEFAULT_BUNDLED_MAPPING,
    build_recorded_series_from_sample,
    load_bundled_provenance,
    load_bundled_sample_payload,
)
from src.data.data_mapping import ColumnMapping
from src.ml.traffic_predictor import compare_models_on_series

DEFAULT_MODELS = [
    "last_value", "moving_average", "seasonal_naive",
    "random_forest", "hist_gradient_boosting", "gru", "tcn",
]
DISCLAIMERS = [
    "One operator and one recorded dataset (Zenodo 17815388 Dataset_01 NR bundled subset); not a general performance claim.",
    "Recorded demand input only; KPIs, latency and capacity remain modeled by the simulator.",
    "No claim that deep-learning models are superior; GRU/TCN are candidates evaluated with the same holdout.",
    "seasonal_naive uses lag 96 (15-min steps = same time previous day); optional lag 672 (previous week) is documented in settings.",
    "Not a live network feed. Slice split is an explicit assumption (no measured slice column in the source).",
    "Default calibration adjusts modeled capacity (eta), not the recorded demand series.",
]


def _mean_or_none(values: List[float]) -> float | None:
    finite = [float(v) for v in values if v is not None and np.isfinite(float(v))]
    return float(np.mean(finite)) if finite else None


def _spread_or_none(values: List[float]) -> float | None:
    """Population standard deviation across cells (spread around the reported mean)."""
    finite = [float(v) for v in values if v is not None and np.isfinite(float(v))]
    return float(np.std(finite)) if finite else None


def _range_or_none(values: List[float]) -> list[float] | None:
    finite = [float(v) for v in values if v is not None and np.isfinite(float(v))]
    return [min(finite), max(finite)] if finite else None


def load_csv_with_provenance(
    csv_path: str,
    provenance_path: str,
    *,
    accept_license: bool = False,
) -> tuple[pd.DataFrame, Dict[str, Any], str]:
    """Load a second-dataset sample only with explicit license confirmation and SHA match."""
    if not accept_license:
        raise ValueError(
            "Second-dataset evaluation requires --accept-license (CC BY 4.0 attribution/citation)."
        )
    path = Path(csv_path)
    if not path.is_absolute():
        path = ROOT / path
    path = path.resolve()
    if not path.exists():
        raise FileNotFoundError(f"CSV not found: {path}")
    data = path.read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    prov_path = Path(provenance_path)
    if not prov_path.is_absolute():
        prov_path = ROOT / prov_path
    prov = json.loads(prov_path.resolve().read_text(encoding="utf-8"))
    expected = str(prov.get("sample_sha256") or "").strip()
    if not expected or sha.lower() != expected.lower():
        raise ValueError(
            f"CSV SHA-256 does not match {prov_path.name} (expected {expected}, got {sha}). "
            "Refusing to benchmark unverified data."
        )
    raw_mapping = dict(prov.get("mapping_defaults") or DEFAULT_BUNDLED_MAPPING.__dict__)
    raw_mapping["timestamp_timezone"] = raw_mapping.pop("timezone", "UTC")
    allowed = {f.name for f in fields(ColumnMapping)}
    mapping = ColumnMapping(**{k: v for k, v in raw_mapping.items() if k in allowed})
    recorded = build_recorded_series_from_sample(data, mapping=mapping)
    prov["_verified_sample_sha256"] = sha
    prov["_sample_path"] = str(path)
    try:
        source_rel = str(path.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        source_rel = str(path)
    return recorded, prov, source_rel


def build_benchmark(
    *,
    test_fraction: float = 0.20,
    models: List[str] | None = None,
    max_seconds: float = 8.0,
    max_epochs: int = 15,
    seed: int = 42,
    cell_ids: List[str] | None = None,
    csv_path: str | None = None,
    provenance_path: str | None = None,
    accept_license: bool = False,
    max_cells: int = 8,
) -> Dict[str, Any]:
    """Run the app's comparison evaluator on each recorded cell and aggregate honestly.

    `--csv` must point at the committed bundled sample; its bytes are SHA-256 checked
    against SAMPLE_PROVENANCE.json before any numbers are computed.
    """
    if provenance_path:
        recorded, prov, source_rel = load_csv_with_provenance(
            csv_path or "", provenance_path, accept_license=accept_license
        )
    elif csv_path:
        path = Path(csv_path)
        if not path.is_absolute():
            path = ROOT / path
        path = path.resolve()
        if not path.exists():
            raise FileNotFoundError(f"CSV not found: {path}")
        data = path.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        prov_file = load_bundled_provenance()
        expected = str(prov_file.get("sample_sha256") or "").strip()
        if not expected or sha.lower() != expected.lower():
            raise ValueError(
                "CSV SHA-256 does not match bundled SAMPLE_PROVENANCE.json "
                f"(expected {expected}, got {sha}). Refusing to benchmark unverified data."
            )
        recorded = build_recorded_series_from_sample(data)
        prov = dict(prov_file)
        prov["_verified_sample_sha256"] = sha
        prov["_sample_path"] = str(path)
        try:
            source_rel = str(path.relative_to(ROOT)).replace("\\", "/")
        except ValueError:
            source_rel = str(path)
    else:
        payload = load_bundled_sample_payload(seed=seed)
        recorded = payload["recorded_df"]
        prov = payload["provenance"]
        source_rel = str(BUNDLED_SAMPLE_REL).replace("\\", "/")
    settings = get_settings()
    chosen_models = list(models or DEFAULT_MODELS)
    all_cells = sorted(recorded["cell_id"].astype(str).unique().tolist())
    cells = [c for c in all_cells if c in set(cell_ids)] if cell_ids else all_cells
    cells = cells[: min(int(max_cells), 8)]
    if not cells:
        raise ValueError("No recorded cells selected for benchmark.")

    dl_budget = {
        "max_seconds": float(max_seconds),
        "max_epochs": int(max_epochs),
        "max_rows": 5000,
        "max_params": 200000,
        "lookback": 12,
        "hidden": 32,
        "patience": 5,
        "num_threads": 1,
        "seed": int(seed),
    }
    per_cell: List[Dict[str, Any]] = []
    for cell_id in cells:
        cell_df = recorded[recorded["cell_id"] == cell_id]
        series = cell_df.groupby("step", as_index=False)["demand_mbps"].sum().sort_values("step")
        cmp_df = compare_models_on_series(
            series,
            target=f"{cell_id}/ALL_SLICES",
            settings=settings,
            window=3,
            dl_budget=dl_budget,
            models=chosen_models,
            test_fraction=float(test_fraction),
        )
        per_cell.append({"cell": cell_id, "n_steps": int(len(series)), "models": cmp_df.to_dict("records")})

    aggregated: List[Dict[str, Any]] = []
    for model in chosen_models:
        rows = [next((r for r in c["models"] if r.get("model") == model), {}) for c in per_cell]
        evaluated = [r for r in rows if r.get("status") == "ok" and float(r.get("n_test") or 0) > 0]
        mape_values = [float(r["MAPE_%"]) for r in evaluated if r.get("MAPE_%") is not None]
        mae_values = [float(r["MAE"]) for r in evaluated if r.get("MAE") is not None]
        rmse_values = [float(r["RMSE"]) for r in evaluated if r.get("RMSE") is not None]
        wape_values = [float(r["WAPE_%"]) for r in evaluated if r.get("WAPE_%") is not None]
        n_tests = sorted({int(r.get("n_test") or 0) for r in evaluated})
        aggregated.append({
            "model": model,
            "MAE": _mean_or_none(mae_values),
            "MAE_std": _spread_or_none(mae_values),
            "MAE_range": _range_or_none(mae_values),
            "RMSE": _mean_or_none(rmse_values),
            "RMSE_std": _spread_or_none(rmse_values),
            "RMSE_range": _range_or_none(rmse_values),
            "WAPE_%": _mean_or_none(wape_values),
            "WAPE_std_%": _spread_or_none(wape_values),
            "WAPE_range_%": _range_or_none(wape_values),
            "MAPE_%": _mean_or_none(mape_values),
            "MAPE_std_%": _spread_or_none(mape_values),
            "MAPE_note": (
                "mean over cells with valid MAPE; skipped where actuals are zero/near-zero"
                if mape_values else "MAPE skipped for all cells (zero/near-zero actuals)"
            ),
            "n_test": min(n_tests) if n_tests else 0,
            "n_test_note": "per-cell holdout size (minimum across cells); identical for all models" if n_tests else "",
            "n_cells": len(evaluated),
            "status": "ok" if len(evaluated) == len(cells) else ("partial" if evaluated else "unavailable"),
            "fallback": bool(any(bool(r.get("fallback")) for r in rows)),
            "note": "unweighted mean of per-cell metrics; spread = population std (min..max) across cells; one-step walk-forward, train-only fit",
        })

    try:
        from src.ml.dl.forecasting import torch_available
        torch_ok = bool(torch_available())
    except Exception:
        torch_ok = False

    disclaimers = list(DISCLAIMERS)
    if prov.get("dataset_name"):
        disclaimers[0] = (
            f"One operator and one recorded dataset ({prov['dataset_name']}); not a general performance claim."
        )
    return {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "scripts/benchmark_real_forecast.py",
        "dataset": {
            "name": prov.get("dataset_name")
            or "Zenodo 17815388 Dataset_01 NR bundled sample (8 sectors, 14 days)",
            "source_name": prov.get("source_name"),
            "csv_path": source_rel,
            "csv_sha256": prov.get("_verified_sample_sha256") or prov.get("sample_sha256"),
            "sample_sha256": prov.get("sample_sha256"),
            "data_descriptor_doi": prov.get("data_descriptor_doi"),
            "zenodo_record_doi": prov.get("zenodo_record_doi"),
            "license": "CC BY 4.0",
            "time_range_utc": {
                "start": str(recorded["timestamp"].min()) if not recorded.empty else None,
                "end": str(recorded["timestamp"].max()) if not recorded.empty else None,
            },
            "provenance_note": prov.get("recorded_series_note"),
            "calibration_note": (prov.get("calibration") or {}).get("note"),
        },
        "torch_available": torch_ok,
        "models_requested": chosen_models,
        "dl_budget": dl_budget,
        "n_cells": len(cells),
        "cells": cells,
        "n_test": min(
            [int(r.get("n_test") or 0) for c in per_cell for r in c["models"] if int(r.get("n_test") or 0) > 0]
            or [0]
        ),
        "split": {
            "method": "chronological holdout, one-step walk-forward, no shuffle",
            "test_fraction": float(test_fraction),
            "train_fraction": round(1.0 - float(test_fraction), 6),
            "identical_for_all_models": True,
        },
        "models": aggregated,
        "per_cell": per_cell,
        "disclaimers": disclaimers,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default=str(ROOT / "docs" / "results.json"))
    parser.add_argument(
        "--csv", default=None,
        help="Path to the sample CSV (SHA-256 verified against the selected provenance).",
    )
    parser.add_argument(
        "--provenance", default=None,
        help="Optional provenance for a second dataset sample (e.g. Dataset_02 NR 2100).",
    )
    parser.add_argument(
        "--accept-license", action="store_true",
        help="Confirm CC BY 4.0 attribution/citation for a second-dataset sample.",
    )
    parser.add_argument("--max-cells", type=int, default=8, help="Hard cap on evaluated sectors (<=8).")
    parser.add_argument("--test-fraction", type=float, default=0.20)
    parser.add_argument("--models", nargs="*", default=None, choices=DEFAULT_MODELS)
    parser.add_argument("--max-seconds", type=float, default=8.0)
    parser.add_argument("--max-epochs", type=int, default=15)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--cells", nargs="*", default=None, help="Optional cell ids to restrict the benchmark")
    args = parser.parse_args()

    result = build_benchmark(
        test_fraction=args.test_fraction,
        models=args.models,
        max_seconds=args.max_seconds,
        max_epochs=args.max_epochs,
        seed=args.seed,
        cell_ids=args.cells,
        csv_path=args.csv,
        provenance_path=args.provenance,
        accept_license=args.accept_license,
        max_cells=args.max_cells,
    )
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {out} (n_cells={result['n_cells']}, n_test={result['n_test']}, torch={result['torch_available']})")
    print(f"  csv={result['dataset'].get('csv_path')} sha256={result['dataset'].get('csv_sha256')}")
    def _fmt(value: float | None, std: float | None) -> str:
        if value is None:
            return "n/a"
        return f"{value:.4f}" + (f"+-{std:.4f}" if std is not None else "")

    for row in result["models"]:
        print(
            f"  {row['model']:>24}: MAE={_fmt(row['MAE'], row['MAE_std'])} "
            f"RMSE={_fmt(row['RMSE'], row['RMSE_std'])} "
            f"WAPE={_fmt(row['WAPE_%'], row['WAPE_std_%'])} "
            f"n_test={row['n_test']} status={row['status']}"
        )


if __name__ == "__main__":
    main()
