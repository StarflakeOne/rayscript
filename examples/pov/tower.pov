// A small POV-Ray scene, to try RayScript's converter.
// Choose this file in the RayScript panel: it is converted to tower_pov.py and built.

#include "colors.inc"
#include "textures.inc"

camera {
  location <7, 6, -11>
  look_at <0, 2.3, 0>
  angle 50
}

light_source { <-10, 15, -10> color White area_light <3,0,0>, <0,0,3>, 4, 4 }
light_source { <10, 6, -5> color rgb <0.5, 0.45, 0.4> }

sky_sphere {
  pigment {
    gradient y
    color_map { [0 color rgb <0.9, 0.8, 0.7>] [1 color rgb <0.2, 0.3, 0.6>] }
  }
}

plane { y, 0 pigment { checker color White color Gray40 } }

#declare Stone = texture {
  pigment { granite color_map { [0 Gray60] [0.6 Gray80] [1 White] } scale 0.6 }
  finish { phong 0.3 }
}

// A tower of rings, made with a #while loop
#declare I = 0;
#while (I < 8)
  torus { 1.2 - I * 0.1, 0.25
    texture { Stone }
    translate y * (0.25 + I * 0.5)
  }
  #declare I = I + 1;
#end

// A gold sphere on top, hollowed out with CSG
difference {
  sphere { <0, 4.85, 0>, 0.8 }
  sphere { <0, 4.85, 0>, 0.7 }
  cylinder { <0, 4.85, -2>, <0, 4.85, 2>, 0.35 }
  cylinder { <-2, 4.85, 0>, <2, 4.85, 0>, 0.35 }
  texture { Gold_Metal }
}

// Glass orbs around it, placed by a macro
#macro Orb(Angle, Height)
  sphere { <3, Height, 0>, 0.4
    texture { Glass3 }
    rotate y * Angle
  }
#end

#for (A, 0, 330, 30)
  Orb(A, 0.4 + mod(A / 30, 3) * 0.3)
#end
