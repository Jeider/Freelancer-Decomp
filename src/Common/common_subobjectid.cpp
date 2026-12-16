// Freelancer Decomp: a reimplementation of the Freelancer (2003) game client and engine,
// faithful to the behaviour of the original game.
// This file was reconstructed by reverse engineering the binaries of Freelancer 1.1,
// developed by Digital Anvil.
// Author: Giperion.

// SubObjectID: collision-group / equipment / shield sub-object id makers and range tests.
#include "common_cobject.h"
#include "common_collision_group_id.h"

// ============================================================================
// SubObjectID implementation
// ============================================================================

namespace SubObjectID
{
    // Common.dll.c 0xd4550: retail starts collision-group IDs at 3 (0/1/2 are
    // reserved -- see IsArchGroupID/IsEquipID/IsShieldEquipID ranges below).
    CollGroupIdMaker::CollGroupIdMaker()
        : NextId(GroupIdBase)
    {
    }

    unsigned short CollGroupIdMaker::CreateGroupID()
    {
        // Keep the counter in wire order, including across the equipment gap.
        if (NextId >= LastGroupByte)
            return SUBOBJ_ID_NONE;
        return ExpandGroupID(++NextId);
    }

    void CollGroupIdMaker::Reset()
    {
        // Common.dll.c 0xd4570: `MOV word ptr [this],0x3`.
        NextId = GroupIdBase;
    }

    // Keep retail's pre-increment: the first equipment item still gets ID 34.
    EquipIdMaker::EquipIdMaker()
        : NextId(FirstEquipId)
    {
    }

    unsigned short EquipIdMaker::CreateEquipID()
    {
        if (NextId >= 0xffef)
            return SUBOBJ_ID_NONE;
        if (IsExtendedGroupID(NextId + 1))
            NextId = ExpandGroupID(LastGroupByte);
        return ++NextId;
    }

    void EquipIdMaker::Reset()
    {
        // Common.dll.c 0xd4590: `MOV word ptr [this],0x21`.
        NextId = FirstEquipId;
    }

    // Common.dll.c 0xd45a0: retail starts shield IDs at 0xfff0 -- matches
    // SubObjectID::IsShieldEquipID's range check ([0xfff0, 0xffff)).
    ShieldIdMaker::ShieldIdMaker()
        : NextId(0xfff0)
    {
    }

    unsigned short ShieldIdMaker::CreateShieldID()
    {
        // Common.dll.c 0xd4560: retail pre-increment.
        ++NextId;
        return NextId;
    }

    void ShieldIdMaker::Reset()
    {
        // Common.dll.c 0xd45b0: `MOV word ptr [this],0xfff0`.
        NextId = 0xfff0;
    }

    bool IsArchGroupID(unsigned short Id)
    {
        return (Id >= GroupIdBase && Id < FirstEquipId) || IsExtendedGroupID(Id);
    }

    bool IsEquipID(unsigned short Id)
    {
        // Shields remain a subset of equipment.
        return Id >= FirstEquipId && Id < 0xffff && !IsExtendedGroupID(Id);
    }

    bool IsShieldEquipID(unsigned short Id)
    {
        // Common.dll.c 0xd4530 (listing 06334530): range check, NOT a bit test.
        // True for ShieldIdMaker's range: 0xfff0 <= Id < 0xffff.
        return Id >= 0xfff0 && Id < 0xffff;
    }
}
