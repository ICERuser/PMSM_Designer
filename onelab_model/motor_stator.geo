// Auto-generated parametric parallel-tooth stator geometry (single-surface-per-slot)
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
