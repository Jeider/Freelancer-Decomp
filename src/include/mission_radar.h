#pragma once
#include "common_exports.h"
#include <vector>

// Single player. Content resolves live mission labels on the server thread.
// The HUD receives display and detection ranges plus resolved danger zones.
namespace MissionRadar
{
    struct Contact
    {
        unsigned id;
        float x, y, z;
        float danger, warning;
    };

    struct View
    {
        float range = 0;
        float detection = 0;
        std::vector<Contact> contacts;
    };

    COMMON_API void Publish(unsigned player, unsigned controller, unsigned ship, unsigned system, View const& view);
    COMMON_API void Clear(unsigned player, unsigned controller);
    COMMON_API void Read(unsigned player, unsigned ship, unsigned system, View& view);
}
