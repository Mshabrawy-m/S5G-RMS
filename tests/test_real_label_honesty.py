"""Guard against ambiguous measurement claims in user-facing text.

In the Real workspace the only measured/recorded quantity is demand input;
latency, SLA, capacity and utilization are modeled outputs. This test scans
every string passed to a Streamlit display widget in pages/ and src/ui.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DISPLAY = {
    "write", "caption", "info", "warning", "error", "markdown", "title",
    "header", "subheader", "expander", "success", "code", "metric",
    "button", "download_button", "selectbox", "checkbox", "radio",
    "number_input", "text_input", "text_area", "dataframe", "table", "json",
}

BANNED = (
    "real kpi", "real chart", "real per-slice", "real traffic analytics",
    "real simulator", "real simulation", "real results", "generate real",
    "measured simulation", "measured per-seed", "measured result",
    "measured comparison", "measured vs", "measured with the real",
    "unless measured", "live replay", "kpi trends (real",
)

# Honest negations and the product's workspace labels are allowed to say "real".
NEGATED_REAL = (
    "not real", "no real", "not a real", "never assume real",
    "not used as real", "not create real", "no real network",
    "not a source of real",
)
WORKSPACE_LABELS = (
    "real data workspace", "real workspace", "real data mode", "real data =",
    "real recorded", "recorded demand", "recorded data", "recorded user-provided",
)
NEGATED_MEASURED = ("not measured", "not a network measurement", "does not represent measured")
# "Live 5G" appears only inside the cited dataset title (attribution, not a claim).
NEGATED_LIVE = ("not live", "not a live", "not connected to live", "live 5g")
UTIL_ALLOW = ("modeled", "target peak", "map a prb utilization", "expected_", "counter")
LATENCY_ALLOW = ("modeled", "simul", "target", "proxy", "expected_")


def _display_strings():
    for path in sorted(list((ROOT / "pages").glob("*.py")) + list((ROOT / "src" / "ui").glob("*.py"))):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
                continue
            if node.func.attr not in DISPLAY:
                continue
            for arg in node.args:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    yield path.name, node.lineno, arg.value
                elif isinstance(arg, ast.JoinedStr):
                    text = "".join(v.value for v in arg.values if isinstance(v, ast.Constant) and isinstance(v.value, str))
                    if text:
                        yield path.name, node.lineno, text


def test_no_ambiguous_real_workspace_labels() -> None:
    for name, line, text in _display_strings():
        low = text.lower()
        where = f"{name}:{line}"
        for phrase in BANNED:
            assert phrase not in low, f"{where}: banned phrase {phrase!r}"
        if re.search(r"\breal\b", low):
            assert any(a in low for a in NEGATED_REAL + WORKSPACE_LABELS + ("recorded",)), f"{where}: ambiguous 'real'"
        if "measured" in low:
            assert any(a in low for a in NEGATED_MEASURED), f"{where}: ambiguous 'measured'"
        if "live" in low:
            assert any(a in low for a in NEGATED_LIVE), f"{where}: ambiguous 'live'"
        if re.search(r"\bactuals?\b", low):
            assert "near-zero actuals" in low, f"{where}: ambiguous 'actual'"
        if "utilization" in low:
            assert any(a in low for a in UTIL_ALLOW), f"{where}: utilization needs a modeled/recorded qualifier"
        if "latency" in low:
            assert any(a in low for a in LATENCY_ALLOW), f"{where}: latency needs a modeled qualifier"
