// Standalone EngBase playback; only loads the supplied offline CMP.
#include "dacom.h"
#include "dacom_iids.h"
#include "engine/engbase.h"
#include "dalib_core.h"
#include "readfile.h"
#include <cstdio>
#include <cstdlib>
#include <map>
#include <string>

namespace DALib { DALIB_API extern ICOManager* Dacom; DALIB_API extern IFileSystem* Data; }

static void check(bool ok, const char* message) {
    if (!ok) {
        std::fprintf(stderr, "Failed: %s\n", message);
        std::exit(1);
    }
}

using Parts = std::map<std::string, void*>;

static void collect(IEngine* engine, void* part, Parts& parts) {
    FEngineName name = {};
    engine->GetInstanceName(&name, part);
    check(name.Text && parts.emplace(name.Text, part).second, "part");
    void* child = G_InvalidEngineHandle;
    while ((child = engine->GetRelatedInstance(part, 1, child)) != G_InvalidEngineHandle)
        collect(engine, child, parts);
}

static void sample(IEngine* engine, const Parts& parts, int frame) {
    for (auto& pair : parts) {
        auto p = engine->GetInstancePosition(pair.second);
        auto r = engine->GetInstanceOrientation(pair.second);
        std::printf("POSE %d %s %.8g %.8g %.8g", frame, pair.first.c_str(), p[0], p[1], p[2]);
        for (int i = 0; i < 9; ++i) std::printf(" %.8g", r[i]);
        std::printf("\n");
    }
}

static void playback(IEngine* engine, IAnimation2* anim, void* archetype, void* scripts,
                     const char* clip, int frames, int stride, bool reverse) {
    void* root = engine->CreateInstance(archetype, nullptr);
    check(root && root != G_InvalidEngineHandle, "CMP instance");
    engine->UpdateInstance(root, 0, nullptr);
    Parts parts;
    collect(engine, root, parts);
    auto play = anim->PlayScript(scripts, root, clip, nullptr, nullptr);
    check(play != ~0ul, "playback");
    std::printf("SCRIPT %s\n", clip);
    for (int pass = 0; pass <= int(reverse); ++pass) {
        anim->EvalPlayback(play, pass, pass ? -2 : 0, 1, nullptr, AsOpaqueDword(1.f), AsOpaqueDword(1.f), nullptr);
        for (int i = 1; i <= frames; ++i) {
            anim->MixerWalk((unsigned long)root, 1.f / 60);
            engine->UpdateInstance(root, 0, nullptr);
            if (i % stride == 0) sample(engine, parts, (pass ? frames-i : i)/stride);
        }
    }
    anim->DestroyScript(AsOpaqueDword(play));
    engine->DestroyInstance(root);
}

int main(int argc, char** argv) {
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    check(argc == 3, "DACOM config and CMP file required");
    DALib::Dacom = DACOM_Acquire();
    check(DALib::Dacom->SetINIConfig(argv[1], 0) >= 0, "DACOM config");
    DALib::OpenData(".");
    struct Desc { unsigned long size; const char* name; } desc = {8, "Engine"};
    IEngine* engine = nullptr;
    check(DALib::Dacom->CreateInstance((AGGDESC*)&desc, (void**)&engine) >= 0, "Engine");
    check(engine->LoadEngineComponents(nullptr) >= 0, "components");
    engine->SetFilesystem(DALib::Data);
    IFileSystem* fs = nullptr;
    check(engine->CreateFileSystem(argv[2], (void**)&fs, nullptr) >= 0 && fs, "CMP filesystem");
    FEngineName model = {argv[2], DACOM_CRC::GetCRC32(argv[2])};
    void* archetype = engine->CreateArchetypeHandle(&model, fs);
    check(archetype && archetype != G_InvalidEngineHandle, "archetype");
    IAnimation2* anim = nullptr;
    check(engine->QueryInterface(Iids::Animation2, (void**)&anim) >= 0, "Animation2");
    fs->OpenNode("\\");
    void* scripts = anim->OpenScript(fs);
    check(scripts && scripts != G_InvalidEngineHandle, "scripts");
    playback(engine, anim, archetype, scripts, "Sc_port dock open", 200, 2, true);
    playback(engine, anim, archetype, scripts, "Sc_solar_fold", 360, 6, false);
    playback(engine, anim, archetype, scripts, "Sc_solar_unfold", 360, 6, false);
    anim->CloseScript(scripts);
    engine->ReleaseHandle(archetype);
    return 0;
}
