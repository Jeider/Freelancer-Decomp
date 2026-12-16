#pragma once

// CreateShip and CreateSolar use one byte per group ID. Damage and equipment
// share the full 16-bit subobject namespace. Keep retail groups 4..32 intact
// and give the rest a separate range whose low byte is still the wire ID.
namespace SubObjectID
{
    constexpr unsigned short FirstEquipId = 0x21;
    constexpr unsigned short GroupIdBase = 3;
    constexpr unsigned short LastGroupByte = 0xff;
    constexpr unsigned MaxCollisionGroups = LastGroupByte - GroupIdBase;

    // Only use for group lists. The same small numbers in a generic damage
    // entry would identify equipment. Full-width IDs pass through unchanged.
    constexpr unsigned short ExpandGroupID(unsigned short Id)
    {
        if (Id >= FirstEquipId && Id <= LastGroupByte)
            return static_cast<unsigned short>(0x7f00 | Id);
        return Id;
    }

    constexpr bool IsExtendedGroupID(unsigned short Id)
    {
        return Id >= ExpandGroupID(FirstEquipId) && Id <= ExpandGroupID(LastGroupByte);
    }
}
