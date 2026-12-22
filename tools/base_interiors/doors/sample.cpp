// Read-only capture of installed Thorn scenes and EngBase compound transforms.
#include "dacom.h"
#include "dacom_iids.h"
#include "engine/engbase.h"
#include "dalib_core.h"
#include "readfile.h"
#include "thorn_iface.h"
#include "common_exports.h"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <cstdarg>

namespace DALib {
    DALIB_API extern ICOManager* Dacom;
    DALIB_API extern IFileSystem* Data;
    DALIB_API extern IEngine* Engine;
    DALIB_API extern IAnimation2* Anim;
}

COMMON_API IScriptEngine* __cdecl ThornScriptLoad(char const* path);
COMMON_API void __cdecl ThornScriptDestroy(IScriptEngine** engine);

#ifdef TEST_ROOM_SOUND
void TestRumble(IScriptEngine* thorn, char const* mode);
#endif

static void __cdecl logDump(int level, char const* message, ...)
{
    va_list args;
    va_start(args, message);
    vfprintf(stderr, message, args);
    va_end(args);
}

static void cameraFrame(IScriptEngine* thorn, int time)
{
    int cut = -1, camera = -1, monitor = -1;
    for (unsigned i = 0; i < thorn->Slot14EventCount(); ++i) {
        auto* event = static_cast<FThornEventDesc const*>(thorn->Slot15EventByIndex(i));
        if (event->Type == kThornTypeSetCamera && event->StartMs > cut && event->StartMs <= time) {
            cut = event->StartMs;
            camera = event->SecondaryIndex;
            monitor = event->PrimaryIndex;
        }
    }
    assert(camera >= 0 && monitor >= 0);
    auto* cam = static_cast<FThornEntitySnap const*>(thorn->Slot9Entity(camera));
    auto* screen = static_cast<FThornEntitySnap const*>(thorn->Slot9Entity(monitor));
    assert(cam->Type == kThornEntityCamera && screen->Type == kThornEntityMonitor);
    printf(" %d %.8g", camera, cam->Fovh);
    for (float v : cam->Pos) printf(" %.9g", v);
    for (float v : cam->Orient) printf(" %.9g", v);
    for (float v : screen->Pos) printf(" %.9g", v);
    for (float v : screen->Orient) printf(" %.9g", v);
}

static void scene(char const* path, int step, bool camera)
{
    auto* thorn = ThornScriptLoad(path);
    assert(thorn);
    FThornEntitySnap const* ship = nullptr;
    for (unsigned i = 0; i < thorn->Slot6EntityCount(); ++i) {
        auto* entity = static_cast<FThornEntitySnap const*>(thorn->Slot9Entity(i));
        if (entity->TemplateName && !_stricmp(entity->TemplateName, "PlayerShip")) {
            assert(!ship);
            ship = entity;
        }
    }
    assert(ship);
    int end = thorn->Slot17GetDuration();
    assert(end > 0 && end < 60000 && step > 0);
    thorn->Slot22Start(0);
    int previous = 0;
    for (int time = 0; ; time += step) {
        if (time > end) time = end;
        thorn->Slot26Tick(time - previous);
        printf("%d", time);
        if (camera) cameraFrame(thorn, time);
        for (float v : ship->Orient) printf(" %.9g", v);
        for (float v : ship->Pos) printf(" %.9g", v);
        printf("\n");
        if (time == end) break;
        previous = time;
    }
    thorn->Slot23Stop();
    ThornScriptDestroy(&thorn);
}

#ifdef TEST_ROOM_DOORS
void TestRoomDoors(void* root, void* script, char const* kind, float land, float launch);
void TestPilot(void* root, void* pilot);
#endif

void capture(void* part, int frame)
{
    auto* engine = DALib::Engine;
    FEngineName name = {};
    engine->GetInstanceName(&name, part);
    printf("%d\t%s", frame, name.Text ? name.Text : "");
    float const* matrix = engine->GetInstanceTransform(part);
    for (int i = 0; i < 12; ++i) printf("\t%.9g", matrix[i]);
    printf("\n");
    void* child = G_InvalidEngineHandle;
    while ((child = engine->GetRelatedInstance(part, 1, child)) != G_InvalidEngineHandle)
        capture(child, frame);
}

static void* loadModel(char const* path)
{
    auto* engine = DALib::Engine;
    IFileSystem* fs = nullptr;
    assert(engine->CreateFileSystem(path, reinterpret_cast<void**>(&fs), nullptr) >= 0 && fs);
    FEngineName name = {path, DACOM_CRC::GetCRC32(path)};
    void* arch = engine->CreateArchetypeHandle(&name, fs);
    assert(arch && arch != G_InvalidEngineHandle);
    void* root = engine->CreateInstance(arch, nullptr);
    assert(root != G_InvalidEngineHandle);
    engine->ReleaseHandle(arch);
    fs->Release();
    engine->UpdateInstance(root, 0, nullptr);
    return root;
}

static void model(char const* path, char const* library, char const* motion, int steps,
                  float land = 0, float launch = 0)
{
    auto* engine = DALib::Engine;
    auto* anim = DALib::Anim;
    void* root = loadModel(path);
    capture(root, -1);
    if (steps != 0) {
        IFileSystem* fs = nullptr;
        assert(engine->CreateFileSystem(library, reinterpret_cast<void**>(&fs), nullptr) >= 0 && fs);
        fs->OpenNode("\\");
        auto* script = anim->OpenScript(fs);
        assert(script && script != G_InvalidEngineHandle);
        fs->Release();
#ifdef TEST_ROOM_DOORS
        if (steps == -1) {
            TestRoomDoors(root, script, motion, land, launch);
            engine->DestroyInstance(root);
            return;
        }
#endif
        unsigned long id = anim->PlayScript(script, root, motion, nullptr, nullptr);
        assert(id != ~0ul);
        float duration = anim->GetScriptDuration(AsOpaqueDword(id));
        assert(duration > 0);
        printf("duration\t%.9g\n", duration);
        anim->EvalPlayback(id, 0, 0, 1, nullptr, AsOpaqueDword(1.f), AsOpaqueDword(1.f), nullptr);
        for (int i = 0; i <= steps; ++i) {
            anim->MixerWalk(reinterpret_cast<unsigned long>(root), i ? duration / steps : 0);
            engine->UpdateInstance(root, 0, nullptr);
            capture(root, i);
        }
        for (int i = 0; i < 10; ++i) {
            anim->MixerWalk(reinterpret_cast<unsigned long>(root), 0.1f);
            engine->UpdateInstance(root, 0, nullptr);
        }
        capture(root, steps + 1);
        anim->DestroyScript(AsOpaqueDword(id));
        anim->CloseScript(script);
    }
    engine->DestroyInstance(root);
}

int main(int argc, char** argv)
{
    assert(argc == 5 || argc == 7);
    FDUMP = logDump;
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    DALib::Dacom = DACOM_Acquire();
    assert(DALib::Dacom->SetINIConfig(argv[1], 0) >= 0);
    DALib::OpenData(".");
    struct Desc { unsigned long size; const char* name; } desc = {8, "Engine"};
    assert(DALib::Dacom->CreateInstance((AGGDESC*)&desc, (void**)&DALib::Engine) >= 0);
    assert(DALib::Engine->LoadEngineComponents(nullptr) >= 0);
    assert(DALib::Engine->QueryInterface(Iids::Animation2, (void**)&DALib::Anim) >= 0);
    DALib::Engine->SetFilesystem(DALib::Data);
#ifdef TEST_ROOM_SOUND
    if (!strcmp(argv[2], "sound")) {
        auto* thorn = ThornScriptLoad(argv[3]);
        assert(thorn);
        TestRumble(thorn, argv[4]);
        ThornScriptDestroy(&thorn);
        return 0;
    }
#endif
#ifdef TEST_ROOM_DOORS
    if (!strcmp(argv[2], "pilot")) {
        TestPilot(loadModel(argv[3]), loadModel(argv[4]));
        return 0;
    }
    if (!strcmp(argv[2], "doors")) {
        assert(argc == 7);
        model(argv[3], argv[3], argv[4], -1, float(atof(argv[5])), float(atof(argv[6])));
        return 0;
    }
#endif
    if (argc == 5) scene(argv[3], atoi(argv[4]), !strcmp(argv[2], "camera"));
    else model(argv[3], argv[4], argv[5], atoi(argv[6]));
    return 0;
}
