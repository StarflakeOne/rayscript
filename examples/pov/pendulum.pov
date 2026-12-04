// A pendulum wave: an animated POV-Ray scene, to try RayScript's converter with
// animation. pendulum.ini beside it gives the frames, as in POV-Ray, and
// RayScript reads it too. Uses rand.inc and transforms.inc, built into RayScript.

#version 3.7;
global_settings { assumed_gamma 1.0 }

#include "colors.inc"
#include "rand.inc"
#include "transforms.inc"

camera { location <-16, 6.5, -14> look_at <0, 1.5, -0.6> right x*image_width/image_height angle 43 }

light_source { <-6, 10, -8> color rgb 1.1 area_light <2, 0, 0>, <0, 0, 2>, 4, 4 }
light_source { <7, 5, -6> color rgb <0.35, 0.4, 0.5> shadowless }

sky_sphere { pigment { gradient y color_map { [0 rgb <0.75, 0.7, 0.65>] [1 rgb <0.25, 0.3, 0.45>] } } }

plane { y, 0 pigment { checker color rgb 0.85 color rgb 0.55 scale 0.75 } }

// The frame: two posts and a beam along z
#declare Wood = texture {
  pigment { wood turbulence 0.08 color_map { [0 rgb <0.55, 0.32, 0.15>] [1 rgb <0.35, 0.18, 0.07>] } scale 0.08 }
  finish { phong 0.3 }
}
#declare Pivot_Y = 4.2;
union {
  box { <-0.15, 0, -3.6>, <0.15, Pivot_Y, -3.3> }
  box { <-0.15, 0,  3.3>, <0.15, Pivot_Y,  3.6> }
  box { <-0.2, Pivot_Y, -3.8>, <0.2, Pivot_Y + 0.3, 3.8> }
  texture { Wood }
}

// Twelve pendulums, each a little shorter and quicker than the one before: over
// the animation the first swings 12 times, the next 13 and so on, so they drift
// apart into waves and meet again where the animation loops.
#for (I, 0, 11)
  #declare Swings = 12 + I;
  #declare Angle = 28 * cos(2 * pi * Swings * clock);
  #declare Length = 3.4 - I * 0.13;
  union {
    cylinder { <0, Pivot_Y, 0>, <0, Pivot_Y - Length, 0>, 0.015 pigment { Gray30 } }
    sphere { <0, Pivot_Y - Length, 0>, 0.22
      pigment { rgb <0.9, 0.25 + 0.05 * I, 0.6 - 0.04 * I> }
      finish { phong 0.8 phong_size 80 reflection 0.1 } }
    transform { Rotate_Around_Trans(z * Angle, <0, Pivot_Y, 0>) }
    translate z * (I - 5.5) * 0.55
  }
#end

// Pebbles, scattered the same way in every frame (and in POV-Ray)
#declare R = seed(2024);
#for (I, 1, 40)
  #declare P = VRand_In_Box(<-4, 0, -4.5>, <4, 0, 4.5>, R);
  #if (abs(P.x) > 1.6 | abs(P.z) > 4.2)
    sphere { P + y * 0.06, 0.08 scale <1, 0.6, 1> pigment { rgb RRand(0.35, 0.6, R) } }
  #end
#end
