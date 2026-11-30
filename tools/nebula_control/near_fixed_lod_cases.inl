// Fixed level2 uses the production selector and indexed shared-placement draw.
{
 unsigned tested=0,minTriangles=~0u,maxTriangles=0;
 for(auto const& model:AsteroidDecorData::Models){
  FMeshBatch batch;batch.SourceRadius=137.25f;batch.LodCount=model.count;
  auto const& original=model.levels[0];
  batch.Vertices.assign(original.vertices,original.vertices+original.verticesCount);
  batch.Indices.assign(original.indices,original.indices+original.indicesCount);
  for(unsigned level=1;level<model.count;++level){auto const& source=model.levels[level];auto& target=batch.Lods[level];
   target.Vertices.assign(source.vertices,source.vertices+source.verticesCount);
   target.Indices.assign(source.indices,source.indices+source.indicesCount);}
  auto const& want=model.levels[(std::min)(2u,model.count-1)];
  SelectFixedAsteroidLod(batch,2);
  R(batch.LodCount==1&&batch.SourceRadius==137.25f,"near fixed level keeps original scale");
  R(batch.Vertices.size()==want.verticesCount&&batch.Indices.size()==want.indicesCount,"near level2 or nearest available model selected");
  R(!memcmp(batch.Vertices.data(),want.vertices,want.verticesCount*32),"near fixed model preserves all vertex attributes");
  for(size_t i=0;i<batch.Indices.size();++i)R(batch.Indices[i]==want.indices[i],"near fixed indices preserved");
  for(auto const& lod:batch.Lods)R(lod.Vertices.empty()&&lod.Indices.empty(),"near unused LOD geometry released");
  ++tested;minTriangles=(std::min)(minTriangles,want.indicesCount/3);maxTriangles=(std::max)(maxTriangles,want.indicesCount/3);
 }
 printf("PASS near fixed level2: %u models, %u..%u triangles; original attributes, scale and short-chain fallback\n",tested,minTriangles,maxTriangles);

 FFarField nearFixed;unsigned submittedVertices=0,submittedIndices=0;
 for(int i=0;i<3;++i){auto& batch=nearFixed.Meshes[i];auto const& source=f.Meshes[i];
  batch.Vertices=source.Vertices;batch.Indices=source.Indices;batch.SourceRadius=source.SourceRadius;batch.LodCount=source.LodCount;
  for(unsigned level=1;level<batch.LodCount;++level){batch.Lods[level].Vertices=source.Lods[level].Vertices;batch.Lods[level].Indices=source.Lods[level].Indices;}
  SelectFixedAsteroidLod(batch,2);batch.Instances=source.Instances;batch.RockIndices=source.RockIndices;
  C(pipeline.CreateExVertexBuffer(unsigned(batch.Vertices.size()*32),batch.Vertices.data(),&batch.Geometry));
  C(pipeline.CreateExIndexBuffer(unsigned(batch.Indices.size()),batch.Indices.data(),&batch.IndexBuffer));
  C(pipeline.CreateExVertexBuffer(unsigned(batch.Instances.size()*36),batch.Instances.data(),&batch.Placement));
  for(auto const& lod:batch.Lods)R(!lod.Geometry&&!lod.IndexBuffer&&!lod.Placement,"near no per-LOD GPU buffers");
  submittedVertices+=unsigned(batch.Vertices.size()*batch.Instances.size());
  submittedIndices+=unsigned(batch.Indices.size()*batch.Instances.size());
 }
 set(0,0,0,0,0);set(7,0,1,4500,1.f/1500);set(14,4500,1.f/1500,1,0);
 auto drawNear=[&](){
  C(d->SetVertexShaderConstantF(0,v,15));
  for(auto const& batch:nearFixed.Meshes){
   C(DrawMeshBatch(&nativeDraw,batch,true,unsigned(batch.Instances.size())));
   R(nativeDraw.lastPlacement==batch.Placement,"near draw consumes the persistent shared placement stream");
  }
 };
 auto renderNear=[&](){C(d->Clear(0,0,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff45250c,1,0));
  C(d->BeginScene());drawNear();C(d->EndScene());return snapshot();};
 auto still=renderNear();R(still==renderNear(),"near fixed draw deterministic at rest");
 R(std::count_if(still.begin(),still.end(),[](DWORD pixel){return pixel!=0xff45250c;})>100,"near fixed field draws textured pixels");
 C(D3DXSaveSurfaceToFileA((std::string(argv[4])+"_near_fixed.png").c_str(),D3DXIFF_PNG,surface,0,0));
 unsigned createCount=pipeline.creates,updateCount=pipeline.updates;
 for(int frame=0;frame<20;++frame){v[0]=float(frame*19);renderNear();}
 R(pipeline.creates==createCount&&pipeline.updates==updateCount,"near camera movement causes no LOD placement uploads or allocations");
 set(0,0,0,0,0);
 // Restore the old adaptive grouping for a same-scene GPU comparison only.
 f.LodRevision=~0u;R(PrepareLocalLods(f,eye,624,population),"adaptive comparison fixture restored");
 std::vector<double> timing[2];
 for(int round=0;round<48;++round)for(int step=0;step<2;++step){int mode=(round+step)%2;
  C(d->Clear(0,0,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff45250c,1,0));C(d->BeginScene());C(start->Issue(D3DISSUE_END));
  if(mode)drawNear();else draw(2);
  C(end->Issue(D3DISSUE_END));C(freq->Issue(D3DISSUE_END));C(d->EndScene());
  UINT64 a=0,b=0,hz=0;query(end,&b,8);query(start,&a,8);query(freq,&hz,8);
  if(round>8&&hz)timing[mode].push_back(double(b-a)*1000/hz);
 }
 for(auto& sample:timing)std::sort(sample.begin(),sample.end());
 printf("GPU near same-scene opaque pass: adaptive %.4f ms, fixed level2 %.4f ms; fixed submission %u vertices / %u indices (%u resident slots)\n",
        timing[0][timing[0].size()/2],timing[1][timing[1].size()/2],submittedVertices,submittedIndices,population);
 // Radius zero is the actual proxy/native handoff representation. In the old
 // route CPU grouping removed it; the shared stream must hide it in the shader.
 auto& batch=nearFixed.Meshes[0];FMeshInstance rock={};rock.Rotation[3]=1;rock.Colour=0xff80ff00;
 rock.CentreRadius[2]=-2000;rock.CentreRadius[3]=500;
 auto single=[&](){C(pipeline.UpdateExVertexBuffer(batch.Placement,0,36,&rock));
  C(d->Clear(0,0,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff45250c,1,0));C(d->BeginScene());
  C(d->SetVertexShaderConstantF(0,v,15));C(DrawMeshBatch(&nativeDraw,batch,true,1));C(d->EndScene());return snapshot();};
 auto visible=single();R(std::count_if(visible.begin(),visible.end(),[](DWORD pixel){return pixel!=0xff45250c;})>100,"near proxy visible before handoff");
 rock.CentreRadius[3]=0;auto hidden=single();
 R(std::all_of(hidden.begin(),hidden.end(),[](DWORD pixel){return pixel==0xff45250c;}),"shared near buffer hides zero-radius native/dead proxy completely");
 rock.CentreRadius[3]=500;R(single()==visible,"same-slot proxy restores after native culling or suspension");
 rock.CentreRadius[0]=600;R(single()!=visible,"partial shared update moves pushed proxy");
 rock.CentreRadius[0]=0;rock.CentreRadius[2]=-7000;
 auto distant=single();R(std::all_of(distant.begin(),distant.end(),[](DWORD pixel){return pixel==0xff45250c;}),"resident near margin is hidden beyond shader range");
 #include "asteroid_placement_gpu_cases.inl"
 for(auto& mesh:nearFixed.Meshes){pipeline.DestroyExVertexBuffer(mesh.Geometry);pipeline.DestroyExVertexBuffer(mesh.IndexBuffer);pipeline.DestroyExVertexBuffer(mesh.Placement);}
 puts("PASS near fixed shared draw, stationary/moving camera, partial pose updates, zero-radius handoff/restore and far fade");
}
