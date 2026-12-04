#include "colors.inc"
camera { location <0, 1.5, -10> look_at <0, 2, 0> angle 60 }
light_source { <-10, 20, -15> color White }
#declare Sky = sky_sphere { pigment { gradient y color_map { [0 rgb <0.6,0.7,0.9>] [1 rgb <0.1,0.2,0.6>] } } }
sky_sphere { Sky }
plane { y, 0 pigment { checker color Gray60 color Gray30 scale 2 } }
fog { fog_type 2 distance 4 color rgb <0.9,0.9,0.95> fog_offset 0.3 fog_alt 0.6 up y }
rainbow { angle 42.5 width 5 distance 1.0e7 direction <-0.2, -0.2, 1> jitter 0.01
  color_map { [0.000 color rgbt <1, 0, 0, 0.6>] [0.25 color rgbt <1, 1, 0, 0.6>] [0.5 color rgbt <0, 1, 0, 0.6>] [0.75 color rgbt <0, 0, 1, 0.6>] [1.000 color rgbt <1, 0, 1, 0.6>] } }
#declare I = 0;
#while (I < 5)
  cylinder { <-6 + I*3, 0, 4 + I*3>, <-6 + I*3, 3, 4 + I*3>, 0.4 pigment { color rgb <0.8, 0.4, 0.2> } }
  #declare I = I + 1;
#end
