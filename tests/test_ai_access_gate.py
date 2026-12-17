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
