// Both actual decoration shaders: constant material, controlled medium/opacity.
{
 FMeshBatch quad;quad.Vertices={{{-1,-1,0},{0,0,1},{0,1}},{{-1,1,0},{0,0,1},{0,0}},
  {{1,-1,0},{0,0,1},{1,1}},{{1,1,0},{0,0,1},{1,0}}};quad.Indices={0,2,1,2,3,1};
 C(pipeline.CreateExVertexBuffer(unsigned(quad.Vertices.size()*32),quad.Vertices.data(),&quad.Geometry));
 C(pipeline.CreateExIndexBuffer(unsigned(quad.Indices.size()),quad.Indices.data(),&quad.IndexBuffer));
 FMeshInstance instance={};instance.CentreRadius[2]=-2000;instance.CentreRadius[3]=500;instance.Rotation[3]=1;
 C(pipeline.CreateExVertexBuffer(36,&instance,&quad.Placement));
 set(0,0,0,0,0);set(7,0,1,50000,1.f/10000);set(14,4500,1.f/1500,1,0);
 float constants[48]={};constants[0]=constants[1]=constants[2]=constants[3]=1;
 constants[20]=constants[21]=constants[22]=1;constants[30]=1;
 for(int shader=0;shader<2;++shader){
  C(d->SetVertexShader(shader?meshVs:vs));C(d->SetPixelShader(shader?meshPs:ps));
  C(d->SetPixelShaderConstantF(0,constants,12));
  auto drawFade=[&](unsigned opacity,bool nebula){
   instance.Colour=(nebula?0xff000000u:0u)|0x00800000u|(opacity<<8);
   C(pipeline.UpdateExVertexBuffer(quad.Placement,0,36,&instance));
   C(d->Clear(0,0,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff000000,1,0));C(d->BeginScene());
   for(int pass=0;pass<2;++pass){
    set(8,float(pass),4,1,1);C(d->SetVertexShaderConstantF(0,v,15));
    C(d->SetRenderState(D3DRS_ALPHABLENDENABLE,pass));C(d->SetRenderState(D3DRS_ZWRITEENABLE,!pass));
    C(d->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA));C(d->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA));
    C(d->SetRenderState(D3DRS_BLENDOP,D3DBLENDOP_ADD));C(d->SetRenderState(D3DRS_CULLMODE,pass?D3DCULL_CW:D3DCULL_NONE));
    C(DrawMeshBatch(&nativeDraw,quad,true,1));
   }
   C(d->EndScene());return snapshot();
  };
  auto full=drawFade(255,false);unsigned checked=0;
  for(unsigned opacity:{0u,32u,64u,128u,192u,254u}){
   auto frame=drawFade(opacity,false);
   for(int y=320;y<400;++y)for(int x=600;x<680;++x)for(unsigned channel=0;channel<3;++channel){
    unsigned ref=(full[y*1280+x]>>(channel*8))&255,got=(frame[y*1280+x]>>(channel*8))&255;
    if(ref<20)continue;++checked;
    R(abs(int(got)-int(ref*opacity/255))<=2,"open-space fade is continuous alpha, not missing pixels");
   }
   R(frame==drawFade(opacity,false),"open-space alpha stable while stationary");
  }
  R(checked>10000,"open-space fixture covers visible front faces");
  auto grid=drawFade(128,true);unsigned holes=0,solid=0;
  for(int y=320;y<400;++y)for(int x=600;x<680;++x){
   auto pixel=grid[y*1280+x]&0xffffffu;
   if(!pixel)++holes;else {++solid;R(pixel==(full[y*1280+x]&0xffffffu),"nebula samples keep full material");}
  }
  R(holes>2500&&solid>2500,"nebula retains approximately half pixel coverage");
  drawFade(128,false);C(D3DXSaveSurfaceToFileA((std::string(argv[4])+"_alpha_"+char('0'+shader)+".png").c_str(),D3DXIFF_PNG,surface,0,0));
  printf("PASS %s: open alpha without holes, nebula coverage retained, front-face culling and deterministic fade\n",shader?"VSMesh/PSMesh":"VSLite/PSLite");
 }
}
