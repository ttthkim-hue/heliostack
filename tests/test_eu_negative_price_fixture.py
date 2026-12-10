"""Deterministic offline checks for CC BY 4.0 European negative-price fixtures."""

from __future__ import annotations

import json
import math
from pathlib import Path

FIXTURE_PATH = (
    Path(__file__).resolve().parent.parent
    / "fixtures"
    / "market"
    / "eu_negative_price_20240512_ccby4.json"
)


def test_eu_negative_price_fixture_schema_and_values() -> None:
    assert FIXTURE_PATH.exists(), "European negative-price fixture must exist offline"
    data = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    assert data["license"] == "CC-BY-4.0"
    assert "SMARD.de" in data["source_attribution"]
    assert data["date_utc"] == "2024-05-12"

    zones = data["bidding_zones"]
    assert set(zones.keys()) == {"DE-LU", "NL"}

    for zone_name, expected_min in (("DE-LU", -135.45), ("NL", -200.0)):
        zone = zones[zone_name]
        ts = zone["unix_seconds"]
        prices = zone["price_eur_per_mwh"]
        assert len(ts) == 24
        assert len(prices) == 24
        assert all(ts[i + 1] - ts[i] == 3600 for i in range(23))
        assert all(math.isfinite(p) for p in prices)
        neg_hours = sum(1 for p in prices if p < 0)
        assert neg_hours == 9
        assert zone["negative_hours"] == 9
        assert abs(min(prices) - expected_min) < 1e-6
