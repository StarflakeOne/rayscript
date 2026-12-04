// POV-Ray's function shapes, converted by RayScript: isosurface, blob,
// julia_fractal, quartic and parametric.

#include "colors.inc"
#include "functions.inc"

camera { location <0, 4, -12> look_at <0, 1.2, 0> angle 50 }
light_source { <-6, 10, -8> color White area_light <2,0,0>, <0,0,2>, 3, 3 }
background { color rgb <0.15, 0.17, 0.2> }
plane { y, 0 pigment { checker color Gray70 color Gray40 } }

#declare Bumpy = function { f_sphere(x, y, z, 0.8) + 0.15 * f_noise3d(x * 4, y * 4, z * 4) }

isosurface {
  function { Bumpy(x, y, z) }
  contained_by { box { -1, 1 } }
  pigment { color rgb <1, 0.55, 0.2> }
  finish { phong 0.6 }
  translate <-4, 1, 0>
}

blob {
  threshold 0.6
  sphere { <0, 0, 0>, 0.9, 1 }
  sphere { <0.7, 0.5, 0>, 0.7, 1 }
  cylinder { <-0.6, -0.3, 0>, <0.2, 0.9, 0.2>, 0.45, 1 }
  pigment { color rgb <0.2, 0.5, 1> }
  finish { phong 0.8 }
  translate <-1.3, 1, 0>
}

julia_fractal {
  <-0.083, 0.0, -0.83, -0.025>
  quaternion sqr
  max_iteration 8
  precision 15
  pigment { color Gold }
  finish { reflection 0.3 metallic }
  scale 0.6
  translate <1.3, 1.1, 0>
}

parametric {
  function { cos(u) * (2 + cos(v)) / 3 }
  function { sin(v) / 3 }
  function { sin(u) * (2 + cos(v)) / 3 }
  <0, 0>, <2 * pi, 2 * pi>
  contained_by { box { -2, 2 } }
  pigment { color rgb <0.3, 0.8, 0.4> }
  rotate x * 70
  translate <4, 1.1, 0>
}
