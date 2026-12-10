# HelioStack Governance

## Mission & Licensing Permanence

`HelioStack` is public digital infrastructure for deterministic, local-first solar PV, thermal CFD, and battery storage engineering. All code, benchmarks, and documentation are permanently governed under pure inbound=outbound **GNU Affero General Public License v3.0 or later (`AGPL-3.0-or-later`)** with **no Contributor License Agreement (CLA)** and **no proprietary dual-licensing**.

## Current Phase (`v0.3.x` – `v0.4.x`): Founding Maintainer

During initial architecture stabilization and `v1.0` milestone delivery, **Tae-Hyung Kim (`@ttthkim-hue`)** serves as Founding Maintainer with responsibility for `main` branch merges, security releases, PyPI/Zenodo publications, and roadmap stewardship. All design decisions, benchmarks, and milestone reviews are conducted openly in public GitHub issues and pull requests.

## Post-`v0.4` Transition to Community Maintainership

To eliminate single-maintainer risk and grow an independent open-energy community, `HelioStack` transitions to a **Core Maintainer Team** model after `v0.4`:
1. **Committer Eligibility:** Any contributor with sustained, high-quality contributions (at least 3 merged non-trivial PRs across physics, OpenFOAM, storage LP, or web/packaging) may be nominated to Core Maintainer status.
2. **Consensus & Lazy Consensus:** Routine PRs require 1 maintainer approval and passing deterministic offline CI. Architectural or breaking schema changes require a public RFC issue open for at least 7 days with lazy consensus (no unresolved technical objections).
3. **Bus-Factor Mitigation:** Upon adding a second Core Maintainer, release-signing keys, PyPI Trusted Publisher permissions, and GitHub repository admin access will be shared across at least 2 independent maintainers, supported by automated GitHub Actions release workflows (`publish-pypi.yml`), `RO-Crate 1.1` reproducible manifests, and archival Zenodo Concept DOI snapshots (`10.5281/zenodo.24491739`).
