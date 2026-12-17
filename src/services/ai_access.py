"""Optional access gate for AI/LLM features.

Public-deployment-safe default: AI stays off unless the deployer configures an
APP_ACCESS_CODE secret and a visitor enters it, or the deployer explicitly sets
``ai_access_required=False`` in AppSettings. The code is compared in-process and
never rendered, logged, or stored outside the current session.
"""
from __future__ import annotations

import hmac
import os
from typing import Any, Dict, Optional


def _configured_code() -> str:
    value = os.environ.get("APP_ACCESS_CODE")
    if value:
        return value
    try:
        import streamlit as st
        if hasattr(st, "secrets") and "APP_ACCESS_CODE" in st.secrets:
            return str(st.secrets.get("APP_ACCESS_CODE") or "")
    except Exception:
        return ""
    return ""


def access_code_configured() -> bool:
    """True when a deployer has configured an access code."""
    return bool(_configured_code())


def access_required() -> bool:
    """True when the AI gate is active (default: safe for public deployments)."""
    from src.config.settings import get_settings
    return bool(get_settings().ai_access_required)


def _session_state(state: Optional[Dict[str, Any]] = None):
    if state is not None:
        return state
    try:
        import streamlit as st
        return st.session_state
    except Exception:
        return {}


def is_unlocked(state: Optional[Dict[str, Any]] = None) -> bool:
    """AI is usable only when the gate is off or the session was unlocked."""
    if not access_required():
        return True
    if not access_code_configured():
        return False
    return bool(_session_state(state).get("ai_access_granted", False))


def try_unlock(code: str, state: Optional[Dict[str, Any]] = None) -> bool:
    """Compare the entered code with the configured secret; unlock on match."""
    expected = _configured_code()
    if not expected:
        return False
    if not hmac.compare_digest(str(code or ""), expected):
        return False
    _session_state(state)["ai_access_granted"] = True
    return True


def lock(state: Optional[Dict[str, Any]] = None) -> None:
    """Drop the in-session unlock flag."""
    try:
        _session_state(state)["ai_access_granted"] = False
    except Exception:
        pass
