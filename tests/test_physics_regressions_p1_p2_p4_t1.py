"""Strict physical regression tests for fixed Critical physics bugs P1, P2, P4, and T1."""

from __future__ import annotations

import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pvlib
import pytest

from heliostack.formats import parse_ond, parse_pan
from heliostack.models import InverterSpec, PVModuleSpec, SiteConfig
from heliostack.pv_engine import (
    _solve_single_diode_pmp,
    derive_pvsyst_single_diode_params,
    run_pv_from_measured_poa,
    run_pv_simulation,
)
from heliostack.shading import compute_near_shading, compute_rear_ground_view_factor
from heliostack.thermal import compute_cell_temperature, load_openfoam_surrogate
from heliostack.weather import load_cached_tmy

ROOT = Path(__file__).resolve().parent.parent
AMSTERDAM_CSV = ROOT / "fixtures" / "weather" / "amsterdam_pvgis_tmy_2023.csv"
PAN_FILE = ROOT / "fixtures" / "equipment" / "ref_550w_bifacial.pan"
OND_FILE = ROOT / "fixtures" / "equipment" / "ref_250kw_inverter.ond"

_KB_EV = 8.617333262e-5
_T_REF_K = 298.15


def _load_ref_equipment() -> tuple[PVModuleSpec, InverterSpec]:
    mod, mod_issues = parse_pan(PAN_FILE)
    inv, inv_issues = parse_ond(OND_FILE)
    assert mod is not None and not [i for i in mod_issues if i.severity == "error"]
    assert inv is not None and not [i for i in inv_issues if i.severity == "error"]
    return mod, inv


def _make_cdte_wide_bandgap_module() -> PVModuleSpec:
    """Wide-bandgap CdTe/HJT-like module with analytic I_o_ref ~ 2.886e-19 A << 1e-14 A."""
    return PVModuleSpec(
        manufacturer="FirstSolar-Ref",
        model="CdTe-450W-WideBandgap",
        p_nom_w=450.0,
        v_mp_v=189.0,
        i_mp_a=2.38,
        v_oc_v=242.0,
        i_sc_a=2.55,
        cells_in_series=216,
        cells_in_parallel=1,
        alpha_sc_a_per_c=0.001,
        beta_voc_pct_per_c=-0.28,
        gamma_pmp_pct_per_c=-0.32,
        gamma_ref=1.0,
        mu_gamma=0.0,
        r_s_ohm=2.5,
        r_sh_ref_ohm=5000.0,
        r_sh_0_ohm=15000.0,
        r_sh_exp=5.5,
        eg_ref_ev=1.45,
        iam_b0=0.05,
        bifaciality_factor=0.0,
    )


# ---------------------------------------------------------------------------
# P1: Single-diode saturation current underflow & non-positive gamma(T_c)
# ---------------------------------------------------------------------------


def test_p1_wide_bandgap_single_diode_saturation_current_and_voc_recovery() -> None:
    """Wide-bandgap CdTe/HJT I_o_ref must match exact STC formula without 1e-14 A clamping."""
    mod = _make_cdte_wide_bandgap_module()
    i_l_ref, i_o_ref = derive_pvsyst_single_diode_params(mod)

    v_th = _KB_EV * _T_REF_K
    n_ns_vth = mod.gamma_ref * mod.cells_in_series * v_th
    i_l_exact = mod.i_sc_a * (1.0 + mod.r_s_ohm / mod.r_sh_ref_ohm)
    i_o_exact = (i_l_exact - mod.v_oc_v / mod.r_sh_ref_ohm) / (math.exp(mod.v_oc_v / n_ns_vth) - 1.0)

    assert i_l_ref == pytest.approx(i_l_exact, rel=1e-9)
    assert i_o_ref == pytest.approx(i_o_exact, rel=1e-6)
    assert i_o_ref < 1e-16

    il, io, rs, rsh, nns = pvlib.pvsystem.calcparams_pvsyst(
        effective_irradiance=1000.0,
        temp_cell=25.0,
        alpha_sc=mod.alpha_sc_a_per_c,
        gamma_ref=mod.gamma_ref,
        mu_gamma=mod.mu_gamma,
        I_L_ref=i_l_ref,
        I_o_ref=i_o_ref,
        R_sh_ref=mod.r_sh_ref_ohm,
        R_sh_0=mod.r_sh_0_ohm,
        R_s=mod.r_s_ohm,
        cells_in_series=mod.cells_in_series,
        R_sh_exp=mod.r_sh_exp,
        EgRef=mod.eg_ref_ev,
    )
    sd = pvlib.pvsystem.singlediode(il, io, rs, rsh, nns)
    voc_rel_err = abs(float(sd["v_oc"]) - mod.v_oc_v) / mod.v_oc_v
    assert voc_rel_err < 1e-3  # < 0.1% V_oc error (eliminates 20-35% collapse)
    assert float(sd["p_mp"]) > 0.85 * mod.p_nom_w


def test_p1_extreme_exponent_reachability_and_strict_positivity() -> None:
    """Exponent up to 80.0 must be reachable and I_o_ref must remain finite and >= 1e-35."""
    base = _make_cdte_wide_bandgap_module()
    v_th = _KB_EV * _T_REF_K

    # Target exponent = 75.0 (< 80.0 cap, well above legacy 40/50 caps)
    target_exp = 75.0
    n_ns_vth = base.gamma_ref * base.cells_in_series * v_th
    mod_high_exp = replace(base, v_oc_v=target_exp * n_ns_vth, r_sh_ref_ohm=1e6)
    i_l_hi, i_o_hi = derive_pvsyst_single_diode_params(mod_high_exp)
    i_o_hi_exact = (i_l_hi - mod_high_exp.v_oc_v / mod_high_exp.r_sh_ref_ohm) / (
        math.exp(target_exp) - 1.0
    )
    assert i_o_hi == pytest.approx(i_o_hi_exact, rel=1e-6)
    assert i_o_hi < 1e-30
    assert i_o_hi >= 1e-35

    # Beyond exponent 80.0: verify exp cap at 80.0 and floor >= 1e-35
    mod_extreme = replace(base, v_oc_v=110.0 * n_ns_vth, r_sh_ref_ohm=1e6)
    _, i_o_ext = derive_pvsyst_single_diode_params(mod_extreme)
    assert math.isfinite(i_o_ext)
    assert i_o_ext >= 1e-35


def test_p1_nonpositive_gamma_tc_remains_finite_and_bounded() -> None:
    """Non-positive gamma(T_c) at == 0 and < 0 must never produce NaN/Inf or power blowup."""
    base_mod, inv = _load_ref_equipment()
    # gamma(T_c) = 1.0 - 0.025 * (T_c - 25.0) => 0.0 at T_c=65 C, -0.5 at T_c=85 C
    mod = replace(base_mod, gamma_ref=1.0, mu_gamma=-0.025)
    i_l_ref, i_o_ref = derive_pvsyst_single_diode_params(mod)

    # Scalar path at gamma > 0, gamma == 0, gamma < 0
    for tc in (25.0, 65.0, 85.0, 105.0):
        p_scalar = _solve_single_diode_pmp(1000.0, tc, mod, i_l_ref, i_o_ref)
        assert isinstance(p_scalar, float)
        assert math.isfinite(p_scalar)
        assert 0.0 < p_scalar <= 2.0 * mod.p_nom_w

    # Vectorized ndarray path
    irrad_arr = np.array([0.0, 400.0, 1000.0, 1000.0, 800.0], dtype=float)
    tc_arr = np.array([20.0, 65.0, 65.0, 85.0, 105.0], dtype=float)
    p_arr = _solve_single_diode_pmp(irrad_arr, tc_arr, mod, i_l_ref, i_o_ref)
    assert isinstance(p_arr, np.ndarray)
    assert np.all(np.isfinite(p_arr))
    assert np.all(p_arr >= 0.0)
    assert np.all(p_arr <= 2.0 * mod.p_nom_w)
    assert np.all(p_arr[1:] > 0.0)

    # Full run_pv_simulation in hot desert conditions forcing T_cell >= 65 C and > 80 C
    times = pd.date_range("2024-07-01 00:00", periods=48, freq="h", tz="UTC")
    hrs = np.arange(48) % 24
    day_profile = np.maximum(0.0, np.sin(np.pi * (hrs - 5.0) / 14.0))
    weather = pd.DataFrame(
        {
            "ghi": 1050.0 * day_profile,
            "dni": 900.0 * day_profile,
            "dhi": 180.0 * day_profile,
            "temp_air": 38.0 + 18.0 * day_profile,  # peaks at 56 C -> T_cell > 85 C
            "wind_speed": np.full(48, 0.8),
            "wind_direction": np.full(48, 180.0),
            "pressure": np.full(48, 101325.0),
        },
        index=times,
    )
    site = SiteConfig(
        site_name="Hot-Desert-Gamma-Check",
        latitude=33.45,
        longitude=0.0,
        surface_tilt_deg=25.0,
        surface_azimuth_deg=180.0,
        dc_kwp=100.0,
        use_3d_shading=False,
        mounting_mode="open_rack",
        grid_export_limit_kw=120.0,
    )
    wf, ac_net_kw, poa, t_cell = run_pv_simulation(weather, site, mod, inv)
    assert np.any(t_cell >= 65.0)
    assert np.any(t_cell > 80.0)
    assert np.all(np.isfinite(ac_net_kw))
    assert np.all(np.isfinite(poa))
    assert np.all(np.isfinite(t_cell))
    assert np.all(ac_net_kw >= 0.0)
    assert np.all(ac_net_kw <= 2.0 * site.dc_kwp)
    assert math.isfinite(wf.net_ac_before_curtail_kwh_yr)
    assert wf.net_ac_before_curtail_kwh_yr > 0.0


# ---------------------------------------------------------------------------
# P2: Behind-plane diffuse preservation & tilt-dependent diffuse IAM
# ---------------------------------------------------------------------------


def test_p2_measured_poa_behind_plane_diffuse_preservation() -> None:
    """Behind-plane daytime hours (zenith < 87, aoi >= 90) must preserve diffuse POA at iam_sky."""
    mod, inv = _load_ref_equipment()
    # Summer morning & midday at Amsterdam
    times = pd.date_range("2024-06-21 05:00", periods=8, freq="h", tz="UTC")
    n = len(times)
    poa_meas = np.full(n, 150.0)
    temp_air = np.full(n, 20.0)
    wind_speed = np.full(n, 2.0)
    wind_dir = np.full(n, 180.0)

    # Steep north-facing 70-deg array has sun behind plane at midday while zenith << 87 deg
    site_north = SiteConfig(
        site_name="Steep-North-BehindPlane",
        latitude=52.37,
        longitude=4.90,
        surface_tilt_deg=70.0,
        surface_azimuth_deg=0.0,
        dc_kwp=100.0,
        soiling_loss_frac=0.02,
        mounting_mode="open_rack",
        grid_export_limit_kw=100.0,
    )
    site_south = replace(site_north, site_name="Steep-South-FrontLit", surface_azimuth_deg=180.0)

    loc = pvlib.location.Location(site_north.latitude, site_north.longitude, tz="UTC")
    solpos = loc.get_solarposition(times)
    aoi_north = pvlib.irradiance.aoi(
        site_north.surface_tilt_deg,
        site_north.surface_azimuth_deg,
        solpos["apparent_zenith"],
        solpos["azimuth"],
    ).to_numpy(dtype=float)
    aoi_south = pvlib.irradiance.aoi(
        site_south.surface_tilt_deg,
        site_south.surface_azimuth_deg,
        solpos["apparent_zenith"],
        solpos["azimuth"],
    ).to_numpy(dtype=float)
    zenith = solpos["apparent_zenith"].to_numpy(dtype=float)

    # Select hours where sun is well up, behind the north array, and in front of the south array
    behind_mask = (zenith < 87.0) & (aoi_north >= 90.0) & (aoi_south < 60.0)
    assert int(np.sum(behind_mask)) >= 3

    res_north = run_pv_from_measured_poa(
        times, poa_meas, temp_air, wind_speed, wind_dir, site_north, mod, inv
    )
    res_south = run_pv_from_measured_poa(
        times, poa_meas, temp_air, wind_speed, wind_dir, site_south, mod, inv
    )

    dc_ratio = res_north["dc_after_losses_kw"][behind_mask] / res_south["dc_after_losses_kw"][behind_mask]
    ac_ratio = res_north["ac_net_kw"][behind_mask] / res_south["ac_net_kw"][behind_mask]
    assert np.all(dc_ratio > 0.80)
    assert np.all(ac_ratio > 0.80)


def test_p2_measured_poa_grazing_incidence_smoothness_across_90_deg() -> None:
    """AOI crossing 90 deg must transition smoothly with zero unphysical step collapse."""
    mod, inv = _load_ref_equipment()
    # 1-minute grid on June 21 at Amsterdam; steep south-facing 60-deg array sweeps AOI across 90 deg
    times = pd.date_range("2024-06-21 05:00", "2024-06-21 07:00", freq="1min", tz="UTC")
    site = SiteConfig(
        site_name="Steep-South-Grazing",
        latitude=52.37,
        longitude=4.90,
        surface_tilt_deg=60.0,
        surface_azimuth_deg=180.0,
        dc_kwp=100.0,
        mounting_mode="open_rack",
        grid_export_limit_kw=100.0,
    )
    loc = pvlib.location.Location(site.latitude, site.longitude, tz="UTC")
    solpos = loc.get_solarposition(times)
    aoi = pvlib.irradiance.aoi(
        site.surface_tilt_deg,
        site.surface_azimuth_deg,
        solpos["apparent_zenith"],
        solpos["azimuth"],
    ).to_numpy(dtype=float)
    zenith = solpos["apparent_zenith"].to_numpy(dtype=float)

    window = (aoi >= 85.0) & (aoi <= 95.0) & (zenith < 87.0)
    assert np.any(aoi < 85.0) and np.any(aoi > 95.0)
    assert int(np.sum(window)) >= 20

    n = len(times)
    res = run_pv_from_measured_poa(
        times=times,
        poa_global=np.full(n, 200.0),
        temp_air=np.full(n, 20.0),
        wind_speed=np.full(n, 2.0),
        wind_direction=np.full(n, 180.0),
        site=site,
        module=mod,
        inverter=inv,
    )
    ac_win = res["ac_net_kw"][window]
    aoi_win = aoi[window]
    assert np.all(ac_win > 0.0)
    # Smooth 1-minute transition across the entire 85..95 deg grazing window (no discontinuity at 90 deg)
    max_rel_step = float(np.max(np.abs(np.diff(ac_win))) / np.max(ac_win))
    assert max_rel_step < 0.04
    # Behind-plane side (aoi >= 90 deg) stays at full diffuse iam_sky level (no 85.6% collapse)
    behind_vals = ac_win[aoi_win >= 90.0]
    front_grazing_vals = ac_win[aoi_win < 90.0]
    assert len(behind_vals) >= 5 and len(front_grazing_vals) >= 5
    assert float(np.min(behind_vals)) >= float(np.max(front_grazing_vals)) * 0.98
    assert float(np.min(ac_win) / np.max(ac_win)) > 0.35


def test_p2_tilt_dependent_ground_vs_sky_diffuse_iam() -> None:
    """run_pv_simulation must apply tilt-dependent martin_ruiz_diffuse for front and rear sky/ground."""
    mod, inv = _load_ref_equipment()
    a_r = 0.16 if mod.iam_b0 <= 0.055 else min(0.30, 0.12 + 0.8 * mod.iam_b0)
    iam_60 = float(pvlib.iam.martin_ruiz(60.0, a_r=a_r))

    for tilt in (20.0, 25.0, 35.0):
        diff = pvlib.iam.martin_ruiz_diffuse(surface_tilt=tilt, a_r=a_r)
        assert float(diff["ground"]) < iam_60
        assert float(diff["ground"]) < float(diff["sky"])

    # Verify run_pv_simulation uses distinct iam_sky, iam_ground, iam_rear_sky, iam_rear_ground
    weather, _ = load_cached_tmy(AMSTERDAM_CSV)
    weather_week = weather.iloc[3600:3768]  # 7 summer days
    tilt_deg = 25.0
    site_base = SiteConfig(
        site_name="Tilt-IAM-Check",
        latitude=52.37,
        longitude=4.90,
        surface_tilt_deg=tilt_deg,
        surface_azimuth_deg=180.0,
        dc_kwp=100.0,
        gcr=0.40,
        albedo=0.80,
        soiling_loss_frac=0.0,
        use_3d_shading=False,
        mounting_mode="open_rack",
        grid_export_limit_kw=120.0,
    )
    mod_mono = replace(mod, bifaciality_factor=0.0)
    wf_mono_hi_alb, _, _, _ = run_pv_simulation(weather_week, site_base, mod_mono, inv)
    wf_mono_zero_alb, _, _, _ = run_pv_simulation(
        weather_week, replace(site_base, albedo=0.0), mod_mono, inv
    )
    # Higher ground-reflected share at 25 deg has steeper incidence => strictly higher IAM loss %
    assert wf_mono_hi_alb.iam_loss_pct > wf_mono_zero_alb.iam_loss_pct

    # Exact quantitative check of front & rear diffuse IAM accounting on bifacial run
    wf_bifi, _, _, _ = run_pv_simulation(weather_week, site_base, mod, inv)
    loc = pvlib.location.Location(site_base.latitude, site_base.longitude, altitude=site_base.elevation_m, tz="UTC")
    solpos = loc.get_solarposition(weather_week.index, pressure=weather_week["pressure"], temperature=weather_week["temp_air"])
    zenith = solpos["apparent_zenith"]
    azimuth = solpos["azimuth"]
    elevation = 90.0 - zenith
    dni_extra = pvlib.irradiance.get_extra_radiation(weather_week.index)
    airmass = pvlib.atmosphere.get_relative_airmass(zenith.clip(upper=89.5))
    poa = pvlib.irradiance.get_total_irradiance(
        surface_tilt=tilt_deg,
        surface_azimuth=180.0,
        solar_zenith=zenith,
        solar_azimuth=azimuth,
        dni=weather_week["dni"],
        ghi=weather_week["ghi"],
        dhi=weather_week["dhi"],
        dni_extra=dni_extra,
        airmass=airmass,
        albedo=site_base.albedo,
        model="perez",
        diffuse_components=True,
    )
    sun_up = elevation.to_numpy(dtype=float) > 0.0
    poa_beam = np.maximum(0.0, np.where(sun_up, np.nan_to_num(poa["poa_direct"].to_numpy(dtype=float), nan=0.0), 0.0))
    poa_sky = np.maximum(0.0, np.where(sun_up, np.nan_to_num(poa["poa_sky_diffuse"].to_numpy(dtype=float), nan=0.0), 0.0))
    poa_gnd = np.maximum(0.0, np.where(sun_up, np.nan_to_num(poa["poa_ground_diffuse"].to_numpy(dtype=float), nan=0.0), 0.0))
    aoi = pvlib.irradiance.aoi(tilt_deg, 180.0, zenith, azimuth)
    iam_beam = np.where(aoi < 90.0, pvlib.iam.martin_ruiz(aoi.clip(0.0, 90.0), a_r=a_r), 0.0)
    iam_front = pvlib.iam.martin_ruiz_diffuse(surface_tilt=tilt_deg, a_r=a_r)
    iam_rear = pvlib.iam.martin_ruiz_diffuse(surface_tilt=180.0 - tilt_deg, a_r=a_r)

    front_eff = poa_beam * iam_beam + poa_sky * float(iam_front["sky"]) + poa_gnd * float(iam_front["ground"])
    ghi_arr = np.maximum(0.0, weather_week["ghi"].to_numpy(dtype=float))
    dhi_arr = np.maximum(0.0, weather_week["dhi"].to_numpy(dtype=float))
    rear_vf = compute_rear_ground_view_factor(tilt_deg, site_base.gcr)
    row_shade_factor = max(0.25, 1.0 - 0.35 * site_base.gcr)
    tilt_rad = math.radians(tilt_deg)
    rear_row_block = math.atan2(0.5 * site_base.gcr * math.sin(tilt_rad), 1.0 + 0.5 * site_base.gcr * math.cos(tilt_rad))
    rear_sky_vf = 0.5 * (1.0 - math.cos(max(0.0, tilt_rad - rear_row_block)))
    rear_irrad = (
        ghi_arr * site_base.albedo * rear_vf * row_shade_factor * float(iam_rear["ground"])
        + dhi_arr * rear_sky_vf * float(iam_rear["sky"])
    )
    expected_eff_kwh_m2 = float(np.sum(front_eff + rear_irrad * mod.bifaciality_factor)) / 1000.0
    assert wf_bifi.poa_effective_kwh_m2 == pytest.approx(expected_eff_kwh_m2, abs=0.02)


# ---------------------------------------------------------------------------
# P4: Rear ground view factor, 3D consistency, vertical E-W, thermal isolation
# ---------------------------------------------------------------------------


def test_p4_rear_ground_view_factor_monotonic_in_tilt_and_gcr() -> None:
    """Rear ground view factor must follow 0.5*(1+cos(tilt)) and decrease monotonically with tilt & GCR."""
    tilts = [0.0, 10.0, 30.0, 60.0, 90.0]
    gcr = 0.40
    dummy_el = np.array([30.0])
    dummy_az = np.array([180.0])

    vf_direct = [compute_rear_ground_view_factor(t, gcr) for t in tilts]
    vf_3d = [
        compute_near_shading(
            solar_elevation_deg=dummy_el,
            solar_azimuth_deg=dummy_az,
            surface_tilt_deg=t,
            surface_azimuth_deg=180.0,
            array_height_m=1.2,
            row_length_m=20.0,
            row_depth_m=2.3,
            gcr=gcr,
            obstacles=[],
        ).rear_view_factor
        for t in tilts
    ]

    for i in range(len(tilts) - 1):
        assert vf_direct[i] > vf_direct[i + 1]
        assert vf_3d[i] > vf_3d[i + 1]

    for t, vf_d, vf_s in zip(tilts, vf_direct, vf_3d, strict=True):
        expected = 0.5 * (1.0 + math.cos(math.radians(t))) * (1.0 - gcr)
        assert vf_d == pytest.approx(expected, abs=1e-9)
        assert vf_s == pytest.approx(vf_d, abs=1e-12)

    gcrs = [0.20, 0.35, 0.50, 0.70]
    vf_by_gcr = [compute_rear_ground_view_factor(30.0, g) for g in gcrs]
    for i in range(len(gcrs) - 1):
        assert vf_by_gcr[i] > vf_by_gcr[i + 1]


def test_p4_3d_shading_no_obstacles_matches_analytic_rear_view_factor() -> None:
    """use_3d_shading=True (no obstacles, gcr=0) must match use_3d_shading=False bifacial optics."""
    mod, inv = _load_ref_equipment()
    weather, _ = load_cached_tmy(AMSTERDAM_CSV)
    weather_slice = weather.iloc[3600:3768]

    cfg_3d = SiteConfig(
        site_name="3D-NoObs",
        latitude=52.37,
        longitude=4.90,
        surface_tilt_deg=35.0,
        surface_azimuth_deg=180.0,
        dc_kwp=100.0,
        gcr=0.0,
        use_3d_shading=True,
        obstacles=[],
        mounting_mode="open_rack",
        grid_export_limit_kw=120.0,
    )
    cfg_2d = replace(cfg_3d, use_3d_shading=False)

    wf_3d, _, _, _ = run_pv_simulation(weather_slice, cfg_3d, mod, inv)
    wf_2d, _, _, _ = run_pv_simulation(weather_slice, cfg_2d, mod, inv)
    assert wf_3d.bifacial_gain_pct == pytest.approx(wf_2d.bifacial_gain_pct, abs=1e-6)
    assert wf_3d.poa_effective_kwh_m2 == pytest.approx(wf_2d.poa_effective_kwh_m2, abs=1e-6)


def test_p4_vertical_90deg_ew_bifacial_gain() -> None:
    """Vertical 90-deg East-West bifacial array must achieve substantial (>20%) bifacial gain."""
    mod, inv = _load_ref_equipment()
    weather, _ = load_cached_tmy(AMSTERDAM_CSV)
    site_ew = SiteConfig(
        site_name="Vertical-EW-Bifacial",
        latitude=52.37,
        longitude=4.90,
        surface_tilt_deg=90.0,
        surface_azimuth_deg=90.0,
        dc_kwp=100.0,
        gcr=0.25,
        albedo=0.25,
        use_3d_shading=False,
        mounting_mode="open_rack",
        grid_export_limit_kw=120.0,
    )
    wf, _, _, _ = run_pv_simulation(weather, site_ew, mod, inv)
    assert 20.0 < wf.bifacial_gain_pct < 120.0


def test_p4_monofacial_vs_bifacial_rear_heat_load_isolation() -> None:
    """At horizontal tilt (0 deg), albedo changes must not heat monofacial cells but must heat bifacial cells."""
    mod_bifi, inv = _load_ref_equipment()
    mod_mono = replace(mod_bifi, bifaciality_factor=0.0)

    # Clear summer day at solar noon so horizontal front ground-reflected POA is identically 0
    times = pd.date_range("2024-06-21 00:00", periods=24, freq="h", tz="UTC")
    hrs = np.arange(24)
    day_sin = np.maximum(0.0, np.sin(np.pi * (hrs - 5.0) / 14.0))
    weather = pd.DataFrame(
        {
            "ghi": 950.0 * day_sin,
            "dni": 820.0 * day_sin,
            "dhi": 160.0 * day_sin,
            "temp_air": np.full(24, 25.0),
            "wind_speed": np.full(24, 1.5),
            "wind_direction": np.full(24, 180.0),
            "pressure": np.full(24, 101325.0),
        },
        index=times,
    )
    site_low = SiteConfig(
        site_name="Horizontal-LowAlbedo",
        latitude=52.37,
        longitude=4.90,
        surface_tilt_deg=0.0,
        surface_azimuth_deg=180.0,
        dc_kwp=100.0,
        gcr=0.35,
        albedo=0.05,
        use_3d_shading=False,
        mounting_mode="open_rack",
        grid_export_limit_kw=120.0,
    )
    site_high = replace(site_low, site_name="Horizontal-HighAlbedo", albedo=0.80)

    wf_m_lo, _, _, tc_m_lo = run_pv_simulation(weather, site_low, mod_mono, inv)
    wf_m_hi, _, _, tc_m_hi = run_pv_simulation(weather, site_high, mod_mono, inv)
    assert float(np.max(np.abs(tc_m_hi - tc_m_lo))) == pytest.approx(0.0, abs=1e-9)
    assert wf_m_hi.mean_cell_temp_day_c - wf_m_lo.mean_cell_temp_day_c == pytest.approx(0.0, abs=1e-9)

    wf_b_lo, _, _, tc_b_lo = run_pv_simulation(weather, site_low, mod_bifi, inv)
    wf_b_hi, _, _, tc_b_hi = run_pv_simulation(weather, site_high, mod_bifi, inv)
    assert wf_b_hi.mean_cell_temp_day_c - wf_b_lo.mean_cell_temp_day_c > 2.0
    assert float(np.max(tc_b_hi - tc_b_lo)) > 2.0


# ---------------------------------------------------------------------------
# T1: cfd_floating_pv zero water-cooling double-counting vs OpenFOAM surrogate
# ---------------------------------------------------------------------------


def test_t1_cfd_floating_pv_exact_openfoam_calibration_match() -> None:
    """At OpenFOAM calibration conditions, cfd_floating_pv must match T_a + POA/(u0+u1*v) to 1e-6 C."""
    surrogate = load_openfoam_surrogate()
    eq = surrogate["surfaces"]["floating_pv"]["faiman_equivalent"]
    u0 = float(eq["u0"])
    u1 = float(eq["u1"])

    winds = np.array([1.0, 2.0, 4.0, 6.0], dtype=float)
    times = pd.date_range("2024-06-21 10:00", periods=len(winds), freq="h", tz="UTC")
    poa = pd.Series(np.full(len(winds), 800.0), index=times)
    t_air = pd.Series(np.full(len(winds), 25.0), index=times)
    ws = pd.Series(winds, index=times)
    wd = pd.Series(np.full(len(winds), 180.0), index=times)

    site = SiteConfig(
        site_name="OpenFOAM-Calib-FPV",
        latitude=52.37,
        longitude=4.90,
        mounting_mode="cfd_floating_pv",
    )
    t_cell = compute_cell_temperature(poa, t_air, ws, wd, site)
    expected = 25.0 + 800.0 / (u0 + u1 * winds)

    for actual_c, expected_c in zip(t_cell.to_numpy(dtype=float), expected, strict=True):
        assert actual_c == pytest.approx(expected_c, abs=1e-6)


def test_t1_cfd_floating_pv_diurnal_zero_double_count_and_cooler_than_cfd_land() -> None:
    """Under diurnal 18..36 C ambient swing, cfd_floating_pv has 0 C bias vs surrogate and stays 1.5..5.0 C cooler than cfd_land."""
    surrogate = load_openfoam_surrogate()
    eq_fpv = surrogate["surfaces"]["floating_pv"]["faiman_equivalent"]
    u0_fpv = float(eq_fpv["u0"])
    u1_fpv = float(eq_fpv["u1"])

    n_hrs = 72
    times = pd.date_range("2024-07-15 00:00", periods=n_hrs, freq="h", tz="UTC")
    hrs = np.arange(n_hrs, dtype=float)
    t_air_arr = 27.0 - 9.0 * np.cos(2.0 * np.pi * (hrs - 3.0) / 24.0)  # 18..36 C
    day_sin = np.maximum(0.0, np.sin(np.pi * ((hrs % 24.0) - 5.0) / 14.0))
    poa_arr = 950.0 * day_sin
    ws_arr = np.full(n_hrs, 2.0)

    poa = pd.Series(poa_arr, index=times)
    t_air = pd.Series(t_air_arr, index=times)
    ws = pd.Series(ws_arr, index=times)
    wd = pd.Series(np.full(n_hrs, 180.0), index=times)

    site_fpv = SiteConfig(
        site_name="Diurnal-CFD-FPV",
        latitude=37.39,
        longitude=-5.98,
        mounting_mode="cfd_floating_pv",
    )
    site_land = replace(site_fpv, site_name="Diurnal-CFD-Land", mounting_mode="cfd_land")

    t_fpv = compute_cell_temperature(poa, t_air, ws, wd, site_fpv).to_numpy(dtype=float)
    t_land = compute_cell_temperature(poa, t_air, ws, wd, site_land).to_numpy(dtype=float)

    t_expected = t_air_arr + poa_arr / (u0_fpv + u1_fpv * ws_arr)
    assert float(np.max(np.abs(t_fpv - t_expected))) == pytest.approx(0.0, abs=1e-6)

    day_sun = poa_arr >= 400.0
    assert np.any(day_sun)
    cooling_delta = t_land[day_sun] - t_fpv[day_sun]
    assert np.all(cooling_delta >= 1.5)
    assert np.all(cooling_delta <= 5.0)
