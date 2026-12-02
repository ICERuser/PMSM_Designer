// Auto-generated parametric SPM rotor geometry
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
