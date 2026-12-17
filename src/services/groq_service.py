"""Groq LLM service (optional). 

Safety rules:
- Read GROQ_API_KEY/GROQ_MODEL from Streamlit secrets or environment ONLY.
- Never hardcode secrets/model; never print/log/store secrets in session state or exports.
- All errors returned as structured data; never raise to UI.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

try:
    from groq import Groq  # type: ignore
except Exception:  # pragma: no cover
    Groq = None  # type: ignore


MAX_PROMPT_CHARS = 12000
MAX_RESPONSE_CHARS = 8000
MAX_TOOL_ROUNDS = 4
MAX_LLM_CALLS_PER_SESSION = 20
DEFAULT_TIMEOUT_SECONDS = 20.0
MAX_RETRIES = 2


@dataclass
class GroqResult:
    ok: bool
    content: str = ""
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    error: Optional[str] = None
    error_type: Optional[str] = None
    model: str = ""
    usage: Dict[str, Any] = field(default_factory=dict)
    latency_ms: int = 0


def _get_secret(name: str) -> Optional[str]:
    # env first (non-UI), then streamlit secrets
    val = os.environ.get(name)
    if val:
        return val
    try:
        import streamlit as st  # local import
        if hasattr(st, "secrets") and name in st.secrets:
            v = st.secrets.get(name)
            return str(v) if v else None
    except Exception:
        return None
    return None


def get_groq_config() -> Dict[str, Any]:
    api_key = _get_secret("GROQ_API_KEY")
    model = _get_secret("GROQ_MODEL")
    return {
        "has_key": bool(api_key),
        "has_model": bool(model),
        "model": model or "",
        # never include key
    }


def groq_available() -> tuple[bool, str]:
    cfg = get_groq_config()
    if Groq is None:
        return False, "AI summaries are unavailable in this deployment. Deterministic tools still work."
    if not cfg["has_key"]:
        return False, "AI summaries are unavailable in this deployment. Deterministic tools still work."
    if not cfg["has_model"]:
        return False, "AI summaries are unavailable in this deployment. Deterministic tools still work."
    return True, "AI available (Groq configured)."


def _truncate(text: str, limit: int) -> str:
    text = text or ""
    if len(text) <= limit:
        return text
    return text[:limit] + "\n[truncated]"


def _safe_error(err: Exception) -> tuple[str, str]:
    name = err.__class__.__name__
    msg = str(err)
    lower = (name + " " + msg).lower()
    if "auth" in lower or "401" in lower or "invalid api key" in lower:
        return "auth_error", "AI authentication is unavailable. Deterministic fallback available."
    if "rate" in lower or "429" in lower:
        return "rate_limit", "AI rate-limited (429). Try again later or reduce calls."
    if "timeout" in lower or "timed out" in lower:
        return "timeout", "AI request timed out. Deterministic fallback available."
    if "connection" in lower or "network" in lower:
        return "network_error", "AI network error. Deterministic fallback available."
    # avoid leaking sensitive details
    return "error", f"AI request failed ({name}). Deterministic fallback available."


class GroqService:
    def __init__(self, *, client: Any = None, timeout: float = DEFAULT_TIMEOUT_SECONDS):
        self._client = client
        self._timeout = timeout

    def _client_or_error(self):
        ok, msg = groq_available()
        if not ok:
            return None, msg
        if self._client is not None:
            return self._client, ""
        cfg = get_groq_config()
        try:
            self._client = Groq(api_key=_get_secret("GROQ_API_KEY"), timeout=self._timeout)
            return self._client, ""
        except Exception as e:
            et, em = _safe_error(e)
            return None, em

    def chat(self, *, messages: List[Dict[str, str]], session_calls: int = 0,
             max_calls_per_session: int = MAX_LLM_CALLS_PER_SESSION,
             max_tokens: int = 700) -> GroqResult:
        if session_calls >= max_calls_per_session:
            return GroqResult(ok=False, error_type="call_cap", error=f"AI call cap reached ({max_calls_per_session} per session). Use deterministic mode.")
        client, err = self._client_or_error()
        if client is None:
            return GroqResult(ok=False, error_type="unavailable", error=err)
        cfg = get_groq_config()
        model = cfg["model"]
        # cap prompt size
        safe_messages = []
        total = 0
        for m in messages:
            role = str(m.get("role", "user"))
            content = _truncate(str(m.get("content", "")), MAX_PROMPT_CHARS)
            total += len(content)
            if total > MAX_PROMPT_CHARS * 2:
                content = "[truncated for size limit]"
            safe_messages.append({"role": role, "content": content})

        last_err: Optional[Exception] = None
        for attempt in range(MAX_RETRIES + 1):
            t0 = time.time()
            try:
                resp = client.chat.completions.create(
                    model=model,
                    messages=safe_messages,
                    temperature=0,
                    max_tokens=max_tokens,
                )
                latency_ms = int((time.time() - t0) * 1000)
                content = ""
                tool_calls: List[Dict[str, Any]] = []
                try:
                    choice = resp.choices[0]
                    msg = choice.message
                    content = _truncate(getattr(msg, "content", "") or "", MAX_RESPONSE_CHARS)
                    # tolerate tool calls if model returns them; we don't execute unknown ones
                    raw_tc = getattr(msg, "tool_calls", None) or []
                    for tc in raw_tc:
                        fn = getattr(tc, "function", None)
                        tool_calls.append({
                            "id": getattr(tc, "id", ""),
                            "name": getattr(fn, "name", "") if fn else "",
                            "arguments": getattr(fn, "arguments", "") if fn else "",
                        })
                except Exception:
                    return GroqResult(ok=False, error_type="malformed_response", error="AI response was malformed. Deterministic fallback available.", model=model, latency_ms=latency_ms)
                usage = {}
                try:
                    u = getattr(resp, "usage", None)
                    if u:
                        usage = {"prompt_tokens": getattr(u, "prompt_tokens", None), "completion_tokens": getattr(u, "completion_tokens", None), "total_tokens": getattr(u, "total_tokens", None)}
                except Exception:
                    usage = {}
                return GroqResult(ok=True, content=content, tool_calls=tool_calls, model=model, usage=usage, latency_ms=latency_ms)
            except Exception as e:
                last_err = e
                et, _ = _safe_error(e)
                if et in {"rate_limit", "timeout", "network_error"} and attempt < MAX_RETRIES:
                    time.sleep(0.5 * (2 ** attempt))
                    continue
                break
        et, em = _safe_error(last_err) if last_err else ("error", "AI request failed.")
        return GroqResult(ok=False, error_type=et, error=em, model=model)
