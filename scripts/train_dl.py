"""Offline DL training CLI for S5G-RMS (deterministic, CPU-only).

Examples:
  python scripts/train_dl.py --mapped-csv data/mapped.csv --cell-id SITE_36|S1 --model gru --out artifacts/gru_site36
  python scripts/train_dl.py --mapped-csv data/mapped.csv --model tcn --max-epochs 20 --max-seconds 15 --out artifacts/tcn

Trains on a mapped dataset (local mapped CSV). Optional --open-dataset uses the
allowlisted Zenodo sample loader (requires internet; unverified in tests).
Writes weights (state_dict .pt, loadable with torch.load(weights_only=True)) + metadata.json.
No pickle of arbitrary objects.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import pandas as pd

# allow running from repo root
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from src.ml.dl import train_dl_on_series, save_dl_artifact, torch_available


def _load_mapped_csv(path: str) -> pd.DataFrame:
    df = pd.read_csv(path)
    required = {"step", "cell_id", "slice_type", "demand_mbps"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Mapped CSV missing required columns: {sorted(missing)}")
    return df


def _series_from_mapped(df: pd.DataFrame, *, cell_id: str, slice_type: str | None) -> pd.DataFrame:
    d = df[df["cell_id"].astype(str) == str(cell_id)].copy()
    if slice_type:
        d = d[d["slice_type"].astype(str) == str(slice_type)]
    if d.empty:
        raise ValueError("No rows matched the selected cell_id/slice_type")
    series = d.groupby("step", as_index=False)["demand_mbps"].mean().sort_values("step")
    return series


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Train S5G-RMS DL forecaster (offline, capped).")
    ap.add_argument("--mapped-csv", help="Path to mapped CSV (step,cell_id,slice_type,demand_mbps,...)")
    ap.add_argument("--open-dataset", help="Allowlisted dataset id (requires internet)")
    ap.add_argument("--max-cells", type=int, default=2)
    ap.add_argument("--max-rows", type=int, default=5000)
    ap.add_argument("--cell-id", required=False, help="Cell id to train on")
    ap.add_argument("--slice-type", default=None, help="Slice type (optional; omit for aggregate)")
    ap.add_argument("--model", choices=["gru", "tcn"], default="gru")
    ap.add_argument("--horizon", type=int, default=5)
    ap.add_argument("--lookback", type=int, default=12)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--max-epochs", type=int, default=30)
    ap.add_argument("--max-seconds", type=float, default=10.0)
    ap.add_argument("--max-rows-train", type=int, default=5000)
    ap.add_argument("--max-params", type=int, default=200000)
    ap.add_argument("--hidden", type=int, default=32)
    ap.add_argument("--patience", type=int, default=5)
    ap.add_argument("--num-threads", type=int, default=1)
    ap.add_argument("--out", required=True, help="Output artifact directory")
    args = ap.parse_args(argv)

    if not torch_available():
        print("ERROR: PyTorch is not installed. Install requirements-dl.txt (CPU torch) first.", file=sys.stderr)
        return 2

    if args.mapped_csv:
        df = _load_mapped_csv(args.mapped_csv)
    elif args.open_dataset:
        from src.data.remote_sources import get_remote_dataset, load_remote_dataset_sample
        spec = get_remote_dataset(args.open_dataset)
        out = load_remote_dataset_sample(spec, max_cells=args.max_cells, max_rows=args.max_rows)
        df = out["dataframe"]
        # minimal mapping-like columns if raw sample has Timestamp/cell_id_site_sector
        if "demand_mbps" not in df.columns:
            # user must provide mapped CSV for arbitrary datasets; keep explicit
            raise ValueError("Open dataset sample is raw; provide --mapped-csv for training or map first in app.")
    else:
        raise ValueError("Provide --mapped-csv (recommended) or --open-dataset")

    cell_id = args.cell_id
    if not cell_id:
        cell_id = str(sorted(df["cell_id"].astype(str).unique())[0])
        print(f"No --cell-id provided; using first cell: {cell_id}")

    series = _series_from_mapped(df, cell_id=cell_id, slice_type=args.slice_type)
    target = f"{cell_id}/{args.slice_type or 'ALL_SLICES'}"
    result = train_dl_on_series(
        series,
        target=target,
        horizon=args.horizon,
        model_type=args.model,
        seed=args.seed,
        lookback=args.lookback,
        max_epochs=args.max_epochs,
        max_seconds=args.max_seconds,
        max_rows=args.max_rows_train,
        max_params=args.max_params,
        hidden=args.hidden,
        patience=args.patience,
        num_threads=args.num_threads,
    )
    if result.is_fallback or result.artifact_state is None:
        print(f"ERROR: training did not produce an artifact: {result.fallback_reason}", file=sys.stderr)
        return 3

    out_dir = save_dl_artifact(result, args.out)
    print(f"Saved DL artifact to: {out_dir}")
    print(json.dumps({"model_type": args.model, "target": target, "metrics": result.metrics, "train_period": result.train_period, "eval_period": result.eval_period}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
