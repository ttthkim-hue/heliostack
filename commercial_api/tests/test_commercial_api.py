import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as hs_app  # noqa: E402


def test_heliostack_simulate_and_circuit_breaker():
    hs_app._BREAKER.failures = 0
    hs_app._BREAKER.opened_at = None

    def failing_live(lat, lon):
        raise ConnectionError("PVGIS timeout")

    for _ in range(3):
        fb = hs_app.fetch_weather_with_fallback(35.1796, 129.0756, live_fetcher=failing_live)
        assert fb["fallback_used"] is True
    assert hs_app._BREAKER.is_open() is True

    res = hs_app.run_commercial_simulation(
        lat=35.1796, lon=129.0756, capacity_kwp=100.0, bess_kwh=200.0, license_key="hs-comm-demo"
    )
    assert res["ok"] is True
    assert res["annual_yield_kwh"] > 100000
    assert len(res["ro_crate_provenance_sha256"]) == 64
