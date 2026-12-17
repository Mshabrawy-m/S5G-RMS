"""Performance caches are keyed by data identity and deterministic."""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pandas as pd

from src.config.settings import get_settings
from src.data import bundled_sample
from src.services import prediction_comparison as pc

ROOT = Path(__file__).resolve().parents[1]


def test_comparison_cache_same_inputs_same_output(monkeypatch) -> None:
    pc.cached_compare_models.clear()
    calls = []

    def fake_compare(series, *, target, settings, window, dl_budget, models, test_fraction):
        calls.append((target, int(window), tuple(models), test_fraction))
        return pd.DataFrame({"model": list(models), "MAE": [1.0] * len(models)})

    monkeypatch.setattr(pc, "compare_models_on_series", fake_compare)
    params = pc.settings_params()
    frame = pd.DataFrame({"step": range(20), "demand_mbps": [float(i % 5 + 1) for i in range(20)]})

    def call(**overrides):
        args = dict(
            workspace="sim", data_sha="sha-1", params=params, series=frame,
            target="C1/ALL_SLICES", window=3, dl_budget_json="{}",
            models=("last_value", "moving_average"), test_fraction=0.2,
        )
        args.update(overrides)
        return pc.cached_compare_models(**args)

    try:
        first = call()
        second = call()
        assert first.equals(second)
        assert len(calls) == 1, calls  # cache hit, no recomputation

        call(data_sha="sha-2")
        call(workspace="real")
        call(window=4)
        changed = pc.settings_params(replace(get_settings(), prediction_random_state=7))
        call(params=changed)
        assert len(calls) == 5, calls  # every explicit key change recomputes
    finally:
        pc.cached_compare_models.clear()


def test_bundled_payload_cache_keyed_by_verified_sample_sha(monkeypatch) -> None:
    bundled_sample.clear_bundled_payload_cache()
    calls = []

    def fake_load(root, *, seed=42, max_sim_steps=None):
        calls.append((str(root), int(seed), int(max_sim_steps or 0)))
        return {"marker": "mapped-payload", "seed": int(seed)}

    monkeypatch.setattr(bundled_sample, "_load_bundled_sample_payload_uncached", fake_load)
    try:
        first = bundled_sample.load_bundled_sample_payload(seed=42)
        second = bundled_sample.load_bundled_sample_payload(seed=42)
        assert first == second
        assert len(calls) == 1, calls
        bundled_sample.load_bundled_sample_payload(seed=43)
        assert len(calls) == 2, calls
    finally:
        bundled_sample.clear_bundled_payload_cache()


def test_prediction_and_sample_loading_show_explicit_progress() -> None:
    prediction = (ROOT / "pages" / "05_Prediction.py").read_text(encoding="utf-8")
    comparison = (ROOT / "src" / "services" / "prediction_comparison.py").read_text(encoding="utf-8")
    layout = (ROOT / "src" / "ui" / "layout.py").read_text(encoding="utf-8")
    app = (ROOT / "app.py").read_text(encoding="utf-8")
    assert "@st.cache_data" in comparison
    assert "workspace, data_sha, params" in prediction
    assert "all_cells_clicked" in prediction and "Compare all cells" in prediction
    assert "with st.spinner" in prediction
    assert "Preparing verified recorded sample" in layout
    assert "st.spinner" in app and "First load" in app
