// Standalone Common/EngBase regression. No world build or game process.
#include "common_cobject.h"
#include "common_physys.h"
#include "DALib.h"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstdarg>
#include <cstring>

static void __cdecl logMessage(int, char const* format, ...)
{
    va_list args;
    va_start(args, format);
    vfprintf(stderr, format, args);
    va_end(args);
    fputc('\n', stderr);
}

static void checkIds()
{
    SubObjectID::CollGroupIdMaker groups;
    bool used[65536] = {};
    for (unsigned index = 1; index <= 252; ++index)
    {
        unsigned short id = groups.CreateGroupID();
        assert(!used[id] && SubObjectID::IsArchGroupID(id));
        assert(!SubObjectID::IsEquipID(id) && !SubObjectID::IsShieldEquipID(id));
        assert((id & 255) == index + 3);
        if (index <= 29) assert(id == index + 3);
        used[id] = true;
    }
    assert(groups.CreateGroupID() == SUBOBJ_ID_NONE);
    assert(groups.CreateGroupID() == SUBOBJ_ID_NONE);
    groups.Reset();
    assert(groups.CreateGroupID() == 4);

    SubObjectID::EquipIdMaker equipment;
    assert(equipment.CreateEquipID() == 34);
    equipment.Reset();
    for (unsigned expected = 34; expected < 0xfff0; ++expected)
    {
        if (used[expected]) continue;
        unsigned short id = equipment.CreateEquipID();
        assert(id == expected && SubObjectID::IsEquipID(id));
        assert(!SubObjectID::IsArchGroupID(id) && !SubObjectID::IsShieldEquipID(id));
    }
    assert(equipment.CreateEquipID() == SUBOBJ_ID_NONE);
    SubObjectID::ShieldIdMaker shields;
    assert(shields.CreateShieldID() == 0xfff1);
    for (unsigned short id = 0xfff0; id < 0xffff; ++id)
        assert(SubObjectID::IsShieldEquipID(id) && SubObjectID::IsEquipID(id) && !used[id]);
    assert(!SubObjectID::IsEquipID(0xffff) && !SubObjectID::IsArchGroupID(0xffff));
    puts("PASS group/equipment ID allocation, reset, exhaustion and shield range");
}

// Assign actual buttons from a single installed CMP to positions on both
// sides of the old boundary, plus the last slot of the largest allowed list.
static void writeGroups(FILE* file, int first, int last)
{
    for (int i = first; i <= last; ++i)
    {
        int button = i;
        int realButton = 2;
        for (int position : {30, 31, 64, 252})
        {
            if (i == position) button = realButton;
            if (i == realButton) button = position;
            ++realButton;
        }
        fprintf(file, "[CollisionGroup]\nobj = btn%02d_lod1\nseparable = true\nhit_pts = 1250\n", button);
    }
}

static void checkLoader(char const* type, bool solar)
{
    FILE* file = nullptr;
    assert(fopen_s(&file, "fixture.ini", "w") == 0);
    fprintf(file, "[%s]\nnickname = cg_%s_base\n", type, type);
    if (solar) fputs("type = NON_TARGETABLE\nmass = 10000\nDA_archetype = hacker_01_layer_01.cmp\n", file);
    writeGroups(file, 1, 29);
    fprintf(file, "[%s]\nnickname = cg_%s_panel\ninherit = cg_%s_base\n", type, type, type);
    writeGroups(file, 30, 64);
    fprintf(file, "[%s]\nnickname = cg_%s_limit\ninherit = cg_%s_panel\n", type, type, type);
    writeGroups(file, 65, 253);
    fprintf(file, "[%s]\nnickname = cg_%s_next\n", type, type);
    writeGroups(file, 1, 1);
    fclose(file);

    printf("Loading %s\n", type);
    int loaded = solar ? Archetype::LoadSolar("fixture.ini", false, nullptr)
                       : Archetype::LoadShips("fixture.ini", false, nullptr);
    assert(loaded == 4);
    for (auto test : { "base", "panel", "limit", "next" })
    {
        char name[64];
        sprintf_s(name, "cg_%s_%s", type, test);
        Archetype::EqObj* arch;
        if (solar) arch = Archetype::GetSolar(CreateID(name));
        else arch = Archetype::GetShip(CreateID(name));
        assert(arch);
        std::list<CollisionGroupDesc> groups;
        arch->get_undamaged_collision_group_list(groups);
        SubObjectID::CollGroupIdMaker ids;
        for (auto const& group : groups)
            assert(group.Id == ids.CreateGroupID() && group.Health == 1);
        unsigned expected = 1;
        if (!strcmp(test, "base")) expected = 29;
        if (!strcmp(test, "panel")) expected = 64;
        if (!strcmp(test, "limit")) expected = 252;
        assert(groups.size() == expected);
        printf("PASS %s %u groups\n", name, expected);
    }
}

static void checkDamage(char const* name, bool compact)
{
    auto* arch = Archetype::GetSolar(CreateID(name));
    printf("Opening %s %s\n", name, arch->DaArchetype.Value);
    auto* panel = static_cast<CSolar*>(CObject::Alloc(CObject::ClassSolar));
    panel->CObject::open(arch);
    assert(arch->is_loaded() && arch->create_instance(panel) != -1);
    static unsigned nextId = 1;
    panel->Id = nextId++;
    DALib::Engine->UpdateInstance((void*)panel->EngineInstanceId, 0, nullptr);
    PhySys::CreateParms parms = {};
    parms.Mass = 10000;
    parms.CollisionGroupId = 1;
    parms.Type = 1;
    parms.bFlag1c = 1;
    parms.bEnableCollisions = 1;
    sprintf_s(parms.Name, "panel%u", panel->Id);
    PhySys::BuildIVP_Real(panel, parms);
    assert(panel->BodyPtr);
    std::list<CollisionGroupDesc> groups;
    arch->get_undamaged_collision_group_list(groups);
    // CreateSolar/CreateShip send one byte per group, other lists keep the word.
    if (compact)
        for (auto& group : groups)
            group.Id = static_cast<unsigned char>(group.Id);
    panel->load_arch_groups(groups);
    assert(panel->ArchGroups.Size() == int(groups.size()));

    SubObjectID::CollGroupIdMaker ids;
    int living = int(groups.size());
    for (int i = 1; i <= int(groups.size()); ++i)
    {
        unsigned short id = ids.CreateGroupID();
        CArchGroup* group = panel->ArchGroups.FindByID(id);
        assert(group);
        float hp = 0;
        assert(panel->get_sub_obj_hit_pts(id, hp) && hp == 1250);
        assert(panel->set_sub_obj_hit_pts(id, float(i)));
        assert(panel->get_sub_obj_hit_pts(id, hp) && hp == float(i));
        if (i != 29 && i != 30 && i != 31 && i != 64 && i != 252) continue;
        long part = group->GetRootIndex();
        assert(part != -1 && panel->inst_to_subobj_id(part) == id);
        DamageList damage;
        damage.add_damage_entry(id, 0, DamageEntry::SubObjFate::HealthProxy);
        panel->destroy_sub_objs(damage, false);
        assert(group->IsDestroyed() && group->GetRootIndex() == -1);
        assert(panel->ArchGroups.NumLiving() == --living);
        assert(!panel->ArchGroups.FindByID(4)->IsDead());
        printf("PASS %s %s group %d -> %04x detached, %d still live\n",
               name, compact ? "byte" : "word", i, id, living);
    }
}

int main(int argc, char** argv)
{
    _set_error_mode(_OUT_TO_STDERR);
    setvbuf(stdout, nullptr, _IONBF, 0);
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    assert(argc == 2);
    char dll[MAX_PATH];
    GetModuleFileNameA(GetModuleHandleA("Common.dll"), dll, MAX_PATH);
    puts(dll);
    checkIds();
    assert(DALib::Startup(nullptr, "check_dacom.ini"));
    DALib::OpenData(argv[1]);
    assert(DALib::Data && DALib::Engine);
    PhySys::Startup(1);
    FDUMP = logMessage;
    puts("PASS engine startup");
    checkLoader("Solar", true);
    checkLoader("Ship", false);
    checkDamage("cg_Solar_panel", false);
    checkDamage("cg_Solar_panel", true);
    checkDamage("cg_Solar_limit", true);
}
