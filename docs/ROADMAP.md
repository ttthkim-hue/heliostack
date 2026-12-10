# HelioStack — Open-Source Engineering Roadmap (`v0.3.5` -> `v1.0` Phase 1)

`HelioStack` (`AGPL-3.0-or-later`) is a local-first, cryptographically reproducible scientific computing stack (`RO-Crate 1.1` + `SHA-256` + pinned OCI containers + zero-CDN offline web/CLI execution) built to free solar PV and battery storage (`BESS`) engineering from closed commercial silos (`PVsyst`, `PV*SOL`, `HOMER Pro`, `HelioScope`). European negative electricity price curtailment benchmarks (`DE-LU`, `NL`, `ES`, `BE`) serve as the canonical open reference workload proving end-to-end deterministic auditability on standard laptops.

## Design Principles

- **100% Deterministic CPU Execution:** Zero generative AI or opaque SaaS APIs at simulation runtime.
- **Open Standards & Provenance:** Couples `RO-Crate 1.1` + `SHA-256` verification bundles, pinned OCI containers, EU PVGIS v5.3, Copernicus GLO-30 DEM, upstream `pvlib-python`, and sparse `HiGHS` LP/MILP dispatch.
- **Local Data Sovereignty:** Runs offline via Python CLI or client-side in the browser (`docs/index.html`) with zero backend telemetry and zero external font CDNs (eliminating all remaining optional third-party script CDNs in Phase 1 M2).

## Phase 1 Core Scope (`v0.4` -> `v1.0`, Focused 7-Month Roadmap)

Phase 1 concentrates strictly on lightweight, verifiable Open Internet Stack commons building blocks:

| Workstream | Current Verified Baseline (`v0.3.5`, `AGPL-3.0`) | Phase 1 Deliverable (`v1.0`, `AGPL-3.0`) | Objective Pass/Fail Verification Gate |
| :--- | :--- | :--- | :--- |
| **M1 — RO-Crate 1.1 & OCI Reproducibility** | Basic `RO-Crate 1.1` JSON-LD + `SHA-256` manifest generation in local CLI | Hardened `RO-Crate 1.1` packaging engine, pinned OCI/Docker deterministic runner (fixed seeds & locked dependencies), automated cross-host hash validator | Independent runs across Linux/macOS/Windows OCI produce byte-identical `ro-crate-metadata.json` and matching `SHA-256` manifest (`pytest` + `rocrate` validator exit 0) |
| **M2 — Local-First Offline CLI & Web Runner** | Local Python CLI + zero-backend, zero-font-CDN browser workbench (`docs/index.html`) | 100% air-gapped zero-CDN offline web & CLI runner (all JS/WebGL assets self-hosted, 0 external network requests), end-to-end offline test suite, WCAG 2.1 AA baseline (aligned with independent accessibility/REUSE review) | Automated network-blocked headless browser & CLI suite records `0` external HTTP requests and passes WCAG 2.1 AA automated + keyboard navigation checks |
| **M3 — European Negative-Price & Curtailment MILP Reference Workload** | 8,760-hr HiGHS export-cap curtailment-recovery LP (`<10^-6 kW` conservation) + pinned 24-hr `CC BY 4.0` `DE-LU`/`NL` fixture | Full European negative day-ahead price & zero-export curtailment HiGHS MILP verifier benchmarked on pinned `CC BY 4.0` open historical datasets (`DE-LU`, `NL`, `ES`, `BE` via SMARD / Energy-Charts) | Offline `pytest` verifies energy balance `<10^-6 kW`, zero negative-price export under zero-feed-in tariff rules, and deterministic `RO-Crate 1.1` hashes across all 4 bidding zones |
| **M4 — Core Interoperability (`pvlib` + `PyPSA`) & Open Exchange Schema** | Standalone `.PAN`/`.OND` validation, `pvlib ModelChain` parity tests & draft MWEs (`examples/eu_interop_rfc/`) | Production bidirectional adapters for **`pvlib`** and **`PyPSA`**, **`oemof.solph`-compatible** open tabular exchange schema specification, automated cross-benchmark CI suite, and compatibility patches driven by external European user feedback | Round-trip CI tests (`HelioStack <-> pvlib`, `HelioStack <-> PyPSA`, `oemof-datapackage` schema validator) pass offline with `>=85%` branch coverage and tagged `v1.0.0` release |

## Phase 2 Optional / Deferred Research Track (Post-`v1.0`)

To keep Phase 1 lean, verifiable, and immediately usable on standard hardware, heavy 3D geometry and fluid-thermal simulation extensions are explicitly deferred to Phase 2:

- **Optional Thermal CFD Extension (Maintained Baseline):** The existing 2D `OpenFOAM 14` tilted-PV thermal surrogate and containerized smoke CI (`.github/workflows/openfoam-ci.yml`) remain maintained as an optional research extension; full 3D multi-row turbulent Conjugate Heat Transfer (`chtMultiRegion`) and OCI 3D CHT parameter atlases are deferred to Phase 2.
- **3D CAD & Full Browser WASM:** Arbitrary 3D CAD obstacle import (`glTF`/`OBJ`), cell/string bypass-diode partial-shading `I-V` solvers, 25-year probabilistic Monte-Carlo / `LiFePO4` SEI aging extensions, and full client-side `Pyodide` WebAssembly porting are scoped for Phase 2.
