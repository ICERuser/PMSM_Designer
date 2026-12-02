#!/usr/bin/env python3
"""End-to-end PMSM sizing, ONELAB model generation, and FEA verification pipeline."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

from onelab_generator import DEFAULT_ONELAB_REF_DIR, generate_onelab_model
from onelab_verifier import run_verification
from pmsm_sizer import format_design_summary, load_design_spec, size_pmsm


def main() -> None:
    parser = argparse.ArgumentParser(description="Size a PMSM and verify with ONELAB FEA.")
    parser.add_argument(
        "design_yaml",
        type=Path,
        nargs="?",
        default=Path("pmsm_design.yaml"),
        help="Input YAML design file (default: pmsm_design.yaml)",
    )
    parser.add_argument(
        "--workdir",
        type=Path,
        default=Path("."),
        help="Directory for design_output, onelab_model, and verification_output",
    )
    parser.add_argument(
        "--onelab-ref-dir",
        type=Path,
        default=DEFAULT_ONELAB_REF_DIR,
        help="Path to ONELAB ElectricMachines templates",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit with non-zero code if any verification check fails",
    )
    args = parser.parse_args()

    workdir = args.workdir.resolve()
    workdir.mkdir(parents=True, exist_ok=True)

    spec = load_design_spec(args.design_yaml)
    design = size_pmsm(spec)

    design_json = workdir / "design_output.json"
    design_yaml = workdir / "design_output.yaml"
    design_json.write_text(json.dumps(design, indent=2), encoding="utf-8")
    design_yaml.write_text(yaml.safe_dump(design, sort_keys=False), encoding="utf-8")
    print(format_design_summary(design))
    print()

    model_dir = workdir / "onelab_model"
    generate_onelab_model(design, model_dir, args.onelab_ref_dir)

    ver_dir = workdir / "verification_output"
    results = run_verification(design, model_dir, ver_dir)

    if args.strict and not results["overall_passed"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
