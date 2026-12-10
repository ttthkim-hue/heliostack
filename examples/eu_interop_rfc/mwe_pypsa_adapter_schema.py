"""MWE 1: Draft HelioStack -> PyPSA Generator/StorageUnit exchange schema (offline)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

FIXTURE = (
    Path(__file__).resolve().parents[2]
    / "fixtures"
    / "market"
    / "eu_negative_price_20240512_ccby4.json"
)


def build_pypsa_exchange_payload(zone: str = "DE-LU") -> dict[str, object]:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    z = data["bidding_zones"][zone]
    prices = [float(p) for p in z["price_eur_per_mwh"]]
    snapshots = [
        datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        for ts in z["unix_seconds"]
    ]
    neg_hours = sum(1 for p in prices if p < 0.0)
    return {
        "schema": "heliostack.pypsa.exchange.v0",
        "bidding_zone": zone,
        "date_utc": data["date_utc"],
        "license": data["license"],
        "snapshots_utc": snapshots,
        "components": {
            "Generator": {
                "name": "pv_array_100kwp",
                "bus": f"grid_{zone.lower()}",
                "carrier": "solar",
                "p_nom_mw": 0.1,
                "marginal_cost_eur_per_mwh": prices,
            },
            "StorageUnit": {
                "name": "lifepo4_bess_200kwh",
                "bus": f"grid_{zone.lower()}",
                "p_nom_mw": 0.1,
                "max_hours": 2.0,
                "efficiency_store": 0.96,
                "efficiency_dispatch": 0.96,
                "cyclic_state_of_charge": True,
            },
        },
        "negative_price_hours": neg_hours,
        "min_price_eur_per_mwh": min(prices),
    }


if __name__ == "__main__":
    print(json.dumps(build_pypsa_exchange_payload("DE-LU"), indent=2))
