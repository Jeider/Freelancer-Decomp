// Included in the existing GPU fixture; helpers are extracted from far_rocks.cpp.
FFarParams bandParams;bandParams.bDebris=true;
R(UsesFixedAsteroidLod(bandParams),"mesh Band selects fixed LOD");
bandParams.bNebulaLocal=true;R(UsesFixedAsteroidLod(bandParams),"near layer uses fixed LOD and shared placements");
bandParams.bNebulaLocal=false;bandParams.bDebrisField=true;
R(!UsesFixedAsteroidLod(bandParams),"authored debris unaffected");
bandParams.bDebrisField=false;bandParams.bDebris=false;
R(!UsesFixedAsteroidLod(bandParams),"flat sprites unaffected");
unsigned modelCount=0,minTriangles=~0u,maxTriangles=0;
for(auto const& model:AsteroidDecorData::Models){
 FMeshBatch mesh;mesh.SourceRadius=137.25f;mesh.LodCount=model.count;
 auto const& native=model.levels[0];
 mesh.Vertices.assign(native.vertices,native.vertices+native.verticesCount);
 mesh.Indices.assign(native.indices,native.indices+native.indicesCount);
 for(unsigned l=1;l<model.count;++l){auto const& s=model.levels[l];auto& target=mesh.Lods[l];
  target.Vertices.assign(s.vertices,s.vertices+s.verticesCount);target.Indices.assign(s.indices,s.indices+s.indicesCount);}
 auto const& want=model.levels[model.count>1?1:0];SelectFixedAsteroidLod(mesh,1);
 R(mesh.LodCount==1&&mesh.SourceRadius==137.25f,"fixed geometry retains source scale");
 R(mesh.Vertices.size()==want.verticesCount&&mesh.Indices.size()==want.indicesCount,"second model LOD selected, source-only fallback");
 R(!memcmp(mesh.Vertices.data(),want.vertices,want.verticesCount*32),"positions, normals and UV preserved exactly");
 for(size_t i=0;i<mesh.Indices.size();++i)R(mesh.Indices[i]==want.indices[i]&&mesh.Indices[i]<mesh.Vertices.size(),"indices valid and unchanged");
 for(auto const& l:mesh.Lods)R(l.Vertices.capacity()==0&&l.Indices.capacity()==0,"unused CPU levels released before upload");
 ++modelCount;minTriangles=(std::min)(minTriangles,want.indicesCount/3);maxTriangles=(std::max)(maxTriangles,want.indicesCount/3);
}
{
 FMeshBatch source;source.Vertices.resize(3);source.Indices={0,1,2};source.SourceRadius=4;
 auto* data=source.Vertices.data();SelectFixedAsteroidLod(source,1);
 R(source.Vertices.data()==data&&source.Indices.size()==3&&source.SourceRadius==4,"source-only model fallback");
}
printf("PASS fixed Band selection: %u reviewed models, %u..%u triangles each; attributes and scale unchanged\n",modelCount,minTriangles,maxTriangles);

IRPDrawEx nativeDraw;nativeDraw.device=d;
// Check both production draw routes against the actual indexed D3D helper.
set(14,4500,1.f/1500,1,0);C(d->SetVertexShaderConstantF(0,v,15));
C(d->BeginScene());C(DrawMeshBatch(&nativeDraw,m,false,1));C(d->EndScene());
R(nativeDraw.lastPlacement==L.Placement&&nativeDraw.calls==1,"authored debris route retains LOD placements");
FFarField band;band.FarDist=60000;unsigned bandPopulation=0;
for(int i=0;i<3;++i){auto& b=band.Meshes[i];auto const& source=f.Meshes[i];
 b.Vertices=source.Vertices;b.Indices=source.Indices;b.SourceRadius=source.SourceRadius;b.LodCount=source.LodCount;
 for(unsigned l=1;l<b.LodCount;++l){b.Lods[l].Vertices=source.Lods[l].Vertices;b.Lods[l].Indices=source.Lods[l].Indices;}
 SelectFixedAsteroidLod(b,1);b.Instances=source.Instances;b.RockIndices=source.RockIndices;
 for(auto& instance:b.Instances){
  for(int k=0;k<3;++k)instance.CentreRadius[k]*=3;
  instance.CentreRadius[2]-=22000;instance.CentreRadius[3]*=3;
 }
 bandPopulation+=unsigned(b.Instances.size());
 C(pipeline.CreateExVertexBuffer(unsigned(b.Vertices.size()*32),b.Vertices.data(),&b.Geometry));
 C(pipeline.CreateExIndexBuffer(unsigned(b.Indices.size()),b.Indices.data(),&b.IndexBuffer));
 C(pipeline.CreateExVertexBuffer(unsigned(b.Instances.size()*36),b.Instances.data(),&b.Placement));
 for(auto const& lod:b.Lods)R(!lod.Geometry&&!lod.IndexBuffer&&!lod.Placement,"Band has no per-LOD GPU resources");
}
set(7,0,1,50000,1.f/10000);set(14,4500,1.f/1500,2,0);set(0,0,0,0,0);
auto renderBand=[&](unsigned include){
 C(d->Clear(0,0,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff45250c,1,0));C(d->BeginScene());C(d->SetVertexShaderConstantF(0,v,15));
 unsigned total=0;
 for(auto const& b:band.Meshes){
  unsigned count=unsigned(std::lower_bound(b.RockIndices.begin(),b.RockIndices.end(),int(include))-b.RockIndices.begin());
  auto before=nativeDraw.calls;C(DrawMeshBatch(&nativeDraw,b,true,count));
  R(nativeDraw.calls==before+(count?1:0),"one indexed batch per Band model or none for empty prefix");
  if(count)R(nativeDraw.lastPlacement==b.Placement&&nativeDraw.lastCount==count,"draw shared placement with exact budget prefix");
  total+=count;
 }
 R(total==include,"Band budget covers each requested rock exactly once");C(d->EndScene());
};
unsigned beforeCreates=pipeline.creates,beforeUpdates=pipeline.updates;
renderBand(bandPopulation);auto bandImage=snapshot();renderBand(bandPopulation);
R(bandImage==snapshot(),"fixed Band deterministic at rest");
R(std::count_if(bandImage.begin(),bandImage.end(),[](DWORD x){return x!=0xff45250c;})>100,"coarse Band actually draws textured pixels");
C(D3DXSaveSurfaceToFileA((std::string(argv[4])+"_band.png").c_str(),D3DXIFF_PNG,surface,0,0));
for(int frame=0;frame<30;++frame){v[0]=float(frame*53);renderBand(frame%2?bandPopulation:bandPopulation/2);}
renderBand(0);
R(pipeline.creates==beforeCreates&&pipeline.updates==beforeUpdates,"Band movement and budgets cause zero buffer creates/uploads");
// The retained shader must fully remove the Band when the ready near layer takes over.
auto& b=band.Meshes[0];FMeshInstance single={};single.Rotation[3]=1;single.Colour=0xff80ff00;
unsigned previousCoverage=0;
for(int step=0;step<=10;++step){float dist=4500+150*step;single.CentreRadius[2]=-dist;single.CentreRadius[3]=dist*.15f;
 C(pipeline.UpdateExVertexBuffer(b.Placement,0,36,&single));set(0,0,0,0,0);
 C(d->Clear(0,0,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff45250c,1,0));C(d->BeginScene());
 C(d->SetVertexShaderConstantF(0,v,15));C(DrawMeshBatch(&nativeDraw,b,true,1));C(d->EndScene());auto shot=snapshot();
 unsigned coverage=unsigned(std::count_if(shot.begin(),shot.end(),[](DWORD x){return x!=0xff45250c;}));
 R(coverage>=previousCoverage,"coarse Band fades monotonically across 4.5-6 km transition");
 if(step==0)R(coverage==0,"Band fully hidden at near takeover");previousCoverage=coverage;
}
R(previousCoverage>100,"Band fully visible beyond handoff");
puts("PASS production Band draw, budget prefixes, no moving uploads, source fallback and existing shader fade; authored debris LOD path retained");
