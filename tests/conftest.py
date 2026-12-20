"""Test configuration: ensure project root is importable and tests are isolated."""
from __future__ import annotations

import os
import socket
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


class _NetworkBlockedError(RuntimeError):
    pass


@pytest.fixture(autouse=True)
def _isolate_test_env(monkeypatch, tmp_path):
    """Keep tests deterministic and independent of machine secrets/network."""
    # Remove real provider secrets/model overrides from environment.
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)

    # Prevent tests from reading a real local secrets.toml / machine secrets.
    import src.config.settings as settings_mod

    if hasattr(settings_mod, "SECRETS_PATH"):
        monkeypatch.setattr(settings_mod, "SECRETS_PATH", tmp_path / "secrets.toml", raising=False)
    if hasattr(settings_mod.get_settings, "cache_clear"):
        settings_mod.get_settings.cache_clear()  # type: ignore[attr-defined]

    # Clear the in-process forecast cache so AppTest order cannot change whether a
    # prediction smoke test sees a warm result from an earlier test. This is test-only.
    try:
        import src.ml.traffic_predictor as traffic_predictor_mod

        if hasattr(traffic_predictor_mod, "_FORECAST_CACHE"):
            traffic_predictor_mod._FORECAST_CACHE.clear()
    except Exception:
        pass

    # Mask Streamlit secrets so local .streamlit/secrets.toml is never used in tests.
    try:
        import streamlit as st
        monkeypatch.setattr(st, "secrets", {}, raising=False)
    except Exception:
        pass
    try:
        import src.services.groq_service as groq_mod
        _orig_get_secret = groq_mod._get_secret
        def _test_get_secret(name: str):
            # env only; secrets.toml masked for tests
            return os.environ.get(name)
        monkeypatch.setattr(groq_mod, "_get_secret", _test_get_secret, raising=False)
    except Exception:
        pass

    # Block real network calls. Tests that need HTTP must monkeypatch requests/socket.
    real_connect = socket.socket.connect

    def _blocked_connect(self, address):  # noqa: ANN001
        host = address[0] if isinstance(address, tuple) and address else address
        host_s = str(host)
        if host_s in {"127.0.0.1", "::1", "localhost"}:
            return real_connect(self, address)
        raise _NetworkBlockedError(f"Real network call blocked in tests: {host_s!r}")

    monkeypatch.setattr(socket.socket, "connect", _blocked_connect)

    try:
        import requests.sessions

        def _blocked_request(self, method, url, *args, **kwargs):  # noqa: ANN001
            raise _NetworkBlockedError(f"Real HTTP call blocked in tests: {method} {url}")

        monkeypatch.setattr(requests.sessions.Session, "request", _blocked_request)
    except Exception:
        pass

    yield
    if hasattr(settings_mod.get_settings, "cache_clear"):
        settings_mod.get_settings.cache_clear()  # type: ignore[attr-defined]
