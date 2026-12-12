"""Seeded, random-access traffic generator: same seed => same demand."""
from __future__ import annotations

import math

import numpy as np

from .models import SimConfig


def _pattern_multiplier(pattern: str, p: dict, t: int, rng) -> float:
    if pattern == "periodic":
        return 1 + p.get("amplitude", 0.4) * math.sin(2 * math.pi * t / p.get("period", 24))
    if pattern == "growth":
        return 1 + p.get("rate", 0.01) * t
    if pattern == "burst":
        return p.get("factor", 2.0) if rng.random() < p.get("probability", 0.1) else 1.0
    return 1.0


class TrafficGenerator:
    def __init__(self, cfg: SimConfig):
        self.cfg = cfg

    def demand(self, cell_idx: int, slice_idx: int, t: int) -> float:
        cell = self.cfg.cells[cell_idx]
        sp = cell.slices[slice_idx]
        rng = np.random.default_rng([self.cfg.seed, cell_idx, slice_idx, t])
        d = sp.base_demand_mbps * _pattern_multiplier(sp.pattern, sp.pattern_params, t, rng)
        d *= 1 + rng.normal(0.0, self.cfg.noise_sigma)
        for ev in self.cfg.events:
            if (ev.start <= t < ev.start + ev.duration
                    and ev.cell_id in (None, cell.cell_id)
                    and ev.slice_type in (None, sp.slice_type)):
                d *= ev.multiplier
        return max(0.0, d)
