"""Offline deterministic tests for European open-energy interoperability MWEs."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

MWE_DIR = Path(__file__).resolve().parent.parent / "examples" / "eu_interop_rfc"


def _run_mwe(filename: str) -> dict[str, object]:
    proc = subprocess.run(
        [sys.executable, str(MWE_DIR / filename)],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(proc.stdout)


def test_eu_interop_mwes_run_offline_and_emit_valid_schemas() -> None:
    pypsa = _run_mwe("mwe_pypsa_adapter_schema.py")
    assert pypsa["bidding_zone"] == "DE-LU"
    assert pypsa["negative_price_hours"] == 9
    assert pypsa["min_price_eur_per_mwh"] == -135.45

    oemof = _run_mwe("mwe_oemof_datapackage_schema.py")
    res = oemof["resources"][0]
    assert res["row_count"] == 24
    assert res["summary"]["negative_hours"] == 9
    assert res["summary"]["min_eur_per_mwh"] == -200.0

    pvlib_crate = _run_mwe("mwe_pvlib_rocrate_provenance.py")
    assert pvlib_crate["@context"] == "https://w3id.org/ro/crate/1.1/context"
    assert len(pvlib_crate["pinned_inputs"][0]["sha256"]) == 64
