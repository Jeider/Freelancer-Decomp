// Native checks of the actual loader/cache and CPU sampling from nebula_volume.cpp.
#include <algorithm>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <vector>

const unsigned long kBadlandsSize = 128;
const unsigned long kNoiseSize = 64;
const int MAX_PATH = 260;
const int GR_OK = 0;
const int RPExFormatA8R8G8B8 = 0;
using GENRESULT = int;
struct FRPExProgram {};
struct FRPExTexture {};
FRPExProgram Program;
FRPExTexture Texture;
FRPExProgram* GBadlandsProgram = nullptr;
FRPExTexture* GBadlandsVolume = nullptr;
bool GbBadlandsProgramCreated = false, GbBadlandsProgramFailed = false, GbBadlandsVolumeFailed = false;
std::vector<unsigned long> GBadlandsTexels, GNoiseTexels;
unsigned long GBadlandsHistogram[256], GBaseHistogram[256], GFacetedBaseHistogram[256];
bool GbBaseHistogramValid = true, GbFacetedHistogramValid = false;
namespace NebulaFacetedNoise { const int Size = 128; }
namespace RenderEx { void* GetExtraData() { return nullptr; } }
const char* FieldPath = nullptr;
int PathQueries = 0;
void GetFileSysPath(char* path, const char*, void*) { ++PathQueries; strcpy(path, FieldPath); }
#define FDUMP(...) ((void)0)
float Clamp(float x, float a, float b) { return std::max(a,std::min(b,x)); }
struct IRenderPipelineEx {
    int programs=0, uploads=0, destroyed=0;
    bool failProgram=false, failUpload=false;
    int CreateExProgram(void*,const char*,const char*,const char*,FRPExProgram** out) {
        ++programs; *out=&Program; return failProgram ? -1 : GR_OK;
    }
    int CreateExVolumeTexture(unsigned long x,unsigned long y,unsigned long z,int,
                              void const* data,FRPExTexture** out) {
        assert(x==128 && y==128 && z==128 && data); ++uploads; *out=&Texture;
        return failUpload ? -1 : GR_OK;
    }
    void DestroyExTexture(FRPExTexture*) { ++destroyed; }
};

#include "badlands_production.inl"

void Reset() {
    GBadlandsProgram=nullptr; GBadlandsVolume=nullptr;
    GbBadlandsProgramCreated=GbBadlandsProgramFailed=GbBadlandsVolumeFailed=false;
    GBadlandsTexels.clear(); PathQueries=0;
}
int main(int argc,char** argv) {
    assert(argc==3);
    FieldPath=argv[1];
    std::vector<unsigned long> texels;
    assert(LoadBadlandsField(FieldPath,&texels));
    assert(texels.size()==128*128*128);
    const unsigned long sample=texels[37*128*128+11*128+23];
    for (const char* suffix : {"missing", "header", "truncated", "extra"}) {
        char path[MAX_PATH]; snprintf(path,sizeof(path),"%s/%s.bin",argv[2],suffix);
        assert(!LoadBadlandsField(path,&texels));
        assert(texels.empty());
    }
    IRenderPipelineEx ex;
    for(int i=0;i<1000;++i)assert(EnsureBadlandsResources(&ex));
    assert(ex.programs==1 && ex.uploads==1 && PathQueries==1);
    assert(GBadlandsTexels.size()==128*128*128);
    float rgba[4];
    SampleNoiseVolume(23.5/128,11.5/128,37.5/128,rgba,true);
    assert(std::abs(rgba[0]-float((sample>>16)&255)/255)<1e-6f);
    float wrapped[4];
    SampleNoiseVolume(23.5/128-2,11.5/128+3,37.5/128-1,wrapped,true);
    for(int i=0;i<4;++i)assert(std::abs(wrapped[i]-rgba[i])<1e-6f);
    GNoiseTexels.assign(64*64*64,0x55779911);
    SampleNoiseVolume(.2,.3,.4,rgba);
    assert(std::abs(rgba[0]-119.f/255)<1e-6f);
    float low,inv;
    CoverageRemap(.72255f,.75821f,&low,&inv,false,true);
    assert(std::abs(low-.3f)<.01f && std::abs(1/inv-.3f)<.01f);
    CoverageRemap(0,.5f,&low,&inv,false,true);assert(low==2);
    Reset(); ex={}; ex.failUpload=true;
    for(int i=0;i<1000;++i)assert(!EnsureBadlandsResources(&ex));
    assert(ex.programs==1 && ex.uploads==1 && ex.destroyed==1 && PathQueries==1);
    assert(GBadlandsTexels.empty() && !GBadlandsVolume);
    Reset(); ex={}; ex.failProgram=true;
    for(int i=0;i<1000;++i)assert(!EnsureBadlandsResources(&ex));
    assert(ex.programs==1 && !ex.uploads && !PathQueries);
    Reset(); ex={}; FieldPath="missing_badlands_field.bin";
    for(int i=0;i<1000;++i)assert(!EnsureBadlandsResources(&ex));
    assert(ex.programs==1 && !ex.uploads && PathQueries==1);
    puts("PASS real Badlands loader: invalid/missing/truncated/extra data rejected; lazy load/upload once; failures latched; CPU wrapped sampling and coverage agree with density field");
}
