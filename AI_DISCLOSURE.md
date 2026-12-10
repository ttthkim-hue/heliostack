# AI Usage & Transparency Disclosure (`HelioStack` v0.3.5)

This disclosure documents software engineering and runtime provenance practices transparently following open-science reproducibility standards.

## 1. Runtime Guarantee (0% Generative AI)
- `heliostack` (`src/heliostack/` and `docs/index.html`) executes **100% deterministically on CPU** using analytical photovoltaic physics (`pvlib`), vectorized 3D ray-box geometry (`numpy`), Copernicus DEM terrain horizon ray-casting, OpenFOAM 14 CFD-calibrated thermal balances, sparse linear programming (`scipy.optimize.linprog` via HiGHS), and cryptographic checksums (`RO-Crate 1.1` + `SHA-256`).
- Zero generative AI, LLMs, closed neural inference endpoints, or external paid APIs are called during validation, simulation, optimization, or audit generation.

## 2. Software Engineering Disclosure & `v0.4+` Zero-GenAI Commitment
- **Historical Early Baseline (`v0.1.0` to `v0.3.x`):** During initial scaffolding, physics regression verification, and QA sprints, AI coding assistance was used under human architecture design, physical model formulation, and line-by-line deterministic audit. Every physical equation, equipment parser guard, LP conservation constraint, OpenFOAM 14 `foamRun` CFD case (`checkMesh` clean, `5,910` cells), `pvlib ModelChain` parity check, US DOE / NREL PVDAQ #2107 check, and European Cyprus PHAETHON testbed check was executed and verified deterministically via `ruff`, `pytest --cov`, and `SHA-256` manifests.
- **Binding `v0.4+` Zero-GenAI Artifact Policy:** Effective from `v0.4.0` onward across all future roadmap milestones (`M1–M4`), `HelioStack` enforces **0% generative AI artifact generation** (zero LLM-generated code, tests, OpenFOAM cases, or documentation). Any AI tool use is strictly limited to **read-only review** (such as auditing diffs or checking edge cases without generating committed artifacts).
- **Commit-Log & Licensing Permanence:** All `v0.4+` commits and pull requests are authored directly by human maintainers/contributors with transparent commit histories, deterministic offline CI verification, and pure inbound=outbound `AGPL-3.0-or-later` licensing (no CLA, no proprietary dual-licensing).

## 3. Open Data Provenance & Attribution
- **Solar & Horizon Weather:** European Commission **PVGIS v5.3** (`SARAH3`, `ERA5`, `printhorizon`, `PVcalc`) and **Copernicus GLO-30 DEM** via Open-Meteo Elevation API.
- **US Utility Telemetry:** Public **US DOE / NREL PVDAQ #2107** (`OEDI`) 2024 hourly data.
- **European Field Telemetry:** University of Cyprus **PHAETHON CoE** outdoor testbed 1-year dataset (`CC-BY-4.0`, DOI: `10.5281/zenodo.10816826`).
- **European Day-Ahead Negative Electricity Prices:** Bundesnetzagentur **SMARD.de** / Fraunhofer ISE **Energy-Charts API** (`2024-05-12` 24-hour `DE-LU` and `NL` stress fixture, `CC BY 4.0`, `https://creativecommons.org/licenses/by/4.0/`).
- Zero proprietary commercial vendor files or confidential institutional data are included.

## 4. Independence & Data Separation
- HelioStack is an independent, non-commercial personal open-source project built solely on publicly available datasets and open-source software, containing zero proprietary vendor files or confidential institutional data.
