#!/usr/bin/env python3
"""Run ONELAB (Gmsh + GetDP) FEA verification suite on a generated PMSM model."""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


VT_PATTERN = re.compile(
    r"VT\(([^)]+)\)\{([^}]+)\};"
)


def _run_cmd(cmd: List[str], cwd: Path) -> str:
    proc = subprocess.run(
        cmd,
        cwd=str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Command failed (exit {proc.returncode}): {' '.join(cmd)}\n"
            f"--- Output ---\n{proc.stdout}"
        )
    return proc.stdout


def _read_dat(path: Path) -> Tuple[np.ndarray, np.ndarray]:
    times: List[float] = []
    vals: List[float] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split()
        if len(parts) >= 2:
            times.append(float(parts[0]))
            vals.append(float(parts[1]))
    return np.asarray(times, dtype=float), np.asarray(vals, dtype=float)


def _parse_pos_triangles(path: Path) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Parse Gmsh parsed-pos VT(...) entries -> (cx, cy, bx, by, |B|) centroids & field."""
    text = path.read_text(encoding="utf-8")
    cx, cy, bmag, bx_list, by_list = [], [], [], [], []
    for m in VT_PATTERN.finditer(text):
        coords = [float(v) for v in m.group(1).split(",")]
        vecs = [float(v) for v in m.group(2).split(",")]
        x = (coords[0] + coords[3] + coords[6]) / 3.0
        y = (coords[1] + coords[4] + coords[7]) / 3.0
        bx = (vecs[0] + vecs[3] + vecs[6]) / 3.0
        by = (vecs[1] + vecs[4] + vecs[7]) / 3.0
        cx.append(x)
        cy.append(y)
        bx_list.append(bx)
        by_list.append(by)
        bmag.append(math.hypot(bx, by))
    return (
        np.asarray(cx, dtype=float),
        np.asarray(cy, dtype=float),
        np.asarray(bmag, dtype=float),
        np.column_stack([bx_list, by_list]) if bx_list else np.zeros((0, 2)),
    )


def _fft_fundamental_and_thd(y: np.ndarray) -> Tuple[float, float]:
    """Compute fundamental amplitude and THD [%] of a uniformly sampled single-period waveform."""
    n = len(y)
    spec = np.fft.rfft(y) * (2.0 / n)
    # Handle slight sampling mismatch by taking dominant harmonic near index 1
    mags = np.abs(spec)
    mags[0] = 0.0
    fund_idx = 1 if mags[1] >= 0.5 * np.max(mags) else int(np.argmax(mags))
    fund = float(mags[fund_idx])
    harmonics = mags[2:]
    thd = float(100.0 * np.sqrt(np.sum(harmonics ** 2)) / fund) if fund > 1e-12 else 0.0
    return fund, thd


def _clean_res(model_dir: Path) -> None:
    res_dir = model_dir / "res"
    if res_dir.exists():
        shutil.rmtree(res_dir)


def run_verification(design: Dict[str, Any], model_dir: Path, out_dir: Path) -> Dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    r = design["ratings"]
    g = design["geometry_m"]
    w = design["winding"]
    a_perf = design["analytical_performance"]
    f = design["fea_settings"]
    crit = design["verification_criteria"]

    p = int(w["pole_pairs"])
    iq_rated = float(a_perf["rated_iq_peak_A"])
    omega_m = float(r["omega_mech_rad_s"])
    omega_e = float(r["omega_elec_rad_s"])
    steps_per_cycle = int(f.get("time_steps_per_elec_cycle", 36))
    elec_deg_mech = 360.0 / p
    delta_theta_deg = elec_deg_mech / steps_per_cycle
    # TimeLoopTheta skips step 1 (t=0), so add 1 extra step to get full 1-period output
    theta_max_deg = elec_deg_mech + delta_theta_deg

    # 1. Mesh with Gmsh (MSH2 format for GetDP 3.2 compatibility)
    gmsh_out = _run_cmd(
        ["gmsh", "motor.geo", "-2", "-format", "msh2", "-v", "1", "-o", "motor.msh"],
        model_dir,
    )
    # Transient mesh with tiny non-rational offset avoids MovingBand2D Delauny_1234 node collinearity
    transient_angle_deg = 0.137
    if f.get("verify_no_load", True) or f.get("verify_rated_load", True):
        _run_cmd(
            [
                "gmsh", "motor.geo", "-2", "-format", "msh2",
                "-setnumber", "InitialRotorAngle_deg", f"{transient_angle_deg}",
                "-v", "1", "-o", "motor_transient.msh",
            ],
            model_dir,
        )
    msh_text = (model_dir / "motor.msh").read_text(encoding="utf-8", errors="ignore")
    nodes_match = re.search(r"\$Nodes\s+(\d+)", msh_text)
    elems_match = re.search(r"\$Elements\s+(\d+)", msh_text)
    mesh_info = {
        "nodes": int(nodes_match.group(1)) if nodes_match else None,
        "elements": int(elems_match.group(1)) if elems_match else None,
        "gmsh_log_tail": gmsh_out.strip().splitlines()[-5:] if gmsh_out.strip() else [],
    }

    results: Dict[str, Any] = {
        "motor_name": design["motor_name"],
        "mesh": mesh_info,
        "tests": {},
        "checks": [],
        "overall_passed": True,
    }

    # 2. Static Verification (0 deg & half-slot-pitch average + Park d/q orthogonality)
    if f.get("verify_static", True):
        z_slots = int(w["stator_slots"])
        half_slot_deg = 180.0 / z_slots
        _run_cmd(
            [
                "gmsh", "motor.geo", "-2", "-format", "msh2",
                "-setnumber", "InitialRotorAngle_deg", f"{half_slot_deg:.6f}",
                "-v", "1", "-o", "motor_halfslot.msh",
            ],
            model_dir,
        )

        _clean_res(model_dir)
        _run_cmd(
            [
                "getdp", "motor.pro", "-msh", "motor.msh",
                "-setnumber", "Flag_PrintFields", "0",
                "-setnumber", "Flag_AnalysisType", "0",
                "-setnumber", "Flag_SrcType_Stator", "1",
                "-setnumber", "ID", "0",
                "-setnumber", "IQ", f"{iq_rated:.8f}",
                "-solve", "Analysis", "-pos", "Get_IronFields", "-v", "2",
            ],
            model_dir,
        )
        _, ts_q0 = _read_dat(model_dir / "res/Ts.dat")
        _, tr_q0 = _read_dat(model_dir / "res/Tr.dat")
        _, fd_q0 = _read_dat(model_dir / "res/Flux_d.dat")
        _, fq_q0 = _read_dat(model_dir / "res/Flux_q.dat")

        _clean_res(model_dir)
        _run_cmd(
            [
                "getdp", "motor.pro", "-msh", "motor_halfslot.msh",
                "-setnumber", "InitialRotorAngle_deg", f"{half_slot_deg:.6f}",
                "-setnumber", "Flag_PrintFields", "0",
                "-setnumber", "Flag_AnalysisType", "0",
                "-setnumber", "Flag_SrcType_Stator", "1",
                "-setnumber", "ID", "0",
                "-setnumber", "IQ", f"{iq_rated:.8f}",
                "-solve", "Analysis", "-v", "2",
            ],
            model_dir,
        )
        _, ts_qh = _read_dat(model_dir / "res/Ts.dat")
        _, tr_qh = _read_dat(model_dir / "res/Tr.dat")

        # Pure d-axis test to verify Park alignment
        _clean_res(model_dir)
        _run_cmd(
            [
                "getdp", "motor.pro", "-msh", "motor.msh",
                "-setnumber", "Flag_PrintFields", "0",
                "-setnumber", "Flag_AnalysisType", "0",
                "-setnumber", "Flag_SrcType_Stator", "1",
                "-setnumber", "ID", f"{iq_rated:.8f}",
                "-setnumber", "IQ", "0",
                "-solve", "Analysis", "-v", "2",
            ],
            model_dir,
        )
        _, ts_d = _read_dat(model_dir / "res/Ts.dat")
        _, fd_d = _read_dat(model_dir / "res/Flux_d.dat")
        _, fq_d = _read_dat(model_dir / "res/Flux_q.dat")

        ts_static_avg = 0.5 * (float(ts_q0[-1]) + float(ts_qh[-1]))
        tr_static_avg = 0.5 * (float(tr_q0[-1]) + float(tr_qh[-1]))

        results["tests"]["static"] = {
            "iq_rated_stator_torque_0deg_Nm": float(ts_q0[-1]),
            "iq_rated_stator_torque_halfslot_Nm": float(ts_qh[-1]),
            "iq_rated_stator_torque_Nm": ts_static_avg,
            "iq_rated_rotor_torque_Nm": tr_static_avg,
            "iq_rated_flux_d_Wb": float(fd_q0[-1]),
            "iq_rated_flux_q_Wb": float(fq_q0[-1]),
            "id_rated_stator_torque_Nm": float(ts_d[-1]),
            "id_rated_flux_d_Wb": float(fd_d[-1]),
            "id_rated_flux_q_Wb": float(fq_d[-1]),
        }

    # 3. Time-Domain No-Load (Back-EMF & Cogging Torque)
    t_nl = fa = fb = fc = ts_nl = np.array([])
    ea_num = np.array([])
    if f.get("verify_no_load", True):
        _clean_res(model_dir)
        _run_cmd(
            [
                "getdp", "motor.pro", "-msh", "motor_transient.msh",
                "-setnumber", "InitialRotorAngle_deg", f"{transient_angle_deg}",
                "-setnumber", "Flag_PrintFields", "0",
                "-setnumber", "Flag_AnalysisType", "1",
                "-setnumber", "Flag_SrcType_Stator", "1",
                "-setnumber", "ID", "0",
                "-setnumber", "IQ", "0",
                "-setnumber", "thetaMax_deg", f"{theta_max_deg:.6f}",
                "-setnumber", "delta_theta_deg", f"{delta_theta_deg:.6f}",
                "-solve", "Analysis", "-v", "2",
            ],
            model_dir,
        )
        t_nl, fa = _read_dat(model_dir / "res/Flux_a.dat")
        _, fb = _read_dat(model_dir / "res/Flux_b.dat")
        _, fc = _read_dat(model_dir / "res/Flux_c.dat")
        _, fd_nl = _read_dat(model_dir / "res/Flux_d.dat")
        _, ts_nl = _read_dat(model_dir / "res/Ts.dat")

        # Periodic spectral/central derivative for back-EMF e = -d(psi)/dt
        dt = float(np.mean(np.diff(t_nl)))
        ea_num = -(np.roll(fa, -1) - np.roll(fa, 1)) / (2.0 * dt)
        psi_m_fund, psi_thd = _fft_fundamental_and_thd(fa)
        e0_peak_fea, e0_thd = _fft_fundamental_and_thd(ea_num)
        # Correct finite-difference sinc rolloff at fundamental frequency
        sinc_corr = (omega_e * dt) / math.sin(omega_e * dt) if abs(omega_e * dt) > 1e-6 else 1.0
        e0_peak_fea *= sinc_corr
        e0_rms_fea = e0_peak_fea / math.sqrt(2.0)

        t_cog_peak = float(np.max(np.abs(ts_nl)))
        t_cog_pp = float(np.max(ts_nl) - np.min(ts_nl))

        results["tests"]["no_load"] = {
            "num_steps": int(len(t_nl)),
            "pm_flux_linkage_mean_Fd_Wb": float(np.mean(fd_nl)),
            "pm_flux_linkage_fund_Wb": psi_m_fund,
            "flux_linkage_thd_pct": psi_thd,
            "back_emf_phase_peak_V": e0_peak_fea,
            "back_emf_phase_rms_V": e0_rms_fea,
            "back_emf_line_rms_V": e0_rms_fea * math.sqrt(3.0),
            "back_emf_thd_pct": e0_thd,
            "cogging_torque_peak_Nm": t_cog_peak,
            "cogging_torque_pp_Nm": t_cog_pp,
            "cogging_torque_pct_of_rated": 100.0 * t_cog_peak / float(r["rated_torque_Nm"]),
        }

    # 4. Time-Domain Rated Load + Iron Flux Density Extraction
    t_ld = ts_ld = tr_ld = np.array([])
    st_cx = st_cy = st_b = rt_cx = rt_cy = rt_b = np.array([])
    if f.get("verify_rated_load", True):
        _clean_res(model_dir)
        _run_cmd(
            [
                "getdp", "motor.pro", "-msh", "motor_transient.msh",
                "-setnumber", "InitialRotorAngle_deg", f"{transient_angle_deg}",
                "-setnumber", "Flag_PrintFields", "0",
                "-setnumber", "Flag_AnalysisType", "1",
                "-setnumber", "Flag_SrcType_Stator", "1",
                "-setnumber", "ID", "0",
                "-setnumber", "IQ", f"{iq_rated:.8f}",
                "-setnumber", "thetaMax_deg", f"{theta_max_deg:.6f}",
                "-setnumber", "delta_theta_deg", f"{delta_theta_deg:.6f}",
                "-solve", "Analysis", "-pos", "Get_IronFields", "-v", "2",
            ],
            model_dir,
        )
        t_ld, ts_ld = _read_dat(model_dir / "res/Ts.dat")
        _, tr_ld = _read_dat(model_dir / "res/Tr.dat")
        _, fd_ld = _read_dat(model_dir / "res/Flux_d.dat")
        _, fq_ld = _read_dat(model_dir / "res/Flux_q.dat")

        st_cx, st_cy, st_b, _ = _parse_pos_triangles(model_dir / "res/b_stator_fe.pos")
        rt_cx, rt_cy, rt_b, _ = _parse_pos_triangles(model_dir / "res/b_rotor_fe.pos")

        st_r = np.hypot(st_cx, st_cy)
        r_s4 = float(g["stator_rS4"])
        teeth_mask = st_r < r_s4
        yoke_s_mask = st_r >= r_s4

        b_teeth = st_b[teeth_mask]
        b_yoke_s = st_b[yoke_s_mask]

        t_avg = float(np.mean(ts_ld))
        t_min = float(np.min(ts_ld))
        t_max = float(np.max(ts_ld))
        t_ripple_pct = 100.0 * (t_max - t_min) / abs(t_avg) if abs(t_avg) > 1e-9 else 0.0

        lq_loaded = float(np.mean(fq_ld)) / iq_rated if iq_rated > 1e-9 else 0.0
        psi_d_loaded = float(np.mean(fd_ld))
        e0_for_v = (
            results["tests"]["no_load"]["back_emf_phase_peak_V"]
            if "no_load" in results["tests"]
            else omega_e * psi_d_loaded
        )
        rs = float(a_perf["phase_resistance_ohm"])
        v_ph_peak_fea = math.hypot(omega_e * lq_loaded * iq_rated, e0_for_v + rs * iq_rated)

        results["tests"]["rated_load"] = {
            "num_steps": int(len(t_ld)),
            "avg_stator_torque_Nm": t_avg,
            "avg_rotor_torque_Nm": float(np.mean(tr_ld)),
            "min_torque_Nm": t_min,
            "max_torque_Nm": t_max,
            "torque_ripple_pp_pct": t_ripple_pct,
            "em_power_W": t_avg * omega_m,
            "mean_flux_d_Wb": psi_d_loaded,
            "mean_flux_q_Wb": float(np.mean(fq_ld)),
            "apparent_lq_loaded_H": lq_loaded,
            "terminal_phase_peak_voltage_V": v_ph_peak_fea,
            "voltage_utilization_ratio": v_ph_peak_fea / float(r["max_phase_peak_voltage_V"]),
            "iron_flux_density_T": {
                "stator_teeth_p99": float(np.percentile(b_teeth, 99)) if len(b_teeth) else 0.0,
                "stator_teeth_max": float(np.max(b_teeth)) if len(b_teeth) else 0.0,
                "stator_yoke_p99": float(np.percentile(b_yoke_s, 99)) if len(b_yoke_s) else 0.0,
                "stator_yoke_max": float(np.max(b_yoke_s)) if len(b_yoke_s) else 0.0,
                "rotor_yoke_p99": float(np.percentile(rt_b, 99)) if len(rt_b) else 0.0,
                "rotor_yoke_max": float(np.max(rt_b)) if len(rt_b) else 0.0,
            },
        }

    # 5. d/q Inductance Verification (b_remanent = 0, static)
    if f.get("verify_inductances", True):
        _clean_res(model_dir)
        _run_cmd(
            [
                "getdp", "motor.pro", "-msh", "motor.msh",
                "-setnumber", "Flag_PrintFields", "0",
                "-setnumber", "Flag_AnalysisType", "0",
                "-setnumber", "Flag_SrcType_Stator", "1",
                "-setnumber", "b_remanent", "0",
                "-setnumber", "ID", f"{iq_rated:.8f}",
                "-setnumber", "IQ", "0",
                "-solve", "Analysis", "-v", "2",
            ],
            model_dir,
        )
        _, fd_ld0 = _read_dat(model_dir / "res/Flux_d.dat")

        _clean_res(model_dir)
        _run_cmd(
            [
                "getdp", "motor.pro", "-msh", "motor.msh",
                "-setnumber", "Flag_PrintFields", "0",
                "-setnumber", "Flag_AnalysisType", "0",
                "-setnumber", "Flag_SrcType_Stator", "1",
                "-setnumber", "b_remanent", "0",
                "-setnumber", "ID", "0",
                "-setnumber", "IQ", f"{iq_rated:.8f}",
                "-solve", "Analysis", "-v", "2",
            ],
            model_dir,
        )
        _, fq_lq0 = _read_dat(model_dir / "res/Flux_q.dat")

        results["tests"]["inductances"] = {
            "ld_unbiased_2d_H": float(fd_ld0[-1]) / iq_rated,
            "lq_unbiased_2d_H": float(fq_lq0[-1]) / iq_rated,
            "analytical_ld_2d_H": float(a_perf["ld_2d_H"]),
        }

    # 6. Evaluate Verification Criteria
    def add_check(name: str, measured: float, target: float, limit_desc: str, passed: bool) -> None:
        results["checks"].append(
            {
                "name": name,
                "measured": measured,
                "reference": target,
                "criterion": limit_desc,
                "passed": bool(passed),
            }
        )
        if not passed:
            results["overall_passed"] = False

    if "static" in results["tests"]:
        st = results["tests"]["static"]
        t_ref = float(r["rated_torque_Nm"])
        err_pct = 100.0 * abs(st["iq_rated_stator_torque_Nm"] - t_ref) / t_ref
        add_check(
            "Static rated torque error [%]",
            err_pct,
            0.0,
            f"<= {crit['torque_tolerance_pct']:.1f}%",
            err_pct <= float(crit["torque_tolerance_pct"]),
        )
        align_ratio = abs(st["id_rated_stator_torque_Nm"]) / max(abs(st["iq_rated_stator_torque_Nm"]), 1e-6)
        add_check(
            "Park d-axis alignment residual |T(Id)/T(Iq)|",
            align_ratio,
            0.0,
            "<= 0.02",
            align_ratio <= 0.02,
        )

    if "no_load" in results["tests"]:
        nl = results["tests"]["no_load"]
        e_ref = float(a_perf["no_load_back_emf_phase_rms_V"])
        e_err_pct = 100.0 * abs(nl["back_emf_phase_rms_V"] - e_ref) / e_ref
        add_check(
            "No-load back-EMF RMS error [%]",
            e_err_pct,
            0.0,
            f"<= {crit['back_emf_tolerance_pct']:.1f}%",
            e_err_pct <= float(crit["back_emf_tolerance_pct"]),
        )
        add_check(
            "Cogging torque [% of rated]",
            nl["cogging_torque_pct_of_rated"],
            0.0,
            f"<= {crit['max_cogging_torque_pct']:.1f}%",
            nl["cogging_torque_pct_of_rated"] <= float(crit["max_cogging_torque_pct"]),
        )

    if "rated_load" in results["tests"]:
        rl = results["tests"]["rated_load"]
        t_ref = float(r["rated_torque_Nm"])
        t_err_pct = 100.0 * abs(rl["avg_stator_torque_Nm"] - t_ref) / t_ref
        add_check(
            "Transient avg torque error [%]",
            t_err_pct,
            0.0,
            f"<= {crit['torque_tolerance_pct']:.1f}%",
            t_err_pct <= float(crit["torque_tolerance_pct"]),
        )
        add_check(
            "Torque ripple peak-to-peak [%]",
            rl["torque_ripple_pp_pct"],
            0.0,
            f"<= {crit['max_torque_ripple_pct']:.1f}%",
            rl["torque_ripple_pp_pct"] <= float(crit["max_torque_ripple_pct"]),
        )
        max_b_p99 = max(
            rl["iron_flux_density_T"]["stator_teeth_p99"],
            rl["iron_flux_density_T"]["stator_yoke_p99"],
            rl["iron_flux_density_T"]["rotor_yoke_p99"],
        )
        add_check(
            "Peak iron flux density (99th pct) [T]",
            max_b_p99,
            1.6,
            f"<= {crit['max_iron_flux_density_T']:.2f} T",
            max_b_p99 <= float(crit["max_iron_flux_density_T"]),
        )
        add_check(
            "Terminal voltage utilization ratio",
            rl["voltage_utilization_ratio"],
            a_perf["voltage_utilization_ratio"],
            f"<= {crit['max_voltage_utilization']:.2f}",
            rl["voltage_utilization_ratio"] <= float(crit["max_voltage_utilization"]),
        )

    # 7. Plots
    _save_plots(
        out_dir / "verification_plots.png",
        design,
        t_nl, fa, ea_num, ts_nl,
        t_ld, ts_ld,
        st_cx, st_cy, st_b, rt_cx, rt_cy, rt_b,
    )

    # 8. Save reports
    (out_dir / "verification_report.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    md_text = _format_markdown_report(design, results)
    (out_dir / "verification_report.md").write_text(md_text, encoding="utf-8")
    print(md_text)
    return results


def _save_plots(
    plot_path: Path,
    design: Dict[str, Any],
    t_nl: np.ndarray,
    fa: np.ndarray,
    ea: np.ndarray,
    ts_nl: np.ndarray,
    t_ld: np.ndarray,
    ts_ld: np.ndarray,
    st_cx: np.ndarray,
    st_cy: np.ndarray,
    st_b: np.ndarray,
    rt_cx: np.ndarray,
    rt_cy: np.ndarray,
    rt_b: np.ndarray,
) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(12, 9))
    rpm = float(design["ratings"]["rated_speed_rpm"])
    p = int(design["winding"]["pole_pairs"])

    # Panel 1: No-load Phase A Flux & Back-EMF
    ax = axes[0, 0]
    if len(t_nl):
        elec_deg = (t_nl - t_nl[0]) * (rpm / 60.0) * 360.0 * p
        ax.plot(elec_deg, fa, "b-", lw=1.8, label="Flux A [Wb]")
        ax2 = ax.twinx()
        ax2.plot(elec_deg, ea, "r--", lw=1.5, label="Back-EMF Ea [V]")
        ax.set_xlabel("Electrical Angle [deg]")
        ax.set_ylabel("Flux Linkage [Wb]", color="b")
        ax2.set_ylabel("Back-EMF [V]", color="r")
        ax.set_title("No-Load Flux Linkage & Back-EMF (Phase A)")
        ax.grid(True, alpha=0.3)
    else:
        ax.set_title("No-Load Test Disabled")

    # Panel 2: Torque Waveforms (Cogging & Rated Load)
    ax = axes[0, 1]
    if len(t_ld):
        elec_deg_ld = (t_ld - t_ld[0]) * (rpm / 60.0) * 360.0 * p
        ax.plot(elec_deg_ld, ts_ld, "g-", lw=2.0, label=f"Loaded Torque (avg={np.mean(ts_ld):.2f} Nm)")
        ax.axhline(design["ratings"]["rated_torque_Nm"], color="k", ls=":", label="Target Torque")
    if len(t_nl):
        elec_deg_nl = (t_nl - t_nl[0]) * (rpm / 60.0) * 360.0 * p
        ax.plot(elec_deg_nl, ts_nl, "m-", lw=1.4, label=f"Cogging Torque (pk={np.max(np.abs(ts_nl)):.2f} Nm)")
    ax.set_xlabel("Electrical Angle [deg]")
    ax.set_ylabel("Torque [Nm]")
    ax.set_title("Electromagnetic & Cogging Torque")
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)

    # Panel 3: Iron Flux Density Distribution Histogram
    ax = axes[1, 0]
    if len(st_b) and len(rt_b):
        r_s4 = float(design["geometry_m"]["stator_rS4"])
        st_r = np.hypot(st_cx, st_cy)
        ax.hist(st_b[st_r < r_s4], bins=30, alpha=0.6, label="Stator Teeth", density=True)
        ax.hist(st_b[st_r >= r_s4], bins=30, alpha=0.6, label="Stator Yoke", density=True)
        ax.hist(rt_b, bins=30, alpha=0.6, label="Rotor Yoke", density=True)
        ax.axvline(design["verification_criteria"]["max_iron_flux_density_T"], color="r", ls="--", label="Limit")
        ax.set_xlabel("|B| [T]")
        ax.set_ylabel("Normalized Density")
        ax.set_title("Iron Core Flux Density Distribution (Rated Load)")
        ax.legend(fontsize=8)
        ax.grid(True, alpha=0.3)
    else:
        ax.set_title("Iron Field Histogram Unavailable")

    # Panel 4: Cross-Section Iron |B| Scatter Map
    ax = axes[1, 1]
    if len(st_b) and len(rt_b):
        all_x = np.concatenate([st_cx, rt_cx]) * 1e3
        all_y = np.concatenate([st_cy, rt_cy]) * 1e3
        all_b = np.concatenate([st_b, rt_b])
        sc = ax.scatter(all_x, all_y, c=all_b, s=6, cmap="inferno", vmin=0.0, vmax=2.0)
        fig.colorbar(sc, ax=ax, label="|B| [T]")
        ax.set_aspect("equal", "box")
        ax.set_xlabel("x [mm]")
        ax.set_ylabel("y [mm]")
        ax.set_title("Iron Core |B| Map (FE Sector)")
        ax.grid(True, alpha=0.2)
    else:
        ax.set_title("Iron |B| Map Unavailable")

    fig.suptitle(f"ONELAB FEA Verification: {design['motor_name']}", fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(plot_path, dpi=150)
    plt.close(fig)


def _format_markdown_report(design: Dict[str, Any], res: Dict[str, Any]) -> str:
    r = design["ratings"]
    a = design["analytical_performance"]
    lines = [
        f"# ONELAB FEA Verification Report: `{design['motor_name']}`",
        "",
        f"**Overall Status:** {'PASS' if res['overall_passed'] else 'FAIL'}",
        f"**Mesh:** {res['mesh']['nodes']} nodes, {res['mesh']['elements']} elements",
        "",
        "## Analytical Design vs. ONELAB FEA Comparison",
        "",
        "| Quantity | Analytical | ONELAB FEA | Unit |",
        "|---|---:|---:|---|",
        f"| Rated Torque | {r['rated_torque_Nm']:.3f} | "
        + (
            f"{res['tests']['rated_load']['avg_stator_torque_Nm']:.3f}"
            if "rated_load" in res["tests"]
            else f"{res['tests'].get('static', {}).get('iq_rated_stator_torque_Nm', float('nan')):.3f}"
        )
        + " | Nm |",
    ]
    if "no_load" in res["tests"]:
        nl = res["tests"]["no_load"]
        lines.extend([
            f"| PM Flux Linkage (fund) | {a['pm_flux_linkage_Wb']:.4f} | {nl['pm_flux_linkage_fund_Wb']:.4f} | Wb |",
            f"| No-Load Back-EMF (phase RMS) | {a['no_load_back_emf_phase_rms_V']:.2f} | {nl['back_emf_phase_rms_V']:.2f} | V |",
            f"| No-Load Back-EMF (line RMS) | {a['no_load_back_emf_line_rms_V']:.2f} | {nl['back_emf_line_rms_V']:.2f} | V |",
            f"| Back-EMF THD | - | {nl['back_emf_thd_pct']:.2f} | % |",
            f"| Cogging Torque (peak) | - | {nl['cogging_torque_peak_Nm']:.3f} ({nl['cogging_torque_pct_of_rated']:.2f}%) | Nm |",
        ])
    if "rated_load" in res["tests"]:
        rl = res["tests"]["rated_load"]
        ib = rl["iron_flux_density_T"]
        lines.extend([
            f"| Torque Ripple (pk-pk) | - | {rl['torque_ripple_pp_pct']:.2f} | % |",
            f"| Electromagnetic Power | {a['electromagnetic_power_W']:.1f} | {rl['em_power_W']:.1f} | W |",
            f"| Terminal Phase Peak Voltage | {a['terminal_phase_peak_voltage_V']:.2f} | {rl['terminal_phase_peak_voltage_V']:.2f} | V |",
            f"| Stator Tooth |B| (p99 / max) | {a['est_tooth_flux_density_T']:.2f} | {ib['stator_teeth_p99']:.2f} / {ib['stator_teeth_max']:.2f} | T |",
            f"| Stator Yoke |B| (p99 / max) | {a['est_stator_yoke_flux_density_T']:.2f} | {ib['stator_yoke_p99']:.2f} / {ib['stator_yoke_max']:.2f} | T |",
            f"| Rotor Yoke |B| (p99 / max) | {a['est_rotor_yoke_flux_density_T']:.2f} | {ib['rotor_yoke_p99']:.2f} / {ib['rotor_yoke_max']:.2f} | T |",
        ])
    if "inductances" in res["tests"]:
        ind = res["tests"]["inductances"]
        lines.extend([
            f"| d-axis Inductance Ld (2D) | {ind['analytical_ld_2d_H']*1e3:.3f} | {ind['ld_unbiased_2d_H']*1e3:.3f} | mH |",
            f"| q-axis Inductance Lq (2D) | {a['lq_2d_H']*1e3:.3f} | {ind['lq_unbiased_2d_H']*1e3:.3f} | mH |",
        ])

    lines.extend([
        "",
        "## Acceptance Criteria Checks",
        "",
        "| Check | Measured | Criterion | Status |",
        "|---|---:|---|---|",
    ])
    for c in res["checks"]:
        lines.append(
            f"| {c['name']} | {c['measured']:.3f} | {c['criterion']} | {'PASS' if c['passed'] else 'FAIL'} |"
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify PMSM design with ONELAB Gmsh + GetDP.")
    parser.add_argument("design_json", type=Path, help="Input design_output.json")
    parser.add_argument("model_dir", type=Path, help="Generated ONELAB model directory")
    parser.add_argument("-o", "--output-dir", type=Path, default=Path("verification_output"))
    args = parser.parse_args()

    design = json.loads(args.design_json.read_text(encoding="utf-8"))
    res = run_verification(design, args.model_dir, args.output_dir)
    if not res["overall_passed"]:
        print("\nWARNING: One or more verification checks FAILED. See verification_report.md.")


if __name__ == "__main__":
    main()
