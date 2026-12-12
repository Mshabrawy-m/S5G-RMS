"""SimConfig JSON export/import (strict, safe).

- JSON only (no pickle/object serialization).
- Schema versioned.
- Unknown keys rejected.
- Size limit enforced.
- No secrets.
"""
from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any, Dict, Tuple

from src.core.exceptions import ValidationError
from src.core.validators import validate_sim_config_dict
from src.simulation.models import CellSpec, SimConfig, SliceSpec, TrafficEvent

SCHEMA_VERSION = 1
MAX_CONFIG_BYTES = 200_000


def _json_safe(obj: Any) -> Any:
    # dataclasses/tuples -> JSON-safe primitives
    if isinstance(obj, dict):
        return {str(k): _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_safe(v) for v in obj]
    if isinstance(obj, (str, int, float, bool)) or obj is None:
        return obj
    # numpy scalars etc.
    if hasattr(obj, "item"):
        return obj.item()
    return str(obj)


def export_config(cfg: SimConfig) -> Dict[str, Any]:
    """Export SimConfig to a JSON-safe dict with schema version."""
    raw = asdict(cfg)
    raw["schema_version"] = SCHEMA_VERSION
    # normalize tuples -> lists for JSON
    data = _json_safe(raw)
    # ensure no secrets keys accidentally included
    for forbidden in ("api_key", "secret", "token", "password", "GROQ_API_KEY"):
        if forbidden in str(data):
            # defensive; should never happen
            raise ValidationError([f"Export blocked: forbidden secret-like field '{forbidden}' detected."])
    return data


def export_config_json(cfg: SimConfig, *, indent: int = 2) -> str:
    return json.dumps(export_config(cfg), indent=indent, ensure_ascii=False)


def _validate_size(text: str) -> None:
    size = len(text.encode("utf-8"))
    if size > MAX_CONFIG_BYTES:
        raise ValidationError([
            f"Config JSON is too large ({size} bytes). Maximum allowed is {MAX_CONFIG_BYTES} bytes. "
            "Reduce cell/step count or remove extra data."
        ])


def import_config_dict(data: Dict[str, Any], *, max_cells: int = 20, max_steps: int = 1000) -> SimConfig:
    """Validate and build SimConfig from dict. Never accepts unknown keys."""
    errors = validate_sim_config_dict(data, max_cells=max_cells, max_steps=max_steps, max_bytes=MAX_CONFIG_BYTES)
    if errors:
        raise ValidationError(errors)

    cells = []
    for c in data["cells"]:
        slices = []
        for s in c["slices"]:
            slices.append(SliceSpec(
                slice_type=s["slice_type"],
                base_demand_mbps=float(s["base_demand_mbps"]),
                eta_mbps_per_prb=float(s["eta_mbps_per_prb"]),
                min_prb=int(s["min_prb"]),
                max_prb=int(s["max_prb"]),
                latency_target_ms=float(s["latency_target_ms"]),
                throughput_target_mbps=float(s["throughput_target_mbps"]),
                base_latency_ms=float(s["base_latency_ms"]),
                congestion_k=float(s["congestion_k"]),
                priority=float(s.get("priority", 1.0)),
                devices=int(s.get("devices", 0)),
                pattern=str(s.get("pattern", "constant")),
                pattern_params=dict(s.get("pattern_params", {})),
            ))
        cells.append(CellSpec(
            cell_id=str(c["cell_id"]),
            total_prb=int(c["total_prb"]),
            slices=tuple(slices),
            idle_energy=float(c.get("idle_energy", 10.0)),
            energy_per_prb=float(c.get("energy_per_prb", 0.5)),
        ))
    events = []
    for e in data.get("events", []) or []:
        events.append(TrafficEvent(
            start=int(e["start"]),
            duration=int(e["duration"]),
            multiplier=float(e["multiplier"]),
            cell_id=e.get("cell_id"),
            slice_type=e.get("slice_type"),
        ))

    try:
        cfg = SimConfig(
            cells=tuple(cells),
            seed=int(data.get("seed", 42)),
            steps=int(data.get("steps", 48)),
            noise_sigma=float(data.get("noise_sigma", 0.05)),
            events=tuple(events),
            util_warning=float(data.get("util_warning", 0.85)),
            latency_warning_frac=float(data.get("latency_warning_frac", 0.8)),
            data_source=str(data.get("data_source", "simulated")),
            data_source_label=str(data.get("data_source_label", "Synthetic traffic generator")),
        )
    except Exception as e:
        # Map model errors to actionable validation
        raise ValidationError([f"Invalid configuration: {e}"])

    return cfg


def import_config_json(text: str, *, max_cells: int = 20, max_steps: int = 1000) -> SimConfig:
    """Parse JSON text and build SimConfig. Rejects malformed/oversized/unknown-key configs."""
    if not isinstance(text, str):
        raise ValidationError(["Config import expects JSON text."])
    _validate_size(text)
    try:
        data = json.loads(text)
    except Exception as e:
        raise ValidationError([f"Malformed JSON: {e}. Provide a valid JSON object exported by this app."])
    if not isinstance(data, dict):
        raise ValidationError(["Config JSON must be a single object (not a list/scalar)."])
    # reject obvious pickle/unsafe markers
    raw_lower = text.lower()
    if "pickle" in raw_lower or "__reduce__" in raw_lower:
        raise ValidationError(["Unsafe serialized content detected. Only plain JSON config is allowed."])
    return import_config_dict(data, max_cells=max_cells, max_steps=max_steps)
