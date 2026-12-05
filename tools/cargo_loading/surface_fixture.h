#pragma once
#include <cassert>
#include <cstdio>
#include <cstring>

// Rendering policy fixture: object/engine boundaries only. The eligibility
// function and caster-kind list are taken from the production scene renderer.
enum class EClientGameobjKind { Loot = 7 };
namespace Archetype {
enum AClassType { AClassCargoPod, AClassLootCrate, AClassShip };
struct ICliObj { char const* envmap; };
inline char const* CliObjEnvmapMaterial(ICliObj* companion) { return companion->envmap; }
struct Root {
    AClassType kind;
    ICliObj* Companion = nullptr;
    AClassType get_class_type() const { return kind; }
};
}
struct CObject {
    enum Class { ClassLoot = 0x803, ClassShip = 0x303, ClassEquipmentObj = 0x5 };
    Class ObjectClass;
    Archetype::Root* arch = nullptr;
    Archetype::Root* get_archetype() { return arch; }
};
struct CLoot : CObject { Archetype::Root* source = nullptr; };
namespace CargoLoading {
inline Archetype::Root* SourceArchetype(CLoot const* object) { return object->source; }
}
struct CEqObj : CObject { float CloakPercent = 0; };
struct FClientGameobj {
    int ManagerKind = 7;
    CObject* Object = nullptr;
    unsigned type = 0;
    float opacity = 1;
    bool procedural = false;
    void get_type(unsigned& value) const { value = type; }
};
inline bool ProceduralAsteroidClientPhysical(FClientGameobj* go) { return go->procedural; }
namespace ServerAsteroidFade {
inline float Opacity(FClientGameobj* go) { return go->opacity; }
}
