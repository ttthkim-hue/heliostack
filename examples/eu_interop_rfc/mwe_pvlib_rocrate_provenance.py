"""MWE 3: Draft pvlib -> RO-Crate 1.1 deterministic provenance manifest (offline)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

FIXTURE = (
    Path(__file__).resolve().parents[2]
    / "fixtures"
    / "market"
    / "eu_negative_price_20240512_ccby4.json"
)


def build_pvlib_rocrate_summary() -> dict[str, object]:
    raw_bytes = FIXTURE.read_bytes()
    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    return {
        "@context": "https://w3id.org/ro/crate/1.1/context",
        "conformsTo": {"@id": "https://w3id.org/ro/crate/1.1"},
        "engine": "heliostack",
        "pv_physics_adapter": {
            "upstream": "pvlib-python",
            "transposition_model": "perez",
            "temperature_model": "sapm_open_rack_glass_glass",
            "dc_model": "desoto_single_diode",
        },
        "pinned_inputs": [
            {
                "path": "fixtures/market/eu_negative_price_20240512_ccby4.json",
                "sha256": sha256,
                "license": "CC-BY-4.0",
            }
        ],
    }


if __name__ == "__main__":
    print(json.dumps(build_pvlib_rocrate_summary(), indent=2))
