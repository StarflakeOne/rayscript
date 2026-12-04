// A morning terrace: eggs (ovus) and lemons (lemon) on hexagon tiles, a vase
// whose gold turns to marble (texture_map), a glass ball that splits light
// (dispersion), a ball of blended pigments (pigment_map), ground fog and a
// rainbow in the sky.

#version 3.7;
#include "colors.inc"

global_settings { assumed_gamma 1 }

camera {
  location <0, 1.6, -7>
  look_at <0, 1.1, 0>
  right x * image_width / image_height
  angle 50
}
light_source { <-6, 9, -8> color rgb 1.2 }

#declare Morning = sky_sphere {
  pigment { gradient y color_map { [0 rgb <0.85, 0.88, 0.92>] [0.4 rgb <0.45, 0.6, 0.85>] } }
}
sky_sphere { Morning }

rainbow {
  angle 42.5 width 5 distance 1.0e7
  direction <0.2, -0.7, 1>
  color_map {
    [0.00 color rgbt <1, 0, 0, 0.7>]
    [0.25 color rgbt <1, 1, 0, 0.7>]
    [0.50 color rgbt <0, 1, 0, 0.7>]
    [0.75 color rgbt <0, 0, 1, 0.7>]
    [1.00 color rgbt <1, 0, 1, 0.7>]
  }
}

fog { fog_type 2 distance 5 color rgb <0.92, 0.93, 0.95> fog_offset 0 fog_alt 0.2 up y }

// Hexagon tiles in three stones
plane { y, 0
  pigment { hexagon color rgb <0.62, 0.58, 0.52> color rgb <0.5, 0.47, 0.42>
            color rgb <0.7, 0.67, 0.6> scale 0.35 }
}

// A plate of eggs
cylinder { <-1.6, 0, 0>, <-1.6, 0.08, 0>, 1
  pigment { color rgb 0.95 } finish { phong 0.6 phong_size 60 }
}
#declare Egg = ovus { 0.25, 0.17
  pigment { color rgb <0.93, 0.85, 0.72> } finish { phong 0.3 phong_size 20 }
}
object { Egg translate <-1.9, 0.33, -0.2> }
object { Egg translate <-1.35, 0.33, -0.1> }
object { Egg translate <-1.65, 0.33, 0.35> }

// Two lemons lying on the tiles
#declare Lemon = lemon { <-0.45, 0, 0>, 0.05, <0.45, 0, 0>, 0.05, 0.6
  pigment { color rgb <0.95, 0.8, 0.1> }
  normal { bumps 0.3 scale 0.02 }
  finish { phong 0.4 phong_size 30 }
}
object { Lemon rotate 30 * y translate <0.4, 0.2, -1.3> }
object { Lemon rotate -20 * y translate <1.4, 0.2, -1.0> }

// A vase: gold below, marble above
sphere { <0, 1, 0>, 1
  scale <0.6, 1, 0.6>
  texture {
    gradient y
    texture_map {
      [0.45 pigment { color rgb <0.85, 0.62, 0.22> } finish { phong 0.9 phong_size 80 reflection 0.3 metallic }]
      [0.55 pigment { marble turbulence 0.8 color_map { [0 rgb 0.95] [0.8 rgb 0.85] [1 rgb <0.4, 0.45, 0.5>] } scale 0.3 }
            finish { phong 0.4 }]
    }
    scale 2
  }
  translate <1.6, 0, 1>
}

// Glass that splits light into colours
sphere { <0, 0.5, 0.6>, 0.5
  pigment { color rgbf <1, 1, 1, 0.95> }
  finish { phong 0.8 phong_size 120 reflection 0.05 }
  interior { ior 1.5 dispersion 1.08 }
}

// Pigments blended by a gradient: stripes into checks
sphere { <2.3, 0.5, -0.4>, 0.5
  pigment {
    gradient y
    pigment_map {
      [0.2 checker color rgb <0.1, 0.3, 0.6> color rgb 0.95 scale 0.15]
      [0.8 gradient x color_map { [0 rgb <0.8, 0.2, 0.1>] [0.5 rgb 0.95] [1 rgb <0.8, 0.2, 0.1>] } scale 0.2]
    }
  }
  finish { phong 0.5 }
}
