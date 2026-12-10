# HelioStack — Open-Source Engineering Roadmap (`v0.3.3` -> `v1.0`)

`HelioStack` (`AGPL-3.0-or-later`) is an open-source Python, OpenFOAM, and open-standards solar PV + storage engineering workbench built to provide deterministic, cryptographically reproducible alternatives to closed commercial software (`PVsyst`, `PV*SOL`, `HOMER Pro`, `HelioScope`).

## Design Principles

- **100% Deterministic CPU Execution:** Zero generative AI or opaque SaaS APIs at simulation runtime.
- **Open Standards & Provenance:** Couples EU PVGIS v5.3, Copernicus GLO-30 DEM, upstream `pvlib-python`, reproducible OpenFOAM 14 CFD cases, sparse `HiGHS` LP dispatch, and `RO-Crate 1.1` + `SHA-256` verification bundles.
- **Local Data Sovereignty:** Runs offline via Python CLI or directly client-side in the browser (`docs/index.html`) with zero third-party CDNs or backend lock-in.

## Engineering Scope: Verified Baseline (`v0.3.3`) vs. Planned Milestones (`v1.0`)

| Workstream | Current Verified Baseline (`v0.3.3`, `AGPL-3.0`) | Planned Open-Source Deliverable (`v1.0`, `AGPL-3.0`) |
| :--- | :--- | :--- |
| **M1 — 3D Geometry & Electrical Stringing** | Vectorized 3D ray-box obstacles + 36-azimuth Copernicus DEM horizon & diffuse SVF | Arbitrary CAD roof/terrain obstacles (`glTF`/`OBJ`), cell/string bypass-diode partial-shading `I-V` solver, single-axis backtracking tracker |
| **M2 — OpenFOAM 3D CHT Baseline** | 2D tilted single-module steady RANS (`5,910` cells) + Churchill-Chu convective surrogate + OpenFOAM 14 smoke CI | Full 3D multi-row turbulent Conjugate Heat Transfer (`chtMultiRegion`) OpenFOAM 14 baseline + outdoor field validation across core topologies (`BIPV` + `Agri-PV/FPV`) |
| **M3 — Reproducible CHT Atlas & Field Suite** | Cached 2D thermal surrogate + Cyprus PHAETHON & US PVDAQ #2107 offline tests | Reproducible OCI-containerized 3D CHT parameter atlas + automated open-DOI field regression test suite |
| **M4 — Storage, Grid & Bankability** | 1-year deterministic HiGHS curtailment-recovery LP + `4.4%` P90 | 25-year probabilistic Monte-Carlo bankability (`P50`/`P90`/`P99`), `LiFePO4` calendar/cycle SEI aging & European `ENTSO-E`/DE/NL negative-price MILP controller |
| **M5 — Local-First Distribution & Audits** | Local Python CLI + zero-CDN offline browser workbench (`docs/index.html`) | Hardened offline `RO-Crate 1.1` verifier & lightweight web viewer, `PyPI`/`Debian`/`Nix` packaging, third-party security, licensing & WCAG 2.1 AA accessibility audits |

> **Future Phase 2 Horizon (Post-`v1.0`):** Full client-side `Pyodide` WebAssembly solver port and community-hosted `.PAN`/`.OND` schema registry are intentionally scoped as a follow-up phase so `v1.0` stays lean, verifiable, and reproducible.
