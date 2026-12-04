#declare Fancy = 0;
#declare Mode = 2;
sphere { 0, 1
  #if (Fancy) pigment { color rgb <1,0,0> } #else pigment { color rgb <0,1,0> } #end
  #if (Mode = 1) finish { phong 1 } #elseif (Mode = 2) finish { phong 0.5 } #else finish { ambient 1 } #end
  #ifdef (Fancy) translate x #end
  #ifndef (Nothing) translate y #end
}
