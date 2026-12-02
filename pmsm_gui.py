#!/usr/bin/env python3
"""Interactive ipywidgets GUI for editing pmsm_design.yaml and running ONELAB FEA."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path
from typing import Any, Dict, Optional

import ipywidgets as widgets
import yaml
from IPython.display import Image, Markdown, clear_output, display

from onelab_generator import DEFAULT_ONELAB_REF_DIR, generate_onelab_model
from onelab_verifier import run_verification
from pmsm_sizer import format_design_summary, load_design_spec, size_pmsm


DEFAULT_DESIGN_DIR = Path("/content/pmsm_design")
DEFAULT_YAML_PATH = DEFAULT_DESIGN_DIR / "pmsm_design.yaml"
DEFAULT_ZIP_PATH = Path("/content/pmsm_design_onelab.zip")
DEFAULT_ONELAB_ZIP_PATH = Path("/content/pmsm_onelab_files.zip")
ONELAB_PREVIEW_FILES = [
    "motor_data.geo",
    "motor.geo",
    "motor_rotor.geo",
    "motor_stator.geo",
    "motor.pro",
    "motor_circuit.pro",
]

DESC_STYLE = {"description_width": "230px"}
FIELD_LAYOUT = widgets.Layout(width="440px")
SMALL_LAYOUT = widgets.Layout(width="210px")

OVERRIDE_FIELDS = [
    ("stator_bore_diameter_mm", "Stator bore diameter [mm]", "float", 89.0),
    ("axial_length_mm", "Axial stack length [mm]", "float", 67.0),
    ("magnet_thickness_mm", "Magnet thickness [mm]", "float", 2.2),
    ("stator_outer_diameter_mm", "Stator outer diameter [mm]", "float", 150.2),
    ("rotor_inner_diameter_mm", "Rotor inner diameter [mm]", "float", 48.0),
    ("slot_depth_mm", "Slot depth [mm]", "float", 21.1),
    ("tooth_width_mm", "Tooth width [mm]", "float", 3.3),
    ("turns_per_coil", "Turns per coil (integer)", "int", 24),
]


def _build_zip(design_dir: Path, zip_path: Path) -> Path:
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(design_dir.rglob("*")):
            if "__pycache__" in p.parts or p.is_dir():
                continue
            zf.write(p, p.relative_to(design_dir.parent))
    return zip_path


def _build_onelab_zip(model_dir: Path, zip_path: Path) -> Path:
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(model_dir.iterdir()):
            if p.is_file() and p.suffix in {".geo", ".pro"}:
                zf.write(p, f"{model_dir.name}/{p.name}")
    return zip_path


class PMSMDesignGUI:
    """Interactive form + YAML editor + ONELAB FEA runner for pmsm_design.yaml."""

    def __init__(
        self,
        yaml_path: Path = DEFAULT_YAML_PATH,
        onelab_ref_dir: Path = DEFAULT_ONELAB_REF_DIR,
    ) -> None:
        self.yaml_path = Path(yaml_path)
        self.design_dir = self.yaml_path.parent
        self.onelab_ref_dir = Path(onelab_ref_dir)

        self.spec: Dict[str, Any] = load_design_spec(self.yaml_path)
        self.output_area = widgets.Output(layout=widgets.Layout(border="1px solid #ddd", padding="8px"))
        self.status_html = widgets.HTML(value="<b>Ready.</b> Edit parameters and click Save or Run.")

        self._build_widgets()
        self._load_spec_into_widgets(self.spec)

    def _ft(self, desc: str, val: float = 0.0, step: float = 0.1) -> widgets.FloatText:
        return widgets.FloatText(
            value=float(val), step=step, description=desc, style=DESC_STYLE, layout=FIELD_LAYOUT
        )

    def _it(self, desc: str, val: int = 1) -> widgets.IntText:
        return widgets.IntText(value=int(val), description=desc, style=DESC_STYLE, layout=FIELD_LAYOUT)

    def _cb(self, desc: str, val: bool = True) -> widgets.Checkbox:
        return widgets.Checkbox(value=bool(val), description=desc, indent=False, layout=widgets.Layout(width="320px"))

    def _build_widgets(self) -> None:
        # Tab 1: Specifications & Topology
        self.w_motor_name = widgets.Text(description="Motor name", style=DESC_STYLE, layout=FIELD_LAYOUT)
        self.w_topology = widgets.Dropdown(
            options=["surface_pm_internal_rotor"],
            value="surface_pm_internal_rotor",
            description="Topology",
            style=DESC_STYLE,
            layout=FIELD_LAYOUT,
        )
        self.w_rated_power = self._ft("Rated power [W]", 3000.0, 100.0)
        self.w_rated_speed = self._ft("Rated speed [rpm]", 1500.0, 50.0)
        self.w_vdc = self._ft("DC bus voltage [V]", 400.0, 10.0)
        self.w_vutil = self._ft("Voltage utilization", 0.90, 0.02)
        self.w_poles = self._it("Poles (even >= 2)", 8)
        self.w_q = self._it("Slots / pole / phase (q)", 2)
        self.w_apar = self._it("Parallel branches", 1)

        tab_specs = widgets.VBox([
            self.w_motor_name,
            self.w_topology,
            self.w_rated_power,
            self.w_rated_speed,
            self.w_vdc,
            self.w_vutil,
            self.w_poles,
            self.w_q,
            self.w_apar,
        ])

        # Tab 2: Materials & Loading
        self.w_br = self._ft("Magnet remanence Br [T]", 1.20, 0.02)
        self.w_murm = self._ft("Magnet rel. permeability", 1.0, 0.01)
        self.w_bh_mode = widgets.Dropdown(
            options=["nonlinear", "linear"],
            value="nonlinear",
            description="Iron BH mode",
            style=DESC_STYLE,
            layout=FIELD_LAYOUT,
        )
        self.w_bh_law = widgets.Dropdown(
            options=[
                ("0: Analytical Mat1", 0),
                ("1: Interpolated Mat1", 1),
                ("2: Analytical VH800-65D", 2),
                ("3: Interpolated VH800-65D", 3),
            ],
            value=3,
            description="BH curve (ONELAB BH.pro)",
            style=DESC_STYLE,
            layout=FIELD_LAYOUT,
        )
        self.w_linear_mur = self._ft("Linear iron mur", 1000.0, 100.0)
        self.w_sigma_cu = self._ft("Copper conductivity [S/m]", 5.8e7, 1e6)
        self.w_stack_fac = self._ft("Stacking factor", 0.95, 0.01)

        self.w_bg = self._ft("Target airgap Bg [T]", 0.85, 0.02)
        self.w_a1 = self._ft("Electric loading A1 [A/m]", 32000.0, 1000.0)
        self.w_bt = self._ft("Target tooth |B| [T]", 1.50, 0.05)
        self.w_bys = self._ft("Target stator yoke |B| [T]", 1.30, 0.05)
        self.w_byr = self._ft("Target rotor yoke |B| [T]", 1.30, 0.05)
        self.w_j = self._ft("Current density J [A/mm^2]", 5.5, 0.25)
        self.w_kfill = self._ft("Slot fill factor", 0.45, 0.02)

        tab_mat = widgets.HBox([
            widgets.VBox([
                widgets.HTML("<b>Materials</b>"),
                self.w_br, self.w_murm, self.w_bh_mode, self.w_bh_law,
                self.w_linear_mur, self.w_sigma_cu, self.w_stack_fac,
            ]),
            widgets.VBox([
                widgets.HTML("<b>Electromagnetic Loading Targets</b>"),
                self.w_bg, self.w_a1, self.w_bt, self.w_bys, self.w_byr, self.w_j, self.w_kfill,
            ]),
        ])

        # Tab 3: Geometry & Overrides
        self.w_aspect = self._ft("Aspect ratio L / Di", 0.75, 0.05)
        self.w_airgap = self._ft("Airgap [mm]", 0.8, 0.05)
        self.w_arc_ratio = self._ft("Magnet pole arc ratio", 0.83, 0.01)
        self.w_bso = self._ft("Slot opening width [mm]", 1.5, 0.1)
        self.w_hso = self._ft("Slot opening height [mm]", 1.0, 0.1)
        self.w_hw = self._ft("Wedge height [mm]", 1.5, 0.1)
        self.w_k3d = self._ft("End-winding R factor", 1.5, 0.05)

        self.override_controls: Dict[str, tuple[widgets.Checkbox, widgets.ValueWidget]] = {}
        override_rows = [widgets.HTML("<b>Optional Geometric Overrides (unchecked = auto-sized)</b>")]
        for key, label, kind, default_val in OVERRIDE_FIELDS:
            cb = widgets.Checkbox(value=False, description=label, indent=False, layout=widgets.Layout(width="250px"))
            val_w: widgets.ValueWidget = (
                widgets.IntText(value=int(default_val), disabled=True, layout=SMALL_LAYOUT)
                if kind == "int"
                else widgets.FloatText(value=float(default_val), step=0.1, disabled=True, layout=SMALL_LAYOUT)
            )
            cb.observe(lambda change, w=val_w: setattr(w, "disabled", not change["new"]), names="value")
            self.override_controls[key] = (cb, val_w)
            override_rows.append(widgets.HBox([cb, val_w]))

        tab_geom = widgets.HBox([
            widgets.VBox([
                widgets.HTML("<b>Proportions & Slot Geometry</b>"),
                self.w_aspect, self.w_airgap, self.w_arc_ratio,
                self.w_bso, self.w_hso, self.w_hw, self.w_k3d,
            ]),
            widgets.VBox(override_rows),
        ])

        # Tab 4: FEA Settings & Criteria
        self.w_poles_model = self._it("Poles in FE model (symmetry)", 1)
        self.w_mesh_scale = self._ft("Mesh scale factor", 1.0, 0.1)
        self.w_steps = self._it("Time steps / elec cycle", 36)
        self.w_ver_static = self._cb("Run static verification", True)
        self.w_ver_noload = self._cb("Run no-load transient (back-EMF & cogging)", True)
        self.w_ver_load = self._cb("Run rated-load transient (torque & |B|)", True)
        self.w_ver_ind = self._cb("Run d/q inductance verification", True)

        self.w_crit_t = self._ft("Torque error tolerance [%]", 10.0, 0.5)
        self.w_crit_e = self._ft("Back-EMF error tolerance [%]", 10.0, 0.5)
        self.w_crit_rip = self._ft("Max torque ripple [%]", 15.0, 0.5)
        self.w_crit_cog = self._ft("Max cogging torque [%]", 5.0, 0.5)
        self.w_crit_b = self._ft("Max iron |B| p99 [T]", 1.85, 0.05)
        self.w_crit_v = self._ft("Max voltage utilization", 1.00, 0.05)

        tab_fea = widgets.HBox([
            widgets.VBox([
                widgets.HTML("<b>ONELAB FEA Settings</b>"),
                self.w_poles_model, self.w_mesh_scale, self.w_steps,
                self.w_ver_static, self.w_ver_noload, self.w_ver_load, self.w_ver_ind,
            ]),
            widgets.VBox([
                widgets.HTML("<b>Acceptance Criteria</b>"),
                self.w_crit_t, self.w_crit_e, self.w_crit_rip,
                self.w_crit_cog, self.w_crit_b, self.w_crit_v,
            ]),
        ])

        # Tab 5: Direct YAML Editor
        self.w_raw_yaml = widgets.Textarea(
            value="",
            layout=widgets.Layout(width="98%", height="340px"),
        )
        btn_sync_from_form = widgets.Button(description="Refresh YAML from Form", icon="refresh")
        btn_apply_to_form = widgets.Button(description="Apply YAML Text to Form", icon="check", button_style="info")
        btn_sync_from_form.on_click(self._on_refresh_yaml_text)
        btn_apply_to_form.on_click(self._on_apply_yaml_text)
        tab_yaml = widgets.VBox([
            widgets.HBox([btn_sync_from_form, btn_apply_to_form]),
            self.w_raw_yaml,
        ])

        # Tab 6: ONELAB .pro/.geo Preview & Export
        self.w_onelab_file_select = widgets.Dropdown(
            options=ONELAB_PREVIEW_FILES,
            value="motor_data.geo",
            description="ONELAB file",
            style={"description_width": "100px"},
            layout=widgets.Layout(width="320px"),
        )
        self.w_onelab_preview = widgets.Textarea(
            value="",
            disabled=False,
            layout=widgets.Layout(width="98%", height="340px"),
        )
        btn_refresh_onelab_preview = widgets.Button(description="Generate & Preview", icon="eye", button_style="info")
        btn_refresh_onelab_preview.on_click(self._on_preview_onelab)
        self.w_onelab_file_select.observe(self._on_onelab_file_changed, names="value")
        tab_onelab = widgets.VBox([
            widgets.HBox([self.w_onelab_file_select, btn_refresh_onelab_preview]),
            self.w_onelab_preview,
        ])

        self.tabs = widgets.Tab(children=[tab_specs, tab_mat, tab_geom, tab_fea, tab_yaml, tab_onelab])
        for idx, title in enumerate([
            "1. Specs",
            "2. Materials & Loading",
            "3. Geometry",
            "4. FEA & Criteria",
            "5. Raw YAML",
            "6. ONELAB .pro/.geo",
        ]):
            self.tabs.set_title(idx, title)

        # Action buttons
        self.btn_reload = widgets.Button(description="Reload File", icon="folder-open")
        self.btn_save = widgets.Button(description="Save YAML", icon="save", button_style="primary")
        self.btn_size = widgets.Button(description="Save & Run Sizer", icon="calculator", button_style="info")
        self.btn_export_onelab = widgets.Button(
            description="Export ONELAB (.pro/.geo)", icon="file-code-o", button_style="primary"
        )
        self.btn_verify = widgets.Button(description="Save & Run ONELAB FEA", icon="play", button_style="success")
        self.btn_zip = widgets.Button(description="Export & Download Full ZIP", icon="download", button_style="warning")

        self.btn_reload.on_click(self._on_reload)
        self.btn_save.on_click(self._on_save)
        self.btn_size.on_click(self._on_run_sizer)
        self.btn_export_onelab.on_click(self._on_export_onelab)
        self.btn_verify.on_click(self._on_run_verify)
        self.btn_zip.on_click(self._on_export_zip)

        self.root = widgets.VBox([
            widgets.HTML(f"<h3>PMSM Design Editor &amp; ONELAB FEA Verifier</h3><code>{self.yaml_path}</code>"),
            self.tabs,
            widgets.HBox([
                self.btn_reload,
                self.btn_save,
                self.btn_size,
                self.btn_export_onelab,
                self.btn_verify,
                self.btn_zip,
            ]),
            self.status_html,
            self.output_area,
        ])

    def _load_spec_into_widgets(self, spec: Dict[str, Any]) -> None:
        sp = spec["specifications"]
        mat = spec["materials"]
        ld = spec["loading_targets"]
        gm = spec["geometry"]
        fea = spec["fea_settings"]
        crit = spec["verification_criteria"]

        self.w_motor_name.value = str(spec["motor_name"])
        self.w_topology.value = str(spec.get("topology", "surface_pm_internal_rotor"))
        self.w_rated_power.value = float(sp["rated_power_W"])
        self.w_rated_speed.value = float(sp["rated_speed_rpm"])
        self.w_vdc.value = float(sp["dc_bus_voltage_V"])
        self.w_vutil.value = float(sp.get("voltage_utilization", 0.90))
        self.w_poles.value = int(sp["poles"])
        self.w_q.value = int(sp["slots_per_pole_per_phase"])
        self.w_apar.value = int(sp.get("parallel_branches", 1))

        self.w_br.value = float(mat["magnet_remanence_T"])
        self.w_murm.value = float(mat.get("magnet_rel_permeability", 1.0))
        self.w_bh_mode.value = str(mat["iron_bh_mode"])
        self.w_bh_law.value = int(mat.get("iron_bh_law_type", 3))
        self.w_linear_mur.value = float(mat.get("iron_linear_mur", 1000.0))
        self.w_sigma_cu.value = float(mat.get("copper_conductivity_S_m", 5.8e7))
        self.w_stack_fac.value = float(mat.get("stacking_factor", 0.95))

        self.w_bg.value = float(ld["airgap_flux_density_T"])
        self.w_a1.value = float(ld["electric_loading_A_m"])
        self.w_bt.value = float(ld["tooth_flux_density_T"])
        self.w_bys.value = float(ld["stator_yoke_flux_density_T"])
        self.w_byr.value = float(ld["rotor_yoke_flux_density_T"])
        self.w_j.value = float(ld["current_density_A_mm2"])
        self.w_kfill.value = float(ld["slot_fill_factor"])

        self.w_aspect.value = float(gm.get("aspect_ratio_L_over_D", 0.75))
        self.w_airgap.value = float(gm["airgap_mm"])
        self.w_arc_ratio.value = float(gm["magnet_pole_arc_ratio"])
        self.w_bso.value = float(gm["slot_opening_width_mm"])
        self.w_hso.value = float(gm["slot_opening_height_mm"])
        self.w_hw.value = float(gm["wedge_height_mm"])
        self.w_k3d.value = float(gm.get("end_winding_factor", 1.5))

        for key, _, kind, default_val in OVERRIDE_FIELDS:
            cb, val_w = self.override_controls[key]
            raw_v = gm.get(key)
            if raw_v is None:
                cb.value = False
                val_w.disabled = True
            else:
                cb.value = True
                val_w.disabled = False
                val_w.value = int(raw_v) if kind == "int" else float(raw_v)

        self.w_poles_model.value = int(fea["poles_in_model"])
        self.w_mesh_scale.value = float(fea.get("mesh_scale", 1.0))
        self.w_steps.value = int(fea.get("time_steps_per_elec_cycle", 36))
        self.w_ver_static.value = bool(fea.get("verify_static", True))
        self.w_ver_noload.value = bool(fea.get("verify_no_load", True))
        self.w_ver_load.value = bool(fea.get("verify_rated_load", True))
        self.w_ver_ind.value = bool(fea.get("verify_inductances", True))

        self.w_crit_t.value = float(crit["torque_tolerance_pct"])
        self.w_crit_e.value = float(crit["back_emf_tolerance_pct"])
        self.w_crit_rip.value = float(crit["max_torque_ripple_pct"])
        self.w_crit_cog.value = float(crit["max_cogging_torque_pct"])
        self.w_crit_b.value = float(crit["max_iron_flux_density_T"])
        self.w_crit_v.value = float(crit["max_voltage_utilization"])

        self.w_raw_yaml.value = yaml.safe_dump(spec, sort_keys=False)

    def collect_spec_from_widgets(self) -> Dict[str, Any]:
        geom: Dict[str, Any] = {
            "aspect_ratio_L_over_D": float(self.w_aspect.value),
            "airgap_mm": float(self.w_airgap.value),
            "magnet_pole_arc_ratio": float(self.w_arc_ratio.value),
            "slot_opening_width_mm": float(self.w_bso.value),
            "slot_opening_height_mm": float(self.w_hso.value),
            "wedge_height_mm": float(self.w_hw.value),
            "end_winding_factor": float(self.w_k3d.value),
        }
        for key, _, kind, _ in OVERRIDE_FIELDS:
            cb, val_w = self.override_controls[key]
            if cb.value:
                geom[key] = int(val_w.value) if kind == "int" else float(val_w.value)
            else:
                geom[key] = None

        return {
            "motor_name": self.w_motor_name.value.strip() or "pmsm_custom",
            "topology": self.w_topology.value,
            "specifications": {
                "rated_power_W": float(self.w_rated_power.value),
                "rated_speed_rpm": float(self.w_rated_speed.value),
                "dc_bus_voltage_V": float(self.w_vdc.value),
                "voltage_utilization": float(self.w_vutil.value),
                "poles": int(self.w_poles.value),
                "slots_per_pole_per_phase": int(self.w_q.value),
                "parallel_branches": int(self.w_apar.value),
            },
            "materials": {
                "magnet_remanence_T": float(self.w_br.value),
                "magnet_rel_permeability": float(self.w_murm.value),
                "iron_bh_mode": self.w_bh_mode.value,
                "iron_bh_law_type": int(self.w_bh_law.value),
                "iron_linear_mur": float(self.w_linear_mur.value),
                "copper_conductivity_S_m": float(self.w_sigma_cu.value),
                "stacking_factor": float(self.w_stack_fac.value),
            },
            "loading_targets": {
                "airgap_flux_density_T": float(self.w_bg.value),
                "electric_loading_A_m": float(self.w_a1.value),
                "tooth_flux_density_T": float(self.w_bt.value),
                "stator_yoke_flux_density_T": float(self.w_bys.value),
                "rotor_yoke_flux_density_T": float(self.w_byr.value),
                "current_density_A_mm2": float(self.w_j.value),
                "slot_fill_factor": float(self.w_kfill.value),
            },
            "geometry": geom,
            "fea_settings": {
                "poles_in_model": int(self.w_poles_model.value),
                "mesh_scale": float(self.w_mesh_scale.value),
                "time_steps_per_elec_cycle": int(self.w_steps.value),
                "verify_static": bool(self.w_ver_static.value),
                "verify_no_load": bool(self.w_ver_noload.value),
                "verify_rated_load": bool(self.w_ver_load.value),
                "verify_inductances": bool(self.w_ver_ind.value),
            },
            "verification_criteria": {
                "torque_tolerance_pct": float(self.w_crit_t.value),
                "back_emf_tolerance_pct": float(self.w_crit_e.value),
                "max_torque_ripple_pct": float(self.w_crit_rip.value),
                "max_cogging_torque_pct": float(self.w_crit_cog.value),
                "max_iron_flux_density_T": float(self.w_crit_b.value),
                "max_voltage_utilization": float(self.w_crit_v.value),
            },
        }

    def save_yaml(self) -> Dict[str, Any]:
        spec = self.collect_spec_from_widgets()
        yaml_text = yaml.safe_dump(spec, sort_keys=False)
        self.yaml_path.write_text(yaml_text, encoding="utf-8")
        self.w_raw_yaml.value = yaml_text
        self.spec = spec
        return spec

    def _on_refresh_yaml_text(self, _: Any) -> None:
        spec = self.collect_spec_from_widgets()
        self.w_raw_yaml.value = yaml.safe_dump(spec, sort_keys=False)
        self.status_html.value = "<span style='color:#0b5394'><b>YAML text refreshed from form.</b></span>"

    def _on_apply_yaml_text(self, _: Any) -> None:
        try:
            parsed = yaml.safe_load(self.w_raw_yaml.value)
            self._load_spec_into_widgets(parsed)
            self.status_html.value = "<span style='color:#137333'><b>Applied raw YAML text to form controls.</b></span>"
        except Exception as exc:
            self.status_html.value = f"<span style='color:#c5221f'><b>YAML parse error:</b> {exc}</span>"

    def _on_reload(self, _: Any) -> None:
        try:
            self.spec = load_design_spec(self.yaml_path)
            self._load_spec_into_widgets(self.spec)
            self.status_html.value = f"<span style='color:#137333'><b>Reloaded</b> {self.yaml_path}</span>"
        except Exception as exc:
            self.status_html.value = f"<span style='color:#c5221f'><b>Reload error:</b> {exc}</span>"

    def _on_save(self, _: Any) -> None:
        try:
            self.save_yaml()
            self.status_html.value = f"<span style='color:#137333'><b>Saved</b> {self.yaml_path}</span>"
        except Exception as exc:
            self.status_html.value = f"<span style='color:#c5221f'><b>Save error:</b> {exc}</span>"

    def _on_run_sizer(self, _: Any) -> None:
        with self.output_area:
            clear_output(wait=True)
            try:
                spec = self.save_yaml()
                design = size_pmsm(spec)
                (self.design_dir / "design_output.json").write_text(json.dumps(design, indent=2), encoding="utf-8")
                (self.design_dir / "design_output.yaml").write_text(yaml.safe_dump(design, sort_keys=False), encoding="utf-8")
                print(format_design_summary(design))
                self.status_html.value = "<span style='color:#137333'><b>Saved YAML &amp; completed analytical sizing.</b></span>"
            except Exception as exc:
                self.status_html.value = f"<span style='color:#c5221f'><b>Sizing failed:</b> {exc}</span>"
                print(f"Error: {exc}")

    def _on_run_verify(self, _: Any) -> None:
        with self.output_area:
            clear_output(wait=True)
            self.status_html.value = "<span style='color:#b06000'><b>Running sizing, ONELAB export, and Gmsh/GetDP FEA...</b></span>"
            try:
                spec = self.save_yaml()
                design = size_pmsm(spec)
                (self.design_dir / "design_output.json").write_text(json.dumps(design, indent=2), encoding="utf-8")
                (self.design_dir / "design_output.yaml").write_text(yaml.safe_dump(design, sort_keys=False), encoding="utf-8")
                print(format_design_summary(design))
                print("\nRunning Gmsh + GetDP ONELAB FEA verification...\n")

                model_dir = self.design_dir / "onelab_model"
                ver_dir = self.design_dir / "verification_output"
                generate_onelab_model(design, model_dir, self.onelab_ref_dir)
                results = run_verification(design, model_dir, ver_dir)

                clear_output(wait=True)
                print(format_design_summary(design))
                display(Markdown((ver_dir / "verification_report.md").read_text(encoding="utf-8")))
                plot_file = ver_dir / "verification_plots.png"
                if plot_file.exists():
                    display(Image(filename=str(plot_file)))

                badge = "PASS" if results["overall_passed"] else "FAIL"
                color = "#137333" if results["overall_passed"] else "#c5221f"
                self.status_html.value = f"<span style='color:{color}'><b>ONELAB FEA Verification Finished: {badge}</b></span>"
            except Exception as exc:
                self.status_html.value = f"<span style='color:#c5221f'><b>FEA Verification failed:</b> {exc}</span>"
                print(f"Error: {exc}")

    def _load_onelab_preview_file(self) -> None:
        model_dir = self.design_dir / "onelab_model"
        target = model_dir / self.w_onelab_file_select.value
        if target.exists():
            self.w_onelab_preview.value = target.read_text(encoding="utf-8")
        else:
            self.w_onelab_preview.value = f"// {target} not generated yet. Click 'Generate & Preview' or 'Export ONELAB (.pro/.geo)'."

    def _on_onelab_file_changed(self, _: Any) -> None:
        self._load_onelab_preview_file()

    def _export_onelab_files(self) -> tuple[Dict[str, Any], Path, Path]:
        spec = self.save_yaml()
        design = size_pmsm(spec)
        (self.design_dir / "design_output.json").write_text(json.dumps(design, indent=2), encoding="utf-8")
        (self.design_dir / "design_output.yaml").write_text(yaml.safe_dump(design, sort_keys=False), encoding="utf-8")
        model_dir = self.design_dir / "onelab_model"
        generate_onelab_model(design, model_dir, self.onelab_ref_dir)
        onelab_zip = _build_onelab_zip(model_dir, DEFAULT_ONELAB_ZIP_PATH)
        self._load_onelab_preview_file()
        return design, model_dir, onelab_zip

    def _on_preview_onelab(self, _: Any) -> None:
        try:
            _, model_dir, _ = self._export_onelab_files()
            self.status_html.value = (
                f"<span style='color:#137333'><b>Generated ONELAB .pro/.geo files in</b> {model_dir}</span>"
            )
        except Exception as exc:
            self.status_html.value = f"<span style='color:#c5221f'><b>ONELAB export error:</b> {exc}</span>"

    def _on_export_onelab(self, _: Any) -> None:
        with self.output_area:
            clear_output(wait=True)
            try:
                design, model_dir, onelab_zip = self._export_onelab_files()
                print(format_design_summary(design))
                print(f"\nExported ONELAB .geo / .pro files to: {model_dir}")
                for p in sorted(model_dir.iterdir()):
                    if p.is_file() and p.suffix in {".geo", ".pro"}:
                        print(f"  - {p.name:26s} ({p.stat().st_size:,} bytes)")
                print(f"\nPackaged ONELAB-only ZIP: {onelab_zip} ({onelab_zip.stat().st_size:,} bytes)")
                print("Open `motor.pro` in Gmsh/ONELAB to run interactively.")
                self.status_html.value = (
                    f"<span style='color:#137333'><b>Exported ONELAB .pro/.geo archive:</b> "
                    f"{onelab_zip} ({onelab_zip.stat().st_size:,} bytes)</span>"
                )
                try:
                    from google.colab import files
                    files.download(str(onelab_zip))
                except Exception:
                    pass
            except Exception as exc:
                self.status_html.value = f"<span style='color:#c5221f'><b>ONELAB export failed:</b> {exc}</span>"
                print(f"Error: {exc}")

    def _on_export_zip(self, _: Any) -> None:
        try:
            self.save_yaml()
            out_zip = _build_zip(self.design_dir, DEFAULT_ZIP_PATH)
            self.status_html.value = (
                f"<span style='color:#137333'><b>Exported ZIP:</b> {out_zip} ({out_zip.stat().st_size:,} bytes)</span>"
            )
            try:
                from google.colab import files
                files.download(str(out_zip))
            except Exception:
                pass
        except Exception as exc:
            self.status_html.value = f"<span style='color:#c5221f'><b>ZIP export failed:</b> {exc}</span>"

    def display(self) -> None:
        display(self.root)


def launch_gui(yaml_path: str | Path = DEFAULT_YAML_PATH) -> PMSMDesignGUI:
    gui = PMSMDesignGUI(yaml_path=Path(yaml_path))
    gui.display()
    return gui
