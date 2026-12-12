"""Congestion and SLA detection (deterministic, rule-based first).

No Streamlit imports. All outputs are labeled as simulation-derived.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from src.config.settings import AppSettings, get_settings


@dataclass(frozen=True)
class Alert:
    cell_id: str
    slice_type: str
    step: int
    severity: str  # Warning | Critical
    rule_name: str
    observed_value: float
    threshold: float
    message: str
    detection_type: str = "rule-based"  # rule-based | ml-anomaly


def _target_for(targets: Optional[Dict], cell_id: str, slice_type: str) -> Dict[str, float]:
    if not targets:
        return {}
    # targets can be keyed by (cell_id,slice_type) or slice_type
    if (cell_id, slice_type) in targets:
        return targets[(cell_id, slice_type)]
    if slice_type in targets:
        return targets[slice_type]
    return {}


def detect_rule_based_alerts(
    df: pd.DataFrame,
    *,
    targets: Optional[Dict] = None,
    settings: Optional[AppSettings] = None,
) -> List[Alert]:
    """Generate rule-based congestion/SLA alerts from simulation observations.

    Expected df columns (simulator history): step, cell_id, slice_type, demand_mbps,
    served_mbps, allocated_prb, utilization, latency_ms, sla_status.
    Targets (optional): mapping to dicts with latency_target_ms / throughput_target_mbps.
    """
    s = settings or get_settings()
    alerts: List[Alert] = []
    if df is None or df.empty:
        return alerts

    warn_util = float(s.util_warning_pct) / 100.0
    crit_util = float(s.util_critical_pct) / 100.0

    for _, row in df.iterrows():
        cell = str(row.get("cell_id", ""))
        sl = str(row.get("slice_type", ""))
        step = int(row.get("step", 0))
        util = float(row.get("utilization", 0.0))
        lat = float(row.get("latency_ms", 0.0))
        demand = float(row.get("demand_mbps", 0.0))
        served = float(row.get("served_mbps", 0.0))
        t = _target_for(targets, cell, sl)
        lat_target = float(t.get("latency_target_ms", np.nan))
        thr_target = float(t.get("throughput_target_mbps", np.nan))

        # Utilization rules
        if util >= crit_util:
            alerts.append(Alert(
                cell_id=cell, slice_type=sl, step=step, severity="Critical",
                rule_name="utilization_critical",
                observed_value=round(util * 100, 2), threshold=round(crit_util * 100, 2),
                message=f"{cell}/{sl} utilization is critical ({util*100:.1f}% >= {crit_util*100:.0f}% threshold).",
            ))
        elif util >= warn_util:
            alerts.append(Alert(
                cell_id=cell, slice_type=sl, step=step, severity="Warning",
                rule_name="utilization_warning",
                observed_value=round(util * 100, 2), threshold=round(warn_util * 100, 2),
                message=f"{cell}/{sl} utilization is elevated ({util*100:.1f}% >= {warn_util*100:.0f}% warning threshold).",
            ))

        # SLA latency rules
        if not np.isnan(lat_target) and lat_target > 0:
            if lat > lat_target:
                alerts.append(Alert(
                    cell_id=cell, slice_type=sl, step=step, severity="Critical",
                    rule_name="latency_sla_violation",
                    observed_value=round(lat, 3), threshold=round(lat_target, 3),
                    message=f"{cell}/{sl} latency violates target ({lat:.2f} ms > {lat_target:.2f} ms).",
                ))
            elif lat >= lat_target * float(s.sla_latency_warning_ratio):
                alerts.append(Alert(
                    cell_id=cell, slice_type=sl, step=step, severity="Warning",
                    rule_name="latency_sla_warning",
                    observed_value=round(lat, 3), threshold=round(lat_target * float(s.sla_latency_warning_ratio), 3),
                    message=f"{cell}/{sl} latency approaching target ({lat:.2f} ms, target {lat_target:.2f} ms).",
                ))

        # SLA throughput rules (only meaningful when there is demand/target)
        if not np.isnan(thr_target) and thr_target > 0 and demand > 0:
            required = min(thr_target, demand)
            if served < required - 1e-9:
                # violation: cannot meet required throughput
                # but avoid duplicate noise when utilization already critical and it's obvious; still report (explicit)
                alerts.append(Alert(
                    cell_id=cell, slice_type=sl, step=step, severity="Critical",
                    rule_name="throughput_sla_violation",
                    observed_value=round(served, 3), threshold=round(required, 3),
                    message=f"{cell}/{sl} served throughput below requirement ({served:.2f} < {required:.2f} Mbps).",
                ))
            elif served < required * 1.05:
                # near miss / warning zone
                alerts.append(Alert(
                    cell_id=cell, slice_type=sl, step=step, severity="Warning",
                    rule_name="throughput_sla_warning",
                    observed_value=round(served, 3), threshold=round(required, 3),
                    message=f"{cell}/{sl} served throughput near requirement ({served:.2f} Mbps, required {required:.2f} Mbps).",
                ))

    return alerts


def detect_ml_anomalies(
    df: pd.DataFrame,
    *,
    settings: Optional[AppSettings] = None,
) -> Tuple[List[Alert], str]:
    """Optional Isolation Forest anomaly detection.

    Returns (alerts, status_message). Uses rule-based fallback when history is insufficient
    or model cannot run.
    """
    s = settings or get_settings()
    if df is None or df.empty:
        return [], "ML anomaly detection skipped: no simulation history."
    if len(df) < int(s.anomaly_min_history_rows):
        return [], (
            f"ML anomaly detection fallback: insufficient history ({len(df)} rows < "
            f"{s.anomaly_min_history_rows} minimum). Rule-based alerts are shown."
        )
    try:
        from sklearn.ensemble import IsolationForest
    except Exception:
        return [], "ML anomaly detection unavailable (scikit-learn not installed). Rule-based alerts are shown."

    features = ["demand_mbps", "served_mbps", "utilization", "latency_ms", "packet_loss"]
    use = df[[c for c in features if c in df.columns]].copy().fillna(0.0)
    if use.empty:
        return [], "ML anomaly detection skipped: no numeric features available."

    model = IsolationForest(n_estimators=100, contamination=0.05, random_state=42)
    preds = model.fit_predict(use.values)
    scores = model.score_samples(use.values)
    alerts: List[Alert] = []
    for i, pred in enumerate(preds):
        if pred == -1:
            row = df.iloc[i]
            alerts.append(Alert(
                cell_id=str(row.get("cell_id", "")),
                slice_type=str(row.get("slice_type", "")),
                step=int(row.get("step", 0)),
                severity="Warning",
                rule_name="isolation_forest_anomaly",
                observed_value=round(float(scores[i]), 6),
                threshold=0.0,
                message=(
                    f"{row.get('cell_id')}/{row.get('slice_type')} step {int(row.get('step',0))}: "
                    "ML anomaly detected (Isolation Forest, simulation-derived)."
                ),
                detection_type="ml-anomaly",
            ))
    return alerts, f"ML anomaly detection ran (Isolation Forest) on {len(df)} rows."


def detect_congestion_alerts(
    df: pd.DataFrame,
    *,
    targets: Optional[Dict] = None,
    settings: Optional[AppSettings] = None,
    include_ml: bool = True,
) -> Dict[str, object]:
    """Return rule-based alerts, optional ML anomalies, and status metadata."""
    rule_alerts = detect_rule_based_alerts(df, targets=targets, settings=settings)
    ml_alerts: List[Alert] = []
    ml_status = "ML anomaly detection not requested."
    if include_ml:
        ml_alerts, ml_status = detect_ml_anomalies(df, settings=settings)
    return {
        "rule_based_alerts": rule_alerts,
        "ml_anomaly_alerts": ml_alerts,
        "ml_status": ml_status,
        "all_alerts": rule_alerts + ml_alerts,
    }


def alerts_to_dataframe(alerts: List[Alert]) -> pd.DataFrame:
    if not alerts:
        return pd.DataFrame(columns=[
            "step", "cell_id", "slice_type", "severity", "rule_name", "observed_value",
            "threshold", "detection_type", "message",
        ])
    return pd.DataFrame([a.__dict__ for a in alerts])
