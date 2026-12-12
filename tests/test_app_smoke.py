"""Streamlit AppTest smoke tests.

Loads the app entry and each page to ensure no exceptions.
"""
from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def _run(path: str) -> AppTest:
    at = AppTest.from_file(str(ROOT / path), default_timeout=30)
    at.run()
    return at


def test_app_entry_loads():
    at = _run("app.py")
    assert not at.exception


def test_home_page_loads():
    at = _run("pages/01_Home.py")
    assert not at.exception


def test_network_configuration_page_loads():
    at = _run("pages/02_Network_Configuration.py")
    assert not at.exception


def test_network_slicing_page_loads():
    at = _run("pages/03_Network_Slicing.py")
    assert not at.exception


def test_traffic_analytics_page_loads():
    at = _run("pages/04_Traffic_Analytics.py")
    assert not at.exception


def test_prediction_page_loads():
    at = _run("pages/05_Prediction.py")
    assert not at.exception


def test_resource_optimization_page_loads():
    at = _run("pages/06_Resource_Optimization.py")
    assert not at.exception


def test_agentic_ai_center_page_loads():
    at = _run("pages/07_Agentic_AI_Center.py")
    assert not at.exception


def test_simulation_lab_page_loads():
    at = _run("pages/08_Simulation_Lab.py")
    assert not at.exception


def test_reports_page_loads():
    at = _run("pages/09_Reports.py")
    assert not at.exception


def test_about_help_page_loads():
    at = _run("pages/10_About_Help.py")
    assert not at.exception
