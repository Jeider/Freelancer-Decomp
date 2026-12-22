#pragma once

#include <map>
#include <vector>

namespace RetailAsteroids
{
    // The slot is the one-based ordinal of an asteroid line in [Cube].
    // A field belongs to exactly one system/zone, including when two zones
    // use the same INI file. Neither the archetype nor the FLID is a slot.
    struct Rock
    {
        unsigned Cube;
        unsigned Slot;
    };

    struct Damage
    {
        // Only touched rocks have an entry. Zero is permanent until unload.
        std::map<unsigned, std::map<unsigned, float>> HitPoints;
        std::vector<Rock> Destroyed;
        unsigned Retired = 0;

        float remaining(unsigned cube, unsigned slot) const
        {
            auto const found = HitPoints.find(cube);
            if (found == HitPoints.end())
                return -1.0f;
            auto const rock = found->second.find(slot);
            return rock == found->second.end() ? -1.0f : rock->second;
        }

        void record(unsigned cube, unsigned slot, float hp)
        {
            float const previous = remaining(cube, slot);
            if (previous == 0 || (previous > 0 && hp >= previous))
                return;
            HitPoints[cube][slot] = hp;
            if (hp == 0)
                Destroyed.push_back({cube, slot});
        }
    };
}
