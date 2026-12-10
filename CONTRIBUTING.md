# Contributing to HelioStack (`AGPL-3.0-or-later`)

Thank you for helping strengthen open, reproducible photovoltaic and thermo-fluid engineering for citizens, researchers, graduate students, and open-energy labs.

## License, Governance & GenAI Policy
- **Pure Inbound=Outbound Open-Source License (No CLA):** All contributions are licensed exclusively under the **GNU Affero General Public License v3.0 or later ([`LICENSE`](./LICENSE))**. By submitting a pull request, you release your contribution under `AGPL-3.0-or-later` with no Contributor License Agreement (CLA) and no proprietary dual-licensing exceptions.
- **Maintainer Governance:** Official merges to `main`, release tags, and PyPI package publications (`publish-pypi.yml`) are currently managed by the founding maintainer (`Tae-Hyung Kim`), with a documented transition path to shared community maintainership post-`v0.4` (see [`GOVERNANCE.md`](./GOVERNANCE.md)).
- **Commons Reciprocity:** Research, academic, citizen, and commercial use is permanently free under `AGPL-3.0-or-later`. Networked hosted services running modified versions must provide corresponding source under `AGPL-3.0-or-later`.
- **Zero-GenAI Artifact Policy (`v0.4+`):** Starting from `v0.4.0` onward, pull requests must contain **0% generative AI-authored code, tests, fixtures, or documentation**. Read-only AI assistance (such as static diff review or debugging hints that are not copied into repository artifacts) is permitted if transparently disclosed in the pull request description. See [`AI_DISCLOSURE.md`](./AI_DISCLOSURE.md).

## Development Setup

```bash
git clone https://github.com/ttthkim-hue/heliostack.git
cd heliostack
pip install -e ".[dev]"
```

## Verification Before Opening a Pull Request

Every pull request must keep runtime execution **100% deterministic CPU** (`0%` generative AI calls at runtime) and pass all local checks:

```bash
ruff check src tests benchmarks openfoam
pytest --cov=heliostack
```

- Please include sanitized public fixtures or cite open DOIs when adding thermal, terrain, or telemetry validation cases.
- Use the issue templates under `.github/ISSUE_TEMPLATE/` for OpenFOAM 3D CHT benchmark requests and `.PAN`/`.OND`/DEM edge cases.
- All participants must follow our [`CODE_OF_CONDUCT.md`](./CODE_OF_CONDUCT.md).
