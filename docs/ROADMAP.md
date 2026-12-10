# HelioStack — Open-Source Engineering Roadmap (`v0.3.5` -> `v1.0` Phase 1)

`HelioStack` (`AGPL-3.0-or-later`) is a local-first, deterministic open-source solar PV & battery energy storage (`BESS`) engineering workbench built to provide cryptographically reproducible (`RO-Crate 1.1` + `SHA-256`) alternatives to closed commercial silos (`PVsyst`, `PV*SOL`, `HOMER Pro`, `HelioScope`).

## Design Principles

- **100% Deterministic CPU Execution:** Zero generative AI or opaque SaaS APIs at simulation runtime.
- **Open Standards & Provenance:** Couples EU PVGIS v5.3, Copernicus GLO-30 DEM, upstream `pvlib-python`, sparse `HiGHS` LP/MILP dispatch, and `RO-Crate 1.1` + `SHA-256` verification bundles.
- **Local Data Sovereignty:** Runs offline via Python CLI or client-side in the browser (`docs/index.html`) with zero backend telemetry and zero external font CDNs (eliminating all remaining optional third-party script CDNs in Phase 1 M2).

## Phase 1 Core Scope (`v0.4` -> `v1.0`, Focused 7-Month Roadmap)

Phase 1 concentrates strictly on lightweight, reproducible Open Internet Stack building blocks that individual researchers, citizen energy communities, and small European installers can run offline on standard laptops:

| Workstream | Current Verified Baseline (`v0.3.5`, `AGPL-3.0`) | Phase 1 Deliverable (`v1.0`, `AGPL-3.0`) |
| :--- | :--- | :--- |
| **M1 — RO-Crate 1.1 & OCI Reproducibility** | Basic `RO-Crate 1.1` JSON-LD + `SHA-256` manifest generation in local CLI | Hardened `RO-Crate 1.1` packaging engine, pinned OCI/Docker deterministic runner (fixed seeds & locked dependencies), automated schema & cross-host byte-identical hash validator |
| **M2 — Local-First Offline CLI & Web Runner** | Local Python CLI + zero-backend, zero-font-CDN browser workbench (`docs/index.html`) | 100% air-gapped zero-CDN offline web & CLI runner (all assets self-hosted, 0 external network calls), end-to-end offline test suite, and WCAG 2.1 AA baseline accessibility |
| **M3 — European Negative-Price & Curtailment MILP** | 1-year deterministic HiGHS export-cap curtailment-recovery LP (`<10^-6 kW` conservation) | European negative day-ahead price & zero-export curtailment MILP verification module benchmarked on pinned `CC BY 4.0` open historical datasets (`DE-LU`, `NL`, `ES`, `BE` via Bundesnetzagentur SMARD / Fraunhofer ISE Energy-Charts) |
| **M4 — Open Energy Interoperability & External Validation** | Standalone `.PAN`/`.OND` validation & `pvlib ModelChain` parity tests | Thin bidirectional data adapters for `pvlib`, `PyPSA`, and `oemof` workflows (round-trip automated tests), external European tester reproducibility verification, and clean open packaging |

## Phase 2 Optional / Deferred Research Track (Post-`v1.0`)

To keep Phase 1 lean, verifiable, and immediately usable on standard hardware, heavy 3D geometry and fluid-thermal simulation extensions are explicitly deferred to Phase 2:

- **Optional Thermal CFD Extension (Maintained Baseline):** The existing 2D `OpenFOAM 14` tilted-PV thermal surrogate and containerized smoke CI (`.github/workflows/openfoam-ci.yml`) remain maintained as an optional research extension; full 3D multi-row turbulent Conjugate Heat Transfer (`chtMultiRegion`) and OCI 3D CHT parameter atlases are deferred to Phase 2.
- **3D CAD & Full Browser WASM:** Arbitrary 3D CAD obstacle import (`glTF`/`OBJ`), cell/string bypass-diode partial-shading `I-V` solvers, 25-year probabilistic Monte-Carlo / `LiFePO4` SEI aging extensions, and full client-side `Pyodide` WebAssembly porting are scoped for Phase 2.
