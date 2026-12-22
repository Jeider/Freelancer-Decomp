// The compiled test uses the real damage list and server methods. Only the ship,
// equipment, player and their physical bounds are fixtures.
#include "common_misc.h"
#include "common_archetype.h"
#include <cassert>
#include <cmath>
#include <cstdio>

namespace ShieldEquipConsts { constexpr float HULL_DAMAGE_FACTOR = .5f; }
bool HEALING_ON() { return false; }
void TrainCourierProtectHull(void*, float&) {}

// EVENT

struct PlayerData { float difficulty_scale = 1; };
struct CEquip
{
    unsigned short Id = 2;
    bool IsFunctioning() const { return true; }
    bool IsDestroyed() const { return false; }
};
struct CAttachedEquip : CEquip
{
    float ExplosionResistance = 1;
    void GetRadius(float& radius) const { radius = 5; }
    void GetCenterOfMass(Vector& pos) const { pos = {}; }
    auto AttachedEquipArch() const { return this; }
};
struct CEShield : CAttachedEquip
{
    float hp = 10000;
    float OfflineThreshold = .05f;
    float GetHitPoints() const { return hp; }
    float GetMaxHitPoints() const { return hp; }
    float GetRelativeHealth() const { return 1; }
};
struct CEArmor : CEquip
{
    float HitPtsScale = 1;
    auto ArmorArch() { return this; }
};
struct CEquipTraverser
{
    explicit CEquipTraverser(int type) { assert(type == 0x100); }
    int index = 0;
};
struct CEquipManager
{
    CEShield shields[2];
    int count = 1;
    CEArmor armor;
    CEquip const* Traverse(CEquipTraverser& it) const
    {
        return it.index < count ? &shields[it.index++] : nullptr;
    }
    CEquip* FindFirst(unsigned type) { assert(type == 0x1000000); return &armor; }
};
struct CEqObj
{
    CEquipManager EquipManager;
    float HitPts = 20000;
    float ExplosionResistance = 1;
    auto get_archetype() { return this; }
    float get_hit_pts() { return HitPts; }
    float get_max_hit_pts() { return HitPts; }
    void get_explosion_dmg_bounding_sphere(float& radius, Vector& pos) { radius = 4; pos = {}; }
};
struct GameObject
{
    CEqObj ship;
    void* Object = &ship;
    bool immune = false;
    bool is_damage_blocked(DamageList const&) { return immune; }
    float get_invincible_timer() { return 0; }
    auto csimple() { return &ship; }
    bool damage_hull(float, DamageList&);
};
struct EqObj : GameObject
{
    PlayerData player;
    bool npc = false;
    int subobjects = 0;
    auto ceqobj() { return &ship; }
    bool damage_shield(CEShield*, float, DamageList&);
    bool damage_hull(float, DamageList&);
    bool explosion_hit_shield(ExplosionDamageEvent const&, DamageList&);
    void explosion_hit_hull(ExplosionDamageEvent const&, DamageList&);
    void explosion_hit(ExplosionDamageEvent const&, DamageList&);
    void explosion_hit_subobjs(ExplosionDamageEvent const&, DamageList&) { ++subobjects; }
    void explosion_hit_power(ExplosionDamageEvent const&, DamageList&) {}
};
PlayerData* EqObj_PlayerOfShip(EqObj* target) { return target->npc ? nullptr : &target->player; }

// FUNCTIONS

int main()
{
    Archetype::Explosion warhead(ID_String{1});
    warhead.HullDamage = 100000;
    warhead.Radius = 40;
    ExplosionDamageEvent hit{};
    hit.Explosion = &warhead;
    EqObj player;
    auto& equipment = player.ship.EquipManager;
    auto& shield = equipment.shields[0];
    auto shoot = [&](float expectedShield, float expectedHull) {
        DamageList damage;
        player.explosion_hit(hit, damage);
        assert(fabs(damage.get_hit_pts_left(2) - expectedShield) < .02);
        assert(fabs(damage.get_hit_pts_left(SUBOBJ_ID_ROOT) - expectedHull) < .02);
        assert(damage.bDestroyed == (expectedHull == 0));
    };
    shoot(0, -1); // ordinary blast, no hull entry
    hit.ShieldOverflow = true;
    shoot(0, 0); // 10k shield and 20k hull
    shield.hp = 60000;
    shoot(10000, -1);
    shield.hp = 50000;
    shoot(0, -1);
    shield.hp = 45000;
    shoot(0, 10000);
    shield.hp = 10000;
    player.player.difficulty_scale = .5f;
    equipment.armor.HitPtsScale = 2;
    shoot(0, 5000); // 60% through, 0.5x difficulty, 2x armor
    player.immune = true;
    shoot(-1, -1);
    player.immune = false;
    hit.Position.x = 60;
    shoot(-1, -1);
    hit.Position.x = 0;
    player.player.difficulty_scale = 1;
    equipment.armor.HitPtsScale = 1;
    equipment.count = 2;
    equipment.shields[1].Id = 3;
    equipment.shields[1].hp = 35000;
    shoot(0, 10000);
    equipment.shields[1].hp = 52000;
    shoot(0, -1);
    assert(player.subobjects == 0);
    equipment.count = 0;
    player.npc = true;
    player.ship.HitPts = 1500000;
    shoot(-1, 1400000);
    hit.ShieldOverflow = false;
    shoot(-1, 1400000);
    assert(player.subobjects == 2);
    puts("PASS shield overflow, lethal and partial hits, exact break, immunity, range, two shields, armor, difficulty and unshielded damage");
}
