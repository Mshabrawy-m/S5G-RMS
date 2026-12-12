"""Tests for rule-based congestion/SLA detector."""
from __future__ import annotations

import pandas as pd

from src.config.settings import AppSettings
from src.ml.congestion_detector import detect_congestion_alerts, detect_rule_based_alerts


def _row(**kw):
    base = {
        "step": 0, "cell_id": "C01", "slice_type": "eMBB",
        "demand_mbps": 50.0, "served_mbps": 50.0, "allocated_prb": 40,
        "utilization": 0.5, "latency_ms": 10.0, "sla_status": "Healthy",
    }
    base.update(kw)
    return base


def test_utilization_warning_boundary():
    s = AppSettings(util_warning_pct=75.0, util_critical_pct=90.0)
    df = pd.DataFrame([_row(utilization=0.75)])
    alerts = detect_rule_based_alerts(df, settings=s)
    assert any(a.rule_name == "utilization_warning" and a.severity == "Warning" and a.detection_type == "rule-based" for a in alerts)
    assert not any(a.rule_name == "utilization_critical" for a in alerts)


def test_utilization_critical_boundary():
    s = AppSettings(util_warning_pct=75.0, util_critical_pct=90.0)
    df = pd.DataFrame([_row(utilization=0.90)])
    alerts = detect_rule_based_alerts(df, settings=s)
    assert any(a.rule_name == "utilization_critical" and a.severity == "Critical" for a in alerts)


def test_latency_sla_warning_vs_violation():
    s = AppSettings(sla_latency_warning_ratio=0.85)
    targets = {("C01", "eMBB"): {"latency_target_ms": 100.0, "throughput_target_mbps": 10.0}}
    warn_df = pd.DataFrame([_row(latency_ms=90.0, demand_mbps=5, served_mbps=5)])
    viol_df = pd.DataFrame([_row(latency_ms=101.0, demand_mbps=5, served_mbps=5)])
    warn_alerts = detect_rule_based_alerts(warn_df, targets=targets, settings=s)
    viol_alerts = detect_rule_based_alerts(viol_df, targets=targets, settings=s)
    assert any(a.rule_name == "latency_sla_warning" and a.severity == "Warning" for a in warn_alerts)
    assert not any(a.rule_name == "latency_sla_violation" for a in warn_alerts)
    assert any(a.rule_name == "latency_sla_violation" and a.severity == "Critical" for a in viol_alerts)


def test_throughput_sla_violation():
    targets = {("C01", "eMBB"): {"latency_target_ms": 100.0, "throughput_target_mbps": 50.0}}
    df = pd.DataFrame([_row(demand_mbps=60.0, served_mbps=30.0, latency_ms=10.0)])
    alerts = detect_rule_based_alerts(df, targets=targets)
    assert any(a.rule_name == "throughput_sla_violation" and a.severity == "Critical" for a in alerts)


def test_ml_insufficient_history_fallback():
    s = AppSettings(anomaly_min_history_rows=30)
    df = pd.DataFrame([_row(step=i) for i in range(5)])
    res = detect_congestion_alerts(df, include_ml=True, settings=s)
    assert res["ml_anomaly_alerts"] == []
    assert "insufficient history" in str(res["ml_status"]).lower()
    # rule-based still present when conditions met
    assert isinstance(res["rule_based_alerts"], list)


def test_ml_detection_labels_when_enough_history():
    s = AppSettings(anomaly_min_history_rows=10)
    # enough rows, mostly normal with one extreme outlier
    rows = []
    for i in range(20):
        rows.append(_row(step=i, utilization=0.4, latency_ms=10.0, demand_mbps=50, served_mbps=50))
    rows.append(_row(step=21, utilization=0.99, latency_ms=900.0, demand_mbps=500, served_mbps=10, unserved_mbps=490))
    df = pd.DataFrame(rows)
    res = detect_congestion_alerts(df, include_ml=True, settings=s)
    # status should indicate ran or unavailable; either is acceptable depending on sklearn
    status = str(res["ml_status"]).lower()
    assert ("ran" in status) or ("unavailable" in status)
    for a in res["ml_anomaly_alerts"]:
        assert a.detection_type == "ml-anomaly"
