"""P2 hardening tests: zip guard, CSV formula escaping, top-level error boundary."""
from __future__ import annotations

import io
import zipfile

import pandas as pd
import pytest

from src.data.remote_sources import RemoteSourceError, list_zip_csv_members
from src.services.report_service import _df_to_csv_bytes
from src.ui.safe_messages import run_safely


def _zip_with(files: dict[str, tuple[str, int]]) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name, (content, compress_type) in files.items():
            # compress_type ignored; use writestr for normal files
            z.writestr(name, content)
    return buf.getvalue()


def test_zip_guard_rejects_unsafe_path_and_ratio_bomb():
    bad_path = _zip_with({"../evil.csv": ("a,b\n1,2\n", 0)})
    with pytest.raises(RemoteSourceError, match="unsafe file path"):
        list_zip_csv_members(bad_path)

    # compression ratio bomb: highly compressible large content
    bomb = io.BytesIO()
    with zipfile.ZipFile(bomb, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("big.csv", "A" * (1024 * 1024))  # 1MB uncompressed, tiny compressed
    with pytest.raises(RemoteSourceError, match="compression ratio|too large|expands"):
        # Force ratio/size guard by using a low threshold in effect? actual guards are 64MB/ratio 200;
        # this file is small but ratio likely high; assert either guard triggers.
        list_zip_csv_members(bomb.getvalue())


def test_zip_guard_allows_normal_small_csv_zip():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr("ok/data.csv", "cell_id,value\nA,1\n")
    assert list_zip_csv_members(buf.getvalue()) == ["ok/data.csv"]


def test_csv_export_escapes_formula_cells():
    df = pd.DataFrame(
        {
            "cell": ["=HYPERLINK(\"http://x\")", "+1", "-2", "@SUM(A1:A2)", "safe"],
            "value": [1, 2, 3, 4, 5],
        }
    )
    out = _df_to_csv_bytes(df).decode("utf-8")
    assert "'=HYPERLINK" in out
    assert "'+1" in out
    assert "'-2" in out
    assert "'@SUM" in out
    assert "safe" in out


def test_run_safely_returns_none_and_reports(monkeypatch):
    calls = {}

    def fake_report(context, detail):
        calls["context"] = context
        calls["detail"] = str(detail)

    import streamlit as st

    monkeypatch.setattr("src.ui.safe_messages.report_internal", fake_report)
    monkeypatch.setattr(st, "error", lambda *a, **k: calls.setdefault("ui", []).append(("error", a)))
    monkeypatch.setattr(st, "caption", lambda *a, **k: calls.setdefault("ui", []).append(("caption", a)))

    result = run_safely("ctx", lambda: (_ for _ in ()).throw(RuntimeError("boom")))
    assert result is None
    assert calls["context"] == "ctx"
    assert "boom" in calls["detail"]
    assert any(kind == "error" for kind, _ in calls.get("ui", []))