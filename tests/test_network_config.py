"""Tests for Network Configuration (Slice: config/presets/validation/JSON/page)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.config.config_io import export_config, export_config_json, import_config_dict, import_config_json
from src.config.presets import PRESETS, get_preset, list_presets, scenario_f_infeasible_draft
from src.core.exceptions import ValidationError
from src.core.validators import validate_sim_config_dict
from src.simulation.models import SimConfig
from src.simulation.presets import balanced_config

ROOT = Path(__file__).resolve().parents[1]


def _run_page() -> AppTest:
    at = AppTest.from_file(str(ROOT / "pages/02_Network_Configuration.py"), default_timeout=60)
    at.run()
    return at


def test_preset_determinism_same_seed():
    for key in ["small_network", "urban_high_demand", "iot_dense", "critical_services", "mixed_traffic",
                "scenario_a", "scenario_b", "scenario_c", "scenario_d", "scenario_e"]:
        p = get_preset(key)
        a = p.builder(42, 48)
        b = p.builder(42, 48)
        assert export_config(a) == export_config(b)
        assert a.seed == 42 and a.steps == 48


def test_preset_list_contains_blueprint_five_and_a_to_e():
    keys = set(PRESETS.keys())
    for k in ["small_network", "urban_high_demand", "iot_dense", "critical_services", "mixed_traffic"]:
        assert k in keys
    for k in ["scenario_a", "scenario_b", "scenario_c", "scenario_d", "scenario_e"]:
        assert k in keys
    assert len(list_presets()) == 10


def test_blueprint_demo_scenarios_a_to_e_selectable():
    from src.services.simulation_service import PRESET_BUILDERS

    for label in [
        "Scenario A - Balanced Network",
        "Scenario B - eMBB Traffic Surge",
        "Scenario C - URLLC Protection",
        "Scenario D - Massive IoT Growth",
        "Scenario E - Multi-Cell Hotspot",
    ]:
        assert label in PRESET_BUILDERS
        network, cfg = PRESET_BUILDERS[label](42, 48)
        assert network is None
        assert cfg is not None and cfg.seed == 42 and cfg.steps == 48


def test_validate_sim_config_dict_valid():
    cfg = balanced_config(seed=42, steps=48)
    data = export_config(cfg)
    errors = validate_sim_config_dict(data, max_cells=20, max_steps=1000)
    assert errors == []


@pytest.mark.parametrize("mutate,expected_fragment", [
    (lambda d: d.__setitem__("steps", 0), "steps must be within"),
    (lambda d: d.__setitem__("steps", 9999), "steps must be within"),
    (lambda d: d.__setitem__("seed", "x"), "seed must be an integer"),
    (lambda d: d.__setitem__("cells", []), "cells must be a non-empty list"),
    (lambda d: d.__setitem__("noise_sigma", -1), "noise_sigma must be >= 0"),
])
def test_validate_sim_config_dict_invalid_top_level(mutate, expected_fragment):
    data = export_config(balanced_config())
    mutate(data)
    errors = validate_sim_config_dict(data, max_cells=20, max_steps=1000)
    assert any(expected_fragment in e for e in errors)


def test_validate_rejects_unknown_top_level_key():
    data = export_config(balanced_config())
    data["rogue"] = True
    errors = validate_sim_config_dict(data)
    assert any("Unknown top-level keys" in e for e in errors)


def test_validate_rejects_duplicate_cell_and_bad_prb():
    data = export_config(balanced_config())
    data["cells"][1]["cell_id"] = data["cells"][0]["cell_id"]
    errors = validate_sim_config_dict(data)
    assert any("duplicated" in e.lower() for e in errors)

    data2 = export_config(balanced_config())
    data2["cells"][0]["total_prb"] = 0
    errors2 = validate_sim_config_dict(data2)
    assert any("total_prb must be a positive integer" in e for e in errors2)


def test_validate_rejects_min_greater_than_max_negative_devices_bad_pattern():
    data = export_config(balanced_config())
    sl = data["cells"][0]["slices"][0]
    sl["min_prb"] = 50
    sl["max_prb"] = 10
    sl["devices"] = -1
    sl["pattern"] = "weird"
    errors = validate_sim_config_dict(data)
    joined = "\n".join(errors)
    assert "min_prb" in joined and "max_prb" in joined
    assert "devices must be a non-negative integer" in joined
    assert "pattern must be one of" in joined


def test_validate_rejects_sum_min_exceeds_budget_infeasible():
    data = scenario_f_infeasible_draft()
    errors = validate_sim_config_dict(data)
    assert any("sum of slice min_prbs" in e and "infeasible" in e.lower() for e in errors)


def test_json_round_trip_equality():
    cfg = balanced_config(seed=7, steps=33)
    text = export_config_json(cfg)
    cfg2 = import_config_json(text)
    assert export_config(cfg2) == export_config(cfg)
    assert isinstance(cfg2, SimConfig)


def test_import_rejects_malformed_oversized_unknown_keys():
    with pytest.raises(ValidationError) as e:
        import_config_json("{not json")
    assert any("Malformed JSON" in msg for msg in e.value.errors)

    with pytest.raises(ValidationError) as e2:
        import_config_json("[]")
    assert any("single object" in msg for msg in e2.value.errors)

    bad = export_config(balanced_config())
    bad["extra"] = 1
    with pytest.raises(ValidationError) as e3:
        import_config_dict(bad)
    assert any("Unknown top-level keys" in msg for msg in e3.value.errors)

    huge = json.dumps({"schema_version": 1, "cells": [], "pad": "x" * 210_000})
    with pytest.raises(ValidationError) as e4:
        import_config_json(huge)
    assert any("too large" in msg.lower() for msg in e4.value.errors)


def test_infeasible_config_refused_with_clear_message():
    bad = scenario_f_infeasible_draft()
    with pytest.raises(ValidationError) as e:
        import_config_dict(bad)
    assert any("sum of slice min_prbs" in msg for msg in e.value.errors)


def test_app_page_select_preset_create_and_state_loaded():
    at = _run_page()
    assert not at.exception
    # select Scenario A preset
    at.selectbox[0].select("scenario_a").run()
    assert not at.exception
    # click Load preset into form
    load_btn = [b for b in at.button if "Load preset into form" in (b.label or "")]
    assert load_btn
    load_btn[0].click().run()
    assert not at.exception
    # confirm and create
    # checkbox exists (history may be empty so default true) but ensure checked
    if len(at.checkbox) > 0:
        at.checkbox[0].check().run()
    create_btn = [b for b in at.button if "Create scenario from draft" in (b.label or "")]
    assert create_btn
    create_btn[0].click().run()
    assert not at.exception
    # scenario loaded
    assert at.session_state["simulator"] is not None
    assert "sim_config" in at.session_state
    assert at.session_state["scenario_name"]


def test_app_page_invalid_input_shows_error():
    at = _run_page()
    assert not at.exception
    # load Scenario F (infeasible) into draft
    f_btn = [b for b in at.button if "Load Scenario F" in (b.label or "")]
    assert f_btn
    f_btn[0].click().run()
    assert not at.exception
    # should show validation errors
    assert len(at.error) > 0
    # try to create without fixing - confirm then click create
    if len(at.checkbox) > 0:
        at.checkbox[0].check().run()
    create_btn = [b for b in at.button if "Create scenario from draft" in (b.label or "")]
    create_btn[0].click().run()
    assert not at.exception
    # still shows error and no simulator loaded from this invalid draft
    assert len(at.error) > 0


def test_app_page_create_blocked_without_confirmation_when_history_exists():
    at = _run_page()
    assert not at.exception
    # create a valid scenario first
    if len(at.checkbox) > 0:
        at.checkbox[0].check().run()
    create_btn = [b for b in at.button if "Create scenario from draft" in (b.label or "")]
    create_btn[0].click().run()
    assert not at.exception
    assert at.session_state["simulator"] is not None
    # run some steps to create history
    # load it manually through service in state
    sim = at.session_state["simulator"]
    sim.run(5)
    at.session_state["sim_history_df"] = sim.history_df()
    # reload page with existing state
    at2 = AppTest.from_file(str(ROOT / "pages/02_Network_Configuration.py"), default_timeout=60)
    for k, v in at.session_state.items():
        at2.session_state[k] = v
    at2.run()
    assert not at2.exception
    # uncheck confirmation
    if len(at2.checkbox) > 0:
        at2.checkbox[0].uncheck().run()
    create_btn2 = [b for b in at2.button if "Create scenario from draft" in (b.label or "")]
    create_btn2[0].click().run()
    assert not at2.exception
    # should show confirmation error
    assert any("Confirmation required" in str(e.value) for e in at2.error)
    # history should still be present (not cleared)
    assert not at2.session_state["sim_history_df"].empty
