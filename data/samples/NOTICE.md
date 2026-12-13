# Bundled sample notice (CC BY 4.0)

This folder contains a **small deterministic subset** derived from the public Zenodo
record below. It is bundled for offline/demo use in S5G-RMS.

## Source (cite both)

- Data Descriptor: Lehoczky P., Turcsany M., Krajcovicova L., Zatroch F., Kajan M., Galinski M.
  Performance Management Counters from Live 5G, 4G and 2G Radio Access Network. Scientific Data (2026).
  https://doi.org/10.1038/s41597-026-07723-0
- Dataset: Zenodo record 17815388, version v1. https://doi.org/10.5281/zenodo.17815388
- License: Creative Commons Attribution 4.0 International (CC BY 4.0) - https://creativecommons.org/licenses/by/4.0/

## What changed (modified subset)

- Selected a deterministic subset of sectors and a contiguous time window from
  `Dataset_01.zip` / `Dataset_01_NR_1800.csv`.
- Kept only columns needed for S5G-RMS demand replay mapping: Base station, Sector, Timestamp, 5G data volume DL, 5G RB utilization plus derived `cell_id_site_sector`.
- Anonymised identifiers (Base station / Sector) are preserved as provided in the source; no de-anonymisation attempted.
- Timestamps kept as UTC.
- No synthetic traffic values were added. Rows were not imputed.

## Honest use statement

This is **recorded demand input only** for a software simulation. It is **not** a live
network feed and **not** real operator control. Latency/SLA/PRB capacity/KPIs in S5G-RMS
remain modeled.

If you redistribute this sample, keep this notice and the citations/license.
