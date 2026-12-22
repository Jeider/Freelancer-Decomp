// Static ship previews with the installed animation engine and lightweight UI controls.
#include "dacom.h"
#include "dacom_iids.h"
#include "engine/engbase.h"
#include "dalib_core.h"
#include "readfile.h"
#include "hud_interface_ids.h"
#include <cassert>
#include <cstdarg>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <array>
#include <map>
#include <string>

namespace DALib {
    DALIB_API extern ICOManager* Dacom;
    DALIB_API extern IFileSystem* Data;
    DALIB_API extern IEngine* Engine;
    DALIB_API extern IAnimation2* Anim;
}

static void __cdecl logDump(int, const char* text, ...)
{
    va_list args;
    va_start(args, text);
    std::vfprintf(stderr, text, args);
    va_end(args);
}

struct WinControl
{
    bool Hidden = false, Selected = false;
    float Offset[3] = {}, Half[3] = {};
    intptr_t SetProperty(int Msg, uintptr_t A, uintptr_t)
    {
        if (Msg == 1) Hidden = A != 0;
        if (Msg == 0xc) Selected = A != 0;
        return 0;
    }
};

struct Holder {void* EngineInstance; long AnimOrArchIndex;};
bool ClientMeshHolderHasInstance(Holder* h) {return h->EngineInstance != G_InvalidEngineHandle;}
void ClientMeshHolderUpdate(Holder* h) {DALib::Engine->UpdateInstance(h->EngineInstance, 0, nullptr);}
void DAEngine_create_filesystem(const char* path, IFileSystem** out, const char*)
{
    assert(DALib::Engine->CreateFileSystem(path, reinterpret_cast<void**>(out), nullptr) >= 0 && *out);
}
void DAEngine_release_filesystem(IFileSystem** fs) {(*fs)->Release(); *fs = nullptr;}

struct ShipViewControl : WinControl
{
    Holder ShipHolder;
    WinControl Buttons[2];
    WinControl* WingFolded = nullptr;
    WinControl* WingExtended = nullptr;
    int Count = 0, Mode = 2;
    unsigned char ViewFlags = 0;
    float ViewOffset[3] = {0.005f, 0.078f, -1.288f};

    WinControl* CreateButtonControl(char const*, char const*, const char*, const char*, const char*,
        const float* pos, const char*, const float* half, int, int, int, int, int tip, int, int command)
    {
        assert(Count < 2 && !command);
        assert(tip == (Count ? HudIds::PreviewWingsExtended : HudIds::PreviewWingsFolded));
        auto& b = Buttons[Count++];
        memcpy(b.Offset, pos, sizeof(b.Offset));
        memcpy(b.Half, half, sizeof(b.Half));
        return &b;
    }
    void CreateWingButtons();
    bool SetWingPose(bool);
    intptr_t SetProperty(int, uintptr_t, uintptr_t);
    void LoadWingPoses(const char* path);
};
#include "wing_methods.inc"

using Pose = std::map<std::string, std::array<float, 12>>;
static void capture(void* part, Pose& out)
{
    auto* engine = DALib::Engine;
    FEngineName name = {};
    engine->GetInstanceName(&name, part);
    auto& matrix = out[name.Text ? name.Text : ""];
    memcpy(matrix.data(), engine->GetInstanceTransform(part), sizeof(matrix));
    for (float v : matrix) assert(std::isfinite(v));
    void* child = G_InvalidEngineHandle;
    while ((child = engine->GetRelatedInstance(part, 1, child)) != G_InvalidEngineHandle)
        capture(child, out);
}

static Pose pose(void* root)
{
    Pose p;
    DALib::Engine->UpdateInstance(root, 0, nullptr);
    capture(root, p);
    return p;
}

static void check(ShipViewControl& view, const char* path, bool animated, bool cached)
{
    fprintf(stderr, "\nLoading %s\n", path);
    auto* e = DALib::Engine;
    auto* a = DALib::Anim;
    IFileSystem* fs = nullptr;
    DAEngine_create_filesystem(path, &fs, nullptr);
    FEngineName name = {path, DACOM_CRC::GetCRC32(path)};
    void* arch = e->CreateArchetypeHandle(&name, fs);
    assert(arch && arch != G_InvalidEngineHandle);
    void* root = e->CreateInstance(arch, nullptr);
    void* other = e->CreateInstance(arch, nullptr);
    assert(root != G_InvalidEngineHandle && other != G_InvalidEngineHandle);
    fs->OpenNode("\\");
    view.ShipHolder = {root, cached ? -1 : reinterpret_cast<long>(a->OpenScript(fs))};
    DAEngine_release_filesystem(&fs);
    auto const initial = pose(other);
    view.LoadWingPoses(path);
    assert(view.WingFolded->Hidden == !animated && view.WingExtended->Hidden == !animated);
    assert(pose(root) == initial);
    if (animated)
    {
        assert(view.WingFolded->Selected && !view.WingExtended->Selected);
        Pose extended;
        for (int i = 0; i < 8; ++i)
        {
            assert(view.SetProperty(0x26, reinterpret_cast<uintptr_t>(view.WingExtended), 0));
            assert(!view.WingFolded->Selected && view.WingExtended->Selected);
            auto const open = pose(root);
            assert(open != initial);
            if (!i) extended = open;
            assert(open == extended);
            a->MixerWalkAll(5.0f);
            assert(pose(root) == open && pose(other) == initial);
            assert(view.SetProperty(0x26, reinterpret_cast<uintptr_t>(view.WingFolded), 0));
            assert(view.WingFolded->Selected && !view.WingExtended->Selected);
            assert(pose(root) == initial);
        }
        // Verify against the endpoint reached by normal playback on an independent instance.
        auto* script = reinterpret_cast<void*>(view.ShipHolder.AnimOrArchIndex);
        unsigned long id = a->PlayScript(script, other, "Sc_launch extend", nullptr, nullptr);
        assert(id != ~0ul);
        float duration = a->GetScriptDuration(AsOpaqueDword(id));
        a->EvalPlayback(id, 0, 0, 1, nullptr, AsOpaqueDword(1.f), AsOpaqueDword(1.f), nullptr);
        a->MixerWalk(reinterpret_cast<unsigned long>(other), duration);
        auto const reference = pose(other);
        for (auto const& [part, m] : extended)
            for (int k = 0; k < 12; ++k)
                assert(fabsf(m[k] - reference.at(part)[k]) < 0.0001f);
        a->DestroyScript(AsOpaqueDword(id));
    }
    if (view.ShipHolder.AnimOrArchIndex != -1)
        a->CloseScript(reinterpret_cast<void*>(view.ShipHolder.AnimOrArchIndex));
    e->DestroyInstance(root);
    e->DestroyInstance(other);
    e->ReleaseHandle(arch);
    printf("PASS %s, %s, %s\n", path, cached ? "cached" : "fresh", animated ? "both endpoints" : "hidden");
}

int main(int argc, char** argv)
{
    FDUMP = logDump;
    setvbuf(stdout, nullptr, _IONBF, 0);
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    assert(argc >= 4 && argc % 2 == 0);
    DALib::Dacom = DACOM_Acquire();
    assert(DALib::Dacom->SetINIConfig(argv[1], 0) >= 0);
    DALib::OpenData(".");
    struct Desc { unsigned long size; const char* name; } desc = {8, "Engine"};
    assert(DALib::Dacom->CreateInstance((AGGDESC*)&desc, (void**)&DALib::Engine) >= 0);
    assert(DALib::Engine->LoadEngineComponents(nullptr) >= 0);
    assert(DALib::Engine->QueryInterface(Iids::Animation2, (void**)&DALib::Anim) >= 0);
    DALib::Engine->SetFilesystem(DALib::Data);
    ShipViewControl view;
    view.CreateWingButtons();
    for (auto const& b : view.Buttons)
    {
        assert(b.Hidden);
        // The inner bezel is 143 px to the right of centre and 245 px up
        // at 768p. Reserve the middle 140 px for the ship name.
        float const scale = 1000.0f / -b.Offset[2];
        assert((b.Offset[0] - view.ViewOffset[0] - b.Half[0]) * scale > 70);
        assert((b.Offset[0] - view.ViewOffset[0] + b.Half[0]) * scale < 143);
        assert((b.Offset[1] + b.Half[1]) * scale < 245);
        assert(b.Offset[1] - b.Half[1] > view.ViewOffset[1] + 0.162f);
        assert(b.Offset[1] - b.Half[1] > 0.33f - 0.07f + 0.015f);
    }
    assert(view.WingFolded->Offset[0] + view.WingFolded->Half[0] <
           view.WingExtended->Offset[0] - view.WingExtended->Half[0]);
    for (bool cached : {false, true})
        for (int i = 2; i < argc; i += 2)
            check(view, argv[i], std::strcmp(argv[i + 1], "animated") == 0, cached);
}
