#pragma once

#include "common_exports.h"

class EquipDescList;

// The base UI and server always require a tractor. A mission may also require a cloak.
namespace LaunchEquipment
{
    enum class Device { None, Tractor, Cloak };

    COMMON_API void SetCloakRequired(unsigned Player, unsigned Controller, bool Required);
    COMMON_API bool IsCloakRequired(unsigned Player, unsigned Controller);
    COMMON_API Device Missing(unsigned Player, EquipDescList const& Equipment);
}
