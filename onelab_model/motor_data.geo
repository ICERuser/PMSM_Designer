// Auto-generated ONELAB data file for pmsm_3kw_1500rpm_8p48s
// Compatible with ONELAB ElectricMachines (machine_magstadyn_a.pro)

mm = 1e-3 ;
deg2rad = Pi/180 ;
pp = "Input/Constructive parameters/";

DefineConstant[
  ResId = "",
  NbrPolesInModel = { 1, Choices {1="1", 2="2", 4="4", 8="8"},
    Name "Input/20Number of poles in FE model", Highlight "Blue", Visible 1},
  InitialRotorAngle_deg = { 0.0,
    Name StrCat[ResId, "Input/21Start rotor angle [deg]"], Highlight "AliceBlue"}
] ;

InitialRotorAngle = InitialRotorAngle_deg * deg2rad ;

NbrPolesTot = 8 ;
NbrPolePairs = NbrPolesTot / 2 ;
SymmetryFactor = NbrPolesTot / NbrPolesInModel ;
Flag_Symmetry = (SymmetryFactor == 1) ? 0 : 1 ;

NbrSectTot = NbrPolesTot ;
NbrSect = NbrSectTot * NbrPolesInModel / NbrPolesTot ;

q_slots = 2 ;
Z = 48 ;
NbrSectTotStator = Z ;
NbrSectStator = NbrSectTotStator * NbrPolesInModel / NbrPolesTot ;

// Pole & slot angular pitches
AlphaPole = 2 * Pi / NbrPolesTot ;
AlphaHalfPole = AlphaPole / 2.0 ;
AlphaSlot = 2 * Pi / Z ;
AlphaHalfSlot = AlphaSlot / 2.0 ;

// Rotor & airgap dimensions [m]
DefineConstant[
  AxialLength = { 6.70000000e-02, Name StrCat[pp, "Axial length [m]"], Closed 1},
  Gap = { 8.00000000e-04, Name StrCat[pp, "Airgap width [m]"], Closed 0},
  hm = { 2.20000000e-03, Name StrCat[pp, "Magnet height [m]"], Closed 0},
  alpha_pm = { 0.830000, Name StrCat[pp, "Magnet pole arc ratio"], Closed 0}
];

rR1 = 3.20000000e-02 ;
rR2 = 4.15000000e-02 ;
rR3 = rR2 + hm ;
thm = alpha_pm * AlphaHalfPole ;

// Moving band radii inside airgap
rB1 = rR3 + Gap / 3.0 ;
rB2 = rR3 + 2.0 * Gap / 3.0 ;

// Stator dimensions [m]
rS1 = rR3 + Gap ;
hso = 1.00000000e-03 ;
hw  = 1.50000000e-03 ;
hc  = 1.86000000e-02 ;
hys = 9.50000000e-03 ;

rS2 = rS1 + hso ;
rS3 = rS2 + hw ;
rS4 = rS3 + hc ;
rS5 = rS4 + hys ;

bso = 1.50000000e-03 ;
tooth_w = 3.30000000e-03 ;

// Material & winding parameters
sigma_fe = 0.0 ;
sigma_cu_val = 5.800000e+07 ;
DefineConstant[
  mur_fe = { 1000.0000, Name StrCat[pp, "Relative permeability for linear case"]},
  b_remanent = { 1.200000, Name StrCat[pp, "Remanent induction [T]"]}
];

nw1 = 24.00000000 ; // effective series turns per slot (Nc / a_par)
FillFactor_Winding = 0.450000 ;
Factor_R_3DEffects = 1.500000 ;

rpm_nominal = 1500.0000 ;
Inominal = 11.020538 ; // rated peak phase current (Iq)

// Mesh characteristic lengths
mesh_scale = 1.0000 ;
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
