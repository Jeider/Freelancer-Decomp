// Keep the real Badlands silhouette large enough for subpixel depth errors to
// be measurable. Move its centre through the actual 6 km decoration limit.
for(float nearPlane:{3.f,3.6f,1.f,.25f})for(float farPlane:{3000.f,250000.f}) {
 sceneNear=nearPlane;sceneFar=farPlane;fogEnd=3000;
 double previous=0;
 for(int metres=6100;metres>=3200;metres-=25) {
  distance=float(metres);auto image=frame(false);double contrast=0;
  for(auto pixel:image)contrast+=delta(pixel,background);
  if(metres>=6000)R(contrast==0,"decoration is absent beyond its own range");
  if(metres==5200)R(contrast>0,"decoration appears in its transition beyond material fog end");
  if(metres<6000)R(contrast+previous*.02+1000>=previous,"range transition has no disappearing frame");
  previous=contrast;
 }
 R(previous>0,"settled distant decoration retains its silhouette");
}
sceneNear=1;sceneFar=50000;distance=1000;fogEnd=2000;
