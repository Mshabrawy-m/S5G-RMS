"""Regression tests: internal/raw details must not reach user-facing text."""
from __future__ import annotations

import logging
from pathlib import Path

from src.services.groq_service import groq_available
from src.ui.safe_messages import report_internal

ROOT = Path(__file__).resolve().parents[1]


def _source(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_dev_only_text_removed_from_pages() -> None:
    ai = _source("pages/07_Agentic_AI_Center.py")
    prediction = _source("pages/05_Prediction.py")
    about = _source("pages/10_About_Help.py")
    assert "Manual test checklist" not in ai
    assert ".streamlit/secrets.toml" not in ai
    assert "benchmark_real_forecast.py" not in prediction
    assert "docs/results.json" not in prediction
    assert "Forecasts use real simulator history only" not in prediction
    assert "GROQ_API_KEY" not in about
    assert "scipy.optimize.milp" not in about
    assert "data/samples/NOTICE.md" not in about


def test_groq_status_messages_do_not_expose_secret_names(monkeypatch) -> None:
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    ok, msg = groq_available()
    assert ok is False
    assert "GROQ_" not in msg


def test_no_raw_exception_interpolation_in_user_widgets() -> None:
    import ast

    display = {"error", "warning", "write", "info", "caption", "markdown", "code"}
    files = list((ROOT / "pages").glob("*.py")) + list((ROOT / "src" / "ui").glob("*.py"))
    for path in files:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for handler in ast.walk(tree):
            if not isinstance(handler, ast.ExceptHandler) or not handler.name:
                continue
            for call in ast.walk(handler):
                if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)):
                    continue
                if call.func.attr not in display or not call.args:
                    continue
                arg = call.args[0]
                if not isinstance(arg, ast.JoinedStr):
                    continue
                names = {
                    v.value.id
                    for v in arg.values
                    if isinstance(v, ast.FormattedValue) and isinstance(v.value, ast.Name)
                }
                assert handler.name not in names, f"raw exception in {path.name}:{call.lineno}"


def test_report_internal_logs_type_and_redacts_secrets(caplog) -> None:
    with caplog.at_level(logging.WARNING, logger="s5g.safe_errors"):
        report_internal("unit", RuntimeError("failed with gsk_abcdefgh12345678"))
    text = caplog.text
    assert "RuntimeError" in text
    assert "gsk_abcdefgh12345678" not in text
    assert "[redacted]" in text
