 // Replay actual production sprite vertices, native textures and live volume constants.
 // Background and opaque occluder are synthetic; this is not a game screenshot.
 struct InputVertex{float x,y,z,r,g,b,a,u,v;};
 struct Batch{int phase,disc,src,dst;InputVertex v[10];};
 auto load=[&](char const*name){FILE*f=nullptr;fopen_s(&f,name,"rb");Require(f!=nullptr,"sprite capture");unsigned n=0;
  Require(fread(&n,4,1,f)==1&&n<32,"bounded batches");std::vector<Batch>b(n);Require(fread(b.data(),sizeof(Batch),n,f)==n,"all sprite vertices");fclose(f);return b;};
 auto before=load("before.bin"),after=load("after.bin");
 IDirect3DTexture9*sunTextures[2]={};Check(D3DXCreateTextureFromFileA(d,"glow2.tga",&sunTextures[0]));Check(D3DXCreateTextureFromFileA(d,"LensGlowSpike.tga",&sunTextures[1]));
 struct V{float x,y,z,w;DWORD color;float u,v;};
 auto sprites=[&](std::vector<Batch>const&bs,int phase){
  Check(d->SetVertexShader(nullptr));Check(d->SetPixelShader(nullptr));Check(d->SetFVF(D3DFVF_XYZRHW|D3DFVF_DIFFUSE|D3DFVF_TEX1));
  Check(d->SetRenderState(D3DRS_FOGENABLE,0));Check(d->SetRenderState(D3DRS_ALPHABLENDENABLE,1));
  Check(d->SetTextureStageState(0,D3DTSS_COLOROP,D3DTOP_MODULATE));Check(d->SetTextureStageState(0,D3DTSS_COLORARG1,D3DTA_TEXTURE));Check(d->SetTextureStageState(0,D3DTSS_COLORARG2,D3DTA_DIFFUSE));
  Check(d->SetTextureStageState(0,D3DTSS_ALPHAOP,D3DTOP_MODULATE));Check(d->SetTextureStageState(0,D3DTSS_ALPHAARG1,D3DTA_TEXTURE));Check(d->SetTextureStageState(0,D3DTSS_ALPHAARG2,D3DTA_DIFFUSE));
  Check(d->SetTextureStageState(1,D3DTSS_COLOROP,D3DTOP_DISABLE));Check(d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_LINEAR));Check(d->SetSamplerState(0,D3DSAMP_MAGFILTER,D3DTEXF_LINEAR));
  for(auto const&b:bs)if(b.phase==phase){V v[10];for(int k=0;k<10;++k){auto&i=b.v[k];float rel[3]={i.x-c[11][0],i.y-c[11][1],i.z-c[11][2]};
    // Camera origin is the world-space camera supplied below, not a shader packing assumption.
    for(int j=0;j<3;++j)rel[j]=(&i.x)[j]+capturedComposite[9][j];
    float px=0,py=0,pz=0;for(int j=0;j<3;++j){px+=rel[j]*capturedComposite[6][j];py+=rel[j]*capturedComposite[7][j];pz-=rel[j]*capturedComposite[8][j];}
    Require(pz>0,"sun vertices ahead of camera");v[k]={(px/pz/capturedComposite[5][0]+1)*W*.5f-.5f,(1-py/pz/capturedComposite[5][1])*H*.5f-.5f,1,1/pz,D3DCOLOR_COLORVALUE(i.r,i.g,i.b,i.a),i.u,i.v};}
   Check(d->SetTexture(0,sunTextures[b.disc]));Check(d->SetRenderState(D3DRS_SRCBLEND,b.src));Check(d->SetRenderState(D3DRS_DESTBLEND,b.dst));Check(d->DrawPrimitiveUP(D3DPT_TRIANGLEFAN,8,v,sizeof(V)));}
 };
 auto volumePass=[&](bool march){Check(d->SetTexture(0,depth));Check(d->SetVertexShader(vs));Check(d->SetFVF(D3DFVF_XYZ|D3DFVF_TEX1));
  Check(d->SetSamplerState(0,D3DSAMP_MINFILTER,D3DTEXF_POINT));Check(d->SetSamplerState(0,D3DSAMP_MAGFILTER,D3DTEXF_POINT));pass(march);};
 auto veil=[&](){V v[4]={{-.5f,-.5f,1,1,D3DCOLOR_COLORVALUE(.03921569f,.02745098f,.11764707f,IMMERSION),0,0},
  {W-.5f,-.5f,1,1,0,0,0},{-.5f,H-.5f,1,1,0,0,0},{W-.5f,H-.5f,1,1,0,0,0}};
  for(auto&q:v)q.color=v[0].color;Check(d->SetTexture(0,nullptr));Check(d->SetVertexShader(nullptr));Check(d->SetPixelShader(nullptr));Check(d->SetFVF(D3DFVF_XYZRHW|D3DFVF_DIFFUSE|D3DFVF_TEX1));
  Check(d->SetTextureStageState(0,D3DTSS_COLOROP,D3DTOP_SELECTARG2));Check(d->SetTextureStageState(0,D3DTSS_ALPHAOP,D3DTOP_SELECTARG2));
  Check(d->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_SRCALPHA));Check(d->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA));Check(d->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,v,sizeof(V)));};
 IDirect3DSurface9*readColor=nullptr;Check(d->CreateOffscreenPlainSurface(W,H,D3DFMT_A8R8G8B8,D3DPOOL_SYSTEMMEM,&readColor,nullptr));
 auto readPixels=[&](){Check(d->GetRenderTargetData(back,readColor));D3DLOCKED_RECT l;Check(readColor->LockRect(&l,nullptr,D3DLOCK_READONLY));std::vector<DWORD>pixels(W*H);for(unsigned y=0;y<H;++y)memcpy(pixels.data()+y*W,(char*)l.pBits+y*l.Pitch,W*4);Check(readColor->UnlockRect());return pixels;};
 setDepth(100000,false);Check(d->BeginScene());volumePass(true);Check(d->EndScene());auto t=transmission();
 printf("Captured volume: mean transmission %.6f; %ux%u / %ux%u, actual native solar textures\n",t.first,W,H,LW,LH);
 std::vector<DWORD> images[2];
 for(int mode=0;mode<2;++mode){auto const&b=mode?after:before;Check(d->SetRenderTarget(0,back));D3DVIEWPORT9 vp={0,0,W,H,0,1};Check(d->SetViewport(&vp));Check(d->Clear(0,nullptr,D3DCLEAR_TARGET,0xff101018,1,0));
  Check(d->BeginScene());sprites(b,0);sprites(b,1);veil();sprites(b,2);volumePass(false);sprites(b,3);Check(d->EndScene());
  Check(D3DXSaveSurfaceToFileA(mode?"../after.png":"../before.png",D3DXIFF_PNG,back,nullptr,nullptr));images[mode]=readPixels();}
 // Local contrast must appear at the recorded solar centre, not just a brighter whole screen.
 auto brightness=[](DWORD p){return double((p>>16)&255)*.2126+((p>>8)&255)*.7152+(p&255)*.0722;};
 auto mean=[&](std::vector<DWORD>const&im,int cx,int cy,int radius){double s=0;int n=0;for(int y=cy-radius;y<=cy+radius;++y)for(int x=cx-radius;x<=cx+radius;++x){s+=brightness(im[y*W+x]);++n;}return s/n;};
 double center[2],ring[2];for(int m=0;m<2;++m){center[m]=mean(images[m],664,399,3);ring[m]=mean(images[m],764,399,3);printf("%s: centre %.3f, offset %.3f, contrast %.3f\n",m?"After":"Before",center[m],ring[m],center[m]-ring[m]);}
 Require(center[1]-ring[1]>center[0]-ring[0]+10,"native core survives the actual captured volume");
 // Same clear-depth foreground mask as the installed late halo; verify the newly restored core obeys it.
 IDirect3DSurface9*zs=nullptr;Check(d->CreateDepthStencilSurface(W,H,D3DFMT_D24S8,D3DMULTISAMPLE_NONE,0,TRUE,&zs,nullptr));Check(d->SetDepthStencilSurface(zs));
 Check(d->SetRenderState(D3DRS_ZWRITEENABLE,0));Check(d->SetRenderState(D3DRS_ZFUNC,D3DCMP_LESSEQUAL));
 Check(d->Clear(0,nullptr,D3DCLEAR_TARGET|D3DCLEAR_ZBUFFER,0xff182430,1,0));D3DRECT rect={650,385,680,415};Check(d->Clear(1,&rect,D3DCLEAR_ZBUFFER,0,.5f,0));
 Check(d->SetRenderState(D3DRS_ZENABLE,1));Check(d->BeginScene());sprites(after,3);Check(d->EndScene());auto masked=readPixels();Require(masked[399*W+664]==0xff182430,"foreground opaque silhouette survives native core");
 puts("PASS actual captured shaders/constants + production sprite geometry + native textures; core restored and opaque mask preserved");return 0;
}
