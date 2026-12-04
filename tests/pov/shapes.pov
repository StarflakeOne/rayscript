#include "colors.inc"
camera { location <0, 4, -9> look_at <0, 1, 0> angle 45 }
light_source { <-10, 20, -15> color White }
background { color rgb <0.2, 0.22, 0.25> }
plane { y, 0 pigment { checker color Gray60 color Gray40 } }
ovus { 1, 0.6 pigment { color rgb <1, 0.9, 0.7> } finish { phong 0.6 } translate <-2.5, 1, 0> }
lemon { <0, 0, 0>, 0.3, <0, 2.2, 0>, 0.2, 1.4 pigment { color Yellow } finish { phong 0.6 } }
sphere { <2.5, 1, 0>, 1
  pigment { color Red }
  clipped_by { box { <-2, -2, -2>, <2, 2, 0.3> } }
  clipped_by { plane { y, 1.6 } }
}
box { <-4, 0, 2>, <4, 0.2, 3> pigment { gradient x color_map { [0 Blue] [1 White] } warp { repeat x*0.5 flip x } scale 1 } }
