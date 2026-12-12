"""Deterministic allocation validator (Blueprint §9.3).

No Streamlit imports. No LLM. Returns exact reasons.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from src.simulation.models import CellSpec, SimConfig
from src.simulation.simulator import check_allocation


@dataclass
class ValidationReport:
    ok: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    checked_cells: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "errors": list(self.errors),
            "warnings": list(self.warnings),
            "checked_cells": list(self.checked_cells),
        }


def _is_int_value(x: object) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def validate_cell_allocation(
    cell: CellSpec,
    alloc: Dict[str, object],
    *,
    previous_alloc: Optional[Dict[str, int]] = None,
    max_change_per_slice: Optional[int] = None,
    reserved_urllc_prbs: int = 0,
    selected_cell_id: Optional[str] = None,
) -> ValidationReport:
    """Validate a single cell allocation against hard constraints (§9.3)."""
    errors: List[str] = []
    warnings: List[str] = []

    # Selected cell / belongs-to check
    if selected_cell_id is not None and cell.cell_id != selected_cell_id:
        errors.append(
            f"Allocation target mismatch: validator expected cell '{selected_cell_id}' but got '{cell.cell_id}'."
        )

    if not isinstance(alloc, dict):
        return ValidationReport(False, [f"{cell.cell_id}: allocation must be a dict of slice_type -> integer PRBs."])

    # Unexpected keys / missing keys
    expected = {s.slice_type for s in cell.slices}
    got = set(alloc.keys())
    unexpected = sorted(got - expected)
    missing = sorted(expected - got)
    if unexpected:
        errors.append(f"{cell.cell_id}: unexpected slice keys: {unexpected}. Expected only {sorted(expected)}.")
    if missing:
        errors.append(f"{cell.cell_id}: missing slice keys: {missing}. All expected slices must be present.")
    if errors:
        return ValidationReport(False, errors=errors, warnings=warnings, checked_cells=[cell.cell_id])

    # Numeric/non-negative/integer checks (explicit)
    for s in cell.slices:
        v = alloc[s.slice_type]
        if not _is_int_value(v):
            errors.append(f"{cell.cell_id}/{s.slice_type}: PRB value must be an integer (got {v!r}).")
            continue
        if v < 0:
            errors.append(f"{cell.cell_id}/{s.slice_type}: PRB value must be non-negative (got {v}).")

    if errors:
        return ValidationReport(False, errors=errors, warnings=warnings, checked_cells=[cell.cell_id])

    # Reuse simulator hard-constraint check (min/max/budget/exact keys)
    base_errors = check_allocation(cell, {k: int(v) for k, v in alloc.items()})
    for e in base_errors:
        errors.append(f"{cell.cell_id}: {e}")

    # Reserved URLLC PRBs (optional extra constraint)
    if reserved_urllc_prbs < 0:
        errors.append(f"{cell.cell_id}: reserved_urllc_prbs must be >= 0 (got {reserved_urllc_prbs}).")
    elif reserved_urllc_prbs > 0:
        urllc = next((s for s in cell.slices if s.slice_type == "URLLC"), None)
        if urllc is None:
            warnings.append(f"{cell.cell_id}: reserved_urllc_prbs set but no URLLC slice exists; reservation ignored.")
        else:
            x_urllc = int(alloc["URLLC"])
            if x_urllc < reserved_urllc_prbs:
                errors.append(
                    f"{cell.cell_id}/URLLC: reserved URLLC PRBs require >= {reserved_urllc_prbs}, got {x_urllc}."
                )
            if reserved_urllc_prbs > cell.total_prb:
                errors.append(
                    f"{cell.cell_id}: reserved_urllc_prbs ({reserved_urllc_prbs}) exceeds cell budget ({cell.total_prb})."
                )

    # Max change per interval (optional)
    if max_change_per_slice is not None:
        if not _is_int_value(max_change_per_slice) or max_change_per_slice < 0:
            errors.append(f"{cell.cell_id}: max_change_per_slice must be a non-negative integer.")
        elif previous_alloc is None:
            warnings.append(f"{cell.cell_id}: max_change_per_slice set but no previous allocation provided; skipped.")
        else:
            for s in cell.slices:
                if s.slice_type not in previous_alloc:
                    errors.append(f"{cell.cell_id}: previous allocation missing slice '{s.slice_type}' for change-limit check.")
                    continue
                prev = previous_alloc[s.slice_type]
                if not _is_int_value(prev):
                    errors.append(f"{cell.cell_id}: previous allocation for '{s.slice_type}' must be integer.")
                    continue
                delta = abs(int(alloc[s.slice_type]) - int(prev))
                if delta > max_change_per_slice:
                    errors.append(
                        f"{cell.cell_id}/{s.slice_type}: change {delta} PRBs exceeds max_change_per_slice={max_change_per_slice} "
                        f"(previous={prev}, proposed={int(alloc[s.slice_type])})."
                    )

    # Belongs to active scenario/cell consistency is checked by caller against config.
    return ValidationReport(ok=len(errors) == 0, errors=errors, warnings=warnings, checked_cells=[cell.cell_id])


def validate_allocation_for_config(
    cfg: SimConfig,
    allocation_by_cell: Dict[str, Dict[str, object]],
    *,
    cell_ids: Optional[List[str]] = None,
    previous_allocations: Optional[Dict[str, Dict[str, int]]] = None,
    max_change_per_slice: Optional[int] = None,
    reserved_urllc_prbs: int = 0,
) -> ValidationReport:
    """Validate allocation(s) against an active SimConfig (§9.3)."""
    errors: List[str] = []
    warnings: List[str] = []
    checked: List[str] = []

    if not isinstance(allocation_by_cell, dict):
        return ValidationReport(False, ["allocation_by_cell must be a dict of cell_id -> allocation."])

    selected = cell_ids or [c.cell_id for c in cfg.cells]
    cfg_ids = {c.cell_id for c in cfg.cells}
    # cell belongs to selected cell and active scenario
    for cid in selected:
        if cid not in cfg_ids:
            errors.append(f"Selected cell '{cid}' does not exist in the active scenario.")
    for cid in allocation_by_cell.keys():
        if cid not in cfg_ids:
            errors.append(f"Allocation contains unknown cell '{cid}' not present in active scenario.")
    if errors:
        return ValidationReport(False, errors=errors, warnings=warnings)

    for cid in selected:
        cell = next(c for c in cfg.cells if c.cell_id == cid)
        if cid not in allocation_by_cell:
            errors.append(f"Missing allocation for selected cell '{cid}'.")
            continue
        prev = (previous_allocations or {}).get(cid)
        rep = validate_cell_allocation(
            cell,
            allocation_by_cell[cid],
            previous_alloc=prev,
            max_change_per_slice=max_change_per_slice,
            reserved_urllc_prbs=reserved_urllc_prbs,
            selected_cell_id=cid,
        )
        checked.extend(rep.checked_cells)
        errors.extend(rep.errors)
        warnings.extend(rep.warnings)

    # no unexpected keys at top level beyond known cells is already handled; also ensure no extra cells when selecting subset? 
    extra = sorted(set(allocation_by_cell.keys()) - set(selected))
    if extra:
        errors.append(f"Allocation contains cells not selected for this operation: {extra}.")

    return ValidationReport(ok=len(errors) == 0, errors=errors, warnings=warnings, checked_cells=checked)
