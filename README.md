# PMSM Motor Design & ONELAB FEA Verification Pipeline

Parametric 3-phase Surface-Mounted Permanent Magnet Synchronous Motor (SPM PMSM) design toolchain with automated electromagnetic FEA verification using [ONELAB ElectricMachines](https://gitlab.onelab.info/doc/models/tree/master/ElectricMachines) (`gmsh` + `getdp` + `machine_magstadyn_a.pro` + `BH.pro`).

## Files

- `pmsm_design.yaml` — Editable motor specification & design input file (target power, speed, DC bus voltage, pole/slot topology, materials, loading targets, optional geometric overrides, and FEA pass/fail criteria).
- `pmsm_sizer.py` — Analytical sizing calculator; outputs `design_output.json` and `design_output.yaml`.
- `onelab_generator.py` — Generates self-contained ONELAB `.geo`/`.pro` files in `onelab_model/`.
- `onelab_verifier.py` — Drives Gmsh + GetDP through static, no-load time-domain, rated-load time-domain, and d/q inductance tests; produces `verification_output/verification_report.md`, `verification_report.json`, and `verification_plots.png`.
- `run_pipeline.py` — Single-command end-to-end runner (`sizing -> ONELAB export -> FEA verification`).

## Quick Start

```bash
python3 run_pipeline.py pmsm_design.yaml
```

You can also open `onelab_model/motor.pro` directly in the Gmsh/ONELAB GUI to inspect the mesh, geometry, or interactively run fields/post-processing.
