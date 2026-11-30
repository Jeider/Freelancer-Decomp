// Dense placement updates through actual managed D3D9 buffers and the native
// indexed instance draw. No model, shading or density changes.
{
 FRPExBuffer* legacy[3]={};unsigned removed=0,beforeVertices=0,afterVertices=0;
 for(int model=0;model<3;++model){auto& mesh=nearFixed.Meshes[model];
  for(size_t i=0;i<mesh.Instances.size();++i){
   if(i%11==0){mesh.Instances[i].CentreRadius[3]=0;++removed;}
   mesh.DirtySlots.push_back(i);
  }
  C(pipeline.CreateExVertexBuffer(unsigned(mesh.Instances.size()*36),mesh.Instances.data(),&legacy[model]));
  R(UpdateAsteroidPlacements(mesh,&pipeline,true),"dense placement upload");
  beforeVertices+=unsigned(mesh.Vertices.size()*mesh.Instances.size());
  afterVertices+=unsigned(mesh.Vertices.size()*mesh.DrawInstances.size());
 }
 auto packedDraw=[&](bool packed){C(d->SetVertexShaderConstantF(0,v,15));
  for(int i=0;i<3;++i){auto& mesh=nearFixed.Meshes[i];auto* buffer=mesh.Placement;
   if(!packed)mesh.Placement=legacy[i];
   C(DrawMeshBatch(&nativeDraw,mesh,true,unsigned(packed?mesh.DrawInstances.size():mesh.Instances.size())));
   mesh.Placement=buffer;
  }
 };
 auto packedRender=[&](bool packed){C(d->Clear(0,0,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff45250c,1,0));
  C(d->BeginScene());packedDraw(packed);C(d->EndScene());return snapshot();};
 R(packedRender(false)==packedRender(true),"dense placements pixel-identical to hidden-slot stream");
 std::vector<double> gpu[2],locks[2];
 for(int round=0;round<80;++round)for(int step=0;step<2;++step){bool packed=(round+step)%2!=0;
  C(d->Clear(0,0,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff45250c,1,0));C(d->BeginScene());
  C(start->Issue(D3DISSUE_END));packedDraw(packed);C(end->Issue(D3DISSUE_END));C(freq->Issue(D3DISSUE_END));C(d->EndScene());
  UINT64 a=0,b=0,hz=0;query(end,&b,8);query(start,&a,8);query(freq,&hz,8);
  if(round>12&&hz)gpu[packed].push_back(double(b-a)*1000/hz);
 }
 // Isolate update cost from GPU draw timing. Both modes submit the SAME packed
 // stream before touching it; otherwise only one mode would contend with a draw.
 for(int round=0;round<160;++round)for(int step=0;step<2;++step){bool sparse=(round+step)%2!=0;
  C(d->Clear(0,0,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff45250c,1,0));C(d->BeginScene());packedDraw(true);C(d->EndScene());
  auto& mesh=nearFixed.Meshes[0];size_t last=mesh.DrawInstances.size()-1;
  auto begin=std::chrono::steady_clock::now();
  if(sparse){C(pipeline.UpdateExVertexBuffer(mesh.Placement,0,36,mesh.DrawInstances.data()));
   C(pipeline.UpdateExVertexBuffer(mesh.Placement,unsigned(last*36),36,mesh.DrawInstances.data()+last));}
  else C(pipeline.UpdateExVertexBuffer(mesh.Placement,0,unsigned(mesh.DrawInstances.size()*36),mesh.DrawInstances.data()));
  double elapsed=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-begin).count();
  C(end->Issue(D3DISSUE_END));UINT64 done;query(end,&done,8);
  if(round>20)locks[sparse].push_back(elapsed);
 }
 for(int mode=0;mode<2;++mode){std::sort(gpu[mode].begin(),gpu[mode].end());std::sort(locks[mode].begin(),locks[mode].end());}
 printf("GPU packed placement: %u hidden proxies removed; %u -> %u vertices; %.4f -> %.4f ms opaque pass\n",
        removed,beforeVertices,afterVertices,gpu[0][gpu[0].size()/2],gpu[1][gpu[1].size()/2]);
 printf("CPU managed D3D9 Lock after draw: span %.2f us, sparse %.2f us (two poses, %zu -> 72 bytes)\n",
        locks[0][locks[0].size()/2],locks[1][locks[1].size()/2],nearFixed.Meshes[0].DrawInstances.size()*36);
 for(auto* buffer:legacy)pipeline.DestroyExVertexBuffer(buffer);
 puts("PASS dense GPU output unchanged; managed buffer sparse updates and native/dead slot compaction");
}
