#include "nebula_preload.h"
#include "nebula_faceted_noise.h"
#include <cassert>
#include <chrono>
#include <cstdio>
#include <cstring>
#include <string>
#include <thread>

const auto MainThread = std::this_thread::get_id();
int Workers = 0, Fallbacks = 0;
struct RuntimeHitchScope
{
    RuntimeHitchScope(char const*, char const* Label)
    {
        if (!strcmp(Label, "nebula CPU noise") || !strcmp(Label, "approach nebula noise"))
        {
            assert(std::this_thread::get_id() != MainThread);
            ++Workers;
        }
        else if (strstr(Label, "fallback"))
            ++Fallbacks;
    }
};

#define FDUMP(...) ((void)0)
using GENRESULT = int;
const int GR_OK = 0, MAX_PATH = 260, RPExFormatA8R8G8B8 = 1, RPExFormatA16B16G16R16F = 2;
struct FRPExRenderTargetDesc { unsigned long Width, Height; float BackBufferScale; int Format; };
struct FRPExProgram {} Program;
struct FRPExTexture {} Texture;
struct FNebulaVolumeSettings
{
    float Enabled = 1, ResolutionScale = .5f, MaxVolumeHeight = 0, ShadowSteps = 4;
    float FacetedClouds = 0, BadlandsClouds = 0, BankClouds = 0, IceCrystal = 0;
    float RheinlandClouds = 0, FibreClouds = 0, AlienVeins = 0, BackdropRadius = 0, SunShaftStrength = 0;
} GSettings;
struct Field { bool FlagLoaded = true, Zone = true; FNebulaVolumeSettings Settings; };
struct Entry { Field* Nebula; bool Volumetric = true, RingOwner = false; };
std::vector<Entry> GNebulae;
FNebulaVolumeSettings SettingsFor(Field* F) { return F->Settings; }
bool QueryCaps() { return true; }
void GetFileSysPath(char* Path, char const* Name, int) { sprintf_s(Path, MAX_PATH, "DATA_EXTRA/%s", Name); }

struct IRenderPipelineEx
{
    int Programs = 0, Uploads = 0, Targets = 0;
    bool Depth = true;
    std::vector<unsigned long> Faceted;
    int GetSceneDepth(FRPExTexture** Out) { *Out = Depth ? &Texture : nullptr; return GR_OK; }
    int GetExTextureSize(FRPExTexture*, unsigned long*, unsigned long*) { return GR_OK; }
    void DestroyExTexture(FRPExTexture*) {}
    int CreateExRenderTarget(FRPExRenderTargetDesc*, FRPExTexture** Out)
    {
        assert(std::this_thread::get_id() == MainThread);
        ++Targets;
        *Out = &Texture;
        return GR_OK;
    }
    int CreateExProgram(int, char const*, char const*, char const*, FRPExProgram** Out)
    {
        assert(std::this_thread::get_id() == MainThread);
        ++Programs;
        *Out = &Program;
        return GR_OK;
    }
    int CreateExVolumeTexture(int Size, int, int, int, unsigned long* Data, FRPExTexture** Out)
    {
        assert(std::this_thread::get_id() == MainThread);
        if (Size == 128) Faceted.assign(Data, Data + Size * Size * Size);
        ++Uploads;
        *Out = &Texture;
        return GR_OK;
    }
} Device;
int Fog = 0, Rays = 0;
void PrepareObjectFade() { ++Fog; }
namespace RenderEx
{
    IRenderPipelineEx* GetPipelineEx() { return &Device; }
    int GetExtraData() { return 0; }
    bool IsAvailable() { return true; }
    void PrepareNebulaSunRays() { ++Rays; }
}
#include "preload.inl"

void Load(char const* Label, bool ExpectBake)
{
    using namespace std::chrono;
    auto Start = steady_clock::now();
    int Uploads = Device.Uploads;
    auto Pending = NebulaVolume::PrepareSystem();
    assert(Pending.valid() == ExpectBake);
    auto Ready = steady_clock::now();
    if (ExpectBake) assert(Device.Uploads == Uploads);
    NebulaVolume::FinishSystemPreparation(Pending);
    assert(!Pending.valid());
    printf("%s: started in %.2f ms, complete in %.2f ms, programs=%d uploads=%d targets=%d\n",
        Label, duration<double, std::milli>(Ready - Start).count(),
        duration<double, std::milli>(steady_clock::now() - Start).count(), Device.Programs, Device.Uploads, Device.Targets);
}

int main()
{
    Field Normal, Disabled, Ice, Badlands, Banks;
    Load("empty system", false);
    Disabled.Settings.Enabled = 0;
    GNebulae = {{&Disabled}, {&Normal, false}};
    Load("retail and disabled", false);
    GNebulae = {{&Normal}};
    Device.Depth = false;
    Load("missing depth", false);
    Device.Depth = true;
    GSettings.Enabled = 0;
    NebulaVolume::PrepareApproach();
    assert(!GApproachNoise.valid());
    Load("off", false);
    assert(!Workers && !Device.Programs && !Device.Uploads && !Device.Targets && !Fog && !Rays);

    GSettings.Enabled = 1;
    NebulaVolume::PrepareApproach();
    NebulaVolume::PrepareApproach();
    assert(GApproachNoise.valid());
    GNebulae.clear();
    Load("cancelled approach", false);
    GNebulae = {{&Normal}};
    Load("airlock", true);
    assert(!GApproachNoise.valid());
    assert(GFourShadowProgram.Program && GCompositeProgram && GRaymarchProgram);
    assert(Workers == 1 && Device.Uploads == 1 && Device.Targets == 1 && Fog == 1 && !Rays);
    Load("revisit", false);
    assert(Device.Programs == 3 && Device.Uploads == 1 && Device.Targets == 1);
    Ice.Settings.FacetedClouds = 1;
    GNebulae = {{&Ice}, {&Ice}};
    Load("ice after normal", true);
    assert(GFacetedProgram && GFacetedNoiseVolume && Device.Uploads == 2 && Device.Programs == 4);
    NebulaVolume::FNoiseData Reference;
    GenerateNoise(&Reference.Base, Reference.Histogram);
    NebulaFacetedNoise::Generate(Reference.Base, &Reference.Faceted);
    assert(GNoiseTexels == Reference.Base && !memcmp(GBaseHistogram, Reference.Histogram, sizeof GBaseHistogram));
    assert(Device.Faceted == Reference.Faceted && GbFacetedHistogramValid && GbBaseHistogramValid);

    Badlands.Settings.BadlandsClouds = 1;
    Badlands.Settings.SunShaftStrength = .5f;
    Banks.Settings.BankClouds = 1;
    Banks.Settings.ResolutionScale = .7f;
    GNebulae = {{&Badlands}, {&Banks}, {&Badlands}};
    Load("Badlands and Generic", false);
    assert(GBadlandsProgram && GBadlandsFourShadowProgram.Program && GBadlandsVolume && GBankProgram && Rays == 1);
    Load("revisit both", false);
    assert(Workers == 2 && !Fallbacks && Device.Uploads == 3 && Device.Programs == 7 && Device.Targets == 1);

    GNoiseVolume = GFacetedNoiseVolume = nullptr;
    GNoiseTexels.clear();
    GNebulae = {{&Ice}};
    Load("cold ice", true);
    assert(Workers == 3 && Device.Uploads == 5 && !Fallbacks && Device.Faceted == Reference.Faceted);
    GNoiseVolume = nullptr;
    GNoiseTexels.clear();
    auto Failed = std::async(std::launch::deferred, []() -> NebulaVolume::FNoiseData { throw std::bad_alloc(); });
    NebulaVolume::FinishSystemPreparation(Failed);
    assert(!GNoiseVolume && EnsureNoise(&Device, false, nullptr) && GNoiseTexels == Reference.Base && Fallbacks == 1);
    puts("PASS: async and synchronous fields match, warm reuse, main-thread uploads, failure fallback");
}
