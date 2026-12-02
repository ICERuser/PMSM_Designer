// Auto-generated GetDP model for pmsm_3kw_1500rpm_8p48s
Include "motor_data.geo" ;

DefineConstant[
  Flag_AnalysisType = {0, Choices{0="Static", 1="Time domain"},
    Name "Input/19Type of analysis", Highlight "Blue"},
  Flag_SrcType_Stator = {1, Choices{0="None", 1="Current"},
    Name "Input/41Source type in stator", Highlight "Blue"},
  Flag_NL = {1, Choices{0,1},
    Name "Input/60Nonlinear BH-curve"},
  Flag_NL_law_Type = {3, Choices{
      0="Analytical", 1="Interpolated",
      2="Analytical VH800-65D", 3="Interpolated VH800-65D"},
    Name "Input/61BH-curve", Highlight "Blue", Visible Flag_NL},
  Flag_PrintIronFields = {0, Choices{0,1},
    Name "Input/03Save iron B-field pos"}
];

Flag_Cir = !Flag_SrcType_Stator ;
Flag_ImposedCurrentDensity = Flag_SrcType_Stator ;

Group {
  Stator_Fe     = Region[STATOR_FE] ;
  Stator_Al     = Region[{}] ;
  Stator_Cu     = Region[{}] ;
  Stator_Air    = Region[STATOR_AIR] ;
  Stator_Airgap = Region[STATOR_AIRGAP] ;
  Stator_Bnd_A0 = Region[STATOR_BND_A0] ;
  Stator_Bnd_A1 = Region[STATOR_BND_A1] ;

  Rotor_Fe     = Region[ROTOR_FE] ;
  Rotor_Al     = Region[{}] ;
  Rotor_Cu     = Region[{}] ;
  Rotor_Air    = Region[ROTOR_AIR] ;
  Rotor_Airgap = Region[ROTOR_AIRGAP] ;
  Rotor_Bnd_A0 = Region[ROTOR_BND_A0] ;
  Rotor_Bnd_A1 = Region[ROTOR_BND_A1] ;

  MovingBand_PhysicalNb = Region[MOVING_BAND] ;
  Surf_Inf = Region[SURF_EXT] ;
  Surf_bn0 = Region[SURF_INT] ;
  Surf_cutA0 = Region[{STATOR_BND_A0, ROTOR_BND_A0}] ;
  Surf_cutA1 = Region[{STATOR_BND_A1, ROTOR_BND_A1}] ;
  Dummy = Region[NICEPOS] ;

  nbMagnets = NbrPolesTot / SymmetryFactor ;
  For k In {1:nbMagnets}
    Rotor_Magnet~{k} = Region[(ROTOR_MAGNET + k - 1)] ;
    Rotor_Magnets += Region[Rotor_Magnet~{k}] ;
  EndFor

  nbInds = (Flag_Symmetry) ? NbrPolesInModel * NbrSectTotStator / NbrPolesTot : NbrSectTotStator ;
  For k In {1:nbInds}
    Stator_Ind~{k} = Region[(STATOR_IND + k - 1)] ;
    Stator_Inds += Region[Stator_Ind~{k}] ;
  EndFor

  // Winding slot assignment for integer-slot 3-phase full-pitch winding (6*q slots per pole-pair)
  Stator_Ind_Ap = Region[{}] ; Stator_Ind_Am = Region[{}] ;
  Stator_Ind_Bp = Region[{}] ; Stator_Ind_Bm = Region[{}] ;
  Stator_Ind_Cp = Region[{}] ; Stator_Ind_Cm = Region[{}] ;

  For k In {0:nbInds-1}
    m_slot = k % (6 * q_slots) ;
    If(m_slot < q_slots)
      Stator_Ind_Ap += Region[Stator_Ind~{k+1}] ;
    EndIf
    If(m_slot >= q_slots && m_slot < 2*q_slots)
      Stator_Ind_Cm += Region[Stator_Ind~{k+1}] ;
    EndIf
    If(m_slot >= 2*q_slots && m_slot < 3*q_slots)
      Stator_Ind_Bp += Region[Stator_Ind~{k+1}] ;
    EndIf
    If(m_slot >= 3*q_slots && m_slot < 4*q_slots)
      Stator_Ind_Am += Region[Stator_Ind~{k+1}] ;
    EndIf
    If(m_slot >= 4*q_slots && m_slot < 5*q_slots)
      Stator_Ind_Cp += Region[Stator_Ind~{k+1}] ;
    EndIf
    If(m_slot >= 5*q_slots)
      Stator_Ind_Bm += Region[Stator_Ind~{k+1}] ;
    EndIf
  EndFor

  PhaseA = Region[{Stator_Ind_Ap, Stator_Ind_Am}] ;
  PhaseB = Region[{Stator_Ind_Bp, Stator_Ind_Bm}] ;
  PhaseC = Region[{Stator_Ind_Cp, Stator_Ind_Cm}] ;

  PhaseA_pos = Region[Stator_Ind~{1}] ;
  PhaseB_pos = Region[Stator_Ind~{1 + 2*q_slots}] ;
  PhaseC_pos = Region[Stator_Ind~{1 + q_slots}] ;

  Stator_IndsP = Region[{Stator_Ind_Ap, Stator_Ind_Bp, Stator_Ind_Cp}] ;
  Stator_IndsN = Region[{Stator_Ind_Am, Stator_Ind_Bm, Stator_Ind_Cm}] ;
  Rotor_Inds   = Region[{}] ;

  StatorC  = Region[{}] ;
  StatorCC = Region[{Stator_Fe}] ;
  RotorC   = Region[{}] ;
  RotorCC  = Region[{Rotor_Fe, Rotor_Magnets}] ;

  Stator_Bnd_MB = Region[STATOR_BND_MOVING_BAND] ;
  For k In {1:SymmetryFactor}
    Rotor_Bnd_MB~{k} = Region[(ROTOR_BND_MOVING_BAND + k - 1)] ;
    Rotor_Bnd_MB += Region[Rotor_Bnd_MB~{k}] ;
  EndFor
  Rotor_Bnd_MBaux = Region[{Rotor_Bnd_MB, -Rotor_Bnd_MB~{1}}] ;
}

Function {
  NbrPhases = 3 ;
  sigma_cu = sigma_cu_val ;

  // Alternating radial remanent magnetization
  For k In {1:nbMagnets}
    br[Rotor_Magnet~{k}] = (-1)^(k-1) * b_remanent * Vector[Cos[Atan2[Y[], X[]]], Sin[Atan2[Y[], X[]]], 0] ;
  EndFor

  NbWires[]  = nw1 ;
  SurfCoil[] = SurfaceArea[]{STATOR_IND} ;

  DefineConstant[
    rpm = {rpm_nominal, Name "Input/7speed in rpm", Highlight "AliceBlue", Visible (Flag_AnalysisType==1)}
  ];
  wr = rpm / 60.0 * 2.0 * Pi ;

  DefineConstant[
    Freq = {wr * NbrPolePairs / (2*Pi), ReadOnly 1, Name "Output/1Freq", Highlight "LightYellow"}
  ];
  Omega = 2 * Pi * Freq ;
  T = 1.0 / Freq ;

  DefineConstant[
    thetaMax_deg = { 360.0 / NbrPolePairs, Name "Input/21End rotor angle (loop)",
      Highlight "AliceBlue", Visible (Flag_AnalysisType==1) },
    delta_theta_deg = { 2.5, Name "Input/22Step [deg]",
      Highlight "AliceBlue", Visible (Flag_AnalysisType==1) }
  ];

  theta0   = InitialRotorAngle ;
  thetaMax = thetaMax_deg * deg2rad ;
  delta_theta[] = delta_theta_deg * deg2rad ;

  time0 = 0.0 ;
  delta_time = delta_theta_deg * deg2rad / wr ;
  timemax = thetaMax / wr ;

  DefineConstant[
    NbTurns = { (thetaMax - theta0) / (2*Pi), Name "Input/24Number of revolutions",
      Highlight "LightGrey", ReadOnly 1, Visible (Flag_AnalysisType==1)},
    NbSteps = { Ceil[(timemax - time0) / delta_time], Name "Input/23Number of steps",
      Highlight "LightGrey", ReadOnly 1, Visible (Flag_AnalysisType==1)}
  ];

  RotorPosition[] = InitialRotorAngle + $Time * wr ;
  RotorPosition_deg[] = RotorPosition[] * 180.0 / Pi ;

  // Exact Park angle alignment: Phase A South-pole axis at +2*Pi/(3*p), North-pole axis shifted by Pi electrical
  Flag_ParkTransformation = 1 ;
  Theta_Park[] = (RotorPosition[] - 2.0*Pi/(3.0*NbrPolePairs)) * NbrPolePairs - Pi/2.0 ;
  Theta_Park_deg[] = Theta_Park[] * 180.0 / Pi ;

  DefineConstant[
    ID = { 0.0, Name "Input/50Id stator current", Highlight "AliceBlue", Visible (Flag_SrcType_Stator==1)},
    IQ = { Inominal, Name "Input/51Iq stator current", Highlight "AliceBlue", Visible (Flag_SrcType_Stator==1)},
    I0 = 0.0
  ];
}

If(Flag_SrcType_Stator)
  UndefineConstant["Input/8Load resistance"] ;
EndIf

If(Flag_Cir)
  Include "motor_circuit.pro" ;
EndIf

Include "machine_magstadyn_a.pro" ;

PostOperation Get_IronFields UsingPost MagStaDyn_a_2D {
  Print[ b, OnElementsOf Stator_Fe, File StrCat[ResDir, "b_stator_fe", ExtGmsh], LastTimeStepOnly ] ;
  Print[ b, OnElementsOf Rotor_Fe,  File StrCat[ResDir, "b_rotor_fe", ExtGmsh],  LastTimeStepOnly ] ;
}
