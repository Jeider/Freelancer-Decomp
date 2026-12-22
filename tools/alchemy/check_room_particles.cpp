// Standalone regression for the Bismarck Cityscape traffic engine effect.
#include "DALib.h"
#include "alchemy.h"
#include "lights_camera.h"
#include "readfile.h"
#include "vis_effect_arch.h"

#include <cassert>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <string>
#include <vector>

// Use the real room particle holder. Stop at the visibility test, before GPU submission.
int GetGameOption(int) { return 1; }
bool MiscUtilSphereInView(ICamera*, float const*, float) { return false; }
FVisEffectArch::~FVisEffectArch() = default;
bool VisEffectArchAddRef(FVisEffectArch* vis) { return ++vis->RefCount == 1; }
bool VisEffectArchRelease(FVisEffectArch* vis) { return --vis->RefCount == 0; }
static void __cdecl IgnoreLog(int, char const*, ...) {}

static IFileSystem* OpenAsset(char const* path)
{
    FFileSystemAggDesc desc = {};
    desc.Size = sizeof(desc);
    desc.ComponentName = "FileSystem";
    desc.DataPath = path;
    desc.Field10 = GENERIC_READ;
    desc.Field14 = FILE_SHARE_READ;
    desc.Field1C = OPEN_EXISTING;
    desc.Field20 = 0x08000080;
    desc.Field30 = 0xffffffff;
    IFileSystem* file = nullptr;
    assert(DALib::Data->CreateInstance((AGGDESC*)&desc, (void**)&file) == GR_OK);
    return file;
}

static void LoadAle(char const* path)
{
    IFileSystem* file = OpenAsset(path);
    assert(DALib::Alchemy->LoadNodeLibrary(file) == GR_OK);
    assert(DALib::FxEffectLibrary->LoadAle(file) == GR_OK);
    file->Release();
}

static void Tick(FLightsCameraParticles& particles)
{
    float dt = 0.016f;
    void* delta;
    memcpy(&delta, &dt, sizeof(dt));
    particles.Effect->Slot7(delta);
    particles.Effect->Slot8(delta);
    particles.Draw(nullptr);
}

static void CheckEffect(char const* name, bool legacy)
{
    FVisEffectArch vis;
    vis.Nickname = name;
    vis.EffectCrc = DALib::Alchemy->HashNodeName(name);
    IFxEffectArchetype* arch = nullptr;
    assert(DALib::FxEffectLibrary->FindByHash(vis.EffectCrc, &arch) == GR_OK);
    unsigned long count = arch->GetRec16Count();
    FAleRec16 root = {};
    arch->GetRec16(0, &root);
    printf("%s nodes=%lu flag=%lu root=%08lx\n", name, count, root.A, root.B);
    if (strcmp(name, "gf_rh_smallengine01_fire") == 0)
    {
        assert(count == 9 && root.A == 0 && root.B == 0xee223b51 && root.C == 0x8000);
        assert(arch->GetRec8Count() == 4);
    }

    FLightsCameraParticles particles = {};
    for (int pass = 0; pass < 100; ++pass)
    {
        bool created = particles.Create(&vis);
        if (legacy)
        {
            // Same state as the dump. Do not dereference the missing first node.
            assert(!created && particles.Effect && !particles.Vis && vis.RefCount == 0);
            void* node = nullptr;
            assert(particles.Effect->Slot10((void*)root.D, &node) != GR_OK);
            particles.Effect->Release();
            printf("REPRO failed creation left a drawable effect without its root\n");
            arch->Release();
            return;
        }
        assert(created && particles.Effect && particles.Vis == &vis && vis.RefCount == 1);
        IFxEffect* effect = particles.Effect;
        for (unsigned long i = 0; i < count; ++i)
        {
            FAleRec16 record = {};
            arch->GetRec16(i, &record);
            void* node = nullptr;
            assert(effect->Slot10((void*)record.D, &node) == GR_OK && node);
        }
        float matrix[] = {1,0,0, 0,1,0, 0,0,1, 153.67f,132.53f,float(pass)};
        assert(effect->Slot3((void*)1, matrix) == GR_OK);
        float* local = nullptr;
        assert(effect->Slot4((void*)1, &local) == GR_OK && local);
        assert(memcmp(local, matrix, sizeof(matrix)) == 0);
        particles.Draw(nullptr);
        Tick(particles);
        particles.Destroy();
        assert(!particles.Effect && !particles.Vis && vis.RefCount == 0);
    }
    FAleRec16 after = {};
    arch->GetRec16(0, &after);
    assert(memcmp(&root, &after, sizeof(root)) == 0);
    arch->Release();
    printf("PASS %s 100 create/update/draw/destroy cycles\n", name);
}

static void CheckTraffic()
{
    // Replay the particle cues only. Positions stand in for the moving hardpoints.
    struct Cue
    {
        int start, end;
        std::string name;
        FVisEffectArch vis;
        FLightsCameraParticles particles = {};
    };
    std::ifstream traffic("traffic.txt");
    std::string scene;
    int duration, count;
    assert(traffic);
    while (traffic >> scene >> duration >> count)
    {
        std::vector<Cue> cues(count);
        for (auto& cue : cues)
        {
            assert(traffic >> cue.start >> cue.end >> cue.name);
            cue.vis.Nickname = cue.name.c_str();
            cue.vis.EffectCrc = DALib::Alchemy->HashNodeName(cue.vis.Nickname);
        }
        int starts = 0;
        for (int ms = 0; ms < duration; ms += 16)
        {
            for (auto& cue : cues)
            {
                if (ms < cue.start)
                    continue;
                if (ms >= cue.end)
                {
                    if (cue.particles.Effect)
                        cue.particles.Destroy();
                    continue;
                }
                if (!cue.particles.Effect)
                {
                    assert(cue.particles.Create(&cue.vis));
                    ++starts;
                }
                float matrix[] = {1,0,0, 0,1,0, 0,0,1, 150,132,ms * 0.01f};
                cue.particles.Effect->Slot3((void*)1, matrix);
                Tick(cue.particles);
            }
        }
        for (auto& cue : cues)
        {
            cue.particles.Destroy();
            assert(!cue.particles.Effect && !cue.particles.Vis && cue.vis.RefCount == 0);
        }
        assert(starts == count);
        printf("PASS %s %d particle cues\n", scene.c_str(), starts);
    }
}

static void CheckFailures()
{
    FVisEffectArch vis;
    FLightsCameraParticles particles = {};
    vis.Nickname = "missing_effect";
    vis.EffectCrc = DALib::Alchemy->HashNodeName(vis.Nickname);
    assert(!particles.Create(&vis));
    assert(!particles.Effect && !particles.Vis && vis.RefCount == 0);
    particles.Draw(nullptr);
    particles.Destroy();

    AGGDESC desc = {8, "FxEffectArchetype"};
    IFxEffectArchetype* empty = nullptr;
    assert(DALib::Dacom->CreateInstance(&desc, (void**)&empty) == GR_OK);
    vis.Nickname = "empty_test_effect";
    empty->SetName(vis.Nickname);
    assert(DALib::FxEffectLibrary->InsertArchetype(empty, &vis.EffectCrc) == GR_OK);
    empty->Release();
    assert(!particles.Create(&vis));
    assert(!particles.Effect && !particles.Vis && vis.RefCount == 0);
    particles.Draw(nullptr);
    particles.Destroy();

    // Drop the last appearance from the test process only. Creation must unwind
    // all eight earlier nodes and the reference to the original archetype.
    vis.Nickname = "gf_rh_smallengine01_fire";
    vis.EffectCrc = DALib::Alchemy->HashNodeName(vis.Nickname);
    IFxEffectArchetype* arch = nullptr;
    assert(DALib::FxEffectLibrary->FindByHash(vis.EffectCrc, &arch) == GR_OK);
    FAleRec16 last = {};
    arch->GetRec16(8, &last);
    assert(DALib::Alchemy->NodeLibSlot7(last.B) == GR_OK);
    unsigned long refs = arch->AddRef();
    for (int i = 0; i < 100; ++i)
    {
        assert(!particles.Create(&vis));
        assert(!particles.Effect && !particles.Vis && vis.RefCount == 0);
        particles.Draw(nullptr);
        particles.Destroy();
    }
    assert(arch->Release() == refs - 1);
    arch->Release();
    printf("PASS missing effect, empty effect and missing last child\n");
}

#ifdef CHECK_SIMULATION
#include "simulation_fixture.h"
#endif

int main(int argc, char** argv)
{
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    setvbuf(stdout, nullptr, _IONBF, 0);
    FDUMP = IgnoreLog;
    assert(argc >= 6);
    bool legacy = strcmp(argv[4], "legacy") == 0;
    assert(DALib::Startup(nullptr, argv[1]));
    char library[MAX_PATH];
    HMODULE alchemy = GetModuleHandleA("alchemy.dll");
    assert(alchemy && GetModuleFileNameA(alchemy, library, MAX_PATH));
    printf("Alchemy %s\n", library);
    assert(_stricmp(library, argv[3]) == 0);
    assert(DALib::Alchemy && DALib::FxEffectLibrary && DALib::FxRuntime);
    DALib::FxRuntime->BindUnknown(DALib::Alchemy);
    DALib::FxRuntime->BindAlchemy(DALib::Alchemy);
    DALib::FxRuntime->BindEffectLibrary(DALib::FxEffectLibrary);
    DALib::OpenData(argv[2]);
    assert(DALib::Data);
#ifdef CHECK_SIMULATION
    CheckSimulation(argv[4], argv[5]);
#else
    for (int i = 5; i < argc; ++i)
    {
        char path[MAX_PATH];
        sprintf_s(path, "FX\\engines\\%s.ale", argv[i]);
        LoadAle(path);
        CheckEffect(argv[i], legacy);
    }
    if (!legacy)
    {
        CheckTraffic();
        CheckFailures();
        // The second stock library with the same unflagged transform folder.
        LoadAle("FX\\misc\\standardeffects_v2.ale");
        CheckEffect("blackhole", false);
    }
#endif
    DALib::CloseData();
    DALib::Shutdown(nullptr);
}
