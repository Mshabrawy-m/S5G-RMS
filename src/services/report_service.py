"""Report/export/import service (deterministic, no Streamlit).

No secrets, no raw prompts, no internal paths in exports.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

APP_VERSION = "s5g-rms-slice6"
SCHEMA_VERSION = 1
MAX_IMPORT_BYTES = 2_000_000  # 2 MB


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


SENSITIVE_KEYS = {
    "groq_api_key", "api_key", "apikey", "secret", "token", "password",
    "authorization", "raw_prompt", "prompt", "internal_path", "path",
    "traceback",
}


def _secret_values() -> List[str]:
    vals = []
    for name in ["GROQ_API_KEY", "GROQ_MODEL"]:
        v = os.environ.get(name)
        if v and len(v) >= 6:
            vals.append(v)
    # also check streamlit secrets if available
    try:
        import streamlit as st
        for name in ["GROQ_API_KEY", "GROQ_MODEL"]:
            if hasattr(st, "secrets") and name in st.secrets:
                v = str(st.secrets.get(name) or "")
                if len(v) >= 6:
                    vals.append(v)
    except Exception:
        pass
    return vals


def _contains_secret_text(text: str, secrets: List[str]) -> bool:
    low = text.lower()
    if "gsk_" in low:
        return True
    for s in secrets:
        if s and s in text:
            return True
    return False


def sanitize_for_export(obj: Any, *, _secrets: Optional[List[str]] = None, _depth: int = 0) -> Any:
    """Remove secrets/raw prompts/internal paths recursively."""
    if _secrets is None:
        _secrets = _secret_values()
    if _depth > 12:
        return "[truncated]"
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            ks = str(k)
            kl = ks.lower()
            if kl in SENSITIVE_KEYS or "api_key" in kl or "secret" in kl or "token" in kl:
                continue
            if kl in {"request", "prompt"}:
                # keep a safe label but not raw prompt text
                out[ks] = "[redacted: user prompt text omitted from export]"
                continue
            out[ks] = sanitize_for_export(v, _secrets=_secrets, _depth=_depth + 1)
        return out
    if isinstance(obj, list):
        return [sanitize_for_export(v, _secrets=_secrets, _depth=_depth + 1) for v in obj[:500]]
    if isinstance(obj, tuple):
        return [sanitize_for_export(v, _secrets=_secrets, _depth=_depth + 1) for v in list(obj)[:500]]
    if isinstance(obj, str):
        if _contains_secret_text(obj, _secrets):
            return "[REDACTED_SENSITIVE]"
        # scrub file-like paths
        if "\\" in obj or ("/" in obj and (":" in obj or obj.startswith("/home") or obj.startswith("/Users"))):
            # allow simple labels but redact obvious absolute paths
            if len(obj) > 60 or ":/" in obj or ":\\\\" in obj or obj.startswith("/"):
                return "[redacted:path]"
        return obj
    if isinstance(obj, (int, float, bool)) or obj is None:
        return obj
    if hasattr(obj, "item"):
        try:
            return obj.item()
        except Exception:
            return str(obj)
    return str(obj)


def build_experiment_report(
    *,
    scenario_name: str,
    config_snapshot: Dict[str, Any],
    history_df: Optional[pd.DataFrame] = None,
    kpis: Optional[Dict[str, Any]] = None,
    alerts: Optional[List[Dict[str, Any]]] = None,
    forecast: Optional[Dict[str, Any]] = None,
    optimization: Optional[Dict[str, Any]] = None,
    strategy_comparison: Optional[Dict[str, Any]] = None,
    multi_seed: Optional[Dict[str, Any]] = None,
    agent_runs: Optional[List[Dict[str, Any]]] = None,
    selected_sections: Optional[List[str]] = None,
    extra_metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    sections = selected_sections or [
        "summary", "kpis", "alerts", "forecast", "optimization", "strategy_comparison", "multi_seed", "agent_runs"
    ]
    # Workspace/provenance metadata (Slice 11). Default to active workspace.
    ws = "sim"
    ws_label = "Fully simulated (synthetic demand + modeled network response)"
    data_provenance = (extra_metadata or {}).get("data_provenance")
    try:
        from src.core.state_manager import get_active_workspace, get_state
        from src.core.workspace import workspace_honest_label
        ws = str(get_active_workspace())
        ws_label = workspace_honest_label(ws)
        if not data_provenance:
            data_provenance = (get_state("data_source_info") or {}).get("provenance") or get_state("data_source_info")
    except Exception:
        pass
    if isinstance(extra_metadata, dict) and extra_metadata.get("workspace"):
        ws = str(extra_metadata.get("workspace"))
    if isinstance(extra_metadata, dict) and extra_metadata.get("workspace_label"):
        ws_label = str(extra_metadata.get("workspace_label"))

    report: Dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "app_version": APP_VERSION,
        "report_type": "s5g_rms_experiment_report",
        "generated_at": _now_iso(),
        "workspace": ws,
        "workspace_label": ws_label,
        "label": "Simulation / simplified modeled profiles",
        "scenario_name": scenario_name,
        "extra_metadata": sanitize_for_export(extra_metadata or {}),
        "reproducibility": {
            "schema_version": SCHEMA_VERSION,
            "app_version": APP_VERSION,
            "generated_at": _now_iso(),
            "workspace": ws,
            "workspace_label": ws_label,
            "scenario_name": scenario_name,
            "seed": config_snapshot.get("seed"),
            "seeds": (multi_seed or {}).get("seeds") or [config_snapshot.get("seed")],
            "steps": config_snapshot.get("steps"),
            "config_snapshot": sanitize_for_export(config_snapshot),
            "strategies": (strategy_comparison or multi_seed or {}).get("strategies", []),
            "data_provenance": sanitize_for_export(data_provenance),
        },
        "assumptions": [
            "Software-only 5G simulation with simplified modeled profiles (not real 5G).",
            "All numbers are from deterministic simulator/optimizer/validator outputs.",
            "Same seed + same config => identical simulator results.",
        ],
        "limitations": [
            "Not validated against real operator data or 3GPP-calibrated radio models.",
            "ML forecasts are data-driven over simulated history only; may be inaccurate.",
            "Agent LLM summaries (if any) are explanatory only and not measured results.",
        ],
        "sections": sections,
    }

    if "summary" in sections:
        report["summary"] = {
            "scenario_name": scenario_name,
            "history_rows": int(len(history_df)) if history_df is not None else 0,
            "has_kpis": bool(kpis),
            "has_comparison": bool(strategy_comparison),
            "has_multi_seed": bool(multi_seed),
            "agent_runs_count": len(agent_runs or []),
        }
    if "kpis" in sections and kpis:
        report["kpis"] = sanitize_for_export(kpis)
    if "alerts" in sections and alerts is not None:
        report["alerts"] = sanitize_for_export(alerts)
    if "forecast" in sections and forecast is not None:
        report["forecast"] = sanitize_for_export(forecast)
    if "optimization" in sections and optimization is not None:
        report["optimization"] = sanitize_for_export(optimization)
    if "strategy_comparison" in sections and strategy_comparison is not None:
        report["strategy_comparison"] = sanitize_for_export(strategy_comparison)
    if "multi_seed" in sections and multi_seed is not None:
        report["multi_seed"] = sanitize_for_export(multi_seed)
    if "agent_runs" in sections and agent_runs:
        safe_runs = []
        for r in agent_runs[:20]:
            rr = sanitize_for_export(r)
            if isinstance(rr, dict):
                rr["ai_generated_explanation_label"] = "AI-generated explanation (not a measured result)"
            safe_runs.append(rr)
        report["agent_runs"] = safe_runs

    # include small history sample metadata (not full giant dump by default) and KPI table
    if history_df is not None and not history_df.empty:
        report["history_summary"] = {
            "rows": int(len(history_df)),
            "steps": int(history_df["step"].nunique()) if "step" in history_df.columns else None,
            "cells": sorted(history_df["cell_id"].astype(str).unique().tolist()) if "cell_id" in history_df.columns else [],
        }
        flag_cols = [c for c in ["is_filled", "is_outlier_flagged"] if c in history_df.columns]
        if flag_cols:
            flagged = history_df.copy()
            for c in flag_cols:
                flagged[c] = flagged[c].astype(bool)
            per_step = []
            for _, r in flagged[["step", "cell_id", "slice_type"] + flag_cols].iterrows():
                row = {"step": int(r["step"]), "cell_id": str(r["cell_id"]), "slice_type": str(r["slice_type"])}
                for c in flag_cols:
                    row[c] = bool(r[c])
                per_step.append(row)
            report["history_provenance"] = {
                "row_level_flags_included": True,
                "filled_row_count": int(flagged["is_filled"].sum()) if "is_filled" in flagged.columns else 0,
                "outlier_flagged_row_count": int(flagged["is_outlier_flagged"].sum()) if "is_outlier_flagged" in flagged.columns else 0,
                "per_step_flags": per_step,
            }
    return sanitize_for_export(report)


def report_to_json(report: Dict[str, Any]) -> str:
    safe = sanitize_for_export(report)
    return json.dumps(safe, ensure_ascii=False, indent=2, default=str)


def _sanitize_csv_value(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    if value.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + value
    return value


def _df_to_csv_bytes(df: pd.DataFrame) -> bytes:
    safe = df.copy()
    for col in safe.columns:
        if pd.api.types.is_object_dtype(safe[col]) or pd.api.types.is_string_dtype(safe[col]):
            safe[col] = safe[col].map(_sanitize_csv_value)
    return safe.to_csv(index=False).encode("utf-8")


def history_to_csv_bytes(history_df: pd.DataFrame) -> bytes:
    return _df_to_csv_bytes(history_df)


def comparison_to_csv_bytes(record: Dict[str, Any]) -> bytes:
    rows = []
    for r in record.get("results", []):
        row = {"strategy": r.get("strategy"), "feasible": r.get("feasible"), "comparison_note": r.get("comparison_note", "")}
        for k, v in (r.get("kpis") or {}).items():
            row[k] = v
        rows.append(row)
    return _df_to_csv_bytes(pd.DataFrame(rows))


def multi_seed_to_csv_bytes(record: Dict[str, Any]) -> bytes:
    return _df_to_csv_bytes(pd.DataFrame(record.get("aggregates", [])))


def report_to_markdown(report: Dict[str, Any]) -> str:
    r = sanitize_for_export(report)
    lines = []
    lines.append("# S5G-RMS Experiment Report")
    lines.append("")
    lines.append(f"- Label: **{r.get('label', 'Simulation / simplified modeled profiles')}**")
    lines.append(f"- Generated at: {r.get('generated_at')}")
    lines.append(f"- Schema version: {r.get('schema_version')}")
    lines.append(f"- Scenario: {r.get('scenario_name')}")
    repro = r.get("reproducibility", {})
    lines.append(f"- Seed(s): {repro.get('seeds')}")
    lines.append(f"- Steps: {repro.get('steps')}")
    lines.append(f"- Strategies: {', '.join(repro.get('strategies', []) or []) or '(none)'}")
    prov = repro.get("data_provenance") or (r.get("extra_metadata") or {}).get("data_provenance")
    if isinstance(prov, dict) and prov:
        lines.append(f"- Data source: {prov.get('data_source_type', 'unknown')} ({prov.get('source_name','')})")
        lines.append(f"- Data SHA-256: {prov.get('sha256','')}")
        lines.append(f"- Rows/time range: {prov.get('row_count_mapped','')} / {prov.get('time_range_start')} to {prov.get('time_range_end')}")
        lines.append(f"- Mapping/unit: {prov.get('column_mapping',{}).get('demand_col','')} ({(prov.get('unit_conversion') or {}).get('from_unit','')} -> Mbps)")
        mdp = prov.get('missing_data_policy') or {}
        lines.append(f"- Missing policy: {mdp.get('policy')} (filled={mdp.get('missing_values_filled',0)}, dropped={mdp.get('missing_values_dropped',0)})")
        lines.append(f"- Outliers flagged: {(prov.get('outliers') or {}).get('flagged_count',0)}")
        rlf = prov.get('row_level_flags') or {}
        if rlf:
            lines.append(f"- Row-level provenance flags: filled_rows={rlf.get('filled_row_count',0)}, outlier_flagged_rows={rlf.get('outlier_row_count',0)} (per mapped row; values not removed/altered)")
        if prov.get('calibration_applied'):
            lines.append(f"- Calibration applied (user-confirmed assumption): {prov.get('calibration_applied')}")
        if prov.get('replay_policy'):
            lines.append(f"- Replay policy: {prov.get('replay_policy')}")
    hp = r.get("history_provenance") or {}
    if isinstance(hp, dict) and hp.get("row_level_flags_included"):
        lines.append(f"- Simulation history per-step flags: filled_rows={hp.get('filled_row_count',0)}, outlier_flagged_rows={hp.get('outlier_flagged_row_count',0)}")
    lines.append("")
    lines.append("## Assumptions")
    for a in r.get("assumptions", []):
        lines.append(f"- {a}")
    lines.append("")
    lines.append("## Limitations")
    for a in r.get("limitations", []):
        lines.append(f"- {a}")

    if "kpis" in r:
        lines.append("")
        lines.append("## KPIs (deterministic simulation)")
        for k, v in (r.get("kpis") or {}).items():
            lines.append(f"- {k}: {v}")

    comp = r.get("strategy_comparison")
    if comp:
        lines.append("")
        lines.append("## Strategy comparison (same scenario/seed/initial conditions)")
        lines.append("")
        lines.append("| Strategy | Feasible | Unserved (Mbps) | SLA viol. rate | Avg latency (ms) | Note |")
        lines.append("|---|---:|---:|---:|---:|---|")
        for row in comp.get("results", []):
            k = row.get("kpis") or {}
            lines.append(f"| {row.get('strategy')} | {row.get('feasible')} | {k.get('unserved_demand_mbps')} | {k.get('sla_violation_rate')} | {k.get('avg_latency_ms')} | {row.get('comparison_note','')} |")
        if comp.get("predictive_note"):
            lines.append("")
            lines.append(f"- Predictive note: {comp.get('predictive_note')}")

    ms = r.get("multi_seed")
    if ms:
        lines.append("")
        lines.append("## Multi-seed aggregate (mean/std/min/max)")
        lines.append("")
        lines.append("| Strategy | n | Unserved mean | Unserved std | SLA mean | SLA std | Latency mean | Latency std | Note |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---|")
        for row in ms.get("aggregates", []):
            lines.append(
                f"| {row.get('strategy')} | {row.get('n_seeds')} | {row.get('unserved_demand_mbps_mean')} | {row.get('unserved_demand_mbps_std')} | {row.get('sla_violation_rate_mean')} | {row.get('sla_violation_rate_std')} | {row.get('avg_latency_ms_mean')} | {row.get('avg_latency_ms_std')} | {row.get('comparison_note','')} |"
            )
        if ms.get("capped_note"):
            lines.append("")
            lines.append(f"- {ms.get('capped_note')}")

    if r.get("agent_runs"):
        lines.append("")
        lines.append("## Agent workflow summaries")
        lines.append("")
        lines.append("_Label: AI-generated explanation (not a measured result). Numbers shown in reports come from deterministic simulation outputs._")
        for run in r.get("agent_runs", []):
            lines.append("")
            lines.append(f"### {run.get('agent')} ({run.get('status')})")
            lines.append(f"- Run ID: {run.get('run_id')}")
            lines.append(f"- Validation: {run.get('validation_status')}")
            lines.append(f"- LLM status: {(run.get('llm') or {}).get('status')}")
            lines.append(f"- Summary: {run.get('final_summary','')}")
    lines.append("")
    lines.append("---")
    lines.append("Generated from deterministic simulation results. No real 5G data. No secrets included.")
    return "\n".join(lines)


# -------------------- Import --------------------

class ReportImportError(ValueError):
    pass


def validate_import_payload(payload: Any) -> Dict[str, Any]:
    if not isinstance(payload, dict):
        raise ReportImportError("Imported JSON must be an object.")
    allowed_top = {
        "schema_version", "app_version", "report_type", "generated_at", "label", "scenario_name",
        "reproducibility", "assumptions", "limitations", "sections", "summary", "kpis", "alerts",
        "forecast", "optimization", "strategy_comparison", "multi_seed", "agent_runs", "history_summary",
        "history_provenance",  # additive: per-step row-level data provenance flags
        "extra_metadata",  # additive: provenance/real-data metadata (sanitized)
        "workspace", "workspace_label",  # additive: sim/real workspace metadata
    }
    unknown = sorted(set(payload.keys()) - allowed_top)
    if unknown:
        raise ReportImportError(f"Unknown top-level keys: {unknown}")
    if payload.get("schema_version") != SCHEMA_VERSION:
        raise ReportImportError(f"Unsupported schema_version: {payload.get('schema_version')} (expected {SCHEMA_VERSION})")
    if payload.get("report_type") != "s5g_rms_experiment_report":
        raise ReportImportError("Unsupported report_type.")
    repro = payload.get("reproducibility")
    if not isinstance(repro, dict):
        raise ReportImportError("reproducibility must be an object.")
    # check for secrets accidentally present
    secrets = _secret_values()
    text = json.dumps(payload, default=str)
    if _contains_secret_text(text, secrets):
        raise ReportImportError("Import rejected: payload appears to contain sensitive secret-like content.")
    return payload


def import_report_json(raw: str | bytes) -> Dict[str, Any]:
    if isinstance(raw, bytes):
        if len(raw) > MAX_IMPORT_BYTES:
            raise ReportImportError(f"Import file too large ({len(raw)} bytes). Max {MAX_IMPORT_BYTES}.")
        try:
            raw = raw.decode("utf-8")
        except Exception as e:
            raise ReportImportError(f"Invalid UTF-8 JSON: {e}")
    if len(raw.encode("utf-8")) > MAX_IMPORT_BYTES:
        raise ReportImportError("Import JSON too large.")
    try:
        payload = json.loads(raw)
    except Exception as e:
        raise ReportImportError(f"Malformed JSON: {e}")
    payload = validate_import_payload(payload)
    payload["imported"] = True
    payload["imported_at"] = _now_iso()
    return payload
