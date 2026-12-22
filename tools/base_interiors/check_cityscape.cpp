// Standalone check of the room projection using the installed room INIs and Thorn sets.
#include "DALib.h"
#include "common_goods.h"
#include "common_misc.h"
#include "common_text.h"
#include "globals.h"
#include "readfile.h"
#include "room_camera.h"
#include "widescreen.h"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>

unsigned G_RenderSurfaceWidth;
unsigned G_RenderSurfaceHeight;

#include "cityscape.inc"

static void __cdecl IgnoreLog(int, char const*, ...) {}

static void CheckView(RoomData const& room, int width, int height, bool city)
{
    G_RenderSurfaceWidth = width;
    G_RenderSurfaceHeight = height;
    FRoomCamera* camera = RoomCameraCreate();
    RoomCameraInfo const& info = room.Camera;
    float const original = info.Fov;
    InstallRoomDataCamera(camera, room);

    double scale = 1.0;
#ifdef FREELANCER_WIDESCREEN_SUPPORT
    if (width * 3 > height * 4)
        scale = (width * 3.0) / (height * 4.0);
#endif
    float const target = RoomCameraTargetFov(camera, room, info);
    if (city && scale > 1.0)
        assert(target < original);
    else
        assert(target == original);
    assert(fabs(camera->GetHalfFovXDeg() - target) < 0.0001);
    double const tanX = tan(original * 0.017453292519943295) * (city ? 1.0 : scale);
    double const tanY = tanX * height / width;
    assert(fabs(camera->TanHalfFovX - tanX) < 0.000001);
    assert(fabs(camera->TanHalfFovY - tanY) < 0.000001);
    if (city && height == 768)
    {
        // Supply the actual projection and basis for offline geometry comparisons.
        printf("VIEW %s %d %.9g %.9g %.9g %.9g", room.File, width, camera->TanHalfFovX,
               camera->TanHalfFovY, camera->ZNear, camera->ZFar);
        for (float v : camera->Pos)
            printf(" %.9g", v);
        for (float v : camera->Orient)
            printf(" %.9g", v);
        RoomCameraSetHalfFovX(camera, original);
        printf(" %.9g %.9g\n", camera->TanHalfFovX, camera->TanHalfFovY);
        RoomCameraSetHalfFovX(camera, target);
        RoomCameraSetZNear(camera, info.NearPlane);
    }

    // Test actual clipping and screen edges with the camera's native orientation.
    float const distance = 100.f + info.NearPlane;
    float const radius = 0.003f * distance;
    for (int side : {-1, 1})
    {
        float point[] = {float(side * tanX * distance * 0.97), 0, -distance};
        assert(camera->ClassifySphere(point, radius) == 4);
        point[0] = float(side * tanX * distance * 1.03);
        assert(camera->ClassifySphere(point, radius) == 1);
        float x, y, depth, world[3];
        for (int i = 0; i < 3; ++i)
            world[i] = float(camera->Pos[i] + distance * (side * tanX * camera->Orient[i*3] - camera->Orient[i*3+2]));
        assert(camera->Project(&x, &y, &depth, world));
        assert(fabs(x - (side == 1 ? width-1 : 0)) < 0.05);
        assert(fabs(y - (height-1)*0.5) < 0.05);
    }

    // Named room transitions use a separate record. The script and walk cameras
    // save the current angle, set their own angle and restore the saved one.
    for (RoomCameraInfo const* other : room.Cameras)
    {
        float const angle = RoomCameraTargetFov(camera, room, *other);
        if (_stricmp(other->Name, info.Name) == 0)
            assert(angle == target);
        else
            assert(angle == other->Fov);
    }
    float const saved = camera->GetHalfFovXDeg();
    RoomCameraSetHalfFovX(camera, 35.f);
    assert(fabs(camera->TanHalfFovX - tan(35 * 0.017453292519943295) * scale) < 0.000001);
    RoomCameraSetHalfFovX(camera, saved);
    RoomCameraSetZNear(camera, info.NearPlane);
    assert(fabs(camera->TanHalfFovX - tanX) < 0.000001);
    assert(info.Fov == original);
    camera->Viewport[2] /= 2;
    assert(RoomCameraTargetFov(camera, room, info) == original);
    RoomCameraDestroy(camera);
}

int main(int argc, char** argv)
{
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    setvbuf(stdout, nullptr, _IONBF, 0);
    FDUMP = IgnoreLog;
    DALib::Dacom = DACOM_Acquire();
    assert(DALib::Dacom->SetINIConfig(argv[1], 0) >= 0);
    DALib::OpenData(argv[2]);
    struct Desc { unsigned long size; const char* name; } desc = {8, "Engine"};
    assert(DALib::Dacom->CreateInstance((AGGDESC*)&desc, (void**)&DALib::Engine) >= 0);
    assert(DALib::Engine->LoadEngineComponents(nullptr) >= 0);
    DALib::Engine->SetFilesystem(DALib::Data);
    for (int i = 3; i < argc; i += 4)
    {
        bool const city = strcmp(argv[i+3], "city") == 0;
        RoomData room;
        room.init(1, 2, argv[i+1], argv[i+2]);
        room.load();
        room.fixup(-1);
        assert(room.Camera.Name && room.Camera.Fov > 0);
        if (city)
            assert(!room.Props.empty() && !room.ShipPlacements.empty());
        int const screens[][2] = {{1280,1024}, {1024,768}, {1600,1200}, {1680,1050},
                                  {1366,768}, {1920,1080}, {3440,1440}, {5120,1440}};
        for (auto const& screen : screens)
            CheckView(room, screen[0], screen[1], city);
        printf("PASS %s %s %s %.4f\n", argv[i], room.Nickname, room.Camera.Name, room.Camera.Fov);
        room.unfixup();
    }
}
