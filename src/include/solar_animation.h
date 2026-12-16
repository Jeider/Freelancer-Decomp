#pragma once
#include "common_exports.h"
class INI_Reader;
class CSolar;
namespace Archetype { struct Root; }

// Optional ACTIVATEOBJECT extension. Native boolean activation packets are unchanged.
struct SolarAnimationCommand
{
    char Name[96]{};
    float Time = 0;
    unsigned Reverse = 0;
    unsigned Sound = 0;
    unsigned Serial = 0;
};
static_assert(sizeof(SolarAnimationCommand) == 112, "animation wire extension");

namespace SolarAnimation
{
struct StarterConfig
{
    bool Enabled = false;
    unsigned Effect = 0, Sound = 0;
    char Fuse[96]{};
    unsigned GrabSound = 0, MountSound = 0, RemoveSound = 0;
    float Scale = 1;
    float ArrowRadius = 3, CaptureRadius = 20, ReceiveRadius = 20;
};
COMMON_API bool GetStarterConfig(Archetype::Root const*, StarterConfig&);
COMMON_API bool SetStarterAngle(CSolar*, float radians);
COMMON_API void ReleaseStarter(CSolar*);
struct RingConfig
{
    bool Physical = false;
    char Left[96]{}, Right[96]{};
};
COMMON_API bool GetRingConfig(Archetype::Root const*, RingConfig&);
struct Config
{
    bool Enabled = false;
    float Radius = 800, ReleaseRadius = 1100, CloseDelay = 3;
    char Open[96]{}, Close[96]{};
    unsigned OpenSound = 0, CloseSound = 0;
};
COMMON_API bool Read(Archetype::Root const*, INI_Reader&);
COMMON_API void Copy(Archetype::Root const*, Archetype::Root const*);
COMMON_API void ForgetDefinition(Archetype::Root const*);
COMMON_API bool GetConfig(Archetype::Root const*, Config&);
COMMON_API float Duration(CSolar const*, char const*);
COMMON_API bool Play(CSolar*, SolarAnimationCommand const&);
COMMON_API void Initialize(CSolar*);
COMMON_API void Forget(CSolar*);
}
