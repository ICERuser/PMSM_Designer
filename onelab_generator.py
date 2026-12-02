#!/usr/bin/env python3
"""Generate ONELAB Gmsh (.geo) and GetDP (.pro) files from a sized PMSM design."""

from __future__ import annotations

import argparse
import json
import math
import shutil
from pathlib import Path
from typing import Any, Dict


DEFAULT_ONELAB_REF_DIR = Path("/content/onelab_models/ElectricMachines")


def _render_data_geo(design: Dict[str, Any]) -> str:
    w = design["winding"]
    m = design["materials"]
    g = design["geometry_m"]
    r = design["ratings"]
    f = design["fea_settings"]
    p_perf = design["analytical_performance"]

    poles = int(w["poles"])
    q = int(w["slots_per_pole_per_phase"])
    poles_in_model = int(f["poles_in_model"])
    if poles % poles_in_model != 0:
        raise ValueError(f"poles_in_model ({poles_in_model}) must divide poles ({poles}).")

    nb_wires_eff = float(w["turns_per_coil"]) / float(w["parallel_branches"])

    return f"""// Auto-generated ONELAB data file for {design['motor_name']}
// Compatible with ONELAB ElectricMachines (machine_magstadyn_a.pro)

mm = 1e-3 ;
deg2rad = Pi/180 ;
pp = "Input/Constructive parameters/";

DefineConstant[
  ResId = "",
  NbrPolesInModel = {{ {poles_in_model}, Choices {{1="1", 2="2", 4="4", 8="8"}},
    Name "Input/20Number of poles in FE model", Highlight "Blue", Visible 1}},
  InitialRotorAngle_deg = {{ 0.0,
    Name StrCat[ResId, "Input/21Start rotor angle [deg]"], Highlight "AliceBlue"}}
] ;

InitialRotorAngle = InitialRotorAngle_deg * deg2rad ;

NbrPolesTot = {poles} ;
NbrPolePairs = NbrPolesTot / 2 ;
SymmetryFactor = NbrPolesTot / NbrPolesInModel ;
Flag_Symmetry = (SymmetryFactor == 1) ? 0 : 1 ;

NbrSectTot = NbrPolesTot ;
NbrSect = NbrSectTot * NbrPolesInModel / NbrPolesTot ;

q_slots = {q} ;
Z = {int(w['stator_slots'])} ;
NbrSectTotStator = Z ;
NbrSectStator = NbrSectTotStator * NbrPolesInModel / NbrPolesTot ;

// Pole & slot angular pitches
AlphaPole = 2 * Pi / NbrPolesTot ;
AlphaHalfPole = AlphaPole / 2.0 ;
AlphaSlot = 2 * Pi / Z ;
AlphaHalfSlot = AlphaSlot / 2.0 ;

// Rotor & airgap dimensions [m]
DefineConstant[
  AxialLength = {{ {g['axial_length']:.8e}, Name StrCat[pp, "Axial length [m]"], Closed 1}},
  Gap = {{ {g['airgap']:.8e}, Name StrCat[pp, "Airgap width [m]"], Closed 0}},
  hm = {{ {g['magnet_height']:.8e}, Name StrCat[pp, "Magnet height [m]"], Closed 0}},
  alpha_pm = {{ {g['magnet_pole_arc_ratio']:.6f}, Name StrCat[pp, "Magnet pole arc ratio"], Closed 0}}
];

rR1 = {g['rotor_inner_radius']:.8e} ;
rR2 = {g['rotor_iron_outer_radius']:.8e} ;
rR3 = rR2 + hm ;
thm = alpha_pm * AlphaHalfPole ;

// Moving band radii inside airgap
rB1 = rR3 + Gap / 3.0 ;
rB2 = rR3 + 2.0 * Gap / 3.0 ;

// Stator dimensions [m]
rS1 = rR3 + Gap ;
hso = {g['slot_opening_height']:.8e} ;
hw  = {g['wedge_height']:.8e} ;
hc  = {g['coil_height']:.8e} ;
hys = {g['stator_yoke_height']:.8e} ;

rS2 = rS1 + hso ;
rS3 = rS2 + hw ;
rS4 = rS3 + hc ;
rS5 = rS4 + hys ;

bso = {g['slot_opening_width']:.8e} ;
tooth_w = {g['tooth_width']:.8e} ;

// Material & winding parameters
sigma_fe = 0.0 ;
sigma_cu_val = {w['copper_conductivity_S_m']:.6e} ;
DefineConstant[
  mur_fe = {{ {m['iron_linear_mur']:.4f}, Name StrCat[pp, "Relative permeability for linear case"]}},
  b_remanent = {{ {m['magnet_remanence_T']:.6f}, Name StrCat[pp, "Remanent induction [T]"]}}
];

nw1 = {nb_wires_eff:.8f} ; // effective series turns per slot (Nc / a_par)
FillFactor_Winding = {w['slot_fill_factor']:.6f} ;
Factor_R_3DEffects = {w['end_winding_factor']:.6f} ;

rpm_nominal = {r['rated_speed_rpm']:.4f} ;
Inominal = {p_perf['rated_iq_peak_A']:.6f} ; // rated peak phase current (Iq)

// Mesh characteristic lengths
mesh_scale = {float(f.get('mesh_scale', 1.0)):.4f} ;
pR1 = (rR2 - rR1) / 5.0 * mesh_scale ;
pR2 = Gap * 1.1 * mesh_scale ;
pB1 = Gap / 1.5 * mesh_scale ;
pS1 = Gap * 1.1 * mesh_scale ;
pS2 = hso * 0.9 * mesh_scale ;
pS3 = hc / 6.0 * mesh_scale ;
pS4 = hys / 4.0 * mesh_scale ;

// Ensure moving band mesh division is an exact even multiple of (3 * q_slots)
NbrDivMB = 6 * q_slots * Ceil[ AlphaPole * rB1 / pB1 / (6.0 * q_slots) ] ;
If(NbrDivMB < 12 * q_slots)
  NbrDivMB = 12 * q_slots ;
EndIf
NbrDivMB_rotor = NbrDivMB ;

// Physical region IDs
ROTOR_FE              = 1000 ;
ROTOR_AIR             = 1001 ;
ROTOR_AIRGAP          = 1002 ;
ROTOR_MAGNET          = 1010 ;
ROTOR_BND_MOVING_BAND = 1100 ;
ROTOR_BND_A0          = 1200 ;
ROTOR_BND_A1          = 1201 ;
SURF_INT              = 1202 ;

STATOR_FE              = 2000 ;
STATOR_AIR             = 2001 ;
STATOR_AIRGAP          = 2002 ;
STATOR_BND_MOVING_BAND = 2100 ;
STATOR_BND_A0          = 2200 ;
STATOR_BND_A1          = 2201 ;
STATOR_IND             = 2300 ;

SURF_EXT    = 3000 ;
MOVING_BAND = 9999 ;
NICEPOS     = 111111 ;
"""


def _render_rotor_geo() -> str:
    return """// Auto-generated parametric SPM rotor geometry
Geometry.AutoCoherence = 0 ;

pr[] = {} ;
pr_[] = {} ;

pr[] += newp ; Point(newp) = {rR1*Cos(AlphaHalfPole),  rR1*Sin(AlphaHalfPole), 0., pR1} ;
pr[] += newp ; Point(newp) = {rR2*Cos(AlphaHalfPole),  rR2*Sin(AlphaHalfPole), 0., pR2} ;
pr[] += newp ; Point(newp) = {rR2*Cos(thm),            rR2*Sin(thm),           0., pR2} ;
pr[] += newp ; Point(newp) = {rR3*Cos(AlphaHalfPole),  rR3*Sin(AlphaHalfPole), 0., pR2} ;
pr[] += newp ; Point(newp) = {rR3*Cos(thm),            rR3*Sin(thm),           0., pR2} ;

pr_[] += newp ; Point(newp) = {rR1*Cos(AlphaHalfPole), -rR1*Sin(AlphaHalfPole), 0., pR1} ;
pr_[] += newp ; Point(newp) = {rR2*Cos(AlphaHalfPole), -rR2*Sin(AlphaHalfPole), 0., pR2} ;
pr_[] += newp ; Point(newp) = {rR2*Cos(thm),           -rR2*Sin(thm),           0., pR2} ;
pr_[] += newp ; Point(newp) = {rR3*Cos(AlphaHalfPole), -rR3*Sin(AlphaHalfPole), 0., pR2} ;
pr_[] += newp ; Point(newp) = {rR3*Cos(thm),           -rR3*Sin(thm),           0., pR2} ;

lr[] = {} ;
lr[] += newl ; Circle(newl) = {pr_[0], cen, pr[0]} ;   // 0: inner shaft arc
lr[] += newl ; Line(newl)   = {pr[0],  pr[1]} ;        // 1: top rotor iron radial
lr[] += newl ; Circle(newl) = {pr[1],  cen, pr[2]} ;   // 2
lr[] += newl ; Circle(newl) = {pr[2],  cen, pr_[2]} ;  // 3
lr[] += newl ; Circle(newl) = {pr_[2], cen, pr_[1]} ;  // 4
lr[] += newl ; Line(newl)   = {pr_[1], pr_[0]} ;       // 5: bot rotor iron radial

lr[] += newl ; Line(newl)   = {pr[1],  pr[3]} ;        // 6: top rotor air radial
lr[] += newl ; Circle(newl) = {pr[3],  cen, pr[4]} ;   // 7
lr[] += newl ; Line(newl)   = {pr[4],  pr[2]} ;        // 8

lr[] += newl ; Circle(newl) = {pr[4],  cen, pr_[4]} ;  // 9
lr[] += newl ; Line(newl)   = {pr_[4], pr_[2]} ;       // 10

lr[] += newl ; Circle(newl) = {pr_[4], cen, pr_[3]} ;  // 11
lr[] += newl ; Line(newl)   = {pr_[3], pr_[1]} ;       // 12: bot rotor air radial

Transfinite Line{lr[1], lr[5]}   = Max[Ceil[(rR2 - rR1)/pR1] + 1, 4] ;
Transfinite Line{lr[6], lr[12]}  = Max[Ceil[(rR3 - rR2)/pR2] + 1, 3] ;

// Positive (counter-clockwise) line loops so Boundary{} matches exact loop order:
// srotor: 0 = inner shaft arc, 1 = top iron radial, 5 = bot iron radial
llrotor = newll ; Line Loop(llrotor) = {lr[0], lr[1], lr[2], lr[3], lr[4], lr[5]} ;
srotor[] += news ; Plane Surface(news) = llrotor ;

// sairrotor[0] (top air pocket): 1 = top air radial
llair0 = newll ; Line Loop(llair0) = {-lr[2], lr[6], lr[7], lr[8]} ;
sairrotor[] += news ; Plane Surface(news) = llair0 ;

llmagnet = newll ; Line Loop(llmagnet) = {-lr[8], lr[9], lr[10], -lr[3]} ;
smagnet[] += news ; Plane Surface(news) = llmagnet ;

// sairrotor[1] (bot air pocket): 2 = bot air radial
llair1 = newll ; Line Loop(llair1) = {-lr[10], lr[11], lr[12], -lr[4]} ;
sairrotor[] += news ; Plane Surface(news) = llair1 ;

// Moving band rotor side
pmbr[] = {} ;
pmbr[] += newp ; Point(newp) = {rB1*Cos(AlphaHalfPole),  rB1*Sin(AlphaHalfPole), 0., pB1} ;
pmbr[] += newp ; Point(newp) = {rB1*Cos(AlphaHalfPole), -rB1*Sin(AlphaHalfPole), 0., pB1} ;

lmbr[] = {} ;
lmbr[] += newl ; Line(newl)   = {pr[3],  pmbr[0]} ;       // 0: top mb radial
lmbr[] += newl ; Circle(newl) = {pmbr[0], cen, pmbr[1]} ; // 1: mb arc
lmbr[] += newl ; Line(newl)   = {pmbr[1], pr_[3]} ;       // 2: bot mb radial

Transfinite Line{lmbr[1]} = NbrDivMB_rotor + 1 ;
Transfinite Line{lmbr[0], lmbr[2]} = Max[Ceil[(rB1 - rR3)/pB1] + 1, 3] ;

// sairrotormb: index 3 = top radial, index 4 = mb arc, index 5 = bot radial
llmbr = newll ; Line Loop(llmbr) = {-lr[11], -lr[9], -lr[7], lmbr[0], lmbr[1], lmbr[2]} ;
sairrotormb[] += news ; Plane Surface(news) = llmbr ;

If(InitialRotorAngle != 0)
  allSurfacesRotor[] = Surface '*' ;
  Rotate {{0,0,1}, {0,0,0}, InitialRotorAngle} { Surface{allSurfacesRotor[]} ; }
EndIf

// Duplicate pole sectors for NbrPolesInModel > 1
For k In {1:NbrPolesInModel-1}
  srotor[]      += Rotate {{0,0,1}, {0,0,0}, k*AlphaPole} { Duplicata{ Surface{srotor[0]} ; } } ;
  smagnet[]     += Rotate {{0,0,1}, {0,0,0}, k*AlphaPole} { Duplicata{ Surface{smagnet[0]} ; } } ;
  sairrotor[]   += Rotate {{0,0,1}, {0,0,0}, k*AlphaPole} { Duplicata{ Surface{sairrotor[{0,1}]} ; } } ;
  sairrotormb[] += Rotate {{0,0,1}, {0,0,0}, k*AlphaPole} { Duplicata{ Surface{sairrotormb[0]} ; } } ;
EndFor

Geometry.AutoCoherence = 1 ;
Coherence ;

// Extract deterministic boundary curves AFTER Coherence
surfint[] = {} ;
lineMBrotor[] = {} ;
For k In {0:NbrPolesInModel-1}
  b_rot[] = Boundary{ Surface{srotor[k]} ; } ;
  surfint[] += b_rot[0] ;
  b_mb[] = Boundary{ Surface{sairrotormb[k]} ; } ;
  lineMBrotor[] += b_mb[4] ;
EndFor

// Complete full 2*Pi moving band line for GetDP MovingBand2D
For k In {NbrPolesInModel:NbrPolesTot-1}
  lineMBrotor[] += Rotate {{0,0,1}, {0,0,0}, k*AlphaPole} { Duplicata{ Line{lineMBrotor[0]} ; } } ;
EndFor

If(Flag_Symmetry)
  b_r0[] = Boundary{ Surface{srotor[0]} ; } ;
  b_a0[] = Boundary{ Surface{sairrotor[1]} ; } ;
  b_m0[] = Boundary{ Surface{sairrotormb[0]} ; } ;
  linR0[] = { b_r0[5], b_a0[2], b_m0[5] } ;

  last = NbrPolesInModel - 1 ;
  b_r1[] = Boundary{ Surface{srotor[last]} ; } ;
  b_a1[] = Boundary{ Surface{sairrotor[2*last]} ; } ;
  b_m1[] = Boundary{ Surface{sairrotormb[last]} ; } ;
  linR1[] = { b_r1[1], b_a1[1], b_m1[3] } ;

  Physical Line("rotor radial bnd (master)", ROTOR_BND_A0) = linR0[] ;
  Physical Line("rotor radial bnd (slave)",  ROTOR_BND_A1) = linR1[] ;
EndIf

Physical Surface("rotor iron", ROTOR_FE)       = {srotor[]} ;
Physical Surface("rotor air", ROTOR_AIR)       = {sairrotor[]} ;
Physical Surface("rotor airgap", ROTOR_AIRGAP) = {sairrotormb[]} ;

NN = (Flag_Symmetry) ? NbrPolesInModel : NbrPolesTot ;
For k In {0:NN-1}
  Physical Surface(Sprintf("rotor magnet %g", k+1), ROTOR_MAGNET + k) = {smagnet[k]} ;
EndFor

Physical Line("inner boundary (rotor shaft)", SURF_INT) = {surfint[]} ;

If(!Flag_Symmetry)
  Physical Line("rotor bnd moving band 1", ROTOR_BND_MOVING_BAND) = {lineMBrotor[]} ;
EndIf
If(Flag_Symmetry)
  nr = #lineMBrotor[] ;
  nnp = nr / (NbrPolesTot / NbrSect) ;
  For k In {1:Ceil[NbrPolesTot/NbrSect]}
    kk = ((k*nnp-1) > nr) ? nr-1 : k*nnp-1 ;
    Physical Line(Sprintf("rotor bnd moving band %g", k), ROTOR_BND_MOVING_BAND+k-1) = {lineMBrotor[{(k-1)*nnp:kk}]} ;
  EndFor
EndIf

linRotor[]  = CombinedBoundary{Surface{srotor[]};} ;
linMagnet[] = Boundary{Surface{smagnet[]};} ;
nicepos_rotor[] = { linRotor[], linMagnet[] } ;

Color SteelBlue {Surface{srotor[]};}
Color SkyBlue   {Surface{sairrotor[], sairrotormb[]};}
Color Orchid    {Surface{smagnet[{0:#smagnet[]-1:2}]};}
If(#smagnet[] > 1)
  Color Purple  {Surface{smagnet[{1:#smagnet[]-1:2}]};}
EndIf
"""


def _render_stator_geo() -> str:
    return """// Auto-generated parametric parallel-tooth stator geometry (single-surface-per-slot)
Geometry.AutoCoherence = 0 ;

alpha_s = AlphaHalfSlot ; // Pi / Z

pmbs_m = newp ; Point(pmbs_m) = {rB2*Cos(alpha_s), -rB2*Sin(alpha_s), 0., pB1} ;
pmbs_p = newp ; Point(pmbs_p) = {rB2*Cos(alpha_s),  rB2*Sin(alpha_s), 0., pB1} ;
l_mb_s = newl ; Circle(l_mb_s) = {pmbs_m, cen, pmbs_p} ;
Transfinite Line{l_mb_s} = NbrDivMB / (3 * q_slots) + 1 ;

// Parallel slot-opening walls and constant tooth-width coil walls
th1 = Asin((bso/2.0) / rS1) ;
th2 = Asin((bso/2.0) / rS2) ;
th3 = alpha_s - Asin((tooth_w/2.0) / rS3) ;
th4 = alpha_s - Asin((tooth_w/2.0) / rS4) ;

// Bottom half points (y < 0)
ps1_1m = newp ; Point(ps1_1m) = {rS1*Cos(th1),     -rS1*Sin(th1),     0., pS1} ;
ps1_2m = newp ; Point(ps1_2m) = {rS1*Cos(alpha_s), -rS1*Sin(alpha_s), 0., pS1} ;
ps2_1m = newp ; Point(ps2_1m) = {rS2*Cos(th2),     -rS2*Sin(th2),     0., pS2} ;
ps3_1m = newp ; Point(ps3_1m) = {rS3*Cos(th3),     -rS3*Sin(th3),     0., pS3} ;
ps4_1m = newp ; Point(ps4_1m) = {rS4*Cos(th4),     -rS4*Sin(th4),     0., pS3} ;
ps5_2m = newp ; Point(ps5_2m) = {rS5*Cos(alpha_s), -rS5*Sin(alpha_s), 0., pS4} ;

// Top half points (y > 0)
ps1_1p = newp ; Point(ps1_1p) = {rS1*Cos(th1),      rS1*Sin(th1),     0., pS1} ;
ps1_2p = newp ; Point(ps1_2p) = {rS1*Cos(alpha_s),  rS1*Sin(alpha_s), 0., pS1} ;
ps2_1p = newp ; Point(ps2_1p) = {rS2*Cos(th2),      rS2*Sin(th2),     0., pS2} ;
ps3_1p = newp ; Point(ps3_1p) = {rS3*Cos(th3),      rS3*Sin(th3),     0., pS3} ;
ps4_1p = newp ; Point(ps4_1p) = {rS4*Cos(th4),      rS4*Sin(th4),     0., pS3} ;
ps5_2p = newp ; Point(ps5_2p) = {rS5*Cos(alpha_s),  rS5*Sin(alpha_s), 0., pS4} ;

// Curves for slot opening + wedge air + coil + iron + stator airgap
c_bore_open = newl ; Circle(c_bore_open) = {ps1_1m, cen, ps1_1p} ;
c_bore_bot  = newl ; Circle(c_bore_bot)  = {ps1_2m, cen, ps1_1m} ;
c_bore_top  = newl ; Circle(c_bore_top)  = {ps1_1p, cen, ps1_2p} ;

l_s12m = newl ; Line(l_s12m) = {ps1_1m, ps2_1m} ;
l_s23m = newl ; Line(l_s23m) = {ps2_1m, ps3_1m} ;
l_s34m = newl ; Line(l_s34m) = {ps3_1m, ps4_1m} ;

l_s12p = newl ; Line(l_s12p) = {ps1_1p, ps2_1p} ;
l_s23p = newl ; Line(l_s23p) = {ps2_1p, ps3_1p} ;
l_s34p = newl ; Line(l_s34p) = {ps3_1p, ps4_1p} ;

c_wedge_top = newl ; Circle(c_wedge_top) = {ps3_1m, cen, ps3_1p} ;
c_coil_out  = newl ; Circle(c_coil_out)  = {ps4_1m, cen, ps4_1p} ;
c_outer     = newl ; Circle(c_outer)     = {ps5_2m, cen, ps5_2p} ;

l_bot_iron = newl ; Line(l_bot_iron) = {ps1_2m, ps5_2m} ;
l_top_iron = newl ; Line(l_top_iron) = {ps1_2p, ps5_2p} ;

l_bot_mb = newl ; Line(l_bot_mb) = {pmbs_m, ps1_2m} ;
l_top_mb = newl ; Line(l_top_mb) = {pmbs_p, ps1_2p} ;

Transfinite Line{l_bot_iron, l_top_iron} = Max[Ceil[(rS5 - rS1)/pS3] + 1, 6] ;
Transfinite Line{l_bot_mb, l_top_mb}     = Max[Ceil[(rS1 - rB2)/pB1] + 1, 3] ;

// 1. Slot air (opening + wedge)
ll_slotair = newll ; Line Loop(ll_slotair) = {
  c_bore_open, l_s12p, l_s23p, -c_wedge_top, -l_s23m, -l_s12m
} ;
sslotair[] += news ; Plane Surface(news) = ll_slotair ;

// 2. Coil region (1 surface per slot)
ll_coil = newll ; Line Loop(ll_coil) = {
  c_wedge_top, l_s34p, -c_coil_out, -l_s34m
} ;
scoil[] += news ; Plane Surface(news) = ll_coil ;

// 3. Stator iron: index 0 = bot radial, index 1 = outer arc, index 2 = top radial
ll_iron = newll ; Line Loop(ll_iron) = {
  l_bot_iron, c_outer, -l_top_iron, -c_bore_top,
  l_s12p, l_s23p, l_s34p, -c_coil_out, -l_s34m, -l_s23m, -l_s12m,
  -c_bore_bot
} ;
sstatoriron[] += news ; Plane Surface(news) = ll_iron ;

// 4. Stator airgap (moving band side): index 0 = mb arc, index 1 = top radial, index 5 = bot radial
ll_mb = newll ; Line Loop(ll_mb) = {
  l_mb_s, l_top_mb, -c_bore_top, -c_bore_open, -c_bore_bot, -l_bot_mb
} ;
sstator_mb[] += news ; Plane Surface(news) = ll_mb ;

For k In {1:Z/SymmetryFactor-1}
  sslotair[]    += Rotate {{0,0,1}, {0,0,0}, k*2*alpha_s} { Duplicata{ Surface{sslotair[0]}; } } ;
  scoil[]       += Rotate {{0,0,1}, {0,0,0}, k*2*alpha_s} { Duplicata{ Surface{scoil[0]}; } } ;
  sstatoriron[] += Rotate {{0,0,1}, {0,0,0}, k*2*alpha_s} { Duplicata{ Surface{sstatoriron[0]}; } } ;
  sstator_mb[]  += Rotate {{0,0,1}, {0,0,0}, k*2*alpha_s} { Duplicata{ Surface{sstator_mb[0]}; } } ;
EndFor

allSurfacesStator[] = {sstatoriron[], sslotair[], sstator_mb[], scoil[]} ;
Rotate {{0,0,1}, {0,0,0}, alpha_s} { Surface{allSurfacesStator[]} ; }

Geometry.AutoCoherence = 1 ;
Coherence ;

// Extract deterministic boundary curves AFTER Coherence
surfout[] = {} ;
lineMBstator[] = {} ;
For k In {0:Z/SymmetryFactor-1}
  b_fe[] = Boundary{ Surface{sstatoriron[k]}; } ;
  surfout[] += b_fe[1] ;
  b_ag[] = Boundary{ Surface{sstator_mb[k]}; } ;
  lineMBstator[] += b_ag[0] ;
EndFor

// Complete full 2*Pi moving band line for GetDP MovingBand2D
For k In {Z/SymmetryFactor:Z-1}
  lineMBstator[] += Rotate {{0,0,1}, {0,0,0}, k*2*alpha_s} { Duplicata{ Line{lineMBstator[0]}; } } ;
EndFor

If(Flag_Symmetry)
  b_fe0[] = Boundary{ Surface{sstatoriron[0]}; } ;
  b_ag0[] = Boundary{ Surface{sstator_mb[0]}; } ;
  lineA0[] = { b_fe0[0], b_ag0[5] } ;

  lastS = Z/SymmetryFactor - 1 ;
  b_fe1[] = Boundary{ Surface{sstatoriron[lastS]}; } ;
  b_ag1[] = Boundary{ Surface{sstator_mb[lastS]}; } ;
  lineA1[] = { b_fe1[2], b_ag1[1] } ;

  Physical Line("stator radial bnd (master)", STATOR_BND_A0) = lineA0[] ;
  Physical Line("stator radial bnd (slave)",  STATOR_BND_A1) = lineA1[] ;
EndIf

Physical Surface("stator iron", STATOR_FE)       = {sstatoriron[]} ;
Physical Surface("stator slots", STATOR_AIR)     = {sslotair[]} ;
Physical Surface("stator airgap", STATOR_AIRGAP) = {sstator_mb[]} ;

For k In {0:Z/SymmetryFactor-1}
  Physical Surface(Sprintf("stator slot %g", k+1), STATOR_IND + k) = {scoil[k]} ;
EndFor

Physical Line("outer boundary", SURF_EXT) = {surfout[]} ;

If(!Flag_Symmetry)
  Physical Line("stator bnd moving band 1", STATOR_BND_MOVING_BAND) = {lineMBstator[]} ;
EndIf
If(Flag_Symmetry)
  ns = #lineMBstator[] ;
  nns = ns / SymmetryFactor ;
  For k In {1:SymmetryFactor}
    kk = ((k*nns-1) > ns) ? ns-1 : k*nns-1 ;
    Physical Line(Sprintf("stator bnd moving band %g", k), STATOR_BND_MOVING_BAND+k-1) = {lineMBstator[{(k-1)*nns:kk}]} ;
  EndFor
EndIf

nicepos_stator[] += CombinedBoundary{Surface{sstatoriron[]};} ;
nicepos_stator[] += CombinedBoundary{Surface{scoil[]};} ;

Color SteelBlue {Surface{sstatoriron[]};}
Color SkyBlue   {Surface{sslotair[], sstator_mb[]};}
"""


def _render_main_geo() -> str:
    return """Include "motor_data.geo" ;

Solver.AutoShowLastStep = 1 ;
Mesh.Algorithm = 6 ;
Geometry.CopyMeshingMethod = 1 ;

cen = newp ; Point(cen) = {0, 0, 0, pR1} ;
nicepos_rotor[] = {} ;
nicepos_stator[] = {} ;

Include "motor_rotor.geo" ;
Include "motor_stator.geo" ;

Hide { Point{ Point '*' }; }
Hide { Line{ Line '*' }; }
Show { Line{ nicepos_rotor[], nicepos_stator[] }; }

Physical Line("Nice view for post-processing", NICEPOS) = { nicepos_rotor[], nicepos_stator[] } ;
"""


def _render_motor_pro(design: Dict[str, Any]) -> str:
    mat = design["materials"]
    flag_nl = 1 if mat["iron_bh_mode"] == "nonlinear" else 0
    nl_law = int(mat.get("iron_bh_law_type", 3))
    q = int(design["winding"]["slots_per_pole_per_phase"])

    return f"""// Auto-generated GetDP model for {design['motor_name']}
Include "motor_data.geo" ;

DefineConstant[
  Flag_AnalysisType = {{0, Choices{{0="Static", 1="Time domain"}},
    Name "Input/19Type of analysis", Highlight "Blue"}},
  Flag_SrcType_Stator = {{1, Choices{{0="None", 1="Current"}},
    Name "Input/41Source type in stator", Highlight "Blue"}},
  Flag_NL = {{{flag_nl}, Choices{{0,1}},
    Name "Input/60Nonlinear BH-curve"}},
  Flag_NL_law_Type = {{{nl_law}, Choices{{
      0="Analytical", 1="Interpolated",
      2="Analytical VH800-65D", 3="Interpolated VH800-65D"}},
    Name "Input/61BH-curve", Highlight "Blue", Visible Flag_NL}},
  Flag_PrintIronFields = {{0, Choices{{0,1}},
    Name "Input/03Save iron B-field pos"}}
];

Flag_Cir = !Flag_SrcType_Stator ;
Flag_ImposedCurrentDensity = Flag_SrcType_Stator ;

Group {{
  Stator_Fe     = Region[STATOR_FE] ;
  Stator_Al     = Region[{{}}] ;
  Stator_Cu     = Region[{{}}] ;
  Stator_Air    = Region[STATOR_AIR] ;
  Stator_Airgap = Region[STATOR_AIRGAP] ;
  Stator_Bnd_A0 = Region[STATOR_BND_A0] ;
  Stator_Bnd_A1 = Region[STATOR_BND_A1] ;

  Rotor_Fe     = Region[ROTOR_FE] ;
  Rotor_Al     = Region[{{}}] ;
  Rotor_Cu     = Region[{{}}] ;
  Rotor_Air    = Region[ROTOR_AIR] ;
  Rotor_Airgap = Region[ROTOR_AIRGAP] ;
  Rotor_Bnd_A0 = Region[ROTOR_BND_A0] ;
  Rotor_Bnd_A1 = Region[ROTOR_BND_A1] ;

  MovingBand_PhysicalNb = Region[MOVING_BAND] ;
  Surf_Inf = Region[SURF_EXT] ;
  Surf_bn0 = Region[SURF_INT] ;
  Surf_cutA0 = Region[{{STATOR_BND_A0, ROTOR_BND_A0}}] ;
  Surf_cutA1 = Region[{{STATOR_BND_A1, ROTOR_BND_A1}}] ;
  Dummy = Region[NICEPOS] ;

  nbMagnets = NbrPolesTot / SymmetryFactor ;
  For k In {{1:nbMagnets}}
    Rotor_Magnet~{{k}} = Region[(ROTOR_MAGNET + k - 1)] ;
    Rotor_Magnets += Region[Rotor_Magnet~{{k}}] ;
  EndFor

  nbInds = (Flag_Symmetry) ? NbrPolesInModel * NbrSectTotStator / NbrPolesTot : NbrSectTotStator ;
  For k In {{1:nbInds}}
    Stator_Ind~{{k}} = Region[(STATOR_IND + k - 1)] ;
    Stator_Inds += Region[Stator_Ind~{{k}}] ;
  EndFor

  // Winding slot assignment for integer-slot 3-phase full-pitch winding (6*q slots per pole-pair)
  Stator_Ind_Ap = Region[{{}}] ; Stator_Ind_Am = Region[{{}}] ;
  Stator_Ind_Bp = Region[{{}}] ; Stator_Ind_Bm = Region[{{}}] ;
  Stator_Ind_Cp = Region[{{}}] ; Stator_Ind_Cm = Region[{{}}] ;

  For k In {{0:nbInds-1}}
    m_slot = k % (6 * q_slots) ;
    If(m_slot < q_slots)
      Stator_Ind_Ap += Region[Stator_Ind~{{k+1}}] ;
    EndIf
    If(m_slot >= q_slots && m_slot < 2*q_slots)
      Stator_Ind_Cm += Region[Stator_Ind~{{k+1}}] ;
    EndIf
    If(m_slot >= 2*q_slots && m_slot < 3*q_slots)
      Stator_Ind_Bp += Region[Stator_Ind~{{k+1}}] ;
    EndIf
    If(m_slot >= 3*q_slots && m_slot < 4*q_slots)
      Stator_Ind_Am += Region[Stator_Ind~{{k+1}}] ;
    EndIf
    If(m_slot >= 4*q_slots && m_slot < 5*q_slots)
      Stator_Ind_Cp += Region[Stator_Ind~{{k+1}}] ;
    EndIf
    If(m_slot >= 5*q_slots)
      Stator_Ind_Bm += Region[Stator_Ind~{{k+1}}] ;
    EndIf
  EndFor

  PhaseA = Region[{{Stator_Ind_Ap, Stator_Ind_Am}}] ;
  PhaseB = Region[{{Stator_Ind_Bp, Stator_Ind_Bm}}] ;
  PhaseC = Region[{{Stator_Ind_Cp, Stator_Ind_Cm}}] ;

  PhaseA_pos = Region[Stator_Ind~{{1}}] ;
  PhaseB_pos = Region[Stator_Ind~{{1 + 2*q_slots}}] ;
  PhaseC_pos = Region[Stator_Ind~{{1 + q_slots}}] ;

  Stator_IndsP = Region[{{Stator_Ind_Ap, Stator_Ind_Bp, Stator_Ind_Cp}}] ;
  Stator_IndsN = Region[{{Stator_Ind_Am, Stator_Ind_Bm, Stator_Ind_Cm}}] ;
  Rotor_Inds   = Region[{{}}] ;

  StatorC  = Region[{{}}] ;
  StatorCC = Region[{{Stator_Fe}}] ;
  RotorC   = Region[{{}}] ;
  RotorCC  = Region[{{Rotor_Fe, Rotor_Magnets}}] ;

  Stator_Bnd_MB = Region[STATOR_BND_MOVING_BAND] ;
  For k In {{1:SymmetryFactor}}
    Rotor_Bnd_MB~{{k}} = Region[(ROTOR_BND_MOVING_BAND + k - 1)] ;
    Rotor_Bnd_MB += Region[Rotor_Bnd_MB~{{k}}] ;
  EndFor
  Rotor_Bnd_MBaux = Region[{{Rotor_Bnd_MB, -Rotor_Bnd_MB~{{1}}}}] ;
}}

Function {{
  NbrPhases = 3 ;
  sigma_cu = sigma_cu_val ;

  // Alternating radial remanent magnetization
  For k In {{1:nbMagnets}}
    br[Rotor_Magnet~{{k}}] = (-1)^(k-1) * b_remanent * Vector[Cos[Atan2[Y[], X[]]], Sin[Atan2[Y[], X[]]], 0] ;
  EndFor

  NbWires[]  = nw1 ;
  SurfCoil[] = SurfaceArea[]{{STATOR_IND}} ;

  DefineConstant[
    rpm = {{rpm_nominal, Name "Input/7speed in rpm", Highlight "AliceBlue", Visible (Flag_AnalysisType==1)}}
  ];
  wr = rpm / 60.0 * 2.0 * Pi ;

  DefineConstant[
    Freq = {{wr * NbrPolePairs / (2*Pi), ReadOnly 1, Name "Output/1Freq", Highlight "LightYellow"}}
  ];
  Omega = 2 * Pi * Freq ;
  T = 1.0 / Freq ;

  DefineConstant[
    thetaMax_deg = {{ 360.0 / NbrPolePairs, Name "Input/21End rotor angle (loop)",
      Highlight "AliceBlue", Visible (Flag_AnalysisType==1) }},
    delta_theta_deg = {{ 2.5, Name "Input/22Step [deg]",
      Highlight "AliceBlue", Visible (Flag_AnalysisType==1) }}
  ];

  theta0   = InitialRotorAngle ;
  thetaMax = thetaMax_deg * deg2rad ;
  delta_theta[] = delta_theta_deg * deg2rad ;

  time0 = 0.0 ;
  delta_time = delta_theta_deg * deg2rad / wr ;
  timemax = thetaMax / wr ;

  DefineConstant[
    NbTurns = {{ (thetaMax - theta0) / (2*Pi), Name "Input/24Number of revolutions",
      Highlight "LightGrey", ReadOnly 1, Visible (Flag_AnalysisType==1)}},
    NbSteps = {{ Ceil[(timemax - time0) / delta_time], Name "Input/23Number of steps",
      Highlight "LightGrey", ReadOnly 1, Visible (Flag_AnalysisType==1)}}
  ];

  RotorPosition[] = InitialRotorAngle + $Time * wr ;
  RotorPosition_deg[] = RotorPosition[] * 180.0 / Pi ;

  // Exact Park angle alignment: Phase A South-pole axis at +2*Pi/(3*p), North-pole axis shifted by Pi electrical
  Flag_ParkTransformation = 1 ;
  Theta_Park[] = (RotorPosition[] - 2.0*Pi/(3.0*NbrPolePairs)) * NbrPolePairs - Pi/2.0 ;
  Theta_Park_deg[] = Theta_Park[] * 180.0 / Pi ;

  DefineConstant[
    ID = {{ 0.0, Name "Input/50Id stator current", Highlight "AliceBlue", Visible (Flag_SrcType_Stator==1)}},
    IQ = {{ Inominal, Name "Input/51Iq stator current", Highlight "AliceBlue", Visible (Flag_SrcType_Stator==1)}},
    I0 = 0.0
  ];
}}

If(Flag_SrcType_Stator)
  UndefineConstant["Input/8Load resistance"] ;
EndIf

If(Flag_Cir)
  Include "motor_circuit.pro" ;
EndIf

Include "machine_magstadyn_a.pro" ;

PostOperation Get_IronFields UsingPost MagStaDyn_a_2D {{
  Print[ b, OnElementsOf Stator_Fe, File StrCat[ResDir, "b_stator_fe", ExtGmsh], LastTimeStepOnly ] ;
  Print[ b, OnElementsOf Rotor_Fe,  File StrCat[ResDir, "b_rotor_fe", ExtGmsh],  LastTimeStepOnly ] ;
}}
"""


def _render_circuit_pro() -> str:
    return """// Auto-generated 3-phase circuit file for open-circuit / resistive-load tests
Group {
  R1 = Region[55551] ;
  R2 = Region[55552] ;
  R3 = Region[55553] ;

  Input1 = Region[10001] ;
  Input2 = Region[10002] ;
  Input3 = Region[10003] ;

  Resistance_Cir = Region[{R1, R2, R3}] ;
  DomainZ_Cir = Region[Resistance_Cir] ;
  DomainSource_Cir = Region[{}] ;
  DomainZt_Cir = Region[{DomainZ_Cir, DomainSource_Cir}] ;
}

Function {
  DefineConstant[ ZR = {1e8, Choices{1e-8, 200, 1e8},
    Name "Input/8Load resistance", Highlight "AliceBlue"} ];
  Resistance[Region[{R1, R2, R3}]] = ZR ;
}

Constraint {
  If(Flag_SrcType_Stator == 0)
    If(NbrPolesInModel > 1)
      { Name ElectricalCircuit ; Type Network ;
        Case Circuit1 {
          { Region Stator_Ind_Ap ; Branch {100,102} ; }
          { Region Stator_Ind_Am ; Branch {103,102} ; }
          { Region R1            ; Branch {103,100} ; }
        }
        Case Circuit2 {
          { Region Stator_Ind_Bp ; Branch {200,202} ; }
          { Region Stator_Ind_Bm ; Branch {203,202} ; }
          { Region R2            ; Branch {203,200} ; }
        }
        Case Circuit3 {
          { Region Stator_Ind_Cp ; Branch {300,302} ; }
          { Region Stator_Ind_Cm ; Branch {303,302} ; }
          { Region R3            ; Branch {303,300} ; }
        }
      }
    EndIf
    If(NbrPolesInModel == 1)
      { Name ElectricalCircuit ; Type Network ;
        Case Circuit1 {
          { Region PhaseA ; Branch {100,102} ; }
          { Region R1     ; Branch {102,100} ; }
        }
        Case Circuit2 {
          { Region PhaseB ; Branch {200,202} ; }
          { Region R2     ; Branch {202,200} ; }
        }
        Case Circuit3 {
          { Region PhaseC ; Branch {302,300} ; }
          { Region R3     ; Branch {300,302} ; }
        }
      }
    EndIf
  EndIf
}
"""


def generate_onelab_model(
    design: Dict[str, Any],
    output_dir: Path,
    onelab_ref_dir: Path = DEFAULT_ONELAB_REF_DIR,
) -> Path:
    """Write self-contained ONELAB .geo/.pro files to output_dir."""
    output_dir.mkdir(parents=True, exist_ok=True)

    (output_dir / "motor_data.geo").write_text(_render_data_geo(design), encoding="utf-8")
    (output_dir / "motor_rotor.geo").write_text(_render_rotor_geo(), encoding="utf-8")
    (output_dir / "motor_stator.geo").write_text(_render_stator_geo(), encoding="utf-8")
    (output_dir / "motor.geo").write_text(_render_main_geo(), encoding="utf-8")
    (output_dir / "motor.pro").write_text(_render_motor_pro(design), encoding="utf-8")
    (output_dir / "motor_circuit.pro").write_text(_render_circuit_pro(), encoding="utf-8")

    # Copy ONELAB generic template & BH curves so output_dir is self-contained
    for ref_name in ("machine_magstadyn_a.pro", "BH.pro"):
        src = onelab_ref_dir / ref_name
        if not src.exists():
            raise FileNotFoundError(f"Required ONELAB template not found: {src}")
        shutil.copy2(src, output_dir / ref_name)

    return output_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate ONELAB .geo/.pro model from design_output.json.")
    parser.add_argument("design_json", type=Path, help="Input design_output.json")
    parser.add_argument(
        "-o", "--output-dir", type=Path, default=Path("onelab_model"),
        help="Target directory for generated ONELAB files"
    )
    parser.add_argument(
        "--onelab-ref-dir", type=Path, default=DEFAULT_ONELAB_REF_DIR,
        help="Path to ONELAB ElectricMachines directory containing machine_magstadyn_a.pro and BH.pro"
    )
    args = parser.parse_args()

    design = json.loads(args.design_json.read_text(encoding="utf-8"))
    out = generate_onelab_model(design, args.output_dir, args.onelab_ref_dir)
    print(f"Generated ONELAB FEA model in {out}")


if __name__ == "__main__":
    main()
