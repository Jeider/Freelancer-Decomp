// Keep the real Badlands silhouette large enough for subpixel depth errors to
// be measurable. Move its centre through the actual 6 km decoration limit.
for(float nearPlane:{3.f,3.6f,1.f,.25f})for(float farPlane:{3000.f,250000.f}) {
 sceneNear=nearPlane;sceneFar=farPlane;fogEnd=3000;
 unsigned leaks=0,frames=0;double worst=0;
 for(int metres=6100;metres>=3200;metres-=25) {
  distance=float(metres);auto hidden=frame(false);unsigned touched=0;double contrast=0;
  for(auto pixel:hidden){touched+=pixel!=background;contrast+=delta(pixel,background);}
  leaks+=touched;worst=(std::max)(worst,contrast);++frames;
 }
 printf("EDGE LOD%d near %.2f far %.0f: %u frames, leaked pixels %u, worst contrast %.0f\n",model?2:0,nearPlane,farPlane,frames,leaks,worst);
 R(!leaks,"distant fully fog-hidden decoration never flashes through the composite");
}
sceneNear=1;sceneFar=50000;distance=1000;fogEnd=2000;
