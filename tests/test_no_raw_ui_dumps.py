"""AST guard: user-facing pages and UI helpers must not dump raw dicts/lists.

Allowed exceptions must be listed explicitly in ALLOWED_RAW_DUMPS as
(relative path, 1-based line, Streamlit call name). The allowlist is intentionally
empty: exports/download buttons and labeled config text areas are the supported
ways to expose machine-readable content.
"""
from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCAN_DIRS = (ROOT / "pages", ROOT / "src" / "ui")
ALLOWED_RAW_DUMPS: set[tuple[str, int, str]] = set()


def _streamlit_call(node: ast.Call) -> str | None:
    if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
        if node.func.value.id == "st":
            return node.func.attr
    return None


def _is_raw_container(node: ast.AST) -> bool:
    if isinstance(node, (ast.Dict, ast.List, ast.DictComp, ast.ListComp)):
        return True
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in {"dict", "list"}
    )


def _violations(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    rel = path.relative_to(ROOT).as_posix()
    found: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = _streamlit_call(node)
        if name is None:
            continue
        raw = name == "json" or (
            name in {"write", "code", "text"}
            and bool(node.args)
            and _is_raw_container(node.args[0])
        )
        if raw and (rel, node.lineno, name) not in ALLOWED_RAW_DUMPS:
            found.append(f"{rel}:{node.lineno}: st.{name}")
    return sorted(found)


def test_no_raw_ui_dumps() -> None:
    violations: list[str] = []
    for directory in SCAN_DIRS:
        for path in sorted(directory.rglob("*.py")):
            violations.extend(_violations(path))
    assert not violations, "Raw UI dumps found:\n" + "\n".join(violations)
