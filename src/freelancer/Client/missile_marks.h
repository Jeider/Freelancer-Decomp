#pragma once

#include "common_archetype.h"
#include "common_cobject.h"
#include "common_iface.h"
#include "player_spawn.h"

// Evaluate the current mission switch for live contacts, including missiles
// already in flight when the player receives a new objective.
inline bool IsAutoMarkedMissile(IObjRW* contact)
{
    auto const* object = contact ? contact->cobject() : nullptr;
    if (!object || object->ObjectClass != CObject::ClassGuided)
        return false;
    auto const* missile = static_cast<CGuided const*>(object);
    auto const* ammo = missile->munitionarch();
    return ammo && ammo->bAutoMark && missile->is_alive() && !contact->is_dying() &&
           contact->is_targetable() && !Archetype::Munition::AutoMarkDisabled(GetPlayerConnectionId());
}
