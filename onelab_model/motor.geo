Include "motor_data.geo" ;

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
