#pragma once
#include "common_exports.h"

class CETractor;
class INI_Reader;
struct CSimple;
class Matrix;
struct Vector;
class Transform;
namespace Archetype { struct Root; struct Equipment; struct Tractor; }

namespace TractorMagnet
{
enum class Mode { Attract, Repel };
struct Settings
{
    float force = 0; // Maximum acceleration in m/s^2; zero disables the skill.
    Mode mode = Mode::Attract;
    float offset[3] = {0, 0, -300}; // Local to HpTractorSource, including its orientation.
    float range = 0; // Zero inherits the tractor's max_length.
    float breakRange = 0; // Distance from the gravity point to the cargo bounds; zero uses max(30, captureRadius).
    float softening = 50;
    float falloff = 0;
    float damping = 2;
    float angularDamping = 1;
    float maxSpeed = 150; // Relative to the moving gravity point.
    float maxMass = 0; // Zero is unrestricted.
    float deadZone = 1;
    float powerUsage = 0; // Energy per second while translating; idle is free.
    unsigned effect = 0;
    float effectScale = 1;
    float effectInterval = .25f;
    float captureRadius = 5; // Manual pickup: distance from the gravity point to the object's bounds.
    float beamOffset[3] = {0, 0, 0}; // Beam origin relative to HpTractorSource, in ship axes.
    float movePowerUsage = 0; // Energy per metre of linear cargo travel.
    float turnSpeed = 90; // Degrees per second.
    float turnAcceleration = 360; // Degrees per second squared.
    float cockpitBeamOffset[3] = {0, 0, 0}; // Independent beam origin for the cockpit camera, in ship axes.
    float turnTorque = 1000000; // Maximum torque; actual IVP inertia determines angular acceleration.
    float turnPower = .001f; // Ship energy per unit of rotational work, including braking.
    unsigned operatingSound = 0;
};
enum class Result { Ready, Disabled, NoTarget, Self, Immovable, DifferentSystem,
                    OutOfRange, TooHeavy, Busy, NoPower, Traveling, Multiplayer };

COMMON_API Settings const& GetSettings(Archetype::Tractor const& arch);
COMMON_API Result CanUse(CETractor const& tractor);
COMMON_API Result CanGrab(CETractor const& tractor, CSimple const* target);
COMMON_API Result Start(CETractor& tractor, CSimple* target);
COMMON_API void Stop(CETractor& tractor);
COMMON_API unsigned GetTarget(CETractor const& tractor);
COMMON_API Transform GetPoint(CETractor const& tractor, bool world);
COMMON_API Vector GetBeamSource(CETractor const& tractor, bool world);
COMMON_API Vector GetBeamSource(CETractor const& tractor, bool world, bool cockpit);
COMMON_API bool GetHeldPose(CETractor const& tractor, Transform& pose, Vector& minimum, Vector& maximum);
COMMON_API bool SetOrientation(CETractor& tractor, Matrix const& orientation);
COMMON_API bool AlignSide(CETractor& tractor);

// Common-owned lifecycle hooks; no fields are added to the native equipment ABI.
bool Read(Archetype::Tractor const& arch, INI_Reader& reader);
void Forget(Archetype::Root const* arch);
void Copy(Archetype::Equipment const& target, Archetype::Equipment const& source);
void Update(CETractor& tractor);
}
