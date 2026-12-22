"""Rendering checks for the Reports page's curated offline evaluation expander."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "pages" / "09_Reports.py"


def _element_texts(at: AppTest, kind: str) -> list[str]:
    return [str(getattr(el, "value", "") or "") for el in getattr(at, kind)]


def test_reports_expander_renders_curated_stress_and_simulated_sections() -> None:
    stress = json.loads((ROOT / "docs" / "optimizer_stress_results.json").read_text(encoding="utf-8"))
    simulated = json.loads((ROOT / "docs" / "optimizer_simulated_results.json").read_text(encoding="utf-8"))
    at = AppTest.from_file(str(PAGE), default_timeout=120)
    at.run()
    assert not at.exception

    markdown = _element_texts(at, "markdown")
    captions = _element_texts(at, "caption")
    tables = [el.value for el in at.dataframe]
    all_text = "\n".join(markdown + captions)

    assert any("Stress-test (model-only, rescaled recorded demand)" in t for t in markdown)
    assert any("SIMULATED (not real data)" in t for t in markdown)
    assert "optimizer value appears mainly under stress" not in all_text.lower()
    assert stress["supported_statement"] in all_text
    assert stress["structural_limitation"] in all_text
    assert "Heavy-tail calibration note" in all_text
    assert "upper-bound reference only" in all_text
    assert "Where Optimized does NOT help" in all_text

    # No raw dict/list dumps anywhere in rendered text.
    assert '"scenarios": [' not in all_text
    assert '"seed_runs":' not in all_text
    assert '"strategies": {' not in all_text

    assert len(tables) >= 6
    rendered_frames = "\n".join(t.to_string() for t in tables)
    for strat in ("Static", "Equal", "Proportional-reactive", "Oracle-proportional",
                  "Optimized-reactive", "Optimized-predictive"):
        assert strat in rendered_frames
    assert "Mean PRB util %" in rendered_frames
    assert "Delta vs Proportional-reactive" in rendered_frames
    assert "95% CI low" in rendered_frames
    assert any(sc["name"] in rendered_frames for sc in simulated["scenarios"])


def test_reports_optional_loader_returns_none_for_missing_file() -> None:
    spec = importlib.util.spec_from_file_location("reports_page_for_test", PAGE)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop(spec.name, None)
    assert module._load_bundled_json("missing_benchmark_results.json") is None
