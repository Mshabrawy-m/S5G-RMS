"""Script-only external-validity path checks for Dataset_02 NR 2100."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import benchmark_real_forecast as bench  # noqa: E402
import compare_forecast_benchmarks as compare  # noqa: E402
import prepare_dataset02_nr2100_sample as prep  # noqa: E402


def _fixture_chunk(n_cells: int = 10) -> pd.DataFrame:
    rows = []
    base = pd.Timestamp("2023-10-06T21:45:00Z")
    for i in range(n_cells):
        cell = f"Site {100 + i}|S1"
        for step in range(6):
            rows.append(
                {
                    "Base station": f"Site {100 + i}",
                    "Sector": "1",
                    "Timestamp": base + pd.Timedelta(minutes=15 * step),
                    "5G data volume DL": 10.0 + step + i,
                    "5G RB utilization": 0.5,
                }
            )
    return pd.DataFrame(rows)


def test_prep_requires_license_and_prints_exact_download_command(capsys: pytest.CaptureFixture[str]) -> None:
    rc = prep.main(["--zip", str(ROOT / "data" / "cache" / "Dataset_02.zip")])
    out = capsys.readouterr().out
    assert rc == 2
    assert "CC BY 4.0" in out
    assert "curl.exe" in out
    assert "zenodo.org/api/records/17815388/files/Dataset_02.zip/content" in out


def test_prep_streamed_sample_is_capped_at_eight_sectors() -> None:
    sample, meta = prep.build_sample_streamed([_fixture_chunk()], max_sectors=8, days=14)
    assert sample["cell_id_site_sector"].nunique() <= 8
    assert meta["cells"] <= 8
    assert meta["rows"] == len(sample)


def _sample_csv(tmp_path: Path) -> tuple[Path, Path, str]:
    csv = tmp_path / "sample.csv"
    csv.write_text(
        "Timestamp,cell_id_site_sector,5G data volume DL\n"
        "2023-10-06T21:45:00Z,Site 1|S1,10\n"
        "2023-10-06T22:00:00Z,Site 1|S1,12\n",
        encoding="utf-8",
        newline="\n",
    )
    sha = hashlib.sha256(csv.read_bytes()).hexdigest()
    prov = tmp_path / "provenance.json"
    prov.write_text(json.dumps({"sample_sha256": sha, "dataset_name": "Dataset_02 NR 2100"}), encoding="utf-8")
    return csv, prov, sha


def test_second_dataset_loader_requires_license_and_exact_sha(tmp_path: Path) -> None:
    csv, prov, _ = _sample_csv(tmp_path)
    with pytest.raises(ValueError, match="--accept-license"):
        bench.load_csv_with_provenance(str(csv), str(prov))
    recorded, loaded_prov, _ = bench.load_csv_with_provenance(
        str(csv), str(prov), accept_license=True
    )
    assert set(["step", "cell_id", "slice_type", "demand_mbps"]) <= set(recorded.columns)
    assert loaded_prov["dataset_name"] == "Dataset_02 NR 2100"
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"sample_sha256": "0" * 64}), encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256 does not match"):
        bench.load_csv_with_provenance(str(csv), str(bad), accept_license=True)


def test_compare_reports_not_evaluated_and_ranking(tmp_path: Path) -> None:
    out = tmp_path / "compare.md"
    compare.main(["--second", str(tmp_path / "missing.json"), "--output-md", str(out)])
    assert "NOT EVALUATED" in out.read_text(encoding="utf-8")

    def payload(wapes: dict[str, float]) -> dict:
        return {
            "models": [
                {"model": m, "status": "ok", "WAPE_%": v}
                for m, v in wapes.items()
            ]
        }

    base = tmp_path / "base.json"
    second = tmp_path / "second.json"
    base.write_text(json.dumps(payload({"last_value": 10.0, "random_forest": 12.0})), encoding="utf-8")
    second.write_text(json.dumps(payload({"last_value": 11.0, "random_forest": 13.0})), encoding="utf-8")
    compare.main(["--baseline", str(base), "--second", str(second), "--output-md", str(out)])
    text = out.read_text(encoding="utf-8")
    assert "Ranking holds exactly: **yes**" in text
    assert "Mean WAPE delta: **+1.000 pp**" in text
