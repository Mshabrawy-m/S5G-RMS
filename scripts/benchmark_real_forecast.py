"""Generate docs/results.json: real recorded-demand forecast benchmark.

Deterministic, offline, and honest:
- Source is the SHA-256-verified bundled Zenodo 17815388 NR sample (recorded demand only).
- Chronological holdout (default 80/20), identical split/n_test for every model/cell.
- One-step walk-forward evaluation via compare_models_on_series (same code as the app).
- No synthetic traffic. No network access. No fabricated numbers.

Usage:
    python scripts/benchmark_real_forecast.py --output docs/results.json

The output is read-only reference data for deployments without PyTorch; it makes no claim
that deep learning is superior.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.config.settings import get_settings
from src.data.bundled_sample import load_bundled_sample_payload
from src.ml.traffic_predictor import compare_models_on_series

DEFAULT_MODELS = ["last_value", "moving_average", "random_forest", "hist_gradient_boosting", "gru", "tcn"]
DISCLAIMERS = [
    "One operator and one recorded dataset (Zenodo 17815388 Dataset_01 NR bundled subset); not a general performance claim.",
    "Recorded demand input only; KPIs, latency and capacity remain modeled by the simulator.",
    "No claim that deep-learning models are superior; GRU/TCN are candidates evaluated with the same holdout.",
    "Not a live network feed. Slice split is an explicit assumption (no measured slice column in the source).",
    "Default calibration adjusts modeled capacity (eta), not the recorded demand series.",
]


def _mean_or_none(values: List[float]) -> float | None:
    finite = [float(v) for v in values if v is not None and np.isfinite(float(v))]
    return float(np.mean(finite)) if finite else None


def build_benchmark(
    *,
    test_fraction: float = 0.20,
    models: List[str] | None = None,
    max_seconds: float = 8.0,
    max_epochs: int = 15,
    seed: int = 42,
    cell_ids: List[str] | None = None,
) -> Dict[str, Any]:
    """Run the app's comparison evaluator on each recorded cell and aggregate honestly."""
    payload = load_bundled_sample_payload(seed=seed)
    recorded = payload["recorded_df"]
    prov = payload["provenance"]
    settings = get_settings()
    chosen_models = list(models or DEFAULT_MODELS)
    all_cells = sorted(recorded["cell_id"].astype(str).unique().tolist())
    cells = [c for c in all_cells if c in set(cell_ids)] if cell_ids else all_cells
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
        n_tests = sorted({int(r.get("n_test") or 0) for r in evaluated})
        aggregated.append({
            "model": model,
            "MAE": _mean_or_none([r.get("MAE") for r in evaluated]),
            "RMSE": _mean_or_none([r.get("RMSE") for r in evaluated]),
            "MAPE_%": _mean_or_none(mape_values),
            "MAPE_note": (
                "mean over cells with valid MAPE; skipped where actuals are zero/near-zero"
                if mape_values else "MAPE skipped for all cells (zero/near-zero actuals)"
            ),
            "n_test": min(n_tests) if n_tests else 0,
            "n_test_note": "per-cell holdout size (minimum across cells)" if n_tests else "",
            "n_cells": len(evaluated),
            "status": "ok" if len(evaluated) == len(cells) else ("partial" if evaluated else "unavailable"),
            "fallback": bool(any(bool(r.get("fallback")) for r in rows)),
            "note": "unweighted mean of per-cell metrics; one-step walk-forward, train-only fit",
        })

    try:
        from src.ml.dl.forecasting import torch_available
        torch_ok = bool(torch_available())
    except Exception:
        torch_ok = False

    return {
        "schema_version": 1,
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "scripts/benchmark_real_forecast.py",
        "dataset": {
            "name": "Zenodo 17815388 Dataset_01 NR bundled sample (8 sectors, 14 days)",
            "source_name": prov.get("source_name"),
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
        "disclaimers": DISCLAIMERS,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default=str(ROOT / "docs" / "results.json"))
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
    )
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {out} (n_cells={result['n_cells']}, n_test={result['n_test']}, torch={result['torch_available']})")
    for row in result["models"]:
        print(f"  {row['model']:>24}: MAE={row['MAE']} RMSE={row['RMSE']} n_test={row['n_test']} status={row['status']}")


if __name__ == "__main__":
    main()
