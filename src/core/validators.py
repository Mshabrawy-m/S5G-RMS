"""Validation helpers for S5G-RMS domain objects.

Validators return a list of clear, actionable error messages.
Use `validate_or_raise` to raise ValidationError when issues exist.
"""
from __future__ import annotations

from typing import List

from src.core.exceptions import ValidationError
from src.core.schemas import Cell, Network, NetworkSlice, SliceSLA


def validate_or_raise(errors: List[str]) -> None:
    """Raise ValidationError if any errors are present."""
    if errors:
        raise ValidationError(errors)


def validate_slice_sla(sla: SliceSLA, slice_label: str = "slice") -> List[str]:
    errors: List[str] = []
    if sla.min_prbs < 0:
        errors.append(f"{slice_label}: min_prbs must be a non-negative integer (got {sla.min_prbs}).")
    if sla.max_prbs < 0:
        errors.append(f"{slice_label}: max_prbs must be a non-negative integer (got {sla.max_prbs}).")
    if sla.min_prbs > sla.max_prbs:
        errors.append(
            f"{slice_label}: min_prbs ({sla.min_prbs}) must be <= max_prbs ({sla.max_prbs})."
        )
    if sla.target_throughput_mbps < 0:
        errors.append(f"{slice_label}: target_throughput_mbps must be non-negative.")
    if sla.max_latency_ms <= 0:
        errors.append(f"{slice_label}: max_latency_ms must be positive.")
    if not (0 <= sla.max_packet_loss_pct <= 100):
        errors.append(f"{slice_label}: max_packet_loss_pct must be between 0 and 100.")
    if sla.priority_weight <= 0:
        errors.append(f"{slice_label}: priority_weight must be positive.")
    return errors


def validate_slice(slice_obj: NetworkSlice, cell_label: str = "cell") -> List[str]:
    label = f"{cell_label}/{slice_obj.slice_id}"
    errors: List[str] = []
    if not slice_obj.slice_id:
        errors.append(f"{label}: slice_id must not be empty.")
    if not slice_obj.name:
        errors.append(f"{label}: name must not be empty.")
    if slice_obj.active_devices < 0:
        errors.append(f"{label}: active_devices must be a non-negative integer (got {slice_obj.active_devices}).")
    if slice_obj.allocated_prbs < 0:
        errors.append(f"{label}: allocated_prbs must be a non-negative integer (got {slice_obj.allocated_prbs}).")
    errors.extend(validate_slice_sla(slice_obj.sla, label))
    return errors


def validate_cell(cell: Cell) -> List[str]:
    errors: List[str] = []
    label = f"cell {cell.cell_id or '<missing-id>'}"
    if not cell.cell_id:
        errors.append("Cell: cell_id must not be empty.")
    if not cell.name:
        errors.append(f"{label}: name must not be empty.")
    if cell.total_prbs <= 0:
        errors.append(f"{label}: total_prbs must be a positive integer (got {cell.total_prbs}).")
    if not cell.slices:
        errors.append(f"{label}: must contain at least one slice.")
        return errors

    seen_ids = set()
    sum_min = 0
    for sl in cell.slices:
        if sl.slice_id in seen_ids:
            errors.append(f"{label}: duplicate slice_id '{sl.slice_id}'.")
        seen_ids.add(sl.slice_id)
        errors.extend(validate_slice(sl, label))
        sum_min += max(sl.sla.min_prbs, 0)
        if sl.sla.max_prbs > cell.total_prbs:
            errors.append(
                f"{label}/{sl.slice_id}: max_prbs ({sl.sla.max_prbs}) exceeds cell total_prbs ({cell.total_prbs})."
            )
        if sl.allocated_prbs > cell.total_prbs:
            errors.append(
                f"{label}/{sl.slice_id}: allocated_prbs ({sl.allocated_prbs}) exceeds cell total_prbs ({cell.total_prbs})."
            )

    if sum_min > cell.total_prbs:
        errors.append(
            f"{label}: sum of slice min_prbs ({sum_min}) exceeds cell total_prbs ({cell.total_prbs}). "
            "Reduce minimums or increase cell capacity."
        )

    total_allocated = sum(sl.allocated_prbs for sl in cell.slices)
    if total_allocated > cell.total_prbs:
        errors.append(
            f"{label}: total allocated_prbs across slices ({total_allocated}) exceeds cell total_prbs ({cell.total_prbs})."
        )
    return errors


def validate_network(network: Network) -> List[str]:
    errors: List[str] = []
    if not network.network_id:
        errors.append("Network: network_id must not be empty.")
    if not network.name:
        errors.append("Network: name must not be empty.")
    if not network.cells:
        errors.append("Network: must contain at least one cell.")
        return errors
    seen = set()
    for cell in network.cells:
        if cell.cell_id in seen:
            errors.append(f"Network: duplicate cell_id '{cell.cell_id}'.")
        seen.add(cell.cell_id)
        errors.extend(validate_cell(cell))
    return errors


# --- Simulation config (SimConfig/draft) validation ---

def validate_sim_config_dict(cfg: dict, *, max_cells: int = 20, max_steps: int = 1000,
                             max_bytes: int = 200_000) -> List[str]:
    """Validate a SimConfig-like dict (JSON-friendly). Actionable errors, no mutation."""
    errors: List[str] = []
    if not isinstance(cfg, dict):
        return ["Configuration must be a JSON object (key/value map)."]

    allowed_top = {
        "schema_version", "seed", "steps", "noise_sigma", "cells", "events",
        "util_warning", "latency_warning_frac",
        # optional real-data mode metadata (additive; default simulated)
        "data_source", "data_source_label",
    }
    unknown = sorted(set(cfg.keys()) - allowed_top)
    if unknown:
        errors.append(f"Unknown top-level keys: {unknown}. Remove them (allowed: {sorted(allowed_top)}).")

    schema_version = cfg.get("schema_version", 1)
    if schema_version != 1:
        errors.append(f"schema_version must be 1 (got {schema_version!r}).")

    # seed
    seed = cfg.get("seed", 42)
    if not isinstance(seed, int) or isinstance(seed, bool):
        errors.append(f"seed must be an integer (got {type(seed).__name__}). Use e.g. 42.")

    # steps
    steps = cfg.get("steps", 48)
    if not isinstance(steps, int) or isinstance(steps, bool):
        errors.append(f"steps must be an integer (got {type(steps).__name__}).")
    elif not (1 <= steps <= max_steps):
        errors.append(f"steps must be within 1..{max_steps} (got {steps}). Reduce steps for the safe hosted demo limit.")

    noise = cfg.get("noise_sigma", 0.05)
    if not isinstance(noise, (int, float)) or isinstance(noise, bool):
        errors.append(f"noise_sigma must be a number (got {type(noise).__name__}).")
    elif noise < 0:
        errors.append(f"noise_sigma must be >= 0 (got {noise}).")

    # optional real-data source metadata (additive)
    ds = cfg.get("data_source", "simulated")
    if not isinstance(ds, str) or ds not in {"simulated", "user_provided"}:
        errors.append("data_source must be 'simulated' or 'user_provided'.")
    dsl = cfg.get("data_source_label", "Synthetic traffic generator")
    if not isinstance(dsl, str) or len(dsl.strip()) == 0 or len(dsl) > 200:
        errors.append("data_source_label must be a non-empty string (max 200 chars).")

    cells = cfg.get("cells")
    if not isinstance(cells, list) or not cells:
        errors.append("cells must be a non-empty list of cell objects.")
        return errors
    if len(cells) > max_cells:
        errors.append(f"Too many cells ({len(cells)}). Maximum allowed is {max_cells}; reduce cell count.")

    seen_cell_ids = set()
    allowed_cell = {"cell_id", "total_prb", "slices", "idle_energy", "energy_per_prb"}
    allowed_slice = {
        "slice_type", "base_demand_mbps", "eta_mbps_per_prb", "min_prb", "max_prb",
        "latency_target_ms", "throughput_target_mbps", "base_latency_ms", "congestion_k",
        "priority", "devices", "pattern", "pattern_params",
    }
    allowed_patterns = {"constant", "periodic", "growth", "burst"}
    allowed_slice_types = {"eMBB", "URLLC", "mMTC"}

    for i, cell in enumerate(cells):
        label = f"cells[{i}]"
        if not isinstance(cell, dict):
            errors.append(f"{label} must be an object.")
            continue
        unknown_c = sorted(set(cell.keys()) - allowed_cell)
        if unknown_c:
            errors.append(f"{label} has unknown keys {unknown_c}. Remove them.")
        cid = cell.get("cell_id")
        if not isinstance(cid, str) or not cid.strip():
            errors.append(f"{label}.cell_id must be a non-empty string.")
            cid = f"<cell-{i}>"
        if cid in seen_cell_ids:
            errors.append(f"{label}.cell_id '{cid}' is duplicated. Cell IDs must be unique.")
        seen_cell_ids.add(cid)
        total_prb = cell.get("total_prb")
        if not isinstance(total_prb, int) or isinstance(total_prb, bool):
            errors.append(f"{cid}.total_prb must be an integer (got {type(total_prb).__name__}).")
        elif total_prb <= 0:
            errors.append(f"{cid}.total_prb must be a positive integer (got {total_prb}). Increase total_prb.")
        slices = cell.get("slices")
        if not isinstance(slices, list) or not slices:
            errors.append(f"{cid}.slices must be a non-empty list.")
            continue
        seen_types = set()
        sum_min = 0
        for j, sl in enumerate(slices):
            slabel = f"{cid}.slices[{j}]"
            if not isinstance(sl, dict):
                errors.append(f"{slabel} must be an object.")
                continue
            unknown_s = sorted(set(sl.keys()) - allowed_slice)
            if unknown_s:
                errors.append(f"{slabel} has unknown keys {unknown_s}. Remove them.")
            stype = sl.get("slice_type")
            if stype not in allowed_slice_types:
                errors.append(f"{slabel}.slice_type must be one of {sorted(allowed_slice_types)} (got {stype!r}).")
            if stype in seen_types:
                errors.append(f"{cid}: duplicate slice_type '{stype}'. Each slice type may appear once per cell.")
            seen_types.add(stype)
            # numeric checks
            for name in ("base_demand_mbps", "eta_mbps_per_prb", "latency_target_ms", "throughput_target_mbps", "base_latency_ms", "congestion_k", "priority"):
                v = sl.get(name)
                if not isinstance(v, (int, float)) or isinstance(v, bool):
                    errors.append(f"{slabel}.{name} must be a number.")
                elif name in ("eta_mbps_per_prb", "latency_target_ms", "priority") and v <= 0:
                    errors.append(f"{slabel}.{name} must be > 0 (got {v}).")
                elif v < 0:
                    errors.append(f"{slabel}.{name} must be >= 0 (got {v}).")
            for name in ("min_prb", "max_prb", "devices"):
                v = sl.get(name)
                if not isinstance(v, int) or isinstance(v, bool):
                    errors.append(f"{slabel}.{name} must be an integer (got {type(v).__name__}).")
                elif v < 0:
                    errors.append(f"{slabel}.{name} must be a non-negative integer (got {v}).")
            min_prb = sl.get("min_prb")
            max_prb = sl.get("max_prb")
            if isinstance(min_prb, int) and isinstance(max_prb, int):
                if min_prb > max_prb:
                    errors.append(f"{slabel}: min_prb ({min_prb}) must be <= max_prb ({max_prb}).")
                sum_min += max(min_prb, 0)
                if isinstance(total_prb, int) and max_prb > total_prb:
                    errors.append(f"{slabel}.max_prb ({max_prb}) exceeds {cid}.total_prb ({total_prb}).")
            pattern = sl.get("pattern", "constant")
            if pattern not in allowed_patterns:
                errors.append(f"{slabel}.pattern must be one of {sorted(allowed_patterns)} (got {pattern!r}).")
            pp = sl.get("pattern_params", {})
            if not isinstance(pp, dict):
                errors.append(f"{slabel}.pattern_params must be an object.")
        if isinstance(total_prb, int) and sum_min > total_prb:
            errors.append(
                f"{cid}: sum of slice min_prbs ({sum_min}) exceeds cell total_prb ({total_prb}). "
                f"Reduce minimums or increase total_prb (infeasible)."
            )

    # events (optional)
    events = cfg.get("events", [])
    if not isinstance(events, list):
        errors.append("events must be a list.")
    else:
        allowed_ev = {"start", "duration", "multiplier", "cell_id", "slice_type"}
        for k, ev in enumerate(events):
            if not isinstance(ev, dict):
                errors.append(f"events[{k}] must be an object.")
                continue
            unknown_e = sorted(set(ev.keys()) - allowed_ev)
            if unknown_e:
                errors.append(f"events[{k}] has unknown keys {unknown_e}.")
            start = ev.get("start"); dur = ev.get("duration"); mult = ev.get("multiplier")
            if not isinstance(start, int) or isinstance(start, bool) or start < 0:
                errors.append(f"events[{k}].start must be a non-negative integer.")
            if not isinstance(dur, int) or isinstance(dur, bool) or dur <= 0:
                errors.append(f"events[{k}].duration must be a positive integer.")
            if not isinstance(mult, (int, float)) or isinstance(mult, bool) or mult <= 0:
                errors.append(f"events[{k}].multiplier must be a positive number.")
    return errors


def validate_sim_config(cfg) -> List[str]:
    """Validate a SimConfig object and return actionable errors (does not raise)."""
    errors: List[str] = []
    try:
        cells = cfg.cells
    except Exception:
        return ["Invalid SimConfig object."]
    seen = set()
    total_steps = getattr(cfg, "steps", None)
    if not isinstance(total_steps, int) or not (1 <= total_steps <= 1000):
        errors.append(f"steps must be within 1..1000 (got {total_steps}).")
    if not isinstance(getattr(cfg, "seed", None), int):
        errors.append("seed must be an integer.")
    for cell in cells:
        cid = cell.cell_id
        if cid in seen:
            errors.append(f"Duplicate cell_id '{cid}'.")
        seen.add(cid)
        if cell.total_prb <= 0:
            errors.append(f"{cid}.total_prb must be positive (got {cell.total_prb}).")
        sum_min = sum(s.min_prb for s in cell.slices)
        if sum_min > cell.total_prb:
            errors.append(
                f"{cid}: sum of slice min_prbs ({sum_min}) exceeds total_prb ({cell.total_prb}). "
                "Reduce minimums or increase total_prb."
            )
        types = set()
        for s in cell.slices:
            if s.slice_type in types:
                errors.append(f"{cid}: duplicate slice_type '{s.slice_type}'.")
            types.add(s.slice_type)
            if s.min_prb < 0 or s.max_prb < s.min_prb:
                errors.append(f"{cid}/{s.slice_type}: min_prb must be <= max_prb and non-negative.")
            if s.max_prb > cell.total_prb:
                errors.append(f"{cid}/{s.slice_type}: max_prb ({s.max_prb}) exceeds cell total_prb ({cell.total_prb}).")
            if s.devices < 0:
                errors.append(f"{cid}/{s.slice_type}: devices must be a non-negative integer.")
            if s.base_demand_mbps < 0:
                errors.append(f"{cid}/{s.slice_type}: base_demand_mbps must be >= 0.")
    return errors
