#!/usr/bin/env python3
"""Generate a PMSM d/q flux-linkage lookup table with static ONELAB FEA.

Each CSV row is one point on the requested electrical-angle, Id, and Iq grid:
(theta_e_deg, id_A, iq_A) -> (psi_d_Wb, psi_q_Wb). The model is solved with
Gmsh and GetDP at every operating point. The generated ONELAB model directory
is copied to a temporary workspace so its existing result files are preserved.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Sequence


def run_command(command: Sequence[str], cwd: Path) -> None:
    """Run a command and include combined output if it fails."""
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
    values: list[float] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        columns = line.split()
        if len(columns) < 2 or columns[0].startswith("#"):
            continue
        try:
            values.append(float(columns[1]))
        except ValueError:
            continue
    if not values:
        raise ValueError(f"No numeric data found in GetDP output: {path}")
    return values[-1]


def parse_values(text: str) -> list[float]:
    """Parse a comma-separated numeric axis and reject empty/invalid grids."""
    try:
        values = [float(item.strip()) for item in text.split(",") if item.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"Invalid comma-separated values: {text}") from exc
    if not values:
        raise argparse.ArgumentTypeError("Each grid axis must contain at least one value.")
    if not all(math.isfinite(value) for value in values):
        raise argparse.ArgumentTypeError("Grid values must be finite numbers.")
    return values


def solve_point(
    workspace: Path,
    theta_e_deg: float,
    id_current: float,
    iq_current: float,
    pole_pairs: int,
) -> tuple[float, float]:
    """Mesh at one rotor angle and return static GetDP psi_d and psi_q."""
    rotor_angle_mech_deg = theta_e_deg / pole_pairs
    mesh_path = workspace / "lookup_point.msh"
    run_command(
        [
            "gmsh", "motor.geo", "-2", "-format", "msh2",
            "-setnumber", "InitialRotorAngle_deg", f"{rotor_angle_mech_deg:.12g}",
            "-v", "1", "-o", str(mesh_path),
        ],
        workspace,
    )

    result_dir = workspace / "res"
    if result_dir.exists():
        shutil.rmtree(result_dir)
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
        workspace,
    )
    return (
        read_last_value(result_dir / "Flux_d.dat"),
        read_last_value(result_dir / "Flux_q.dat"),
    )


def generate_lookup_table(
    design_json: Path,
    model_dir: Path,
    output_csv: Path,
    theta_values_deg: list[float],
    id_values: list[float],
    iq_values: list[float],
) -> int:
    """Run the requested FEA grid and write long-form CSV rows."""
    design = json.loads(design_json.read_text(encoding="utf-8"))
    pole_pairs = int(design["winding"]["pole_pairs"])
    if pole_pairs <= 0:
        raise ValueError("The design must specify a positive winding.pole_pairs value.")

    if not model_dir.is_dir():
        raise FileNotFoundError(f"ONELAB model directory does not exist: {model_dir}")
    for filename in ("motor.geo", "motor.pro"):
        if not (model_dir / filename).is_file():
            raise FileNotFoundError(
                f"Missing {model_dir / filename}; generate the ONELAB model first."
            )

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    total = len(theta_values_deg) * len(id_values) * len(iq_values)
    completed = 0

    # Work on an isolated copy: Gmsh/GetDP can create or replace files in cwd.
    with tempfile.TemporaryDirectory(prefix="pmsm_flux_lookup_") as temp_name:
        workspace = Path(temp_name) / "model"
        shutil.copytree(model_dir, workspace)
        with output_csv.open("w", newline="", encoding="utf-8") as csv_file:
            writer = csv.writer(csv_file)
            writer.writerow(["theta_e_deg", "id_A", "iq_A", "psi_d_Wb", "psi_q_Wb"])
            for theta_e_deg in theta_values_deg:
                for id_current in id_values:
                    for iq_current in iq_values:
                        psi_d, psi_q = solve_point(
                            workspace, theta_e_deg, id_current, iq_current, pole_pairs
                        )
                        writer.writerow([
                            f"{theta_e_deg:.12g}",
                            f"{id_current:.12g}",
                            f"{iq_current:.12g}",
                            f"{psi_d:.12g}",
                            f"{psi_q:.12g}",
                        ])
                        completed += 1
                        print(
                            f"[{completed}/{total}] theta_e={theta_e_deg:g} deg, "
                            f"Id={id_current:g} A, Iq={iq_current:g} A -> "
                            f"psi_d={psi_d:.8g} Wb, psi_q={psi_q:.8g} Wb",
                            flush=True,
                        )
    return completed


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Run static Gmsh/GetDP FEA over an electrical-angle, Id, and Iq grid, "
            "and save psi_d/psi_q results as a CSV lookup table. Angles are electrical degrees; "
            "currents are peak d/q phase currents in amperes."
        )
    )
    parser.add_argument("design_json", type=Path, help="Design JSON with winding.pole_pairs")
    parser.add_argument("model_dir", type=Path, help="Generated ONELAB model directory")
    parser.add_argument("-o", "--output", type=Path, default=Path("flux_linkage_lookup.csv"))
    parser.add_argument(
        "--theta-values", type=parse_values, required=True,
        help="Comma-separated electrical rotor positions in degrees, e.g. 0,10,20",
    )
    parser.add_argument(
        "--id-values", type=parse_values, required=True,
        help="Comma-separated d-axis currents in A, e.g. -10,0,10",
    )
    parser.add_argument(
        "--iq-values", type=parse_values, required=True,
        help="Comma-separated q-axis currents in A, e.g. 0,5,10",
    )
    args = parser.parse_args()

    count = generate_lookup_table(
        args.design_json,
        args.model_dir,
        args.output,
        args.theta_values,
        args.id_values,
        args.iq_values,
    )
    print(f"Wrote {count} lookup points to {args.output}")


if __name__ == "__main__":
    main()
