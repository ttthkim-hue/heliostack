"""Deterministic offline acceptance benchmarks, physical invariants, and provenance tests."""

from __future__ import annotations

import dataclasses
import hashlib
import json
import math
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from heliostack.audit import write_audit_bundle
from heliostack.ess_optimizer import run_full_simulation
from heliostack.formats import parse_ond, parse_pan
from heliostack.models import ObstacleBox3D, SiteConfig
from heliostack.telemetry import evaluate_eu_cyprus_validation, load_cyprus_telemetry_csv
from heliostack.terrain import (
    compare_horizon_profiles,
    fetch_copernicus_dem_horizon,
    fetch_pvgis_horizon,
)
from heliostack.thermal import load_openfoam_surrogate
from heliostack.weather import fetch_pvgis_pvcalc, fetch_pvgis_tmy, load_cached_tmy

ROOT = Path(__file__).resolve().parent.parent
FIXTURES_DIR = ROOT / "fixtures"
WEATHER_DIR = FIXTURES_DIR / "weather"
EQUIPMENT_DIR = FIXTURES_DIR / "equipment"
TELEMETRY_DIR = FIXTURES_DIR / "telemetry"
RESULTS_DIR = ROOT / "results"

AMSTERDAM_CSV = WEATHER_DIR / "amsterdam_pvgis_tmy_2023.csv"
PAN_FILE = EQUIPMENT_DIR / "ref_550w_bifacial.pan"
OND_FILE = EQUIPMENT_DIR / "ref_250kw_inverter.ond"
PVDAQ_CSV = TELEMETRY_DIR / "pvdaq_2107_2024_hourly.csv"
CYPRUS_CSV = TELEMETRY_DIR / "eu_cyprus_pcoe_2015_2016_hourly.csv"
FIXTURE_SURROGATE = FIXTURES_DIR / "thermal" / "openfoam14_pv_thermal_surrogate.json"
PACKAGE_SURROGATE = ROOT / "src" / "heliostack" / "data" / "openfoam14_pv_thermal_surrogate.json"


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _sha256_text_variants(path: Path) -> set[str]:
    """Return SHA-256 digests for raw, LF, and CRLF line-ending forms of a text fixture."""
    raw = path.read_bytes()
    lf = raw.replace(b"\r\n", b"\n")
    crlf = lf.replace(b"\n", b"\r\n")
    return {
        hashlib.sha256(raw).hexdigest(),
        hashlib.sha256(lf).hexdigest(),
        hashlib.sha256(crlf).hexdigest(),
    }


def _is_sha256_hex(digest: str) -> bool:
    return len(digest) == 64 and all(ch in "0123456789abcdef" for ch in digest)


def _block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def _forbid(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("Offline acceptance tests must not perform network requests")

    monkeypatch.setattr("requests.get", _forbid)


def test_physical_invariants_shading_bifacial_thermal_and_ess(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _block_network(monkeypatch)
    weather, prov = load_cached_tmy(AMSTERDAM_CSV)
    mod_bi, mod_errs = parse_pan(PAN_FILE)
    inv, inv_errs = parse_ond(OND_FILE)
    assert mod_bi is not None and not any(e.severity == "ERROR" for e in mod_errs)
    assert inv is not None and not any(e.severity == "ERROR" for e in inv_errs)
    mod_mono = replace(mod_bi, bifaciality_factor=0.0)

    base_site = SiteConfig(
        site_name="Amsterdam Invariant Check",
        latitude=52.37,
        longitude=4.90,
        elevation_m=3.0,
        surface_tilt_deg=35.0,
        surface_azimuth_deg=180.0,
        dc_kwp=100.0,
        gcr=0.45,
        use_3d_shading=True,
        mounting_mode="open_rack",
        grid_export_limit_kw=100.0,
    )

    res_mono = run_full_simulation(weather, prov, base_site, mod_mono, inv)
    res_bi = run_full_simulation(weather, prov, base_site, mod_bi, inv)
    res_shaded = run_full_simulation(
        weather,
        prov,
        replace(base_site, obstacles=[ObstacleBox3D("SouthBlock", -7.5, -10.0, 12.0, 5.0, 7.5)]),
        mod_bi,
        inv,
    )
    res_fpv = run_full_simulation(
        weather,
        prov,
        replace(base_site, mounting_mode="floating_pv", albedo=0.08),
        mod_bi,
        inv,
    )
    res_ess = run_full_simulation(
        weather,
        prov,
        replace(base_site, grid_export_limit_kw=65.0, ess_energy_kwh=200.0, ess_power_kw=50.0),
        mod_bi,
        inv,
    )

    wf_mono = res_mono.loss_waterfall
    for field_name, val in dataclasses.asdict(wf_mono).items():
        if isinstance(val, (int, float)):
            assert math.isfinite(val), f"Non-finite waterfall metric {field_name}={val}"

    # Monofacial energy conservation & exceedance monotonicity
    assert 0.0 < wf_mono.diffuse_svf <= 1.0
    assert 0.65 <= wf_mono.performance_ratio <= 0.96
    assert wf_mono.poa_effective_kwh_m2 <= wf_mono.poa_global_kwh_m2 + 1e-6
    assert 0.0 < wf_mono.net_ac_before_curtail_kwh_yr <= wf_mono.dc_after_losses_kwh_yr
    assert wf_mono.dc_after_losses_kwh_yr <= wf_mono.dc_nominal_kwh_yr
    assert wf_mono.p99_kwh_yr < wf_mono.p90_kwh_yr < wf_mono.p75_kwh_yr < wf_mono.p50_kwh_yr

    # Bifacial optics, 3D obstacle shading, and Floating PV thermal-albedo invariants
    assert res_bi.loss_waterfall.bifacial_gain_pct > 0.0
    assert res_bi.loss_waterfall.specific_yield_kwh_kwp > wf_mono.specific_yield_kwh_kwp
    assert res_shaded.loss_waterfall.specific_yield_kwh_kwp < res_bi.loss_waterfall.specific_yield_kwh_kwp
    assert res_shaded.loss_waterfall.diffuse_svf < res_bi.loss_waterfall.diffuse_svf
    assert res_shaded.loss_waterfall.shading_loss_pct > res_bi.loss_waterfall.shading_loss_pct
    assert res_fpv.loss_waterfall.mean_cell_temp_day_c < res_bi.loss_waterfall.mean_cell_temp_day_c - 2.0
    assert res_fpv.loss_waterfall.bifacial_gain_pct < res_bi.loss_waterfall.bifacial_gain_pct

    # Sparse HiGHS ESS conservation & round-trip loss invariants
    ess = res_ess.ess_metrics
    assert ess.solver_success is True
    assert ess.max_hourly_conservation_err_kw < 1e-6
    assert 0.0 <= ess.curtailed_with_ess_kwh_yr <= ess.curtailed_no_ess_kwh_yr
    assert 0.0 <= ess.curtailment_recovery_pct <= 100.0
    assert ess.ess_discharge_kwh_yr <= ess.ess_charge_kwh_yr
    assert ess.net_export_with_ess_kwh_yr + ess.curtailed_with_ess_kwh_yr <= ess.pv_ac_available_kwh_yr + 1e-2


def test_pvgis_benchmark_summary_bounds_and_offline_reproduction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _block_network(monkeypatch)
    summary = json.loads((RESULTS_DIR / "europe_benchmark_v01.json").read_text(encoding="utf-8"))
    sites_by_id = {site["id"]: site for site in summary["sites"]}
    assert set(sites_by_id) == {"amsterdam", "munich", "seville", "busan"}

    for site in sites_by_id.values():
        tmy_path = WEATHER_DIR / f"pvgis_tmy_{site['latitude']:.4f}_{site['longitude']:.4f}.json"
        assert tmy_path.is_file()
        assert site["tmy_sha256"] in _sha256_text_variants(tmy_path)
        assert abs(site["poa_delta_pct"]) <= 3.5
        assert abs(site["pvcalc_delta_pct"]) <= 6.5
        # Bifacial front-POA PR can reach ~0.934 under corrected rear-view-factor gain in cool climates (Busan)
        assert 0.80 <= site["land_pr"] <= 0.95
        assert site["fpv_delta_cell_c"] <= -3.0
        assert site["fpv_pure_thermal_gain_pct"] >= 1.0
        assert site["ess_conservation_err_kw"] < 1e-6
        assert site["ess_recovery_pct"] == pytest.approx(100.0, abs=1e-6)

    # Climate gradient: warmer Seville captures larger FPV cooling and thermal gain than Amsterdam
    seville = sites_by_id["seville"]
    amsterdam = sites_by_id["amsterdam"]
    assert seville["fpv_pure_thermal_gain_pct"] > amsterdam["fpv_pure_thermal_gain_pct"]
    assert seville["fpv_yield_delta_pct"] > amsterdam["fpv_yield_delta_pct"]
    assert seville["fpv_delta_cell_c"] < amsterdam["fpv_delta_cell_c"]
    assert amsterdam["fpv_yield_delta_pct"] < 0.0

    # Live offline reproduction on Amsterdam & Seville cached PVGIS fixtures
    mod, _ = parse_pan(PAN_FILE)
    inv, _ = parse_ond(OND_FILE)
    assert mod is not None and inv is not None

    for site_id in ("amsterdam", "seville"):
        ref = sites_by_id[site_id]
        weather, prov = fetch_pvgis_tmy(ref["latitude"], ref["longitude"], cache_dir=WEATHER_DIR)
        assert prov["cache_hit"] is True
        pvcalc = fetch_pvgis_pvcalc(
            ref["latitude"],
            ref["longitude"],
            peakpower_kw=100.0,
            loss_pct=10.0,
            tilt_deg=ref["tilt_deg"],
            surface_azimuth_deg=180.0,
            cache_dir=WEATHER_DIR,
        )
        cfg_land = SiteConfig(
            site_name=ref["name"],
            latitude=ref["latitude"],
            longitude=ref["longitude"],
            elevation_m=float(prov.get("elevation_m") or ref["elevation_m"]),
            surface_tilt_deg=ref["tilt_deg"],
            surface_azimuth_deg=180.0,
            dc_kwp=100.0,
            gcr=0.45,
            use_3d_shading=True,
            mounting_mode="open_rack",
            grid_export_limit_kw=100.0,
        )
        res_land = run_full_simulation(weather, prov, cfg_land, mod, inv)
        res_fpv = run_full_simulation(
            weather, prov, replace(cfg_land, mounting_mode="floating_pv", albedo=0.08), mod, inv
        )

        poa_delta = (res_land.loss_waterfall.poa_global_kwh_m2 - pvcalc["h_i_y_kwh_m2"]) / pvcalc["h_i_y_kwh_m2"] * 100.0
        dt_cell = res_fpv.loss_waterfall.mean_cell_temp_day_c - res_land.loss_waterfall.mean_cell_temp_day_c
        fpv_delta = (
            (res_fpv.loss_waterfall.specific_yield_kwh_kwp - res_land.loss_waterfall.specific_yield_kwh_kwp)
            / res_land.loss_waterfall.specific_yield_kwh_kwp
            * 100.0
        )

        assert res_land.loss_waterfall.specific_yield_kwh_kwp == pytest.approx(
            ref["land_bifacial_yield_kwh_kwp"], abs=0.1
        )
        assert poa_delta == pytest.approx(ref["poa_delta_pct"], abs=0.05)
        assert dt_cell == pytest.approx(ref["fpv_delta_cell_c"], abs=0.05)
        assert fpv_delta == pytest.approx(ref["fpv_yield_delta_pct"], abs=0.05)


def test_alpine_horizon_and_modelchain_parity_bounds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _block_network(monkeypatch)
    phase2 = json.loads((RESULTS_DIR / "phase2_validation_v02.json").read_text(encoding="utf-8"))

    alpine_by_id = {row["id"]: row for row in phase2["pillar_a_alpine_terrain"]}
    assert set(alpine_by_id) == {"innsbruck", "bolzano", "zermatt"}

    for row in alpine_by_id.values():
        h_cop, meta_cop = fetch_copernicus_dem_horizon(
            row["latitude"], row["longitude"], cache_dir=WEATHER_DIR
        )
        h_pvg, meta_pvg = fetch_pvgis_horizon(
            row["latitude"], row["longitude"], cache_dir=WEATHER_DIR
        )
        assert meta_cop["cache_hit"] is True
        assert meta_pvg["cache_hit"] is True
        cmp_stats = compare_horizon_profiles(h_cop, h_pvg)
        assert cmp_stats["mae_deg"] <= 2.0
        assert cmp_stats["mae_deg"] == pytest.approx(row["horizon_comparison"]["mae_deg"], abs=0.05)
        assert abs(row["copernicus_vs_pvgis_yield_delta_pct"]) <= 3.0

    # Deeper Alpine valleys must experience monotonically steeper terrain shading loss
    assert (
        alpine_by_id["zermatt"]["mountain_shading_loss_pct"]
        < alpine_by_id["bolzano"]["mountain_shading_loss_pct"]
        < alpine_by_id["innsbruck"]["mountain_shading_loss_pct"]
        < 0.0
    )

    # Canonical pvlib ModelChain parity acceptance bounds (within +/-1.0%)
    mc_by_id = {row["id"]: row for row in phase2["pillar_c_modelchain_parity"]}
    assert set(mc_by_id) == {"amsterdam", "seville"}
    for row in mc_by_id.values():
        assert abs(row["modelchain_delta_pct"]) <= 1.0
        assert len(row["loss_tree_12_steps"]) == 12


def test_pvdaq_and_phaethon_field_telemetry_acceptance_bounds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _block_network(monkeypatch)
    phase2 = json.loads((RESULTS_DIR / "phase2_validation_v02.json").read_text(encoding="utf-8"))
    phase3 = json.loads((RESULTS_DIR / "phase3_validation_v03.json").read_text(encoding="utf-8"))

    # US DOE / NREL PVDAQ #2107 fixture integrity and summary acceptance bounds
    pvdaq = phase2["pillar_b_pvdaq_2107_field"]
    assert pvdaq["data_provenance"]["hourly_csv_sha256"] in _sha256_text_variants(PVDAQ_CSV)
    assert pvdaq["valid_operating_hours"] == 3255
    for mode in ("open_rack", "convective_land"):
        stats = pvdaq["models"][mode]
        assert stats["r2"] >= 0.90
        assert abs(stats["mbe_pct"]) <= 5.0
        assert stats["nrmse_pct"] <= 8.0

    # EU Cyprus PHAETHON CoE fixture integrity, live offline replay, and acceptance bounds
    cy_ref = phase3["eu_cyprus_field_validation"]
    assert cy_ref["data_provenance"]["hourly_csv_sha256"] in _sha256_text_variants(CYPRUS_CSV)
    cy_live = evaluate_eu_cyprus_validation(load_cyprus_telemetry_csv(CYPRUS_CSV))
    assert cy_live["valid_operating_hours"] == cy_ref["valid_operating_hours"] == 3935

    temp_rmse_bounds = {"open_rack": 2.5, "convective_land": 2.5, "cfd_land": 4.5}
    temp_r2_bounds = {"open_rack": 0.96, "convective_land": 0.96, "cfd_land": 0.88}
    for mode in ("open_rack", "convective_land", "cfd_land"):
        live_m = cy_live["models"][mode]
        ref_m = cy_ref["models"][mode]
        assert live_m["module_temp"]["rmse_c"] == pytest.approx(ref_m["module_temp"]["rmse_c"], abs=0.05)
        assert live_m["module_temp"]["r2"] == pytest.approx(ref_m["module_temp"]["r2"], abs=0.005)
        assert live_m["dc_power"]["mbe_pct"] == pytest.approx(ref_m["dc_power"]["mbe_pct"], abs=0.05)
        assert live_m["module_temp"]["rmse_c"] <= temp_rmse_bounds[mode]
        assert live_m["module_temp"]["r2"] >= temp_r2_bounds[mode]
        assert live_m["dc_power"]["r2"] >= 0.98
        assert abs(live_m["dc_power"]["mbe_pct"]) <= 4.0
        assert live_m["ac_power"]["r2"] >= 0.98
        assert abs(live_m["ac_power"]["mbe_pct"]) <= 3.0


def test_openfoam14_surrogate_integrity_and_heat_transfer_bounds() -> None:
    assert FIXTURE_SURROGATE.read_bytes().replace(b"\r\n", b"\n") == PACKAGE_SURROGATE.read_bytes().replace(
        b"\r\n", b"\n"
    )
    surrogate = load_openfoam_surrogate(FIXTURE_SURROGATE)
    phase3 = json.loads((RESULTS_DIR / "phase3_validation_v03.json").read_text(encoding="utf-8"))
    assert surrogate == phase3["openfoam14_thermal_surrogate"]

    assert "OpenFOAM 14" in surrogate["solver"]
    assert surrogate["cells"] == 5910

    land = surrogate["surfaces"]["land_rack"]
    fpv = surrogate["surfaces"]["floating_pv"]
    expected_winds = [1.0, 2.0, 4.0, 6.0]

    for sdata in (land, fpv):
        cases = sdata["cases"]
        assert [c["wind_speed_ms"] for c in cases] == expected_winds
        h_convs: list[float] = []
        for case in cases:
            assert case["final_step"] == 800
            assert _is_sha256_hex(case["foam_log_sha256"])
            h_top = float(case["h_conv_top_w_m2k"])
            h_bot = float(case["h_conv_bottom_w_m2k"])
            h_tot = float(case["h_conv_total_w_m2k"])
            h_rad = float(case["h_rad_eff_w_m2k"])
            h_all = float(case["h_total_with_rad_w_m2k"])
            assert all(math.isfinite(v) and v > 0.0 for v in (h_top, h_bot, h_tot, h_rad, h_all))
            assert h_top + h_bot == pytest.approx(h_tot, abs=0.005)
            assert h_tot + h_rad == pytest.approx(h_all, abs=0.005)
            h_convs.append(h_tot)
        assert all(b > a for a, b in zip(h_convs[:-1], h_convs[1:], strict=True))

    # Floating PV delivers 14-20% higher total heat rejection across all wind speeds
    for c_land, c_fpv in zip(land["cases"], fpv["cases"], strict=True):
        ratio = c_fpv["h_total_with_rad_w_m2k"] / c_land["h_total_with_rad_w_m2k"]
        assert 1.10 <= ratio <= 1.25

    assert 20.0 <= land["faiman_equivalent"]["u0"] <= 26.0
    assert 4.0 <= land["faiman_equivalent"]["u1"] <= 6.0
    assert 24.0 <= fpv["faiman_equivalent"]["u0"] <= 30.0
    assert 4.5 <= fpv["faiman_equivalent"]["u1"] <= 6.5
    assert fpv["faiman_equivalent"]["u0"] > land["faiman_equivalent"]["u0"]


def test_rocrate_and_sha256_manifest_determinism(tmp_path: Path) -> None:
    weather, prov = load_cached_tmy(AMSTERDAM_CSV)
    mod, _ = parse_pan(PAN_FILE)
    inv, _ = parse_ond(OND_FILE)
    assert mod is not None and inv is not None

    site = SiteConfig(
        site_name="Acceptance RO-Crate Determinism",
        latitude=52.37,
        longitude=4.90,
        elevation_m=3.0,
        surface_tilt_deg=35.0,
        surface_azimuth_deg=180.0,
        dc_kwp=100.0,
        grid_export_limit_kw=70.0,
        ess_energy_kwh=150.0,
        ess_power_kw=40.0,
        mounting_mode="floating_pv",
        albedo=0.08,
    )
    res_a = run_full_simulation(weather, prov, site, mod, inv)
    res_b = run_full_simulation(weather, prov, site, mod, inv)

    out_a = tmp_path / "bundle_a"
    out_b = tmp_path / "bundle_b"
    write_audit_bundle(res_a, out_a, input_files=[PAN_FILE, OND_FILE])
    write_audit_bundle(res_b, out_b, input_files=[PAN_FILE, OND_FILE])

    bundle_files = (
        "audit_report.json",
        "bankable_report.html",
        "repro-manifest.json",
        "ro-crate-metadata.json",
    )
    for fname in bundle_files:
        fa = out_a / fname
        fb = out_b / fname
        assert fa.is_file() and fb.is_file()
        assert _sha256_file(fa) == _sha256_file(fb), f"SHA-256 mismatch for {fname}"
        assert fa.read_bytes() == fb.read_bytes(), f"Byte mismatch for {fname}"

    repro = json.loads((out_a / "repro-manifest.json").read_text(encoding="utf-8"))
    assert repro["schema"] == "heliostack.repro-manifest.v1"
    assert repro["license"] == "AGPL-3.0-or-later"
    assert repro["runtime_environment"]["external_llm_used_at_runtime"] is False
    assert _is_sha256_hex(repro["weather_provenance"]["payload_sha256"])

    expected_paths = {
        "audit_report.json": out_a / "audit_report.json",
        "bankable_report.html": out_a / "bankable_report.html",
        PAN_FILE.name: PAN_FILE,
        OND_FILE.name: OND_FILE,
    }
    manifest_by_path = {entry["relative_path"]: entry for entry in repro["artifacts"]}
    assert set(manifest_by_path) == set(expected_paths)
    for rel_name, disk_path in expected_paths.items():
        digest = manifest_by_path[rel_name]["sha256"]
        assert _is_sha256_hex(digest)
        assert digest == _sha256_file(disk_path)

    crate = json.loads((out_a / "ro-crate-metadata.json").read_text(encoding="utf-8"))
    assert crate["@context"] == "https://w3id.org/ro/crate/1.1/context"
    graph_by_id = {node["@id"]: node for node in crate["@graph"]}
    root_dataset = graph_by_id["./"]
    assert root_dataset["license"] == "https://www.gnu.org/licenses/agpl-3.0.html"
    for part in root_dataset["hasPart"]:
        part_id = part["@id"]
        assert part_id in graph_by_id
        assert (out_a / part_id).is_file()
