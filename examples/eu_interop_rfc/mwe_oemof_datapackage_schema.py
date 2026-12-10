"""MWE 2: Draft HelioStack -> oemof-datapackage tabular resource & RO-Crate link (offline)."""

from __future__ import annotations

import json
from pathlib import Path

FIXTURE = (
    Path(__file__).resolve().parents[2]
    / "fixtures"
    / "market"
    / "eu_negative_price_20240512_ccby4.json"
)


def build_oemof_datapackage_descriptor(zone: str = "NL") -> dict[str, object]:
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    z = data["bidding_zones"][zone]
    prices = [float(p) for p in z["price_eur_per_mwh"]]
    return {
        "profile": "oemof-datapackage-draft",
        "name": f"heliostack-eu-negative-price-{zone.lower()}",
        "licenses": [{"name": "CC-BY-4.0", "path": data["license_url"]}],
        "resources": [
            {
                "name": "electricity_price_sequence",
                "profile": "tabular-data-resource",
                "row_count": len(prices),
                "schema": {
                    "fields": [
                        {"name": "timestamp_utc", "type": "datetime"},
                        {"name": "day_ahead_eur_per_mwh", "type": "number"},
                        {"name": "zero_export_flag", "type": "boolean"},
                    ]
                },
                "summary": {
                    "negative_hours": sum(1 for p in prices if p < 0.0),
                    "min_eur_per_mwh": min(prices),
                    "max_eur_per_mwh": max(prices),
                },
            }
        ],
    }


if __name__ == "__main__":
    print(json.dumps(build_oemof_datapackage_descriptor("NL"), indent=2))
