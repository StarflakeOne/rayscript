#include "colors.inc"
#include "textures.inc"
#include "stones.inc"
camera { location <0, 6, -11> look_at <0, 1, 0> angle 45 }
light_source { <-10, 20, -15> color White }
background { color rgb <0.2, 0.22, 0.25> }
plane { y, 0 pigment { hexagon color Gray60 color Gray40 color Gray80 scale 0.5 } }
sphere { <-3.2, 1, 0>, 1
  pigment { gradient y pigment_map { [0 color Red] [0.5 checker color White color Black scale 0.2] [1 color Blue] } scale 2 translate -1*y }
}
sphere { <0, 1, 0>, 1
  texture { gradient x texture_map { [0.3 pigment { color Gold } finish { phong 1 }] [0.7 T_Stone1] } scale 2 translate -1*x }
}
sphere { <3.2, 1, 0>, 1
  pigment { color White }
  normal { gradient y normal_map { [0 bumps 1 scale 0.1] [1 dents 1 scale 0.1] } }
}
box { <-1,0,-1>, <1,0.5,1> translate <-3.2, 0, 3> pigment { tiling 2 color_map { [0 Black] [1 White] } scale 0.3 } }
box { <-1,0,-1>, <1,0.5,1> translate <0, 0, 3> pigment { spiral1 4 color_map { [0 Red] [1 Yellow] } } }
box { <-1,0,-1>, <1,0.5,1> translate <3.2, 0, 3> pigment { quilted color_map { [0 Navy] [1 White] } scale 0.3 } normal { facets size 0.1 } }
