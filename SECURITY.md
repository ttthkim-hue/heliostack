# Security Policy

## Supported Versions

Security fixes are applied to the latest minor release on `main`:

| Version | Supported |
| :--- | :---: |
| `0.3.x` | Yes |
| `< 0.3.0` | No |

## Threat Model (Deterministic Offline Workbench)

`HelioStack` executes 100% locally on CPU or client-side in the browser with zero runtime telemetry, no authentication backend, and no runtime generative AI calls. Primary security boundaries are:
- **Untrusted Input Parsing:** Malformed `.PAN`, `.OND`, ESRI `.asc` DEM, JSON, or future `glTF`/`OBJ` files causing parser crashes, path traversal, or resource exhaustion.
- **Supply Chain & Reproducibility:** Tampered fixtures, dependency vulnerabilities (`numpy`, `scipy`, `pandas`, `pvlib`, `requests`), or compromised `RO-Crate 1.1` / `SHA-256` verification manifests.
- **Local Web Preview (`heliostack serve`):** Binding scope and static file serving strictly confined to the specified directory.

## Reporting a Vulnerability

Please report suspected security vulnerabilities privately rather than opening a public issue:
- **GitHub Security Advisories (preferred):** Submit a private report via the repository's **Security -> Advisories -> Report a vulnerability** page (`https://github.com/ttthkim-hue/heliostack/security/advisories/new`).
- **Email:** `ttthkim@gmail.com` with subject `[HelioStack Security] <short summary>`.

Reports will be acknowledged within **72 hours**, with a triage assessment and remediation timeline provided within **7 days**. Coordinated disclosure follows fix publication and a tagged PyPI/Zenodo release.
