// POV-Ray's texture libraries: metals.inc, golds.inc, woods.inc, stones.inc and
// glass.inc. RayScript converts them from POV-Ray's own include folder, so this
// scene needs POV-Ray installed (or its include folder chosen in RayScript's
// preferences); without it those textures are left out and the shapes are plain.

#version 3.7;
global_settings { assumed_gamma 1.0 }

#include "colors.inc"
#include "metals.inc"
#include "golds.inc"
#include "woods.inc"
#include "stones.inc"
#include "glass.inc"
#include "rand.inc"

camera { location <0, 3.4, -9> look_at <0, 0.9, 0> right x*image_width/image_height angle 50 }

light_source { <-6, 9, -7> color rgb 1 area_light <2, 0, 0>, <0, 0, 2>, 3, 3 }
light_source { <6, 5, -5> color rgb 0.45 }

sky_sphere { pigment { gradient y color_map { [0 rgb <0.8, 0.75, 0.7>] [1 rgb <0.35, 0.4, 0.5>] } } }

// A marble floor
plane { y, 0 texture { T_Stone8 scale 2 } }

// A wooden plinth
box { <-4.3, 0, -1.2>, <4.3, 0.4, 1.2> texture { T_Wood10 scale 0.5 rotate y*90 } }

// Metal spheres from metals.inc and golds.inc
sphere { <-3.2, 1.2, 0>, 0.8 texture { T_Gold_3C } }
sphere { <-1.1, 1.2, 0>, 0.8 texture { T_Silver_3B } }
sphere { < 1.1, 1.2, 0>, 0.8 texture { T_Copper_3C } }
sphere { < 3.2, 1.2, 0>, 0.8 texture { T_Brass_3B } }

// Glass from glass.inc in front
sphere { <0, 0.6, -2.4>, 0.6
  material { texture { pigment { Col_Glass_Bluish } finish { F_Glass5 } } interior { I_Glass1 } } }

// Stone blocks, scattered with rand.inc
#declare R = seed(11);
#for (I, 0, 5)
  #declare X = -4 + I * 1.6 + RRand(-0.2, 0.2, R);
  box { -0.3, 0.3 rotate y * RRand(0, 90, R) translate <X, 0.3, 2.6> texture { T_Stone21 scale 0.5 } }
#end
