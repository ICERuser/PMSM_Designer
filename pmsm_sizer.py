#!/usr/bin/env python3
"""Analytical electromagnetic sizing and design output generator for 3-phase SPM PMSMs."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any, Dict

import yaml


MU0 = 4.0e-7 * math.pi


def load_design_spec(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _solve_coil_height(r_s3: float, z_slots: int, tooth_w: float, target_area: float) -> float:
    """Solve trapezoidal slot coil height h_coil for area = ((pi*(r_s3 + r_s4)/Z) - w_t) * h_coil."""
    # Let w3 = 2*pi*r_s3/Z - w_t, slope s = pi/Z, area(h) = (w3 + s*h) * h = target_area
    w3 = 2.0 * math.pi * r_s3 / z_slots - tooth_w
    s = math.pi / z_slots
    if w3 <= 0.0:
        raise ValueError(
            f"Stator tooth width ({tooth_w*1e3:.2f} mm) exceeds slot pitch at r_S3 ({r_s3*1e3:.2f} mm)."
        )
    disc = w3 * w3 + 4.0 * s * target_area
    h_coil = (-w3 + math.sqrt(disc)) / (2.0 * s)
    return max(h_coil, 6.0e-3)


def size_pmsm(spec: Dict[str, Any]) -> Dict[str, Any]:
    """Perform analytical sizing of a 3-phase integer-slot surface-mounted PMSM."""
    sp = spec["specifications"]
    mat = spec["materials"]
    ld = spec["loading_targets"]
    gm = spec["geometry"]

    poles = int(sp["poles"])
    if poles < 2 or poles % 2 != 0:
        raise ValueError(f"poles must be an even integer >= 2, got {poles}")
    p = poles // 2
    q = int(sp["slots_per_pole_per_phase"])
    if q < 1:
        raise ValueError(f"slots_per_pole_per_phase must be >= 1, got {q}")
    z_slots = 6 * p * q
    a_par = int(sp.get("parallel_branches", 1))
    if p % a_par != 0 and a_par != 1:
        raise ValueError(f"parallel_branches ({a_par}) must divide pole pairs ({p})")

    p_rated = float(sp["rated_power_W"])
    rpm = float(sp["rated_speed_rpm"])
    v_dc = float(sp["dc_bus_voltage_V"])
    v_util = float(sp.get("voltage_utilization", 0.90))

    omega_m = rpm * 2.0 * math.pi / 60.0
    freq_e = p * rpm / 60.0
    omega_e = 2.0 * math.pi * freq_e
    t_target = p_rated / omega_m

    br = float(mat["magnet_remanence_T"])
    mu_rm = float(mat.get("magnet_rel_permeability", 1.0))
    sigma_cu = float(mat.get("copper_conductivity_S_m", 5.8e7))

    bg_target = float(ld["airgap_flux_density_T"])
    a1_target = float(ld["electric_loading_A_m"])
    bt_target = float(ld["tooth_flux_density_T"])
    bys_target = float(ld["stator_yoke_flux_density_T"])
    byr_target = float(ld["rotor_yoke_flux_density_T"])
    j_target = float(ld["current_density_A_mm2"]) * 1.0e6  # A/m^2
    k_fill_target = float(ld["slot_fill_factor"])

    alpha_pm = float(gm["magnet_pole_arc_ratio"])
    g = float(gm["airgap_mm"]) * 1.0e-3
    b_so = float(gm["slot_opening_width_mm"]) * 1.0e-3
    h_so = float(gm["slot_opening_height_mm"]) * 1.0e-3
    h_w = float(gm["wedge_height_mm"]) * 1.0e-3
    k_3d = float(gm.get("end_winding_factor", 1.5))
    aspect = float(gm.get("aspect_ratio_L_over_D", 0.75))

    # Fundamental winding factor for full-pitch integer-slot 3-phase winding
    k_p1 = 1.0
    k_d1 = math.sin(math.pi / 6.0) / (q * math.sin(math.pi / (6.0 * q)))
    k_w1 = k_p1 * k_d1

    # Fundamental airgap flux density and tangential stress
    bg1_peak = (4.0 / math.pi) * bg_target * math.sin(0.5 * math.pi * alpha_pm)
    sigma_tan = 0.5 * bg1_peak * (math.sqrt(2.0) * a1_target) * k_w1

    # Main dimensions D_i and L_stk
    di_ov = gm.get("stator_bore_diameter_mm")
    lstk_ov = gm.get("axial_length_mm")
    if di_ov is not None and lstk_ov is not None:
        d_i = float(di_ov) * 1.0e-3
        l_stk = float(lstk_ov) * 1.0e-3
    elif di_ov is not None:
        d_i = float(di_ov) * 1.0e-3
        l_stk = (2.0 * t_target) / (math.pi * d_i * d_i * sigma_tan)
        l_stk = round(l_stk * 2.0e3) / 2.0e3
    elif lstk_ov is not None:
        l_stk = float(lstk_ov) * 1.0e-3
        d_i = math.sqrt((2.0 * t_target) / (math.pi * l_stk * sigma_tan))
        d_i = round(d_i * 2.0e3) / 2.0e3
    else:
        d_i = ((2.0 * t_target) / (math.pi * aspect * sigma_tan)) ** (1.0 / 3.0)
        d_i = round(d_i * 2.0e3) / 2.0e3
        l_stk = round((aspect * d_i) * 2.0e3) / 2.0e3

    tau_p = math.pi * d_i / poles
    tau_s = math.pi * d_i / z_slots

    # Carter factor & magnet height
    gamma_carter = (b_so / g) ** 2 / (5.0 + b_so / g)
    k_c = tau_s / (tau_s - gamma_carter * g)
    c_phi = 1.05  # minor iron MMF + fringing allowance
    if gm.get("magnet_thickness_mm") is not None:
        h_m = float(gm["magnet_thickness_mm"]) * 1.0e-3
    else:
        if bg_target >= br:
            raise ValueError("Target airgap flux density must be < magnet remanence Br.")
        h_m = mu_rm * k_c * g * c_phi * (bg_target / (br - bg_target))
        h_m = max(round(h_m * 1.0e4) / 1.0e4, 2.0e-3)

    # Recompute analytical Bg from actual h_m
    bg_actual = br * (h_m / mu_rm) / (h_m / mu_rm + k_c * g * c_phi)
    bg1_peak = (4.0 / math.pi) * bg_actual * math.sin(0.5 * math.pi * alpha_pm)

    # Radii on rotor
    r_s1 = 0.5 * d_i
    r_r_mag = r_s1 - g
    r_r_fe = r_r_mag - h_m

    # Tooth width & yoke heights
    if gm.get("tooth_width_mm") is not None:
        tooth_w = float(gm["tooth_width_mm"]) * 1.0e-3
    else:
        tooth_w = round((bg_actual / bt_target * tau_s) * 1.0e4) / 1.0e4

    # Check slot opening fits between adjacent teeth
    if b_so >= (tau_s - tooth_w) * 0.9:
        b_so = round(0.5 * (tau_s - tooth_w) * 1.0e4) / 1.0e4

    phi_pole = alpha_pm * bg_actual * tau_p * l_stk
    h_ys = round((0.5 * phi_pole / (bys_target * l_stk)) * 1.0e4) / 1.0e4
    h_yr = round((0.5 * phi_pole / (byr_target * l_stk)) * 1.0e4) / 1.0e4

    if gm.get("rotor_inner_diameter_mm") is not None:
        r_r_in = 0.5 * float(gm["rotor_inner_diameter_mm"]) * 1.0e-3
    else:
        r_r_in = max(r_r_fe - h_yr, 6.0e-3)

    # Turns per coil from voltage headroom
    v_ph_limit = v_dc / math.sqrt(3.0)
    e0_target = 0.88 * v_util * v_ph_limit
    psi_m_target = e0_target / omega_e
    if gm.get("turns_per_coil") is not None:
        n_c = int(gm["turns_per_coil"])
    else:
        n_c_float = (psi_m_target * a_par) / (k_w1 * q * d_i * l_stk * bg1_peak)
        n_c = max(int(round(n_c_float)), 1)

    # Exact PM flux linkage & required Iq current
    n_ph = (p * q * n_c) / a_par
    phi_1 = (d_i * l_stk / p) * bg1_peak
    psi_m = k_w1 * n_ph * phi_1
    e0_peak = omega_e * psi_m
    e0_rms = e0_peak / math.sqrt(2.0)

    iq_peak = t_target / (1.5 * p * psi_m)
    i_ph_rms = iq_peak / math.sqrt(2.0)
    i_path_rms = i_ph_rms / a_par
    a1_actual = (z_slots * (n_c / a_par) * i_ph_rms) / (math.pi * d_i)

    # Slot coil geometry
    r_s2 = r_s1 + h_so
    r_s3 = r_s2 + h_w
    a_cu_slot = (n_c * i_path_rms) / j_target
    a_coil_req = a_cu_slot / k_fill_target

    if gm.get("slot_depth_mm") is not None:
        h_s = float(gm["slot_depth_mm"]) * 1.0e-3
        h_coil = h_s - h_so - h_w
        if h_coil <= 2.0e-3:
            raise ValueError("slot_depth_mm is too small for h_so + h_w.")
    else:
        h_coil = _solve_coil_height(r_s3, z_slots, tooth_w, a_coil_req)
        h_coil = round(h_coil * 1.0e4) / 1.0e4
        h_s = h_so + h_w + h_coil

    r_s4 = r_s3 + h_coil
    bs_3 = 2.0 * math.pi * r_s3 / z_slots - tooth_w
    bs_4 = 2.0 * math.pi * r_s4 / z_slots - tooth_w
    a_coil_actual = 0.5 * (bs_3 + bs_4) * h_coil
    k_fill_actual = a_cu_slot / a_coil_actual
    j_actual = (n_c * i_path_rms) / (k_fill_target * a_coil_actual)

    if gm.get("stator_outer_diameter_mm") is not None:
        r_s5 = 0.5 * float(gm["stator_outer_diameter_mm"]) * 1.0e-3
        h_ys = r_s5 - r_s4
        if h_ys <= 2.0e-3:
            raise ValueError("stator_outer_diameter_mm leaves insufficient stator yoke height.")
    else:
        r_s5 = r_s4 + h_ys

    # Phase resistance (using target fill factor for actual wire sizing)
    n_slots_per_phase = 2 * p * q
    r_s = k_3d * (n_slots_per_phase / (a_par ** 2)) * (l_stk * (n_c ** 2)) / (
        sigma_cu * k_fill_target * a_coil_actual
    )

    # Analytical 2D d/q inductances (SPM: Ld ≈ Lq)
    g_eff_mag = k_c * g + h_m / mu_rm
    l_m = (3.0 / math.pi) * MU0 * ((k_w1 * n_ph / p) ** 2) * (d_i * l_stk / g_eff_mag)
    bs_avg = 0.5 * (bs_3 + bs_4)
    lambda_slot = (h_coil / (3.0 * bs_avg)) + (2.0 * h_w / (bs_avg + b_so)) + (h_so / b_so)
    l_slot = (n_slots_per_phase / (a_par ** 2)) * MU0 * l_stk * (n_c ** 2) * lambda_slot
    l_d_2d = l_m + l_slot
    l_q_2d = l_d_2d

    # Terminal voltage & losses at rated point (Id=0, Iq=iq_peak)
    v_d = -omega_e * l_q_2d * iq_peak
    v_q = e0_peak + r_s * iq_peak
    v_ph_peak = math.hypot(v_d, v_q)
    v_ph_rms = v_ph_peak / math.sqrt(2.0)
    p_cu = 3.0 * (i_ph_rms ** 2) * r_s
    p_em = t_target * omega_m
    eff_cu_only = p_em / (p_em + p_cu)

    # Peak iron flux densities (analytical)
    b_tooth_est = bg_actual * tau_s / tooth_w
    b_yoke_s_est = 0.5 * phi_pole / (h_ys * l_stk)
    b_yoke_r_est = 0.5 * phi_pole / ((r_r_fe - r_r_in) * l_stk)

    return {
        "motor_name": spec["motor_name"],
        "topology": spec.get("topology", "surface_pm_internal_rotor"),
        "ratings": {
            "rated_power_W": p_rated,
            "rated_speed_rpm": rpm,
            "rated_torque_Nm": t_target,
            "electrical_frequency_Hz": freq_e,
            "omega_mech_rad_s": omega_m,
            "omega_elec_rad_s": omega_e,
            "dc_bus_voltage_V": v_dc,
            "max_phase_peak_voltage_V": v_ph_limit,
        },
        "winding": {
            "poles": poles,
            "pole_pairs": p,
            "slots_per_pole_per_phase": q,
            "stator_slots": z_slots,
            "parallel_branches": a_par,
            "turns_per_coil": n_c,
            "effective_series_turns_per_phase": n_ph,
            "winding_factor_kw1": k_w1,
            "slot_fill_factor": k_fill_target,
            "actual_fill_factor_at_target_J": k_fill_actual,
            "end_winding_factor": k_3d,
            "copper_conductivity_S_m": sigma_cu,
        },
        "materials": {
            "magnet_remanence_T": br,
            "magnet_rel_permeability": mu_rm,
            "iron_bh_mode": mat["iron_bh_mode"],
            "iron_bh_law_type": int(mat.get("iron_bh_law_type", 3)),
            "iron_linear_mur": float(mat.get("iron_linear_mur", 1000.0)),
        },
        "geometry_m": {
            "axial_length": l_stk,
            "airgap": g,
            "stator_bore_diameter": d_i,
            "stator_outer_diameter": 2.0 * r_s5,
            "rotor_inner_radius": r_r_in,
            "rotor_iron_outer_radius": r_r_fe,
            "rotor_magnet_outer_radius": r_r_mag,
            "magnet_height": h_m,
            "magnet_pole_arc_ratio": alpha_pm,
            "magnet_half_angle_rad": 0.5 * alpha_pm * (math.pi / poles * 2.0) * 0.5,
            "stator_rS1": r_s1,
            "stator_rS2": r_s2,
            "stator_rS3": r_s3,
            "stator_rS4": r_s4,
            "stator_rS5": r_s5,
            "slot_opening_width": b_so,
            "slot_opening_height": h_so,
            "wedge_height": h_w,
            "coil_height": h_coil,
            "slot_depth": h_s,
            "tooth_width": tooth_w,
            "coil_width_inner": bs_3,
            "coil_width_outer": bs_4,
            "coil_area_m2": a_coil_actual,
            "stator_yoke_height": h_ys,
            "rotor_yoke_height": r_r_fe - r_r_in,
        },
        "analytical_performance": {
            "airgap_flux_density_flat_T": bg_actual,
            "airgap_flux_density_fund_peak_T": bg1_peak,
            "electric_loading_rms_A_m": a1_actual,
            "tangential_stress_Pa": sigma_tan,
            "pm_flux_linkage_Wb": psi_m,
            "no_load_back_emf_phase_peak_V": e0_peak,
            "no_load_back_emf_phase_rms_V": e0_rms,
            "no_load_back_emf_line_rms_V": e0_rms * math.sqrt(3.0),
            "rated_iq_peak_A": iq_peak,
            "rated_phase_current_rms_A": i_ph_rms,
            "current_density_A_mm2": j_actual * 1.0e-6,
            "phase_resistance_ohm": r_s,
            "ld_2d_H": l_d_2d,
            "lq_2d_H": l_q_2d,
            "terminal_phase_peak_voltage_V": v_ph_peak,
            "terminal_phase_rms_voltage_V": v_ph_rms,
            "voltage_utilization_ratio": v_ph_peak / v_ph_limit,
            "copper_loss_W": p_cu,
            "electromagnetic_power_W": p_em,
            "efficiency_excl_iron_W_ratio": eff_cu_only,
            "est_tooth_flux_density_T": b_tooth_est,
            "est_stator_yoke_flux_density_T": b_yoke_s_est,
            "est_rotor_yoke_flux_density_T": b_yoke_r_est,
        },
        "fea_settings": spec["fea_settings"],
        "verification_criteria": spec["verification_criteria"],
    }


def format_design_summary(design: Dict[str, Any]) -> str:
    r = design["ratings"]
    w = design["winding"]
    g = design["geometry_m"]
    p = design["analytical_performance"]
    lines = [
        f"=== PMSM Analytical Design Output: {design['motor_name']} ===",
        f"Topology          : {w['poles']}-pole / {w['stator_slots']}-slot (q={w['slots_per_pole_per_phase']}), parallel branches={w['parallel_branches']}",
        f"Target Rating     : {r['rated_power_W']:.1f} W @ {r['rated_speed_rpm']:.1f} rpm -> T_rated = {r['rated_torque_Nm']:.3f} Nm, f_e = {r['electrical_frequency_Hz']:.2f} Hz",
        f"Main Dimensions   : Bore Di = {g['stator_bore_diameter']*1e3:.2f} mm, OD = {g['stator_outer_diameter']*1e3:.2f} mm, Stack L = {g['axial_length']*1e3:.2f} mm",
        f"Airgap & Magnet   : g = {g['airgap']*1e3:.2f} mm, hm = {g['magnet_height']*1e3:.2f} mm, arc ratio = {g['magnet_pole_arc_ratio']:.2f}, Br = {design['materials']['magnet_remanence_T']:.2f} T",
        f"Stator Slot/Tooth : wt = {g['tooth_width']*1e3:.2f} mm, hs = {g['slot_depth']*1e3:.2f} mm, hys = {g['stator_yoke_height']*1e3:.2f} mm, Acu_slot = {g['coil_area_m2']*1e6:.2f} mm^2",
        f"Winding           : Nc = {w['turns_per_coil']} turns/slot, kw1 = {w['winding_factor_kw1']:.4f}, J = {p['current_density_A_mm2']:.2f} A/mm^2",
        f"Electromagnetics  : Bg = {p['airgap_flux_density_flat_T']:.3f} T (B1={p['airgap_flux_density_fund_peak_T']:.3f} T), psi_m = {p['pm_flux_linkage_Wb']:.4f} Wb",
        f"Voltage & Current : E0_rms = {p['no_load_back_emf_phase_rms_V']:.2f} V (L-L {p['no_load_back_emf_line_rms_V']:.2f} V), Iq_pk = {p['rated_iq_peak_A']:.2f} A (I_rms = {p['rated_phase_current_rms_A']:.2f} A)",
        f"Terminal Check    : Vph_pk = {p['terminal_phase_peak_voltage_V']:.2f} V / {r['max_phase_peak_voltage_V']:.2f} V limit (util = {p['voltage_utilization_ratio']*100:.1f}%)",
        f"Impedance & Loss  : Rs = {p['phase_resistance_ohm']:.4f} ohm, Ld=Lq(2D) = {p['ld_2d_H']*1e3:.3f} mH, P_cu = {p['copper_loss_W']:.1f} W",
        f"Est. Iron |B|     : Tooth = {p['est_tooth_flux_density_T']:.2f} T, Stator yoke = {p['est_stator_yoke_flux_density_T']:.2f} T, Rotor yoke = {p['est_rotor_yoke_flux_density_T']:.2f} T",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Size a PMSM motor from YAML design spec.")
    parser.add_argument("design_yaml", type=Path, help="Input YAML design file")
    parser.add_argument(
        "-o", "--output", type=Path, default=Path("design_output.json"),
        help="Output JSON path (default: design_output.json)"
    )
    args = parser.parse_args()

    spec = load_design_spec(args.design_yaml)
    design = size_pmsm(spec)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as f:
        json.dump(design, f, indent=2)
    yaml_out = args.output.with_suffix(".yaml")
    with yaml_out.open("w", encoding="utf-8") as f:
        yaml.safe_dump(design, f, sort_keys=False)

    print(format_design_summary(design))
    print(f"\nSaved design output to {args.output} and {yaml_out}")


if __name__ == "__main__":
    main()
