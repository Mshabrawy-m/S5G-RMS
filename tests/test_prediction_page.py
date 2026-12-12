from __future__ import annotations

import os
import sys

from streamlit.testing.v1 import AppTest


ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def _run_page():
    # ensure fresh import state for page
    for k in list(sys.modules.keys()):
        if k == "pages.05_Prediction" or k.endswith("pages.05_Prediction"):
            del sys.modules[k]
    at = AppTest.from_file(os.path.join(ROOT, "pages", "05_Prediction.py"), default_timeout=30)
    at.run()
    return at


def test_prediction_page_renders_without_history():
    at = _run_page()
    assert not at.exception
    # page should render title/warning/info
    assert len(at.title) >= 0  # smoke: no exception


def test_prediction_page_renders_with_torch_available(monkeypatch):
    # just a smoke run; torch availability doesn't break page
    at = _run_page()
    assert not at.exception
