// GPU regression for the generated fields. Reuse the same native FFP and shader draws as Sigma-8.
#define EXTERIOR_WORLD
#include "sigma8_exterior.cpp"

struct Field
{
    const char *system,*name,*style,*clouds,*fill;
    Vector centre,size;
    float angle,lens;
    int slices,minimum,maximum;
    float radius,variation,move,bias;
    Vector tint,fog;
    float nearFog,distance;
};
const Field fields[]={
#include "cases.inl"
};

struct FLens {FNebulaEffect* Nebula;float Pixels;};
namespace Timing {float time;float GetGlobalTime(){return time;}}
double StartTime=0;
#include "lens.inl"

const char* output;
void Save(Field const& c,const char* suffix)
{
    char path[1024];
    sprintf_s(path,"%s/%s_%s.png",output,c.name,suffix);
    Check(D3DXSaveSurfaceToFileA(path,D3DXIFF_PNG,Cpu,nullptr,nullptr));
}

IDirect3DPixelShader9* Low;
IDirect3DPixelShader9* Previous;
int MaxRGB(std::vector<DWORD> const& a,std::vector<DWORD> const& b)
{
    int peak=0;
    for(size_t i=0;i<a.size();++i)
        for(int shift:{0,8,16})
            peak=std::max(peak,std::abs(int(a[i]>>shift&255)-int(b[i]>>shift&255)));
    return peak;
}

void CompareApproach(Field const& c,FNebulaEffect& f,Vector eye)
{
    auto painted=Render(f,eye,0,Material::Original);
    Save(c,"painted");
    std::swap(Previous,PS);
    auto old=Render(f,eye,0,Material::Shader);
    Save(c,"old");
    auto oldClouds=Render(f,eye,0,Material::Shader,Layer::Clouds);
    std::swap(Previous,PS);
    auto now=Render(f,eye,0,Material::Shader);
    Save(c,"near");
    auto next=Render(f,eye,1.f/60,Material::Shader);
    auto later=Render(f,eye,9,Material::Shader);
    Save(c,"motion");
    auto clouds=Render(f,eye,0,Material::Shader,Layer::Clouds);
    printf("%s near peak %d motion %d frame %d cloud delta %d\n",c.name,
           MaxRGB(now,painted),Difference(now,later),MaxRGB(now,next),MaxRGB(oldClouds,clouds));
    assert(MaxRGB(now,next)<12);
}
void Clouds(Field const& c,FNebulaEffect& f,bool video)
{
    auto* profile=RibbonsFor(CreateID(c.system),c.name,c.style);
    assert((profile==&Omega15)==(std::string(c.system)=="om15" && std::string(c.style)=="walker"));
    assert(profile);
    RibbonConstants(*profile,P);
    LoadAtlas(f,c.clouds,c.fill);
    f.At<float>(0xa4)=c.radius;
    f.At<float>(0xb4)=.75f;
    f.At<int>(0xbc)=c.slices;
    f.At<int>(0xc0)=c.minimum;
    f.At<int>(0xc4)=c.maximum;
    f.At<float>(0xc8)=1-c.variation;
    f.At<float>(0xcc)=1+c.variation;
    f.At<float>(0xd0)=1-c.bias;
    f.At<float>(0xd4)=c.move;
    f.At<int>(0xd8)=1;
    f.FogDistance=c.distance;
    f.FogNear=c.nearFog;
    for(int i=0;i<3;i++)
    {
        f.At<float>(0xa8+i*4)=c.tint[i]/255;
        P[12+i]=f.Fog[i]=c.fog[i]/255;
    }
    srand(CreateID(c.name));
    NebulaRebuild(&f);
    Vector dir(.25f,.12f,-1);
    D3DXVec3Normalize(&dir,&dir);
    float r=std::min({c.size.x,c.size.y,c.size.z});
    float boundary=f.Zone->GetRadiusAlong(dir);
    Vector eye=c.centre+dir*(boundary+1.1f*r);
    if(video)
    {
        _setmode(_fileno(stdout),_O_BINARY);
        for(int frame=0;frame<240;++frame)
        {
            float t=std::min(1.f,frame/179.f);
            float gap=1.36f-.88f*t*t*(3-2*t);
            auto pixels=Render(f,c.centre+dir*(boundary+gap*r),frame/30.f,Material::Shader);
            if(fwrite(pixels.data(),sizeof(DWORD),pixels.size(),stdout)!=pixels.size())exit(2);
        }
        operator delete(f.At<void*>(0xe0));
        return;
    }
    auto before=Render(f,eye,0,Material::Original);
    Save(c,"original");
    auto after=Render(f,eye,0,Material::Shader);
    Save(c,"shader");
    assert(after==Render(f,eye,0,Material::Shader));
    auto later=Render(f,eye,9,Material::Shader);
    Save(c,"later");
    int changed=Difference(before,after),moving=Difference(after,later);
    auto medium=Render(f,eye,0,Material::Shader,Layer::Both,false,true);
    std::swap(PS,Low);
    auto low=Render(f,eye,0,Material::Shader,Layer::Both,false,true);
    std::swap(PS,Low);
    int lo=Difference(before,low),mid=Difference(before,medium);
    printf("%s %s changed %d moving %d low %d medium %d\n",c.name,c.style,changed,moving,lo,mid);
    assert(changed>100 && moving>100 && lo>100 && mid>100 && Difference(low,medium)>100);
    auto art=Render(f,eye,0,Material::Original,Layer::Fill);
    auto fill=Render(f,eye,0,Material::Shader,Layer::Fill);
    assert(fill==Render(f,eye,9,Material::Shader,Layer::Fill));
    std::swap(PS,Low);
    assert(fill==Render(f,eye,9,Material::Shader,Layer::Fill));
    std::swap(PS,Low);
    printf("%s static circle, peak vs native %d, combined %d\n",c.name,MaxRGB(art,fill),MaxRGB(after,medium));
    assert(MaxRGB(art,fill)<=1 && MaxRGB(after,medium)<=1);
    if(Previous)
    {
        if(!strcmp(c.style,"walker") || !strcmp(c.style,"crow_exclusion"))
            CompareApproach(c,f,c.centre+dir*(boundary+.62f*r));
        else
        {
            std::swap(Previous,PS);
            auto prior=Render(f,eye,0,Material::Shader,Layer::Clouds);
            std::swap(Previous,PS);
            assert(MaxRGB(prior,Render(f,eye,0,Material::Shader,Layer::Clouds))<=1);
        }
    }
    eye=c.centre+dir*(boundary+3.01f*r);
    auto distant=Render(f,eye,0,Material::Original);
    assert(distant==Render(f,eye,9,Material::Shader) && P[15]==0);
    operator delete(f.At<void*>(0xe0));
}

Texture Sky;
IDirect3DSurface9* skySurface;
void PrepareSky(char const* shader)
{
    Compile(shader,"VSMain",nullptr);
    Compile(shader,"PSMain",&PS);
    Check(Device->CreateTexture(Width,Height,1,0,D3DFMT_X8R8G8B8,D3DPOOL_MANAGED,&Sky,nullptr));
    Check(Sky->GetSurfaceLevel(0,&skySurface));
    D3DLOCKED_RECT lock;
    Check(Sky->LockRect(0,&lock,nullptr,0));
    srand(42);
    for(int y=0;y<Height;++y)
    {
        auto row=(DWORD*)((char*)lock.pBits+lock.Pitch*y);
        for(int x=0;x<Width;++x)
        {
            int bank=int(20*expf(-powf((y-.24f*x-230)/125.f,2)));
            int star=rand()%120==1?50+rand()%150:0;
            row[x]=D3DCOLOR_XRGB(4+bank/2+star,8+bank+star,15+bank*2+star);
        }
    }
    Check(Sky->UnlockRect(0));
    Check(Device->SetRenderState(D3DRS_ALPHABLENDENABLE,FALSE));
    Check(Device->SetRenderState(D3DRS_FOGENABLE,FALSE));
    Check(Device->SetSamplerState(0,D3DSAMP_MIPFILTER,D3DTEXF_NONE));
    Check(Device->SetFVF(D3DFVF_XYZ|D3DFVF_TEX1));
    Check(Device->SetVertexShader(VS));
    Check(Device->SetPixelShader(PS));
    Check(Device->SetTexture(0,Sky));
}

void Lens(Field const& c,FNebulaEffect& f,bool video)
{
    NebulaRebuild(&f);
    assert(!f.At<void*>(0xe0) && !f.At<int>(0xdc));
    ICamera cam={};
    cam.Pose.Rotation={1,0,0,0,1,0,0,0,1};
    FLensVertex quad[4];
    float v[12],p[12];
    auto project=[&](Vector d,float amount)
    {
        cam.Pose.Translation={c.centre.x+d.x,c.centre.y+d.y,c.centre.z+d.z};
        std::fill_n(v,12,0.f);
        std::fill_n(p,12,0.f);
        return ProjectLens({&f,amount},&cam,Width,Height,quad,v,p);
    };
    float r=c.size.z;
    for(Vector d:{Vector(0,0,0),Vector(0,0,-2*r),Vector(0,0,16*r),Vector(5*r,0,2*r)})
        assert(!project(d,c.lens));
    // Both invisible fields have circular XZ sections. Walk into the lens
    // and back, including the first and last culled frames.
    assert(c.size.x==r);
    for(int direction:{1,-1})
    {
        float previous=0;
        for(int i=0;i<=14000;++i)
        {
            float distance=direction>0 ? 1+i*.001f : 15-i*.001f;
            bool visible=project(Vector(0,0,distance*r),c.lens);
            float strength=visible ? p[3]*1080/(Height*c.lens) : 0;
            assert(strength>=0 && strength<=1.00001f);
            assert(std::fabs(strength-previous)<.008f);
            if(distance>=1.2f && distance<=6)assert(strength>.99999f);
            if(i==0 || i==14000)assert(strength<.00001f);
            previous=strength;
        }
    }
    auto reset=[]{
        Check(D3DXLoadSurfaceFromSurface(Target,nullptr,nullptr,skySurface,nullptr,nullptr,D3DX_FILTER_NONE,0));
    };
    auto render=[&](float time,float amount)
    {
        Timing::time=time;
        assert(project(Vector(.15f*r,0,2.4f*r),amount));
        reset();
        Check(Device->BeginScene());
        Check(Device->SetVertexShaderConstantF(0,v,3));
        Check(Device->SetPixelShaderConstantF(0,p,3));
        Check(Device->DrawPrimitiveUP(D3DPT_TRIANGLESTRIP,2,quad,sizeof(*quad)));
        Check(Device->EndScene());
        return ReadPixels();
    };
    if(video)
    {
        _setmode(_fileno(stdout),_O_BINARY);
        for(int frame=0;frame<270;++frame)
        {
            auto pixels=render(frame/30.f,c.lens);
            if(fwrite(pixels.data(),sizeof(DWORD),pixels.size(),stdout)!=pixels.size())exit(2);
        }
        return;
    }
    reset();
    auto before=ReadPixels();
    Save(c,"original");
    auto zero=render(0,0);
    auto after=render(0,c.lens);
    Save(c,"shader");
    assert(after==render(0,c.lens));
    auto later=render(9,c.lens);
    Save(c,"later");
    int outside=0,changed=Difference(before,after),motion=Difference(after,later);
    // Independent ray/ellipsoid discriminant for the two axis-aligned Sigma-42 zones.
    double tanY=tan(25.*3.14159265/180);
    for(int i=0;i<Width*Height;++i)
    {
        // X8R8G8B8 only specifies the low three bytes.
        if(!(((before[i]^after[i])|(before[i]^later[i]))&0xffffff))continue;
        double x=(2*(i%Width)+1-Width)*tanY/Height*r/c.size.x;
        double y=(Height-2*(i/Width)-1)*tanY/Height*r/c.size.y;
        double b=.15*x-2.4;
        if(b*b<(x*x+y*y+1)*(.15*.15+2.4*2.4-1))
        {
            if(!outside)printf("outside RGB at %d,%d %08lx %08lx %08lx\n",i%Width,i/Width,before[i],after[i],later[i]);
            ++outside;
        }
    }
    printf("%s %.2fpx changed %d moving %d outside %d zero %d\n",
           c.name,c.lens,changed,motion,outside,Difference(before,zero));
    assert(changed>100 && motion>100 && !outside && Difference(before,zero)==0);
}

int main(int argc,char** argv)
{
    assert(argc==4 || argc==5 || argc==6);
    setbuf(stdout,nullptr);
    output=argv[2];
    Setup(argv[1]);
    Compile(argv[1],"PSLow",&Low);
    if(argc==6)Compile(argv[5],"PSMain",&Previous);
    assert(!RibbonsFor(CreateID("om15"),"manual","walker"));
    assert(!RibbonsFor(CreateID("om15"),"gen_new","unknown"));
    assert(RibbonsFor(CreateID("om15"),"gen_new","edge")!=&Omega15);
    for(auto name:{"sig13","tau23","om7","tau31"})assert(InteriorSystem(CreateID(name)));
    for(bool lenses:{false,true})
    {
        if(lenses)PrepareSky(argv[3]);
        for(auto& c:fields)
        {
            if(argc==5 && strcmp(argv[4],c.name))continue;
            if(argc==6 && *argv[4] && !strstr(c.name,argv[4]))continue;
            if(lenses!=(c.lens>0))continue;
            assert(!InteriorSystem(CreateID(c.system)));
            float a=D3DXToRadian(c.angle);
            Universe::IZone z={c.centre,c.size,{cosf(a),0,sinf(a),0,1,0,-sinf(a),0,cosf(a)}};
            FNebulaEffect f={};
            f.Zone=&z;
            if(lenses)Lens(c,f,argc==5);
            else Clouds(c,f,argc==5);
        }
    }
}
