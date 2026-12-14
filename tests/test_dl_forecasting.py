from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd
import pytest

from src.ml.traffic_predictor import predict_series, clear_forecast_cache
from src.ml.dl import torch_available


torch = pytest.importorskip("torch", reason="PyTorch not installed; DL tests skipped (install requirements-dl.txt).")


def _make_series(n=80, seed=0):
    rng = np.random.default_rng(seed)
    base = 20 + np.sin(np.linspace(0, 8, n)) * 5 + rng.normal(0, 0.3, size=n)
    return pd.DataFrame({"step": list(range(n)), "demand_mbps": base.astype(float)})


def _budget():
    return {"max_epochs": 8, "max_seconds": 5.0, "max_rows": 2000, "max_params": 50000, "lookback": 12, "hidden": 8, "patience": 3, "num_threads": 1}


def test_dl_gru_runs_and_returns_metrics():
    clear_forecast_cache()
    df = _make_series(80, seed=1)
    res = predict_series(df, target="cell/slice", horizon=3, model_name="gru", dl_budget=_budget())
    assert res.model_name.startswith("gru")
    assert res.is_fallback is False
    assert len(res.forecasts) == 3
    assert res.metrics is not None
    assert res.metrics["mae"] is not None
    assert res.metrics["rmse"] is not None
    assert res.baseline_comparison is not None


def test_dl_tcn_runs():
    clear_forecast_cache()
    df = _make_series(80, seed=2)
    res = predict_series(df, target="cell/slice", horizon=3, model_name="tcn", dl_budget=_budget())
    assert res.model_name.startswith("tcn")
    assert res.is_fallback is False
    assert len(res.forecasts) == 3


def test_dl_determinism_same_seed_cpu():
    clear_forecast_cache()
    df = _make_series(80, seed=3)
    r1 = predict_series(df, target="t", horizon=3, model_name="gru", dl_budget=_budget())
    clear_forecast_cache()
    r2 = predict_series(df, target="t", horizon=3, model_name="gru", dl_budget=_budget())
    assert r1.forecasts == r2.forecasts
    assert r1.metrics == r2.metrics


def test_dl_horizon_cap_and_budget_abort():
    from src.ml.dl.forecasting import train_dl_on_series, DLBudgetExceededError
    df = _make_series(60, seed=4)
    res = train_dl_on_series(df, target="t", horizon=2, model_type="gru", seed=42, lookback=8, max_epochs=5, max_seconds=5.0, max_rows=500, max_params=50000, hidden=8, num_threads=1)
    assert len(res.forecasts) == 2
    # budget abort: too many params
    with pytest.raises(DLBudgetExceededError):
        train_dl_on_series(df, target="t", horizon=2, model_type="gru", seed=42, lookback=8, max_epochs=5, max_seconds=5.0, max_rows=500, max_params=10, hidden=64, num_threads=1)


def test_artifact_save_load_roundtrip_and_weights_only(tmp_path):
    from src.ml.dl import train_dl_on_series, save_dl_artifact, load_dl_artifact, predict_with_artifact
    df = _make_series(80, seed=5)
    res = train_dl_on_series(df, target="t", horizon=3, model_type="gru", seed=42, lookback=12, max_epochs=5, max_seconds=5.0, max_rows=500, max_params=50000, hidden=8, num_threads=1)
    out = save_dl_artifact(res, str(tmp_path / "art"))
    # weights must be loadable with weights_only=True
    state = torch.load(os.path.join(out, "weights.pt"), map_location="cpu", weights_only=True)
    assert isinstance(state, dict)
    art = load_dl_artifact(out)
    pred = predict_with_artifact(art, df, target="t")
    assert pred.is_fallback is False
    assert len(pred.forecasts) == 3


def test_artifact_schema_validation_rejects_tampered_and_pickle(tmp_path):
    from src.ml.dl import train_dl_on_series, save_dl_artifact, load_dl_artifact, DLArtifactError
    df = _make_series(80, seed=6)
    res = train_dl_on_series(df, target="t", horizon=3, model_type="gru", seed=42, lookback=12, max_epochs=5, max_seconds=5.0, max_rows=500, max_params=50000, hidden=8, num_threads=1)
    out = save_dl_artifact(res, str(tmp_path / "art"))
    # tamper metadata
    meta_path = os.path.join(out, "metadata.json")
    meta = json.loads(open(meta_path).read())
    meta.pop("model_type")
    open(meta_path, "w").write(json.dumps(meta))
    with pytest.raises(DLArtifactError):
        load_dl_artifact(out)

    # mismatched weights / bad file
    out2 = save_dl_artifact(res, str(tmp_path / "art2"))
    with open(os.path.join(out2, "weights.pt"), "wb") as f:
        f.write(b"not a torch file")
    with pytest.raises(DLArtifactError):
        load_dl_artifact(out2)

    # reject non-pt extension by schema
    out3 = save_dl_artifact(res, str(tmp_path / "art3"))
    meta3 = json.loads(open(os.path.join(out3, "metadata.json")).read())
    meta3["weights_file"] = "evil.pkl"
    open(os.path.join(out3, "metadata.json"), "w").write(json.dumps(meta3))
    os.rename(os.path.join(out3, "weights.pt"), os.path.join(out3, "evil.pkl"))
    with pytest.raises(DLArtifactError):
        load_dl_artifact(out3)


def test_no_leakage_chronological_split():
    # train_dl_on_series uses _make_supervised which builds windows from [i-lookback:i] -> [i:i+horizon]
    # and chronological split by window index. Verify by checking split boundaries do not overlap.
    from src.ml.dl.forecasting import _make_supervised, _chronological_split
    values = np.arange(50, dtype=np.float32)
    steps = np.arange(50)
    X, y, y_steps = _make_supervised(values, steps, lookback=5, horizon=2)
    tr, va, te = _chronological_split(len(X))
    assert len(tr) > 0 and len(va) > 0 and len(te) > 0
    assert tr.max() < va.min()
    assert va.max() < te.min()
    # ensure no target uses future relative to input? target is at/after i, input before i
    # check first sample
    assert X[0].tolist() == [0.0,1.0,2.0,3.0,4.0]
    assert y[0].tolist() == [5.0,6.0]


def test_fallback_when_torch_missing(monkeypatch):
    # simulate missing torch by forcing torch_available False and import failure
    import builtins
    real_import = builtins.__import__

    def fake_import(name, *a, **k):
        if name == "torch":
            raise ImportError("simulated missing torch")
        return real_import(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    clear_forecast_cache()
    df = _make_series(80, seed=7)
    res = predict_series(df, target="t", horizon=3, model_name="gru", dl_budget=_budget())
    assert res.is_fallback is True
    assert "torch" in (res.fallback_reason or "").lower() or "dl" in (res.fallback_reason or "").lower()
    assert len(res.forecasts) == 3  # baseline fallback provided


def test_model_vs_baseline_comparison_runs():
    clear_forecast_cache()
    df = _make_series(100, seed=8)
    res = predict_series(df, target="t", horizon=3, model_name="gru", dl_budget=_budget())
    assert res.baseline_comparison is not None
    assert "moving_average" in res.baseline_comparison
    assert "last_value" in res.baseline_comparison
    assert "seasonal_naive" in res.baseline_comparison
