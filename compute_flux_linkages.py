#!/usr/bin/env python3
"""Compute PMSM d/q flux linkages at one electrical angle and current point.

The script runs a static ONELAB GetDP solve for a generated motor model. It
expects Gmsh, GetDP, and the model files produced by onelab_generator.py.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Sequence


def run_command(command: Sequence[str], cwd: Path) -> None:
    """Run a command and include its output if it fails."""
    result = subprocess.run(
        command,
        cwd=cwd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(
            f"Command failed (exit {result.returncode}): {' '.join(command)}\n"
            f"{result.stdout}"
        )


def read_last_value(path: Path) -> float:
    """Read the final value from a GetDP two-column .dat result."""
    rows: list[tuple[float, float]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        columns = stripped.split()
        if len(columns) >= 2:
            try:
                rows.append((float(columns[0]), float(columns[1])))
            except ValueError:
                continue
    if not rows:
        raise ValueError(f"No numeric data found in GetDP output: {path}")
    return rows[-1][1]


def compute_flux_linkages(
    design_json: Path,
    model_dir: Path,
    theta_e: float,
    id_current: float,
    iq_current: float,
    angle_unit: str,
) -> tuple[float, float, float]:
    """Return (theta_e_rad, psi_d_Wb, psi_q_Wb) from a static GetDP solve."""
    design = json.loads(design_json.read_text(encoding="utf-8"))
    pole_pairs = int(design["winding"]["pole_pairs"])
    if pole_pairs <= 0:
        raise ValueError("The design must specify a positive winding.pole_pairs value.")

    required = (model_dir / "motor.geo", model_dir / "motor.pro")
    missing = [str(path) for path in required if not path.is_file()]
    if missing:
        raise FileNotFoundError(
            "Missing generated ONELAB model file(s): " + ", ".join(missing)
            + ". Generate the model first with onelab_generator.py."
        )

    theta_e_rad = math.radians(theta_e) if angle_unit == "deg" else theta_e
    # InitialRotorAngle_deg is mechanical angle. The GetDP model applies its
    # own Park-frame offset when evaluating Flux_d.dat and Flux_q.dat.
    rotor_angle_mech_deg = math.degrees(theta_e_rad) / pole_pairs

    res_dir = model_dir / "res"
    if res_dir.exists():
        shutil.rmtree(res_dir)

    # Mesh the rotor at the requested mechanical position, then solve the
    # static operating point with the same angle and d/q current inputs.
    with tempfile.TemporaryDirectory(prefix="pmsm_flux_") as temporary_dir:
        mesh_path = Path(temporary_dir) / "motor.msh"
        run_command(
            [
                "gmsh", "motor.geo", "-2", "-format", "msh2",
                "-setnumber", "InitialRotorAngle_deg", f"{rotor_angle_mech_deg:.12g}",
                "-v", "1", "-o", str(mesh_path),
            ],
            model_dir,
        )
        run_command(
            [
                "getdp", "motor.pro", "-msh", str(mesh_path),
                "-setnumber", "InitialRotorAngle_deg", f"{rotor_angle_mech_deg:.12g}",
                "-setnumber", "Flag_PrintFields", "0",
                "-setnumber", "Flag_AnalysisType", "0",
                "-setnumber", "Flag_SrcType_Stator", "1",
                "-setnumber", "ID", f"{id_current:.12g}",
                "-setnumber", "IQ", f"{iq_current:.12g}",
                "-solve", "Analysis", "-v", "2",
            ],
            model_dir,
        )

    psi_d = read_last_value(res_dir / "Flux_d.dat")
    psi_q = read_last_value(res_dir / "Flux_q.dat")
    return theta_e_rad, psi_d, psi_q


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Compute PMSM d/q flux linkages using a static GetDP FEA solve. "
            "theta_e is electrical rotor position; currents are peak d/q phase currents in A."
        )
    )
    parser.add_argument("design_json", type=Path, help="Design JSON containing winding.pole_pairs")
    parser.add_argument("model_dir", type=Path, help="Generated ONELAB model directory")
    parser.add_argument("--theta-e", type=float, required=True, help="Electrical rotor position")
    parser.add_argument(
        "--angle-unit", choices=("deg", "rad"), default="deg",
        help="Unit for --theta-e (default: degrees)",
    )
    parser.add_argument("--id", type=float, required=True, help="d-axis current [A]")
    parser.add_argument("--iq", type=float, required=True, help="q-axis current [A]")
    args = parser.parse_args()

    theta_e_rad, psi_d, psi_q = compute_flux_linkages(
        args.design_json,
        args.model_dir,
        args.theta_e,
        args.id,
        args.iq,
        args.angle_unit,
    )
    print(json.dumps({
        "theta_e_rad": theta_e_rad,
        "id_A": args.id,
        "iq_A": args.iq,
        "psi_d_Wb": psi_d,
        "psi_q_Wb": psi_q,
    }, indent=2))


if __name__ == "__main__":
    main()
