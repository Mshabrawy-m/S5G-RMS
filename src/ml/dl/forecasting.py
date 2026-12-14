"""DL forecasters (GRU/TCN) - deterministic, lazy torch import.

No Streamlit imports. Torch is imported only inside functions that need it.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional, Tuple
import hashlib
import json
import os
import time

import numpy as np
import pandas as pd

from src.ml.evaluation import compute_metrics, residual_prediction_interval


class DLNotAvailableError(RuntimeError):
    pass


class DLBudgetExceededError(RuntimeError):
    pass


class DLArtifactError(ValueError):
    pass


def torch_available() -> bool:
    try:
        import torch  # noqa: F401
        return True
    except Exception:
        return False


def _require_torch():
    try:
        import torch
        return torch
    except Exception as e:
        raise DLNotAvailableError(f"PyTorch is not installed: {e}") from e


def _set_determinism(torch, seed: int, num_threads: int = 1) -> None:
    seed = int(seed)
    np.random.seed(seed)
    import random
    random.seed(seed)
    torch.manual_seed(seed)
    try:
        torch.use_deterministic_algorithms(True)
    except Exception:
        pass
    try:
        torch.set_num_threads(max(1, int(num_threads)))
    except Exception:
        pass


def _make_supervised(values: np.ndarray, steps: np.ndarray, lookback: int, horizon: int) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build windows using only past data. X[i] uses values [i-lookback:i], y[i] uses [i:i+horizon]."""
    X, y, y_steps = [], [], []
    n = len(values)
    for i in range(lookback, n - horizon + 1):
        X.append(values[i - lookback:i])
        y.append(values[i:i + horizon])
        y_steps.append(steps[i:i + horizon])
    if not X:
        return np.empty((0, lookback), dtype=np.float32), np.empty((0, horizon), dtype=np.float32), np.empty((0, horizon), dtype=np.int64)
    return np.array(X, dtype=np.float32), np.array(y, dtype=np.float32), np.array(y_steps, dtype=np.int64)


def _chronological_split(n: int, train_frac: float = 0.7, val_frac: float = 0.15, test_fraction: float | None = None) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    if n < 3:
        idx = np.arange(n)
        return idx, np.array([], dtype=int), np.array([], dtype=int)
    if test_fraction is not None:
        n_test = max(1, int(round(n * float(test_fraction))))
        n_test = min(n_test, max(1, n - 2))
        n_val = max(1, int(round(n * float(val_frac))))
        n_val = min(n_val, max(1, n - n_test - 1))
        train_end = n - n_test - n_val
        if train_end < 1:
            train_end = 1
            n_val = max(1, n - n_test - train_end)
        val_end = train_end + n_val
    else:
        train_end = max(1, int(n * train_frac))
        val_end = max(train_end + 1, int(n * (train_frac + val_frac)))
        val_end = min(val_end, n - 1) if n >= 3 else n
    train_idx = np.arange(0, train_end)
    val_idx = np.arange(train_end, val_end)
    test_idx = np.arange(val_end, n)
    # ensure non-empty test/val when possible
    if len(test_idx) == 0 and len(val_idx) > 1:
        test_idx = val_idx[-1:]
        val_idx = val_idx[:-1]
    if len(val_idx) == 0 and len(train_idx) > 2:
        val_idx = train_idx[-1:]
        train_idx = train_idx[:-1]
    return train_idx, val_idx, test_idx


def _build_model(torch, model_type: str, lookback: int, horizon: int, hidden: int = 32):
    nn = torch.nn

    class GRUForecaster(nn.Module):
        def __init__(self):
            super().__init__()
            self.gru = nn.GRU(input_size=1, hidden_size=hidden, num_layers=1, batch_first=True)
            self.head = nn.Linear(hidden, horizon)

        def forward(self, x):
            # x: [B, L]
            x = x.unsqueeze(-1)
            out, _ = self.gru(x)
            h = out[:, -1, :]
            return self.head(h)

    class TCNForecaster(nn.Module):
        def __init__(self):
            super().__init__()
            c = hidden
            self.net = nn.Sequential(
                nn.Conv1d(1, c, kernel_size=3, padding=2, dilation=1),
                nn.ReLU(),
                nn.Conv1d(c, c, kernel_size=3, padding=4, dilation=2),
                nn.ReLU(),
                nn.AdaptiveAvgPool1d(1),
            )
            self.head = nn.Linear(c, horizon)

        def forward(self, x):
            # x: [B, L]
            z = x.unsqueeze(1)
            z = self.net(z).squeeze(-1)
            return self.head(z)

    model_type = str(model_type).lower()
    if model_type == "gru":
        return GRUForecaster()
    if model_type == "tcn":
        return TCNForecaster()
    raise ValueError(f"Unsupported DL model_type '{model_type}'. Supported: gru, tcn")


def _count_params(model) -> int:
    return int(sum(p.numel() for p in model.parameters()))


@dataclass
class DLTrainResult:
    model_name: str
    is_fallback: bool
    fallback_reason: Optional[str]
    horizon: int
    target: str
    forecasts: List[float]
    forecast_steps: List[int]
    history_steps: List[int]
    history_values: List[float]
    metrics: Optional[Dict[str, Any]]
    baseline_comparison: Optional[Dict[str, Any]]
    train_period: Optional[Dict[str, int]]
    eval_period: Optional[Dict[str, int]]
    uncertainty: List[Dict[str, float]]
    limitations: List[str]
    artifact_meta: Optional[Dict[str, Any]] = None
    artifact_state: Optional[Dict[str, Any]] = None


def train_dl_on_series(
    series_df: pd.DataFrame,
    *,
    target: str,
    horizon: int = 5,
    model_type: str = "gru",
    seed: int = 42,
    lookback: int = 12,
    max_epochs: int = 30,
    max_seconds: float = 10.0,
    max_rows: int = 5000,
    max_params: int = 200000,
    hidden: int = 32,
    learning_rate: float = 1e-2,
    patience: int = 5,
    num_threads: int = 1,
    test_fraction: float = 0.2,
    val_fraction: float = 0.15,
) -> DLTrainResult:
    """Train a small DL model on one series. CPU-only, capped, deterministic best-effort."""
    torch = _require_torch()
    _set_determinism(torch, seed=seed, num_threads=num_threads)

    d = series_df.sort_values("step")
    history_steps = d["step"].astype(int).tolist() if not d.empty else []
    history_values = d["demand_mbps"].astype(float).tolist() if not d.empty else []
    if len(d) > max_rows:
        d = d.iloc[-max_rows:].copy()
        history_steps = d["step"].astype(int).tolist()
        history_values = d["demand_mbps"].astype(float).tolist()

    min_needed = max(lookback + horizon + 4, 20)
    if len(d) < min_needed:
        return DLTrainResult(
            model_name=model_type, is_fallback=True,
            fallback_reason=f"Insufficient history for DL ({len(d)} < {min_needed}).",
            horizon=horizon, target=target, forecasts=[], forecast_steps=[],
            history_steps=history_steps, history_values=history_values,
            metrics=None, baseline_comparison=None, train_period=None, eval_period=None,
            uncertainty=[], limitations=["DL fallback: insufficient history."], artifact_meta=None, artifact_state=None,
        )

    values = d["demand_mbps"].astype(float).to_numpy()
    steps = d["step"].astype(int).to_numpy()
    X, y, y_steps = _make_supervised(values, steps, lookback=lookback, horizon=horizon)
    if len(X) < 8:
        return DLTrainResult(
            model_name=model_type, is_fallback=True,
            fallback_reason=f"Insufficient supervised windows for DL ({len(X)}).",
            horizon=horizon, target=target, forecasts=[], forecast_steps=[],
            history_steps=history_steps, history_values=history_values,
            metrics=None, baseline_comparison=None, train_period=None, eval_period=None,
            uncertainty=[], limitations=["DL fallback: insufficient supervised windows."], artifact_meta=None, artifact_state=None,
        )

    tr_idx, va_idx, te_idx = _chronological_split(len(X), val_frac=float(val_fraction), test_fraction=float(test_fraction))
    if len(tr_idx) < 4 or len(va_idx) < 1 or len(te_idx) < 1:
        return DLTrainResult(
            model_name=model_type, is_fallback=True,
            fallback_reason="Insufficient chronological split for DL train/val/test.",
            horizon=horizon, target=target, forecasts=[], forecast_steps=[],
            history_steps=history_steps, history_values=history_values,
            metrics=None, baseline_comparison=None, train_period=None, eval_period=None,
            uncertainty=[], limitations=["DL fallback: insufficient split."], artifact_meta=None, artifact_state=None,
        )

    # scaler fit on train only
    x_mean = float(X[tr_idx].mean())
    x_std = float(X[tr_idx].std())
    if not np.isfinite(x_std) or x_std < 1e-8:
        x_std = 1.0
    y_mean = float(y[tr_idx].mean())
    y_std = float(y[tr_idx].std())
    if not np.isfinite(y_std) or y_std < 1e-8:
        y_std = 1.0

    def sx(a):
        return (a - x_mean) / x_std
    def sy(a):
        return (a - y_mean) / y_std
    def iy(a):
        return (a * y_std) + y_mean

    Xtr = torch.tensor(sx(X[tr_idx]), dtype=torch.float32)
    ytr = torch.tensor(sy(y[tr_idx]), dtype=torch.float32)
    Xva = torch.tensor(sx(X[va_idx]), dtype=torch.float32)
    yva = torch.tensor(sy(y[va_idx]), dtype=torch.float32)
    Xte = torch.tensor(sx(X[te_idx]), dtype=torch.float32)
    yte = y[te_idx]  # keep original scale for metrics

    model = _build_model(torch, model_type, lookback=lookback, horizon=horizon, hidden=hidden)
    n_params = _count_params(model)
    if n_params > max_params:
        raise DLBudgetExceededError(f"Model too large ({n_params} params > {max_params}).")

    opt = torch.optim.Adam(model.parameters(), lr=learning_rate)
    loss_fn = torch.nn.MSELoss()

    best_state = None
    best_val = float("inf")
    bad_epochs = 0
    start = time.time()
    epochs_ran = 0
    for epoch in range(int(max_epochs)):
        if (time.time() - start) > float(max_seconds):
            if epochs_ran == 0:
                raise DLBudgetExceededError(f"DL training exceeded time budget ({max_seconds}s) before first epoch completed.")
            break
        model.train()
        opt.zero_grad()
        pred = model(Xtr)
        loss = loss_fn(pred, ytr)
        loss.backward()
        opt.step()
        epochs_ran += 1

        model.eval()
        with torch.no_grad():
            va_pred = model(Xva)
            va_loss = float(loss_fn(va_pred, yva).item())
        if va_loss + 1e-9 < best_val:
            best_val = va_loss
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
            bad_epochs = 0
        else:
            bad_epochs += 1
            if bad_epochs >= int(patience):
                break

    if best_state is None:
        best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}
    model.load_state_dict(best_state)
    model.eval()

    with torch.no_grad():
        te_pred = iy(model(Xte).detach().cpu().numpy())
        va_pred_np = iy(model(Xva).detach().cpu().numpy())

    # evaluate on test (flatten across horizon for simple comparable metrics)
    y_true_flat = yte.reshape(-1)
    y_pred_flat = te_pred.reshape(-1)
    metrics = compute_metrics(y_true_flat, y_pred_flat)

    # residual-based uncertainty from validation residuals (flattened)
    yva_true = y[va_idx]
    va_resid = np.abs(yva_true.reshape(-1) - va_pred_np.reshape(-1))
    resid_q = float(np.quantile(va_resid, 0.8)) if len(va_resid) else 0.0

    # Baseline comparison on the same test windows (no future leakage):
    # last-value / moving-average from the input window, plus seasonal naive
    # (same time previous day = lag 96 at 15-min steps) from observed history.
    naive_preds = X[te_idx][:, -1]
    naive_flat = np.repeat(naive_preds[:, None], horizon, axis=1).reshape(-1)
    ma_base = []
    for row in X[te_idx]:
        ma_base.append(np.repeat(np.mean(row[-3:]), horizon))
    ma_flat = np.array(ma_base).reshape(-1)

    from src.config.settings import get_settings as _get_settings
    seasonal_lag = int(_get_settings().prediction_seasonal_daily_lag)
    seasonal_rows: List[float] = []
    seasonal_fallbacks = 0
    for i in te_idx:
        src_start = int(i) - seasonal_lag
        for k in range(horizon):
            src = src_start + k
            if 0 <= src < len(values):
                seasonal_rows.append(float(values[src]))
            else:
                seasonal_rows.append(float(X[i][-1]))
                seasonal_fallbacks += 1
    seasonal_flat = np.asarray(seasonal_rows, dtype=float)

    baseline_metrics = {
        "moving_average": compute_metrics(y_true_flat, ma_flat),
        "last_value": compute_metrics(y_true_flat, naive_flat),
        "seasonal_naive": compute_metrics(y_true_flat, seasonal_flat),
    }
    best_name = min(baseline_metrics, key=lambda k: baseline_metrics[k].rmse)
    baseline_cmp = {
        "best_baseline": best_name,
        **{k: v.__dict__ for k, v in baseline_metrics.items()},
    }
    if seasonal_fallbacks:
        baseline_cmp["seasonal_naive_note"] = (
            f"lag={seasonal_lag} (15-min steps = previous day); "
            f"{seasonal_fallbacks}/{len(seasonal_flat)} points used explicit last-value fallback"
        )
    baseline_cmp["selected_baseline_metrics"] = baseline_cmp[best_name]

    # direct multi-step forecast from last window
    last_window = values[-lookback:].astype(np.float32)
    with torch.no_grad():
        fw = torch.tensor(sx(last_window[None, :]), dtype=torch.float32)
        pred_future = iy(model(fw).detach().cpu().numpy().reshape(-1))
    pred_future = [float(max(0.0, v)) for v in pred_future.tolist()]
    next_step = int(steps[-1]) + 1
    forecast_steps = list(range(next_step, next_step + horizon))
    uncertainty = [{
        "step": forecast_steps[i], "point": pred_future[i],
        "lower": max(0.0, pred_future[i] - resid_q), "upper": pred_future[i] + resid_q,
        "residual_quantile": resid_q, "label": "residual-based range (not confidence)"
    } for i in range(len(pred_future))]

    # training metadata (for artifact)
    meta = {
        "schema_version": 1,
        "model_type": model_type,
        "target": target,
        "horizon": int(horizon),
        "lookback": int(lookback),
        "hidden": int(hidden),
        "seed": int(seed),
        "epochs_ran": int(epochs_ran),
        "max_epochs": int(max_epochs),
        "max_seconds": float(max_seconds),
        "max_rows": int(max_rows),
        "max_params": int(max_params),
        "n_params": int(n_params),
        "scaler": {"x_mean": x_mean, "x_std": x_std, "y_mean": y_mean, "y_std": y_std},
        "train_size": int(len(tr_idx)),
        "val_size": int(len(va_idx)),
        "test_size": int(len(te_idx)),
        "train_step_range": [int(steps[X.shape[0] and tr_idx[0] and 0]) if len(tr_idx) else None, int(steps[tr_idx[-1]]) if len(tr_idx) else None],
        "test_step_range": [int(steps[te_idx[0]]) if len(te_idx) else None, int(steps[te_idx[-1]]) if len(te_idx) else None],
        "metrics": metrics.__dict__,
        "library_versions": {"torch": str(getattr(torch, "__version__", "unknown")), "numpy": np.__version__},
        "data_sha256": hashlib.sha256(pd.util.hash_pandas_object(d[["step","demand_mbps"]], index=False).values.tobytes()).hexdigest(),
    }

    return DLTrainResult(
        model_name=f"{model_type}_dl",
        is_fallback=False,
        fallback_reason=None,
        horizon=horizon,
        target=target,
        forecasts=pred_future,
        forecast_steps=forecast_steps,
        history_steps=history_steps,
        history_values=history_values,
        metrics={
            "mae": metrics.mae, "rmse": metrics.rmse, "mape": metrics.mape,
            "wape": metrics.wape,
            "n_test": metrics.n, "mape_skipped_reason": metrics.mape_skipped_reason,
        },
        baseline_comparison=baseline_cmp,
        train_period={"start_step": int(steps[0]), "end_step": int(steps[max(0, tr_idx[-1])]) if len(tr_idx) else None, "rows": int(len(tr_idx))},
        eval_period={"start_step": int(steps[te_idx[0]]), "end_step": int(steps[te_idx[-1]]), "rows": int(len(te_idx))},
        uncertainty=uncertainty,
        limitations=[
            "Trained on simulated/selected history only (no real network data).",
            "Chronological split used; no shuffle, no future leakage in features/scalers.",
            "Residual-based range from validation errors (not confidence/probability).",
            "Direct multi-step DL forecast; may be less accurate than baselines on small/noisy series.",
        ],
        artifact_meta=meta,
        artifact_state=best_state,
    )


def save_dl_artifact(result: DLTrainResult, out_dir: str) -> str:
    """Save weights (state_dict) + metadata.json. No pickle of arbitrary objects."""
    torch = _require_torch()
    if result.artifact_state is None or result.artifact_meta is None:
        raise DLArtifactError("No artifact state/metadata to save (was this a fallback result?).")
    os.makedirs(out_dir, exist_ok=True)
    weights_path = os.path.join(out_dir, "weights.pt")
    meta_path = os.path.join(out_dir, "metadata.json")
    # save only state_dict tensor dict
    torch.save(result.artifact_state, weights_path)
    meta = dict(result.artifact_meta)
    meta["artifact_format"] = "torch_state_dict"
    meta["weights_file"] = "weights.pt"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    return out_dir


def _validate_meta(meta: Dict[str, Any]) -> Dict[str, Any]:
    required = ["schema_version","model_type","horizon","lookback","hidden","seed","scaler","n_params","artifact_format","weights_file"]
    for k in required:
        if k not in meta:
            raise DLArtifactError(f"Artifact metadata missing required field '{k}'.")
    if int(meta.get("schema_version")) != 1:
        raise DLArtifactError("Unsupported artifact schema_version.")
    if str(meta.get("model_type")) not in {"gru","tcn"}:
        raise DLArtifactError("Unsupported model_type in artifact.")
    if str(meta.get("artifact_format")) != "torch_state_dict":
        raise DLArtifactError("Unsupported artifact format.")
    if not isinstance(meta.get("scaler"), dict):
        raise DLArtifactError("Invalid scaler metadata.")
    for k in ["x_mean","x_std","y_mean","y_std"]:
        if k not in meta["scaler"]:
            raise DLArtifactError(f"Scaler metadata missing '{k}'.")
    # basic bounds
    for k in ["horizon","lookback","hidden","n_params"]:
        v = int(meta[k])
        if v <= 0 or v > 1_000_000:
            raise DLArtifactError(f"Artifact metadata field '{k}' out of bounds.")
    return meta


def load_dl_artifact(artifact_dir: str) -> Dict[str, Any]:
    """Load and validate artifact metadata + weights. Uses torch.load(weights_only=True)."""
    torch = _require_torch()
    meta_path = os.path.join(artifact_dir, "metadata.json")
    if not os.path.exists(meta_path):
        raise DLArtifactError("metadata.json not found in artifact directory.")
    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)
    meta = _validate_meta(meta)
    weights_path = os.path.join(artifact_dir, str(meta["weights_file"]))
    if not os.path.exists(weights_path):
        raise DLArtifactError("weights file not found.")
    # refuse pickle-like non-pt files by extension check too
    if not weights_path.endswith(".pt"):
        raise DLArtifactError("Only .pt weights files are supported.")
    try:
        state = torch.load(weights_path, map_location="cpu", weights_only=True)
    except TypeError:
        # older torch without weights_only arg
        raise DLArtifactError("torch.load(weights_only=True) is required; upgrade torch.")
    except Exception as e:
        raise DLArtifactError(f"Failed to load weights safely: {e}") from e
    if not isinstance(state, dict):
        raise DLArtifactError("Weights payload must be a state_dict dict.")
    # build model and validate keys/shapes match
    model = _build_model(torch, meta["model_type"], lookback=int(meta["lookback"]), horizon=int(meta["horizon"]), hidden=int(meta["hidden"]))
    try:
        model.load_state_dict(state, strict=True)
    except Exception as e:
        raise DLArtifactError(f"Weights do not match artifact architecture: {e}") from e
    n_params = _count_params(model)
    if n_params != int(meta["n_params"]):
        raise DLArtifactError("Artifact n_params mismatch.")
    return {"meta": meta, "state": state, "model": model}


def predict_with_artifact(artifact: Dict[str, Any], series_df: pd.DataFrame, *, target: str) -> DLTrainResult:
    torch = _require_torch()
    meta = _validate_meta(dict(artifact["meta"]))
    model = artifact["model"]
    model.eval()
    d = series_df.sort_values("step")
    history_steps = d["step"].astype(int).tolist() if not d.empty else []
    history_values = d["demand_mbps"].astype(float).tolist() if not d.empty else []
    lookback = int(meta["lookback"])
    horizon = int(meta["horizon"])
    if len(history_values) < lookback:
        return DLTrainResult(
            model_name=f"{meta['model_type']}_dl_pretrained", is_fallback=True,
            fallback_reason=f"Insufficient history for pretrained model ({len(history_values)} < {lookback}).",
            horizon=horizon, target=target, forecasts=[], forecast_steps=[],
            history_steps=history_steps, history_values=history_values,
            metrics=None, baseline_comparison=None, train_period=None, eval_period=None,
            uncertainty=[], limitations=["Pretrained DL model needs more history."], artifact_meta=meta, artifact_state=None,
        )
    scaler = meta["scaler"]
    x_mean, x_std = float(scaler["x_mean"]), float(scaler["x_std"]) or 1.0
    y_mean, y_std = float(scaler["y_mean"]), float(scaler["y_std"]) or 1.0
    last_window = np.array(history_values[-lookback:], dtype=np.float32)
    x = (last_window - x_mean) / (x_std if abs(x_std) > 1e-8 else 1.0)
    with torch.no_grad():
        pred = model(torch.tensor(x[None, :], dtype=torch.float32)).detach().cpu().numpy().reshape(-1)
    pred = (pred * (y_std if abs(y_std) > 1e-8 else 1.0)) + y_mean
    forecasts = [float(max(0.0, v)) for v in pred.tolist()]
    next_step = int(history_steps[-1]) + 1
    forecast_steps = list(range(next_step, next_step + horizon))
    # no validation residuals stored; provide no uncertainty but label clearly
    return DLTrainResult(
        model_name=f"{meta['model_type']}_dl_pretrained",
        is_fallback=False,
        fallback_reason=None,
        horizon=horizon,
        target=target,
        forecasts=forecasts,
        forecast_steps=forecast_steps,
        history_steps=history_steps,
        history_values=history_values,
        metrics=meta.get("metrics"),
        baseline_comparison=None,
        train_period={"trained_on": meta.get("data_sha256"), "train_size": meta.get("train_size")},
        eval_period={"test_size": meta.get("test_size")},
        uncertainty=[],
        limitations=[
            f"Pretrained on artifact data SHA-256 {meta.get('data_sha256')} (not necessarily this session's data).",
            "No uncertainty range attached to loaded artifact (residual range available only during training).",
            "Use only on compatible series; results may be invalid for different data distributions.",
        ],
        artifact_meta=meta,
        artifact_state=None,
    )
