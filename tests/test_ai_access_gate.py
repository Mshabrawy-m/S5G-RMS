"""AI access gate is off by default for public deployments."""
from __future__ import annotations

from src.config.settings import AppSettings
from src.services import ai_access


def test_ai_locked_by_default_without_configured_code(monkeypatch) -> None:
    monkeypatch.delenv("APP_ACCESS_CODE", raising=False)
    state: dict = {}
    assert ai_access.access_required() is True
    assert ai_access.access_code_configured() is False
    assert ai_access.is_unlocked(state) is False
    assert ai_access.try_unlock("anything", state) is False
    assert state == {}


def test_correct_code_unlocks_only_session_flag(monkeypatch) -> None:
    monkeypatch.setenv("APP_ACCESS_CODE", "correct-horse")
    state: dict = {}
    assert ai_access.try_unlock("wrong", state) is False
    assert ai_access.is_unlocked(state) is False
    assert ai_access.try_unlock("correct-horse", state) is True
    assert ai_access.is_unlocked(state) is True
    assert state == {"ai_access_granted": True}
    ai_access.lock(state)
    assert ai_access.is_unlocked(state) is False


def test_deployer_can_disable_gate(monkeypatch) -> None:
    monkeypatch.delenv("APP_ACCESS_CODE", raising=False)
    monkeypatch.setattr("src.config.settings.get_settings", lambda: AppSettings(ai_access_required=False))
    assert ai_access.is_unlocked({}) is True


def test_ai_page_never_calls_llm_while_locked() -> None:
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "pages" / "07_Agentic_AI_Center.py").read_text(encoding="utf-8")
    assert "GroqService() if unlocked else None" in src
    assert "is_unlocked()" in src


def test_failed_attempts_are_limited_with_backoff(monkeypatch) -> None:
    monkeypatch.setenv("APP_ACCESS_CODE", "correct-horse")
    state: dict = {}
    now = 1000.0
    for _ in range(ai_access.FREE_FAILED_ATTEMPTS):
        assert ai_access.try_unlock("wrong", state, now=now) is False
    assert ai_access.retry_after_seconds(state, now=now) == 0
    assert ai_access.try_unlock("wrong", state, now=now) is False

    assert ai_access.retry_after_seconds(state, now=now) == 2
    assert ai_access.try_unlock("correct-horse", state, now=now) is False
    assert ai_access.is_unlocked(state) is False
    assert ai_access.try_unlock("correct-horse", state, now=now + 2) is True
    assert ai_access.is_unlocked(state) is True
    assert state == {"ai_access_granted": True}


def test_access_code_is_compared_in_constant_time_and_never_logged(monkeypatch) -> None:
    import ast
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    gate_src = (root / "src" / "services" / "ai_access.py").read_text(encoding="utf-8")
    page_src = (root / "pages" / "07_Agentic_AI_Center.py").read_text(encoding="utf-8")
    assert "hmac.compare_digest" in gate_src
    assert "print(" not in gate_src and "logger" not in gate_src.lower()

    display_calls = {"write", "error", "info", "warning", "success", "markdown", "caption", "json", "code", "print", "debug", "exception"}
    secret_names = {"code", "entered", "expected"}
    for source in (gate_src, page_src):
        for node in ast.walk(ast.parse(source)):
            if not isinstance(node, ast.Call):
                continue
            name = node.func.attr if isinstance(node.func, ast.Attribute) else (
                node.func.id if isinstance(node.func, ast.Name) else ""
            )
            if name not in display_calls:
                continue
            for arg in node.args + [kw.value for kw in node.keywords]:
                for inner in ast.walk(arg):
                    if isinstance(inner, ast.Name) and inner.id in secret_names:
                        raise AssertionError(f"{name} receives a secret-bearing name: {inner.id}")

    monkeypatch.setenv("APP_ACCESS_CODE", "secret-value")
    state: dict = {}
    assert ai_access.try_unlock("wrong", state, now=1000.0) is False
    assert "secret-value" not in json.dumps(state)
