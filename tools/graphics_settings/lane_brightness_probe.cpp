#define main OriginalLaneProbe
#include "../check_tradelane_render.cpp"
#undef main
int main(int argc,char** argv)
{
 Require(argc==3,"new and installed shader paths");Out="lane_";
 SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
 HWND window=CreateWindowA("STATIC","lane brightness",WS_POPUP,0,0,64,64,0,0,GetModuleHandle(nullptr),nullptr);
 auto* api=Direct3DCreate9(D3D_SDK_VERSION);Require(api!=nullptr,"D3D9");
 D3DPRESENT_PARAMETERS pp={};pp.Windowed=1;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
 pp.BackBufferWidth=pp.BackBufferHeight=64;pp.BackBufferFormat=D3DFMT_A8R8G8B8;
 Check(api->CreateDevice(0,D3DDEVTYPE_HAL,window,D3DCREATE_HARDWARE_VERTEXPROCESSING,&pp,&Dev));
 CreateNoise();Size(384,216);WarpEnabled=false;
 Mesh.resize(TradeLaneVertexCount);BuildTradeLaneVisualMesh(Mesh.data());
 Check(Dev->CreateVertexBuffer(UINT(Mesh.size()*sizeof(Vertex)),D3DUSAGE_WRITEONLY,0,D3DPOOL_MANAGED,&VB,nullptr));
 void* data=nullptr;Check(VB->Lock(0,0,&data,0));memcpy(data,Mesh.data(),Mesh.size()*sizeof(Vertex));Check(VB->Unlock());
 Dev->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE);Dev->SetRenderState(D3DRS_ZENABLE,TRUE);
 Dev->SetRenderState(D3DRS_ZWRITEENABLE,FALSE);Dev->SetRenderState(D3DRS_ZFUNC,D3DCMP_LESSEQUAL);
 Dev->SetRenderState(D3DRS_ALPHATESTENABLE,FALSE);Dev->SetRenderState(D3DRS_ALPHABLENDENABLE,TRUE);
 Dev->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_ONE);Dev->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA);
 Dev->SetRenderState(D3DRS_BLENDOP,D3DBLENDOP_ADD);Dev->SetRenderState(D3DRS_LIGHTING,FALSE);
 for(char const* entry:{"PSStandard","PSLow","PSMedium","PSMain"})
 {
  PixelEntry=entry;std::vector<std::vector<DWORD>> Before;
  for(int version=0;version<2;++version)
  {
   Release(VS);Release(PS);Release(Warp);Release(White);ShaderSource=argv[version?1:2];Compile();
   for(unsigned mode=0;mode<=5;++mode)
   {
    Style=mode?ConfigStyle(mode):FTradeLaneVisualStyle();Camera();Params(.3125f);
    auto pixels=Render();
    if(!version){Before.push_back(std::move(pixels));continue;}
    unsigned long long sumBefore=0,sumAfter=0;unsigned channels=0,alphaErrors=0;
    for(size_t i=0;i<pixels.size();++i)
    {
     alphaErrors+=(pixels[i]>>24)!=(Before[mode][i]>>24);
     for(int k=0;k<3;++k){unsigned a=(Before[mode][i]>>(k*8))&255,b=(pixels[i]>>(k*8))&255;
      if(a>=16 && a<=200){sumBefore+=a;sumAfter+=b;++channels;}}
    }
    double ratio=double(sumAfter)/double(sumBefore);
    Require(alphaErrors==0,"unchanged opacity");
    printf("%s style %u brightness %.5f (%u channels)\n",entry,mode,ratio,channels);
    Require(channels>50 && ratio>.67 && ratio<.73,"30 percent less light on real corridor");
   }
   if(version){Params(.3125f,0);auto off=Render();Require(std::all_of(off.begin(),off.end(),[](DWORD p){return !(p&0xffffff);}),"zero travel remains invisible");}
  }
 }
 puts("PASS all four qualities and six lane palettes: 70 percent light, identical opacity");return 0;
}
