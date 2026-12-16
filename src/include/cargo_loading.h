#pragma once
#include "common_cobject.h"
#include <string>
#include <vector>

class INI_Reader;

// SP prototype. Extra state lives outside native object layouts.
namespace CargoLoading {
struct MountPoint {
    std::string hardpoint;
    Vector approach{0, 1, 0};
    float entryDistance = -1; // Negative: clear the hull; otherwise offset from the seated pose.
};
struct CarrierSettings {
    unsigned boardingShip=0, boardingSolar=0, loadout=0, trailer=0;
    std::vector<MountPoint> mounts;
};
// Opt-in archetype data; ordinary ships and service CargoPods are unchanged.
COMMON_API CarrierSettings const& Settings(unsigned archetype);
COMMON_API bool IsTransport(CObject const* object);
bool ReadSettings(unsigned archetype, INI_Reader& reader);
struct Pod {
    unsigned short equipment = 0, contents = 0;
    Archetype::CargoPod* shell = nullptr;
    Archetype::Equipment* commodity = nullptr;
    CacheString hardpoint = {};
    unsigned count = 0;
    float shellHealth = 0, contentsHealth = 0;
    bool mission = false;
    Transform pose;
    Vector minimum, maximum, velocity;
};
COMMON_API bool ReadPod(CEqObj* source, unsigned short equipment, Pod& result);
COMMON_API bool FindPod(CEqObj* source, Vector const& point, float radius, Pod& result);
// The free replacement must already exist. Failure leaves the source untouched.
COMMON_API bool ReleasePod(CEqObj* source, Pod const& pod, CLoot* replacement);
// Only for resetting this transient test stand, after all transferred copies are removed.
COMMON_API bool RestorePod(CEqObj* source, Pod const& pod);
// Mission-controlled replacement/removal, without damage or automatic loot.
COMMON_API bool ReplacePod(CEqObj* source, Pod const& original, Pod const* replacement);
COMMON_API bool ReturnBlocked(CSimple const* object);
COMMON_API void RestoreLoose(CLoot* object, Archetype::Root* appearance, CEqObj* returnCarrier);
COMMON_API bool HoldShip(CShip* ship, Transform const& pose);
struct Slot {
    Transform seated, entry;
    Vector halfExtents, velocity;
    CObject* body = nullptr;
};
COMMON_API void Prepare(unsigned id, float mass);
COMMON_API float SpawnMass(unsigned id, float fallback);
COMMON_API bool Bind(CLoot* object);
COMMON_API bool Managed(CSimple const* object);
// Detached shells retain the carrier's appearance until mounted elsewhere.
COMMON_API Archetype::Root* SourceArchetype(CSimple const* object);
COMMON_API bool Installing(CSimple const* object);
COMMON_API void SetInstalling(CLoot* object, bool value);
// Kinematic installation: clear current AND queued motion before placing the body.
COMMON_API bool MoveInstalling(CLoot* object, Transform const& pose);
// Re-arm return to the source carrier only after clearing its acceptance zones.
COMMON_API void UpdateReturnBlocks(float height, float clearance);
COMMON_API void Forget(unsigned id);
COMMON_API void Clear();
COMMON_API bool Pose(CObject const* object, Transform& result);
COMMON_API bool BlocksExit(CObject const* object, Vector const& position, float radius);
COMMON_API bool GetSlot(CShip* carrier, unsigned index, CLoot* cargo, float height, Slot& result);
COMMON_API bool GetSlot(CEqObj* carrier, unsigned index, CLoot* cargo, float height, Slot& result);
// Commits the shell AND contents, verifies the native connection and rolls back
// both on failure. The caller removes the loose object only after success.
COMMON_API bool Mount(CShip* carrier, unsigned index, CLoot* cargo,
                      unsigned short podId, unsigned short contentsId);
COMMON_API bool Mount(CEqObj* carrier, unsigned index, CLoot* cargo,
                      unsigned short podId, unsigned short contentsId);
}
