"""Compare forecast rankings/WAPE between two offline benchmark JSON files.

Script-only and report-only: it does not modify the app. If the second-dataset
result is absent, it prints the exact preparation/benchmark commands and reports
the comparison as NOT EVALUATED (no invented numbers).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]

PREP_COMMAND = (
    "python scripts/prepare_dataset02_nr2100_sample.py --accept-license"
)
BENCH_COMMAND = (
    "python scripts/benchmark_real_forecast.py "
    "--csv data/samples/zenodo17815388_dataset02_nr2100_sample.csv "
    "--provenance data/samples/DATASET02_PROVENANCE.json --accept-license "
    "--output docs/dataset02_results.json"
)


def _models(path: Path) -> Dict[str, float]:
    data = json.loads(path.read_text(encoding="utf-8"))
    out: Dict[str, float] = {}
    for row in data.get("models") or []:
        if not isinstance(row, dict) or row.get("status") not in {"ok", "partial"}:
            continue
        value = row.get("WAPE_%")
        if value is None:
            continue
        try:
            out[str(row.get("model"))] = float(value)
        except (TypeError, ValueError):
            continue
    return out


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}%"


def compare(
    baseline_path: Path,
    second_path: Path,
    *,
    wape_tolerance_pp: float,
) -> Dict[str, Any]:
    base = _models(baseline_path)
    second = _models(second_path)
    shared = sorted(set(base) & set(second))
    if not shared:
        return {
            "evaluated": False,
            "reason": "No shared models with a valid WAPE were found in both files.",
        }
    base_order = sorted(shared, key=lambda m: base[m])
    second_order = sorted(shared, key=lambda m: second[m])
    base_level = sum(base[m] for m in shared) / len(shared)
    second_level = sum(second[m] for m in shared) / len(shared)
    level_delta = second_level - base_level
    return {
        "evaluated": True,
        "baseline_file": str(baseline_path),
        "second_file": str(second_path),
        "shared_models": shared,
        "baseline_order": base_order,
        "second_order": second_order,
        "ranking_holds": base_order == second_order,
        "top_model_holds": bool(base_order and base_order[0] == second_order[0]),
        "baseline_mean_wape_pct": base_level,
        "second_mean_wape_pct": second_level,
        "wape_delta_pp": level_delta,
        "wape_tolerance_pp": float(wape_tolerance_pp),
        "wape_level_holds": abs(level_delta) <= float(wape_tolerance_pp),
        "rows": [
            {
                "model": m,
                "baseline_rank": base_order.index(m) + 1,
                "second_rank": second_order.index(m) + 1,
                "baseline_wape_pct": base[m],
                "second_wape_pct": second[m],
                "delta_pp": second[m] - base[m],
            }
            for m in shared
        ],
    }


def render_markdown(result: Dict[str, Any]) -> str:
    if not result.get("evaluated"):
        return "\n".join(
            [
                "# Forecast external validity: NOT EVALUATED",
                "",
                result.get("reason", "Second-dataset results are not available."),
                "",
                "Exact commands (script-only, after the user downloads and accepts CC BY 4.0):",
                "",
                "```powershell",
                PREP_COMMAND,
                BENCH_COMMAND,
                "```",
                "",
                "No numbers are reported until the second dataset is prepared and benchmarked.",
            ]
        )
    rows = [
        [
            r["model"],
            r["baseline_rank"],
            r["second_rank"],
            _fmt(r["baseline_wape_pct"]),
            _fmt(r["second_wape_pct"]),
            f"{r['delta_pp']:+.3f} pp",
        ]
        for r in result["rows"]
    ]
    table = [
        "| Model | Baseline rank | Dataset 02 rank | Baseline WAPE | Dataset 02 WAPE | Δ |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    table += ["| " + " | ".join(str(x) for x in row) + " |" for row in rows]
    return "\n".join(
        [
            "# Forecast external validity (Dataset_02 NR 2100)",
            "",
            f"Baseline: `{result['baseline_file']}` · Second: `{result['second_file']}`",
            "",
            "Ranking is by mean WAPE across shared models (lower is better). WAPE level uses the "
            f"unweighted mean over shared models; the ±{result['wape_tolerance_pp']:.1f} pp threshold "
            "is a reporting convention, not a statistical test.",
            "",
            *table,
            "",
            f"- Ranking holds exactly: **{'yes' if result['ranking_holds'] else 'no'}**",
            f"- Top model holds: **{'yes' if result['top_model_holds'] else 'no'}**",
            f"- Mean WAPE delta: **{result['wape_delta_pp']:+.3f} pp** "
            f"(level holds: **{'yes' if result['wape_level_holds'] else 'no'}**)",
            "",
            "Recorded demand from one operator; no live network. Forecast inputs are recorded counters; "
            "capacity/SLA remain modeled.",
        ]
    )


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--baseline", default=str(ROOT / "docs" / "results.json"))
    ap.add_argument("--second", default=str(ROOT / "docs" / "dataset02_results.json"))
    ap.add_argument("--wape-tolerance-pp", type=float, default=5.0)
    ap.add_argument("--output-md", default=str(ROOT / "docs" / "FORECAST_EXTERNAL_VALIDITY.md"))
    args = ap.parse_args(argv)

    baseline = Path(args.baseline).resolve()
    second = Path(args.second).resolve()
    if not second.exists():
        print("NOT EVALUATED: second-dataset benchmark is not present.")
        print(PREP_COMMAND)
        print(BENCH_COMMAND)
        out = Path(args.output_md).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_markdown({"evaluated": False, "reason": f"Missing {second}."}), encoding="utf-8")
        return 0
    if not baseline.exists():
        print(f"NOT EVALUATED: baseline benchmark is missing: {baseline}")
        return 0
    result = compare(baseline, second, wape_tolerance_pp=float(args.wape_tolerance_pp))
    out = Path(args.output_md).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_markdown(result) + "\n", encoding="utf-8")
    print(
        f"wrote {out.name}: evaluated={result['evaluated']} "
        f"ranking_holds={result.get('ranking_holds')} wape_delta_pp={result.get('wape_delta_pp')}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
