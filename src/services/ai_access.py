"""Optional access gate for AI/LLM features.

Public-deployment-safe default: AI stays off unless the deployer configures an
APP_ACCESS_CODE secret and a visitor enters it, or the deployer explicitly sets
``ai_access_required=False`` in AppSettings. The code is compared in-process
with ``hmac.compare_digest``, never rendered, logged, stored, or echoed back.
Repeated failures are rate-limited per session with exponential backoff.
"""
from __future__ import annotations

import hmac
import math
import os
import time
from typing import Any, Dict, Optional


# First three failures are immediate (typo tolerance); then back off 2s, 4s, 8s...
FREE_FAILED_ATTEMPTS = 3
BACKOFF_BASE_SECONDS = 2.0
BACKOFF_MAX_SECONDS = 60.0

_FAILED_KEY = "ai_access_failed_attempts"
_NEXT_KEY = "ai_access_next_attempt_at"
_GRANTED_KEY = "ai_access_granted"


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


def _now(now: Optional[float]) -> float:
    return time.monotonic() if now is None else float(now)


def is_unlocked(state: Optional[Dict[str, Any]] = None) -> bool:
    """AI is usable only when the gate is off or the session was unlocked."""
    if not access_required():
        return True
    if not access_code_configured():
        return False
    return bool(_session_state(state).get(_GRANTED_KEY, False))


def retry_after_seconds(state: Optional[Dict[str, Any]] = None, *, now: Optional[float] = None) -> int:
    """Whole seconds remaining before another attempt is accepted (0 = allowed)."""
    if not access_required() or not access_code_configured():
        return 0
    remaining = float(_session_state(state).get(_NEXT_KEY) or 0) - _now(now)
    return int(math.ceil(remaining)) if remaining > 0 else 0


def try_unlock(code: str, state: Optional[Dict[str, Any]] = None, *, now: Optional[float] = None) -> bool:
    """Constant-time compare; unlock on match and back off repeated failures."""
    expected = _configured_code()
    if not expected:
        return False
    session = _session_state(state)
    current = _now(now)
    if retry_after_seconds(session, now=current) > 0:
        return False
    if hmac.compare_digest(str(code or ""), expected):
        session[_GRANTED_KEY] = True
        session.pop(_FAILED_KEY, None)
        session.pop(_NEXT_KEY, None)
        return True
    failures = int(session.get(_FAILED_KEY) or 0) + 1
    session[_FAILED_KEY] = failures
    if failures > FREE_FAILED_ATTEMPTS:
        delay = min(
            BACKOFF_MAX_SECONDS,
            BACKOFF_BASE_SECONDS * (2 ** min(failures - FREE_FAILED_ATTEMPTS - 1, 10)),
        )
        session[_NEXT_KEY] = current + delay
    return False


def lock(state: Optional[Dict[str, Any]] = None) -> None:
    """Drop the in-session unlock flag and failure counters."""
    try:
        session = _session_state(state)
        session[_GRANTED_KEY] = False
        session.pop(_FAILED_KEY, None)
        session.pop(_NEXT_KEY, None)
    except Exception:
        pass
