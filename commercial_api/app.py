"""HelioStack Commercial Simulation API (TMY Cache Fallback + Circuit Breaker + Paddle Gate)."""
from __future__ import annotations

import hashlib
import os
import sys
import time
from pathlib import Path
from typing import Any

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

COMMERCIAL_KEYS = {k for k in os.getenv("HELIOSTACK_COMMERCIAL_KEYS", "hs-comm-demo").split(",") if k}


class CircuitBreaker:
    def __init__(self, fail_threshold: int = 3, recovery_sec: float = 60.0) -> None:
        self.fail_threshold = fail_threshold
        self.recovery_sec = recovery_sec
        self.failures = 0
        self.opened_at: float | None = None

    def is_open(self) -> bool:
        if self.opened_at is None:
            return False
        if time.time() - self.opened_at >= self.recovery_sec:
            self.failures = 0
            self.opened_at = None
            return False
        return True

    def record_failure(self) -> None:
        self.failures += 1
        if self.failures >= self.fail_threshold:
            self.opened_at = time.time()

    def record_success(self) -> None:
        self.failures = 0
        self.opened_at = None


_BREAKER = CircuitBreaker()
_TMY_CACHE: dict[str, dict[str, Any]] = {
    "35.1796:129.0756": {"site": "Busan_KR_Cached", "ghi_kwh_m2_yr": 1520.4, "source": "local_tmy_cache"},
    "52.3676:4.9041": {"site": "Amsterdam_NL_Cached", "ghi_kwh_m2_yr": 1068.2, "source": "local_tmy_cache"},
}


def fetch_weather_with_fallback(lat: float, lon: float, live_fetcher: Any = None) -> dict[str, Any]:
    key = f"{lat:.4f}:{lon:.4f}"
    if not _BREAKER.is_open() and live_fetcher is not None:
        try:
            data = live_fetcher(lat, lon)
            _BREAKER.record_success()
            _TMY_CACHE[key] = data
            return data
        except Exception:
            _BREAKER.record_failure()
    if key in _TMY_CACHE:
        return {**_TMY_CACHE[key], "fallback_used": True, "circuit_open": _BREAKER.is_open()}
    return {
        "site": f"Synthetic_{key}",
        "ghi_kwh_m2_yr": round(1650.0 - abs(lat) * 8.5, 1),
        "source": "deterministic_latitude_fallback",
        "fallback_used": True,
        "circuit_open": _BREAKER.is_open(),
    }


def run_commercial_simulation(
    lat: float,
    lon: float,
    capacity_kwp: float = 100.0,
    bess_kwh: float = 200.0,
    export_cap_ratio: float = 0.65,
    license_key: str | None = None,
) -> dict[str, Any]:
    if license_key not in COMMERCIAL_KEYS:
        raise PermissionError("Commercial Paddle/RapidAPI key required")
    weather = fetch_weather_with_fallback(lat, lon)
    pr = 0.865
    annual_kwh = round(capacity_kwp * weather["ghi_kwh_m2_yr"] * pr, 2)
    curtailment_saved_kwh = round(
        annual_kwh * max(0.0, 1.0 - export_cap_ratio) * min(1.0, bess_kwh / max(capacity_kwp, 1.0) * 0.5),
        2,
    )
    provenance_sha = hashlib.sha256(f"{lat}:{lon}:{capacity_kwp}:{bess_kwh}".encode()).hexdigest()
    return {
        "ok": True,
        "weather": weather,
        "annual_yield_kwh": annual_kwh,
        "bess_recovery_kwh": curtailment_saved_kwh,
        "ro_crate_provenance_sha256": provenance_sha,
    }


try:
    from fastapi import FastAPI, Header, HTTPException
    from pydantic import BaseModel, Field

    app = FastAPI(title="HelioStack Commercial API", version="0.3.5")

    class SimulateRequest(BaseModel):
        lat: float = Field(ge=-90.0, le=90.0)
        lon: float = Field(ge=-180.0, le=180.0)
        capacity_kwp: float = Field(default=100.0, gt=0.0, le=500000.0)
        bess_kwh: float = Field(default=200.0, ge=0.0, le=500000.0)
        export_cap_ratio: float = Field(default=0.65, gt=0.0, le=1.0)

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "circuit_open": _BREAKER.is_open(), "cached_sites": len(_TMY_CACHE)}

    @app.post("/v1/simulate")
    def simulate(req: SimulateRequest, x_license_key: str | None = Header(default=None)) -> dict[str, Any]:
        try:
            return run_commercial_simulation(
                req.lat, req.lon, req.capacity_kwp, req.bess_kwh, req.export_cap_ratio, x_license_key
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
except ImportError:
    app = None  # Pure-stdlib core remains importable without FastAPI
