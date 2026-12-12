"""Data loading helpers for user-provided CSVs (simulation tool)."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List

import pandas as pd

from src.data.csv_validator import ValidationResult


@dataclass
class LoadedDataset:
    name: str
    source: str
    limitations: str
    dataframe: pd.DataFrame
    row_count: int
    columns: List[str] = field(default_factory=list)

    @property
    def is_user_provided(self) -> bool:
        return True


def load_validated_csv(
    validation: ValidationResult,
    *,
    name: str = "User-provided CSV",
    source: str = "",
    limitations: str = "",
) -> LoadedDataset:
    """Convert a validated CSV into a LoadedDataset.

    Never assumes real operator data. Source and limitations must be declared by the user.
    """
    if not validation.ok or validation.dataframe is None:
        raise ValueError("Cannot load dataset: CSV validation did not pass.")
    src = source.strip() or "User-provided (source not specified)"
    lim = limitations.strip() or "Limitations not specified by user; treat as unverified/simulated input."
    df = validation.dataframe.copy()
    return LoadedDataset(
        name=name.strip() or "User-provided CSV",
        source=src,
        limitations=lim,
        dataframe=df,
        row_count=len(df),
        columns=list(df.columns),
    )
