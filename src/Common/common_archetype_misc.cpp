// Freelancer Decomp: a reimplementation of the Freelancer (2003) game client and engine,
// faithful to the behaviour of the original game.
// This file was reconstructed by reverse engineering the binaries of Freelancer 1.1,
// developed by Digital Anvil.
// Author: Giperion.

// Archetype::Asteroid, DynamicAsteroid, MotorData, Explosion and the explosion map -- split out of
// common_archetype.cpp (retail Archetype.cpp, one TU) in CMN-SPLIT phase B.

#include "common_archetype.h"
#ifdef FREELANCER_MOD_PLUGINS
#include "nomad_plugins.h" // Nomad Legacy Engine mod plugins
#include "common_mod_plugins_api.h"
#include <set>
#endif
#ifdef FREELANCER_ADOXA
#include "common_adoxa.h" // Nomad Legacy Engine adoxa plugins
#include "common_adoxa_api.h"
#include <cstdlib>
#endif
#include "common_archetype_internal.h"

#include "common_cobject.h" // CollisionGroupDesc (get_undamaged_collision_group_list)
#include "common_fuses.h"
#include "common_ini.h"
#include "common_misc.h"
#include "common_phyarch.h"
#include "common_universe.h"
#include "DALib.h"
#include "dacom.h"
#include "readfile.h"

#include <cstddef>
#include <list>
#include <map>
#include <math.h>
#include <memory>
#include <stdlib.h>
#include <string.h>
#include <vector>

#ifdef FREELANCER_MOD_PLUGINS
namespace Archetype
{
    struct Explosion;
}
std::set<Archetype::Explosion const*>& ModForcedEnergyExplosions();
#endif

namespace Archetype
{
    std::map<unsigned, Explosion> GExplosionDb;

    Asteroid::Asteroid(ICliObj* InCompanion)
        : Root(InCompanion)
        , DetectRadius(25.0f)
        , ExplosionOffset(0.0f)
        , RechargeTime(1000.0f)
    {
        ObjectType = 0x20000000;
    }

    bool Asteroid::read(INI_Reader& Reader)
    {
        // No "inherit" case: LoadAsteroids handles that key before calling read() (062fa2c0).
        if (Root::read(Reader))
            return true;

        if (Reader.is_value("detect_radius"))
        {
            DetectRadius = Reader.get_value_float(0);
            return true;
        }

        if (Reader.is_value("explosion_offset"))
        {
            ExplosionOffset = Reader.get_value_float(0);
            return true;
        }

        if (Reader.is_value("recharge_time"))
        {
            RechargeTime = Reader.get_value_float(0);
            return true;
        }

        return false;
    }

    AClassType Asteroid::get_class_type() const
    {
        // Common.dll.c 0xfd90 (Archetype::Asteroid::get_class_type): return 4.
        return AClassAsteroid;
    }

    DynamicAsteroid::DynamicAsteroid(ICliObj* InCompanion)
        : Root(InCompanion)
    {
        ObjectType = 0x40000000;
    }

    // Common.dll.txt 0x062fa0b0-0x062fa0bf: Root::read(Reader), result normalised with SETNZ.
    bool DynamicAsteroid::read(INI_Reader& Reader)
    {
        return Root::read(Reader) != false;
    }

    AClassType DynamicAsteroid::get_class_type() const
    {
        // Common.dll.c 0xfe80 (Archetype::DynamicAsteroid::get_class_type): return 5.
        return AClassDynamicAsteroid;
    }

    MotorData::MotorData()
        : VtableUnused(0)
        , Delay(0.0f)
        , Accel(15.0f)
        , Lifetime(1.5f)
    {
        Nickname.clear();
    }

    void MotorData::redefine(MotorData const& Other)
    {
        // Retail vtable 063a1ecc slot 1 = 062f7ba0 (left undisassembled by Ghidra; decoded from
        // the raw bytes): for accel (+0x0c), lifetime (+0x10) and delay (+0x08) in that order,
        // `FLD Other; FCOMP this; FNSTSW; TEST AH,0x44; JNP skip` -- equal skips, unequal or
        // unordered copies the dword. The nickname is not touched. RET 4.
        if (Other.Accel != Accel)
            Accel = Other.Accel;
        if (Other.Lifetime != Lifetime)
            Lifetime = Other.Lifetime;
        if (Other.Delay != Delay)
            Delay = Other.Delay;
    }

    bool MotorData::read(INI_Reader& Reader)
    {
        // Retail 062f7b00..062f7b99. "nickname" uses the no-argument get_value_string
        // (062f7b1a -> 06310b70, the whole value).
        if (Reader.is_value("nickname"))
        {
            Nickname.Id = CreateID(Reader.get_value_string());
            return true;
        }

        if (Reader.is_value("accel"))
        {
            Accel = Reader.get_value_float(0);
            return true;
        }

        if (Reader.is_value("lifetime"))
        {
            Lifetime = Reader.get_value_float(0);
            return true;
        }

        if (Reader.is_value("delay"))
        {
            Delay = Reader.get_value_float(0);
            return true;
        }

        return false;
    }

    // Common.dll.txt 0x0630b730-0x0630b7b2: Nickname = *InNickname; Radius, Impulse,
    // HullDamage, EnergyDamage = 0; Process = 1; Lifetime = 0; LifetimeMax = 10000.0f; empty
    // effect list; NumChildPieces = 0; DebrisImpulse = 5.0f; InnardsDebrisStartTime = -1.0f;
    // InnardsDebrisNum/Radius = 0; both vectors empty -- exactly reset()'s values.
    Explosion::Explosion(ID_String const& InNickname)
        : Nickname(InNickname)
    {
        reset();
    }

    void Explosion::reset()
    {
        Radius = 0.0f;
        Impulse = 0.0f;
        HullDamage = 0.0f;
        EnergyDamage = 0.0f;
        Process = 1;
        Lifetime = 0.0f;
        LifetimeMax = 10000.0f;
        Effects.clear();
        NumChildPieces = 0;
        DebrisImpulse = 5.0f;
        InnardsDebrisStartTime = -1.0f;
        InnardsDebrisNum = 0.0f;
        InnardsDebrisRadius = 0.0f;
        InnardsDebrisObjects.clear();
        DebrisTypes.clear();
    }

    bool Explosion::read(INI_Reader& Reader)
    {
        if (Reader.is_value("radius"))
        {
            Radius = Reader.get_value_float(0);
            return true;
        }
        if (Reader.is_value("impulse"))
        {
            Impulse = Reader.get_value_float(0);
            return true;
        }
        if (Reader.is_value("hull_damage"))
        {
            HullDamage = Reader.get_value_float(0);
            return true;
        }
        if (Reader.is_value("energy_damage"))
        {
            EnergyDamage = Reader.get_value_float(0);
            return true;
        }
        if (Reader.is_value("lifetime"))
        {
            Lifetime = Reader.get_value_float(0);
            if (Reader.is_value_empty(1))
                LifetimeMax = Lifetime;
            else
                LifetimeMax = Reader.get_value_float(1);
            return true;
        }
        if (Reader.is_value("effect"))
        {
            FExplosionEffect Effect;
            Effect.Fx.Id = CreateID(Reader.get_value_string(0));
            if (Reader.is_value_empty(1))
                Effect.Strength = -1.0f;
            else
                Effect.Strength = Reader.get_value_float(1);
            Effects.push_back(Effect);
            return true;
        }
        if (Reader.is_value("process"))
        {
            // 0630b94c..0630b99b: the 3-entry table 063ed218 {none 2, shatter 0, disappear 1},
            // DACOM.DLL stricmp, first match stored at +0x14; no match leaves it.
            char const* Text = Reader.get_value_string();
            if (CallDacomStricmp(Text, "none") == 0)
                Process = 2;
            else if (CallDacomStricmp(Text, "shatter") == 0)
                Process = 0;
            else if (CallDacomStricmp(Text, "disappear") == 0)
                Process = 1;
            return true;
        }
        if (Reader.is_value("debris_type"))
        {
            FExplosionDebrisType Debris;
            Debris.Debris.Id = CreateID(Reader.get_value_string(0));
            Debris.Count = 0.0f;
            if (!Reader.is_value_empty(1))
                Debris.Count = (float)Reader.get_value_int(1);
            DebrisTypes.push_back(Debris);
            return true;
        }
        if (Reader.is_value("num_child_pieces"))
        {
            // 0630ba34: ftol on the unrounded get_value_float result (value_num = same read).
            NumChildPieces = (int)Reader.value_num(0);
            return true;
        }
        if (Reader.is_value("debris_impulse"))
        {
            DebrisImpulse = Reader.get_value_float(0);
            return true;
        }
        if (Reader.is_value("innards_debris_object"))
        {
            InnardsDebrisObjects.push_back(CreateID(Reader.get_value_string()));
            return true;
        }
        if (Reader.is_value("innards_debris_radius"))
        {
            InnardsDebrisRadius = Reader.get_value_float(0);
            return true;
        }
        if (Reader.is_value("innards_debris_start_time"))
        {
            InnardsDebrisStartTime = Reader.get_value_float(0);
            return true;
        }
        if (Reader.is_value("innards_debris_num"))
        {
            InnardsDebrisNum = Reader.get_value_float(0);
            return true;
        }
#ifdef FREELANCER_MOD_PLUGINS
        // Nomad Legacy Engine, the mod's PowerDamage.dll (docs/mod_plugins.md): force_energy_damage = true
        // keeps this explosion's energy damage when [ModServer] no_energy_damage switches it off.
        // The plugin read only DATA\EQUIPMENT\weapon_equip.ini; every [Explosion] is read here.
        if (NOMAD_PLUGIN_ON("PowerDamage") && Reader.is_value("force_energy_damage"))
        {
            if (Reader.get_value_bool(0))
                ModForcedEnergyExplosions().insert(this);
            return true;
        }
#endif
#ifdef FREELANCER_ADOXA
        // Nomad Legacy Engine, adoxa's criticalhit.dll (docs/adoxa.md), on retail's unknown-key path
        // (0630bb21): critical_hit = <percent>, <multiplier>.
        if (NOMAD_PLUGIN_ON("criticalhit") && Reader.is_value("critical_hit"))
        {
            float Probability = Reader.get_value_float(0) / 100.0f;
            if (Probability > 0.0f && !Reader.is_value_empty(1))
            {
                if (Probability > 1.0f)
                    Probability = 1.0f;
                float const Multiplier = Reader.get_value_float(1);
                if (Multiplier != 1.0f && !(Multiplier < 0.0f))
                    AdoxaCriticalHits()[this] = std::make_pair(Probability, Multiplier);
            }
        }
#endif
        return true;
    }
}

#ifdef FREELANCER_ADOXA
std::map<Archetype::Explosion const*, std::pair<float, float>>& AdoxaCriticalHits()
{
    static std::map<Archetype::Explosion const*, std::pair<float, float>> S_Hits;
    return S_Hits;
}

float __cdecl AdoxaCriticalHitMultiplier(Archetype::Explosion const* Explosion)
{
    if (!NOMAD_PLUGIN_ON("criticalhit"))
        return 1.0f;
    std::map<Archetype::Explosion const*, std::pair<float, float>>::const_iterator const Found =
        AdoxaCriticalHits().find(Explosion);
    if (Found != AdoxaCriticalHits().end() && rand() / (RAND_MAX + 1.0f) < Found->second.first)
        return Found->second.second;
    return 1.0f;
}
#endif

#ifdef FREELANCER_MOD_PLUGINS
std::set<Archetype::Explosion const*>& ModForcedEnergyExplosions()
{
    static std::set<Archetype::Explosion const*> S_Explosions;
    return S_Explosions;
}

bool __cdecl ModExplosionForcesEnergyDamage(Archetype::Explosion const* Explosion)
{
    return NOMAD_PLUGIN_ON("PowerDamage") && ModForcedEnergyExplosions().count(Explosion) != 0;
}
#endif
