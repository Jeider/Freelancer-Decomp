// Freelancer Decomp: a reimplementation of the Freelancer (2003) game client and engine,
// faithful to the behaviour of the original game.
// This file was reconstructed by reverse engineering the binaries of Freelancer 1.1,
// developed by Digital Anvil.
// Author: Giperion.

#include "cli_asteroid_dynamic.h"
#ifdef FREELANCER_RP9
#include "nebula_volume.h"
#include "nebula_fog_shape.h"
#include "nomad_config.h"
#include "solar_spheres.h" // SolarSunlitAt
#include <algorithm>
#include <cmath>
#include <string>
#include <unordered_map>
#endif
#ifdef FREELANCER_ADOXA
#include "nomad_plugins.h" // Nomad Legacy Engine adoxa plugins
#include <cstdlib>
#include <map>
#endif

#include "DALib.h"
#include "cli_asteroid_med.h"       // CliAsteroidSlot1bcBody (LAB_005250f0)
#include "cli_projectile_fx.h"      // CliEffectListRemove (FUN_004fcef0)
#include "client_cliobj.h"          // CliDynamicAsteroidHasParticleEffect / ...ParticleEffect
#include "client_explosion.h"       // Action_Explode (FUN_005361e0)
#include "client_objdb.h"           // ClientObjDb_RegisterGameobj (FUN_00540c30)
#include "common_archetype.h"
#include "common_misc.h"            // random_on_unit_sphere, ICamera, SUBOBJ_ID_NONE
#include "common_physys.h"
#include "common_server.h"          // IServer::MineAsteroid (slot 62)
#include "common_universe.h"        // Archetype::GetDynamicAsteroidID
#include "dacom.h"                  // FDUMP
#include "dacom_iids.h"
#include "engine/engbase.h"         // IEngine::QueryEngineComponent
#include "engine_light.h"           // FGameLight, GameLightRelease (FUN_00537ad0)
#include "game_options.h"           // GetGameOption (FUN_005792b0)
#include "particle_effect.h"        // FParticleEffect, CliCreateEffectOneShot (FUN_00503070)
#include "player_behavior.h"        // GetPlayerObjRW (FUN_0054baf0)
#include "player_spawn.h"           // GetPlayerCharacterId / GetPlayerConnectionId
#include "render/IMaterial.h"
#include "render/IRPRockNormals.h"
#include "render/IRPLocalShadows.h"
#include "render/IRenderPipeline.h"
#include "render/mesh_iface.h"      // IMesh
#include "render/rendcomp.h"        // IRenderableMesh, IRenderer2
#include "server_connect.h"         // GetLocalServerInterface (DAT_0067ecd0)
#include "soundmanager.h"           // ISoundSource
#include "space_camera.h"           // AsCamera
#include "space_scene_obj_draw.h"   // GameobjSweepEffectListRetail (FUN_004fd040)
#include "star_sys.h"               // StarSysGetActiveSystemId (FUN_00554e90)
#include "vis_effect_arch.h"        // FindEffectArch (FUN_0040f080)
#include "x86math.h"                // I3DMathEngine::MulTransform, FTransform

#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <float.h>

namespace
{
    // .rdata:005dc47c -- CliAsteroid.cpp's FDUMP file argument.
    char const kCliAsteroidSourceFile[] = "E:\\FL\\Scratch\\Source\\Client\\Space\\CliAsteroid.cpp";

    // DAT_005caeec: 1/32768, the rand() scale.
    constexpr float kRandScale = 3.0517578125e-05f;
    // DAT_005dce9c: 1/16384 (twice the rand() scale).
    constexpr float kRandScale2 = 6.103515625e-05f;
    // DAT_005d3e44: the alpha a dynamic asteroid must exceed to count as visible / be drawn.
    constexpr float kVisibleAlpha = 0.005f;
    // DAT_005d1494: the zone immersion the spawn point must exceed.
    constexpr float kSpawnImmersion = 0.001f;
    // DAT_005d3e6c: the recycle radius factor (1.05) on the squared placement radius.
    constexpr float kFarFactor = 1.05f;
    // DAT_00613858 (.data, 0.35, read only at 0x00525e4a): the fade band on the squared
    // placement radius.
    constexpr float kFadeFactor = 0.35f;

    // DAT_005dc374: LIGHTING (0x89) on, SPECULARENABLE (0x1d) off, ALPHABLENDENABLE (0x1b) off
    // (the opaque draw state).
    unsigned long const kRsDynOpaque[] = {0x89, 1, 0x1d, 0, 0x1b, 0, 0};
    // DAT_005dc394: the same with ALPHABLENDENABLE on, SRCBLEND (0x13) SRCALPHA (5), DESTBLEND
    // (0x14) INVSRCALPHA (6).
    unsigned long const kRsDynBlend[] = {0x89, 1, 0x1d, 0, 0x1b, 1, 0x13, 5, 0x14, 6, 0};

    // The render-state table loop FUN_005261b0 inlines three times (0x00526290, 0x00526500,
    // 0x00526545, 0x00526624): the first state is the table's first dword, then value / next
    // state pairs until a zero state.
    void ApplyRsTable(IRenderPipeline* Pipe, unsigned long const* Table)
    {
        unsigned long State = Table[0];
        do
        {
            Pipe->SetRenderState((D3DRENDERSTATETYPE)State, static_cast<int>(Table[1]));
            State = Table[2];
            Table += 2;
        } while (State != 0);
    }

    IServer* LocalServer()
    {
        return static_cast<IServer*>(GetLocalServerInterface());
    }

    // The particle's vt+0xc (SetIntensity), __thiscall with one float.
    void ParticleSetIntensity(FParticleEffect* Particle, float Intensity)
    {
        typedef void(__thiscall * FSetIntensity)(FParticleEffect*, float);
        Particle->SetIntensity(Intensity);
    }
}

#ifdef FREELANCER_RP9
namespace
{
    // Nomad Legacy Engine [DynamicAsteroids] band_thickness: the field's asteroids are kept in a slab of this
    // half-thickness around the zone's plane (a flat ring field) instead of on a sphere ahead of
    // the camera. Kept beside FCliDynamicAsteroid (whose size is fixed at 0xE8), keyed by it.
    std::unordered_map<FCliDynamicAsteroid const*, float>& DynamicBandThickness()
    {
        // Never destroyed: the atexit teardown still destroys fields after function statics.
        static auto* const S_Band = new std::unordered_map<FCliDynamicAsteroid const*, float>();
        return *S_Band;
    }

    float DynamicBandOf(FCliDynamicAsteroid const* This)
    {
        auto const Found = DynamicBandThickness().find(This);
        return Found != DynamicBandThickness().end() ? Found->second : 0.0f;
    }

    std::unordered_map<FCliDynamicAsteroid const*, bool>& DynamicUpright()
    {
        static auto* const Settings = new std::unordered_map<FCliDynamicAsteroid const*, bool>();
        return *Settings;
    }
}

// The field's billboards read the manager's band to lie in the same plane (asteroid_billboard.cpp).
float CliDynamicAsteroidBandThickness(FCliDynamicAsteroid const* This)
{
    return DynamicBandOf(This);
}

bool CliDynamicAsteroidUpright(FCliDynamicAsteroid const* This)
{
    return DynamicUpright().count(This) != 0;
}
#endif

// ===========================================================================
// DynamicAsteroid (the gameobj)
// ===========================================================================

FCliDynamicAsteroidGameobj::FCliDynamicAsteroidGameobj(FCliDynamicAsteroid* Owner)
    : FClientGameobj(EClientGameobjKind::DynamicAsteroid)
{
    // 0x00526693..0x005266d4 after FUN_005392d0(9). Alpha (+0xb0) is not written.
    SetOwner(Owner);
    Companion[0] = nullptr;
    Companion[1] = nullptr;
    Companion[2] = nullptr;
    Companion[3] = nullptr;
    bActive = 0;
    bPlaced = 0;
    Object = nullptr;
    Nickname.Id = 0;
}

#ifdef FREELANCER_ADOXA
namespace
{
    // Nomad Legacy Engine, adoxa's dynastex.dll (docs/adoxa.md): a dynamic asteroid's hit_pts. Health is
    // rolled (+-10%) each time the asteroid is placed; the player's shots take their munition's
    // hull_damage off it, and only a shot that empties it breaks the asteroid.
    struct FDynastexHealth
    {
        float HitPts;
        float Health;
    };

    std::map<FCliDynamicAsteroidGameobj const*, FDynastexHealth>& DynastexHealth()
    {
        static auto* const S_Health = new std::map<FCliDynamicAsteroidGameobj const*, FDynastexHealth>();
        return *S_Health;
    }
}
#endif

FCliDynamicAsteroidGameobj::~FCliDynamicAsteroidGameobj()
{
#ifdef FREELANCER_ADOXA
    DynastexHealth().erase(this); // hooked destructor slot (.rdata:005dce38)
#endif
    // FUN_00525140 (this = the CBase sub-object, so +0xb4 / +0xb0 / +0xb8 / +0xac there are
    // the gameobj's +0xc0 / +0xbc / +0xc4 / +0xb8).
    if (Companion[2] != nullptr)
    {
        ParticleEffectRelease(static_cast<FParticleEffect*>(Companion[2]));   // FUN_004f7a90
        Companion[2] = nullptr;
    }
    if (Companion[1] != nullptr)
    {
        static_cast<ISoundSource*>(Companion[1])->Release();                  // vt+8
        Companion[1] = nullptr;
    }
    if (Companion[3] != nullptr)
    {
        GameLightRelease(static_cast<FGameLight*>(Companion[3]));             // FUN_00537ad0
        Companion[3] = nullptr;
    }
    Companion[0] = nullptr;
    // 0x005251b4: GameObject's FUN_005394b0 (the base destructor).
}

int FCliDynamicAsteroidGameobj::get_type(uint& OutType) const
{
    // LAB_00525690.
    OutType = 0x20000000u;
    return 0;
}

void FCliDynamicAsteroidGameobj::create(Archetype::Root* Arch)
{
    // FUN_005251d0 (RET 4).
    GameobjCreateOfClass(this, CObject::ClassDynamicAsteroid, Arch);
    Object->open(Arch);                                                       // vt+0x4c
    Nickname = Arch->Nickname;                                                // Arch +0x08
}

bool FCliDynamicAsteroidGameobj::find(unsigned const& Id)
{
    // FUN_0053f330: XOR AL,AL / RET 4.
    (void)Id;
    return false;
}

void FCliDynamicAsteroidGameobj::Slot194(void const* A, void const* B, FClientGameobj* Other,
                                         void const* D)
{
    // LAB_00525480 (RET 0x10). B is not read.
    (void)B;
    // 0x00525490..0x005254a5: Other's slot 104 (+0x1a0) with (A, D, this, SUBOBJ_ID_NONE's
    // word zero-extended). Unlike GameObject's slot 101 there is no own slot 107 afterwards.
    Other->Slot1a0(A, D, this,
                   reinterpret_cast<void const*>(static_cast<uintptr_t>(SUBOBJ_ID_NONE)));
#ifdef FREELANCER_ADOXA
    // Nomad Legacy Engine extension of dynastex (docs/adoxa.md, [dynastex] collision_damage = 1): the
    // collision report every other gameobj makes (Slot1ac: the relative speed and both masses
    // through Collision::CalcCollisionDamage, sent as SPObjCollision against Other), so a ship
    // that rams a dynamic asteroid takes damage. Retail and the plugin skip it: the asteroid is
    // client-only and the dynamic-asteroid gameobj's slot 0x194 never reports.
    static bool const S_bCollisionDamage = NomadConfigInt("dynastex", "collision_damage", 0) != 0;
    if (S_bCollisionDamage && NOMAD_PLUGIN_ON("dynastex"))
        Slot1ac(A, reinterpret_cast<void const*>(static_cast<uintptr_t>(SUBOBJ_ID_NONE)), Other, D);
#endif

    // 0x005254ab..0x005254d8: an active asteroid, Other's object narrowed by class & 7.
    if (bActive == 0)
        return;
    CObject* const OtherObj = Other->GetObject();
    if (OtherObj == nullptr || (static_cast<unsigned>(OtherObj->ObjectClass) & 7u) != 7u)
        return;

#ifdef FREELANCER_ADOXA
    // Nomad Legacy Engine, adoxa's dynastex.dll (0x005254d2): a shot that leaves health over 0 is absorbed.
    if (NOMAD_PLUGIN_ON("dynastex"))
    {
        std::map<FCliDynamicAsteroidGameobj const*, FDynastexHealth>::iterator const Found =
            DynastexHealth().find(this);
        if (Found != DynastexHealth().end())
        {
            Found->second.Health -=
                static_cast<Archetype::Munition const*>(OtherObj->get_archetype())->HullDamage;
            if (Found->second.Health > 0.0f)
                return;
        }
    }
#endif
    // 0x005254de..0x005254e3: own slot 108 at A.
    Slot1b0(static_cast<Vector const*>(A));

    // 0x005254e9..0x00525503: the shot's owner (+0xe4) must be the player's character
    // (DAT_00673378), and there must be an owner manager (+0xa8).
    if (static_cast<CProjectile const*>(OtherObj)->OwnerId != GetPlayerCharacterId())
        return;
    FCliDynamicAsteroid* const Owner = GetOwner();
    if (Owner == nullptr)
        return;

    // 0x00525509..0x00525529: the manager's common field (+4, no null test) at the camera
    // position the draw last stored (+0x28): its lootable zone and that zone's loot record
    // (vt+0x7c).
    Universe::IZone const* const Zone =
        Owner->CmnField->get_lootable_zone(*reinterpret_cast<Vector const*>(Owner->CameraPos));
    if (Zone == nullptr)
        return;
    CmnAsteroid::LootableZoneEntry const* const Loot =
        static_cast<CmnAsteroid::LootableZoneEntry const*>(Zone->GetLootableInfo());
    if (Loot == nullptr)
        return;

    // 0x00525535..0x00525555: rand() / 32768 against 1.0 / dynamic_loot_difficulty (+0x24):
    // FCOMPP of the quotient with the roll, TEST AH,0x41 / JNZ -- on only while the quotient is
    // strictly greater.
    double const Roll = static_cast<double>(rand()) * kRandScale;
    double const Chance = 1.0 / static_cast<double>(Loot->DynamicLootDifficulty);
    if (!(Chance > Roll))
        return;

    // 0x00525557..0x0052559b: count = ftol(rand() * InvDetailScale * (max - min) / 32768 +
    // min + 0.5); min and max - min are stored as floats first.
    float const Min = static_cast<float>(Loot->DynamicLootCountMin);
    float const InvDetail = Owner->InvDetailScale;
    float const Range = static_cast<float>(static_cast<double>(Loot->DynamicLootCountMax) - Min);
    double const Scaled =
        static_cast<double>(rand()) * InvDetail * Range * kRandScale + Min + 0.5f;
    unsigned const Quantity = static_cast<unsigned>(static_cast<int>(Scaled));

    // 0x005255a0..0x005255cb: DAT_0067ecd0 slot 62 (+0xf8) MineAsteroid(the active system,
    // get_position(), dynamic_loot_container (+4), dynamic_loot_commodity (+0xc), count,
    // DAT_00673344). get_position runs before FUN_00554e90.
    Vector const& Pos = get_position();
    unsigned const SystemId = StarSysGetActiveSystemId();
    LocalServer()->MineAsteroid(SystemId, Pos, Loot->DynamicLootContainerId.Id,
                                Loot->DynamicLootCommodityId.Id, Quantity,
                                GetPlayerConnectionId());
}

void FCliDynamicAsteroidGameobj::Slot1b0(Vector const* Pos)
{
    // LAB_005255e0 (RET 4).
    bActive = 0;
    if (Object != nullptr)
        PhySys::SetCollisionState(Object, false);                             // 0x005255f7
    CliEffectListRemove(&EffectList, Companion);                             // 0x0052560a
    // 0x0052560f..0x0052562d: Pos, or vt+0 get_position() when null, copied to the stack.
    Vector const* const Where = (Pos != nullptr) ? Pos : &get_position();
    Vector const Copy = *Where;

    if (ExplosionArch == nullptr)
        return;
    if (ExplosionArch->Process != 2)
    {
        // 0x0052563e..0x00525667.
        FDUMP(0x100002, "%s(%d) : *** WARNING: %s", kCliAsteroidSourceFile, 0x84c,
              "Explosion process for dynamic asteroid should be set to NONE");
        return;
    }
    // 0x0052566a..0x0052567d: FUN_005361e0(ExplosionArch, this, &Copy) into the action list.
    Actions.add(Action_Explode::Create(ExplosionArch, this, &Copy));
}

unsigned short* FCliDynamicAsteroidGameobj::Slot1bc(unsigned short* Out, unsigned A, unsigned B,
                                                   unsigned C, unsigned D)
{
    // LAB_005250f0 (shared with MedAsteroid).
    (void)A;
    (void)B;
    (void)C;
    (void)D;
    return CliAsteroidSlot1bcBody(Out);
}

void FCliDynamicAsteroidGameobj::Place(Vector const* Pos, float MaxVelocity,
                                       float MaxAngularVelocity)
{
    // FUN_00525200 (RET 0xc). 0x00525206..0x00525254: an identity orientation on the stack and
    // _control87(0, 0) (reads the control word, changes nothing).
    Matrix const Identity(1.0f, 0.0f, 0.0f, 0.0f, 1.0f, 0.0f, 0.0f, 0.0f, 1.0f);
    _control87(0, 0);
    // 0x0052525a..0x0052526a: PhySys::BeamR(Object, *Pos, identity, true), no null test.
    PhySys::BeamR(Object, *Pos, Identity, true);

    // 0x00525279..0x005252c3: three rand() * (1/16384) - 1.0, each stored as a float.
    float const X = static_cast<float>(rand()) * kRandScale2 - 1.0f;
    float const Y = static_cast<float>(rand()) * kRandScale2 - 1.0f;
    float const Z = static_cast<float>(rand()) * kRandScale2 - 1.0f;
    // 0x005252c7..0x00525316: each squared, the square negated unless the value is above 0
    // (FCOMP 0.0, TEST AH,0x41 / JZ skips the FCHS).
    float SignedX = X * X;
    if (!(X > 0.0f))
        SignedX = -SignedX;
    float SignedY = Y * Y;
    if (!(Y > 0.0f))
        SignedY = -SignedY;
    float SignedZ = Z * Z;
    if (!(Z > 0.0f))
        SignedZ = -SignedZ;

    // 0x00525318..0x0052536e: the target velocity (* MaxVelocity) minus the current one
    // (PhySys::GetVelocity) through PhySys::AddToVelocity.
    Vector Target;
    Target.x = SignedX * MaxVelocity;
    Target.y = SignedY * MaxVelocity;
    Target.z = SignedZ * MaxVelocity;
    Vector const Current = PhySys::GetVelocity(Object);
    Vector Delta;
    Delta.x = Target.x - Current.x;
    Delta.y = Target.y - Current.y;
    Delta.z = Target.z - Current.z;
    PhySys::AddToVelocity(Object, Delta);

    // 0x00525374..0x00525434: the current angular velocity, then the target: x = 2 * (r2 /
    // 32768 * M) - M, y = 2 * (r1 / 32768 * M) - M, z = r3 * M / 16384 - M (r1 drawn first and
    // kept as a float), through PhySys::AddToAngularVelocityOS as the difference.
    Vector const AngCurrent = PhySys::GetAngularVelocityOS(Object);
    float const R1 = static_cast<float>(rand()) * kRandScale;
    float const R2Scaled = static_cast<float>(rand()) * kRandScale * MaxAngularVelocity;
    float const AngX = (R2Scaled + R2Scaled) - MaxAngularVelocity;
    float const R1Scaled = R1 * MaxAngularVelocity;
    float const AngY = (R1Scaled + R1Scaled) - MaxAngularVelocity;
    float const AngZ =
        static_cast<float>(rand()) * MaxAngularVelocity * kRandScale2 - MaxAngularVelocity;
    Vector AngDelta;
    AngDelta.x = AngX - AngCurrent.x;
    AngDelta.y = AngY - AngCurrent.y;
    AngDelta.z = AngZ - AngCurrent.z;
#ifdef FREELANCER_RP9
    if (CliDynamicAsteroidUpright(GetOwner()))
    {
        AngDelta.x = -AngCurrent.x;
        AngDelta.z = -AngCurrent.z;
    }
#endif
    PhySys::AddToAngularVelocityOS(Object, AngDelta);
    // 0x0052543a..0x00525462: GetAngularVelocityOS once more; the result is dropped.
    (void)PhySys::GetAngularVelocityOS(Object);

    // 0x00525451..0x0052546d: the particle (+0xc0) starts at intensity 0 (vt+0xc).
    if (Companion[2] != nullptr)
        ParticleSetIntensity(static_cast<FParticleEffect*>(Companion[2]), 0.0f);
}

FCliDynamicAsteroid* FCliDynamicAsteroidGameobj::GetOwner() const
{
    FCliDynamicAsteroid* Owner = nullptr;
    std::memcpy(&Owner, &bWatchListed, sizeof(Owner));
    return Owner;
}

void FCliDynamicAsteroidGameobj::SetOwner(FCliDynamicAsteroid* Owner)
{
    static_assert(sizeof(FCliDynamicAsteroid*) == 4, "the +0xa8 owner is one dword");
    std::memcpy(&bWatchListed, &Owner, sizeof(Owner));
}

// ===========================================================================
// The [DynamicAsteroids] manager
// ===========================================================================

FCliDynamicAsteroid* CliDynamicAsteroidConstruct(FCliDynamicAsteroid* This,
                                                 CmnAsteroid::CAsteroidField* CmnField)
{
    // FUN_005256a0 (RET 4), in store order. SlotCount (+0x14), CameraPos (+0x28), MeshDesc
    // (+0x38), PrimitiveType (+0xac), the two totals (+0xb4 / +0xb8) and InvDetailScale (+0xe4)
    // are not written; FUN_00520850 sets InvDetailScale right after.
    This->CmnField = CmnField;
    This->TintedDiffuse0 = 1.0f;
    This->TintedDiffuse1 = 1.0f;
    This->TintedDiffuse2 = 1.0f;
    This->TintedAmbient0 = 1.0f;
    This->TintedAmbient1 = 1.0f;
    This->TintedAmbient2 = 1.0f;
    This->ColorShift0 = 1.0f;
    This->ColorShift1 = 1.0f;
    This->ColorShift2 = 1.0f;
    This->DetailScale = 1.0f;
    This->MaxVelocity = 50.0f;
    This->MaxAngularVelocity = 5.0f;
    This->CountIni = 10;
    This->PlacementRadius = 150.0f;
    This->PlacementRadiusInner = 75.0f;
#ifdef FREELANCER_RP9
    DynamicBandThickness().erase(This); // a reused address must not inherit a band
    DynamicUpright().erase(This);
#endif
    This->Arch = nullptr;
    This->SlotPtrs = nullptr;
    This->bSpawnAllowed = 0;
    This->bAnyVisible = 0;
    This->Zone = nullptr;
    This->Material = nullptr;
    This->Mesh = nullptr;
    if (This->CmnField == nullptr)
    {
        // 0x0052572f..0x00525751.
        FDUMP(0x100001, "%s(%d) : *** ERROR: %s", kCliAsteroidSourceFile, 0x8ab,
              "NULL common field passed to dynamic asteroid manager");
    }
    return This;
}

void CliDynamicAsteroidReleaseSlots(FCliDynamicAsteroid* This)
{
    // FUN_005267b0.
    if (This->SlotPtrs == nullptr)
        return;
    for (int Index = 0; Index < This->SlotCount; ++Index)
    {
        if (This->SlotPtrs[Index] == nullptr)
            continue;
        This->SlotPtrs[Index]->Slot15c(true);
        This->SlotPtrs[Index] = nullptr;
    }
}

void CliDynamicAsteroidDestroy(FCliDynamicAsteroid* This)
{
#ifdef FREELANCER_RP9
    DynamicBandThickness().erase(This);
    DynamicUpright().erase(This);
#endif
    // FUN_00525760. 0x00525764..0x0052576d: the archetype released (+8 is left as it is).
    if (This->Arch != nullptr)
        This->Arch->Release();
    // 0x00525773..0x005257b8: the slot loop (FUN_005267b0's body, inlined), then the array.
    CliDynamicAsteroidReleaseSlots(This);
    ::operator delete(This->SlotPtrs);
    This->SlotPtrs = nullptr;
    // 0x005257ad..0x005257c4: the material (vt+8).
    if (This->Material != nullptr)
    {
        This->Material->Release();
        This->Material = nullptr;
    }
    // 0x005257ca..0x005257f1: the mesh copy -- vertices, indices, the block (+0xb0 is not
    // cleared).
    FCliDynamicAsteroidMesh* const Mesh = This->Mesh;
    if (Mesh != nullptr)
    {
        ::operator delete(Mesh->Verts);
        Mesh->Verts = nullptr;
        Mesh->VertCount = 0;
        ::operator delete(Mesh->Indices);
        Mesh->Indices = nullptr;
        Mesh->IndexCount = 0;
        ::operator delete(Mesh);
    }
}

void CliDynamicAsteroidParseIni(FCliDynamicAsteroid* This, INI_Reader& Reader)
{
    int decorationLod = 0;
    // FUN_00525800 (RET 4). 0x00525824..0x00525998: the section's values.
    if (Reader.read_value())
    {
        do
        {
            if (Reader.is_value("asteroid"))
            {
                // 0x00525847..0x005258be: Archetype::GetDynamicAsteroid(GetDynamicAsteroidID(
                // CreateID(name))) into +8; a miss warns; a hit is loaded (vt+0xc) and its
                // companion Load(0) (vt+0x20).
                char const* const Name = Reader.get_value_string(0);
                ID_String Id;
                Id.Id = CreateID(Name);
                This->Arch = Archetype::GetDynamicAsteroid(Archetype::GetDynamicAsteroidID(Id));
                if (This->Arch == nullptr)
                {
                    FDUMP(0x100002,
                          "%s(%d) : *** WARNING: dynamic asteroid archetype (%s) not found",
                          kCliAsteroidSourceFile, 0x8cb, Name);
                }
                if (This->Arch != nullptr)
                {
                    This->Arch->load();
                    if (This->Arch->Companion != nullptr)
                        This->Arch->Companion->Load(0);
                }
            }
            else if (Reader.is_value("count"))
            {
                // 0x005258d0..0x005258dd: ftol.
                This->CountIni = static_cast<int>(Reader.get_value_float(0));
            }
            else if (Reader.is_value("decoration_lod"))
            {
                decorationLod = Reader.get_value_int(0);
            }
            else if (Reader.is_value("placement_radius"))
            {
                // 0x005258f2..0x00525903: the radius, and radius * 0.7 (double DAT_005cf0f8).
                float const Radius = Reader.get_value_float(0);
                This->PlacementRadius = Radius;
                This->PlacementRadiusInner = static_cast<float>(Radius * 0.7);
            }
#ifdef FREELANCER_RP9
            else if (Reader.is_value("band_thickness"))
            {
                // Nomad Legacy Engine: > 0 keeps the asteroids in a slab of this half-thickness (metres)
                // around the zone's plane, and centres the field on the camera.
                float const Band = Reader.get_value_float(0);
                if (Band > 0.0f)
                    DynamicBandThickness()[This] = Band;
                else
                    DynamicBandThickness().erase(This);
            }
            else if (Reader.is_value("upright"))
            {
                if (Reader.get_value_int(0) != 0)
                    DynamicUpright()[This] = true;
                else
                    DynamicUpright().erase(This);
            }
#endif
            else if (Reader.is_value("max_velocity"))
            {
                This->MaxVelocity = Reader.get_value_float(0);
            }
            else if (Reader.is_value("max_angular_velocity"))
            {
                This->MaxAngularVelocity = Reader.get_value_float(0);
            }
            else if (Reader.is_value("color_shift"))
            {
                // 0x0052594a..0x0052598b: all three read, then stored.
                float const R = Reader.get_value_float(0);
                float const G = Reader.get_value_float(1);
                float const B = Reader.get_value_float(2);
                This->ColorShift0 = R;
                This->ColorShift1 = G;
                This->ColorShift2 = B;
            }
        } while (Reader.read_value());
    }

    // 0x0052599e..0x005259f2: FUN_005267b0, the array freed, SlotCount = ftol(CountIni *
    // DetailScale + 0.5), a new array zeroed.
    CliDynamicAsteroidReleaseSlots(This);
    ::operator delete(This->SlotPtrs);
    This->SlotPtrs = nullptr;
    This->SlotCount = static_cast<int>(
        static_cast<double>(This->CountIni) * This->DetailScale + 0.5f);
    This->SlotPtrs = static_cast<FCliDynamicAsteroidGameobj**>(::operator new(
        static_cast<unsigned>(This->SlotCount) * sizeof(FCliDynamicAsteroidGameobj*)));
    for (int Index = 0; Index < This->SlotCount; ++Index)
        This->SlotPtrs[Index] = nullptr;

    // 0x005259f4..0x00525a18: the material released, both totals zeroed.
    if (This->Material != nullptr)
    {
        This->Material->Release();
        This->Material = nullptr;
    }
    This->MeshVertTotal = 0;
    This->MeshIndexTotal = 0;

    if (This->Arch != nullptr)
    {
        // 0x00525a24..0x00525a4d: IMesh for the archetype's engine index (+0x40).
        IMesh* Mesh = nullptr;
        IRenderableMesh* RMesh = nullptr;
        int const EngineIndex = static_cast<int>(This->Arch->EngineIndex);
        auto* const handle = reinterpret_cast<void*>(static_cast<intptr_t>(EngineIndex));
        // Only the zero-count visual recipe borrows a lower LOD. Both interfaces
        // must describe the same level. Leave unrelated archetypes untouched.
        int levels = 0, previousLod = 0;
        bool const changedLod = decorationLod > 0 && This->CountIni == 0 &&
            DALib::Renderer->GetArchetypeLodCount(handle, &levels) == 0 && decorationLod < levels &&
            DALib::Renderer->GetArchetypeCurrentLod(handle, &previousLod) == 0 &&
            DALib::Renderer->SetArchetypeLod(handle, decorationLod) == 0;
        if (DALib::Engine->QueryEngineComponent(EngineIndex, const_cast<char*>(Iids::Mesh),
                                                reinterpret_cast<void**>(&Mesh)) < 0)
        {
            if (changedLod)
                DALib::Renderer->SetArchetypeLod(handle, previousLod);
            // 0x00525a54..0x00525a8b: no mesh block, whatever was handed out released, and
            // no vertex source descriptor.
            This->Mesh = nullptr;
            if (RMesh != nullptr)
                RMesh->Release();
            if (Mesh != nullptr)
                Mesh->Release();
            return;
        }
        // 0x00525a90..0x00525ac5: IMesh slot 9 (0, 1), slot 14 into the material while there is
        // none, slot 13 into the primitive type, slot 10.
        Mesh->OpenFaceGroup(0, 1);
        if (This->Material == nullptr)
            Mesh->GetFaceGroupMaterial(&This->Material);
        Mesh->GetFaceGroupPrimitiveType(&This->PrimitiveType);
        Mesh->CloseFaceGroup();
        // 0x00525ad8..0x00525aee: IRenderableMesh.
        DALib::Engine->QueryEngineComponent(EngineIndex,
                                            const_cast<char*>(Iids::RenderableMesh),
                                            reinterpret_cast<void**>(&RMesh));
        if (changedLod)
            DALib::Renderer->SetArchetypeLod(handle, previousLod);
        if (!RMesh)
        {
            Mesh->Release();
            return;
        }
        // 0x00525af1..0x00525b12: the block, operator new(0x10) zeroed.
        FCliDynamicAsteroidMesh* const Block =
            static_cast<FCliDynamicAsteroidMesh*>(::operator new(sizeof(FCliDynamicAsteroidMesh)));
        Block->Verts = nullptr;
        Block->Indices = nullptr;
        Block->IndexCount = 0;
        Block->VertCount = 0;
        This->Mesh = Block;
        // 0x00525b1a..0x00525ba9: vertex count (slot 3), operator new(count * 0x2c) (the
        // per-vertex texcoord constructors FUN_0043d950 write nothing), the total, then the
        // vertices in FVF 0x252 (slot 4).
        RMesh->GetVertexCount(&Block->VertCount);
        Block->Verts = static_cast<unsigned char*>(
            ::operator new(static_cast<unsigned>(Block->VertCount) * 0x2c));
        This->MeshVertTotal += static_cast<unsigned>(Block->VertCount);
        RMesh->CopyVertexData(Block->Verts, 0x252u,
                     0, Block->VertCount);
        // 0x00525bac..0x00525c0c: index count (slot 5), operator new(count * 2), the indices
        // (slot 6), the total.
        RMesh->GetIndexCount(&Block->IndexCount);
        Block->Indices = static_cast<unsigned short*>(
            ::operator new(static_cast<unsigned>(Block->IndexCount) * 2));
        RMesh->CopyIndices(&Block->Indices, Block->IndexCount);
        This->MeshIndexTotal += static_cast<unsigned>(Block->IndexCount);
        // 0x00525c0a..0x00525c3a: both interfaces released.
        if (RMesh != nullptr)
            RMesh->Release();
        if (Mesh != nullptr)
            Mesh->Release();
    }

    // 0x00525c3d..0x00525c54: FUN_0051feb0(&MeshDesc, the block's vertices, the total's low
    // word) -- with no archetype too, through whatever +0xb0 holds (no null test).
    CliAsteroidFillVertexSource(&This->MeshDesc, This->Mesh->Verts,
                                static_cast<unsigned short>(This->MeshVertTotal));
}

FCliDynamicAsteroidGameobj* CliDynamicAsteroidSpawn(FCliDynamicAsteroid* This)
{
    // FUN_00526650. 0x0052666b..0x005266da: operator new(0xc8) and the inlined ctor.
    FCliDynamicAsteroidGameobj* const Go = new FCliDynamicAsteroidGameobj(This);
    // 0x005266de..0x005266ee: vt+0x168 create(the archetype).
    Go->create(This->Arch);
    // 0x005266f4..0x0052675d: the object narrowed by class & 0x4001 (null otherwise, not
    // tested) gets CDynamicAsteroid::init({the active system, zero velocity, zero spin}).
    CObject* const Obj = Go->GetObject();
    CDynamicAsteroid* const Dynamic =
        (Obj != nullptr &&
         (static_cast<unsigned>(Obj->ObjectClass) & 0x4001u) == 0x4001u)
            ? static_cast<CDynamicAsteroid*>(Obj)
            : nullptr;
    CDynamicAsteroid::CreateParms Parms;
    Parms.CollisionGroupId = 0;
    Parms.Velocity.x = 0.0f;
    Parms.Velocity.y = 0.0f;
    Parms.Velocity.z = 0.0f;
    Parms.AngularVelocity.x = 0.0f;
    Parms.AngularVelocity.y = 0.0f;
    Parms.AngularVelocity.z = 0.0f;
    Parms.CollisionGroupId = StarSysGetActiveSystemId();
    Dynamic->init(Parms);
    // 0x00526763..0x00526772: collisions off while it waits to be placed.
    if (Go->GetObject() != nullptr)
        PhySys::SetCollisionState(Go->GetObject(), false);
    // 0x00526775..0x00526781: slot 92 (FUN_00539740), then FUN_00540c30(Go, 0).
    Go->Slot170();
    ClientObjDb_RegisterGameobj(Go, false);
    Go->bActive = 0;
    Go->bPlaced = 0;
    return Go;
}

void CliDynamicAsteroidUpdate(FCliDynamicAsteroid* This, FSpaceCamera* Cam, float Dt,
                              Exclusion::AsteroidExclusionZoneMgr* ExclusionMgr)
{
    // FUN_00525c80 (RET 0xc). Dt is not read.
    (void)Dt;

    if (GetGameOption(kGameOptDynAsteroids) == 0)
    {
        // 0x00525c9b..0x00525cf1: DYN_ASTEROIDS off -- every slot released, the array freed.
        if (This->SlotPtrs == nullptr)
            return;
        for (int Index = 0; Index < This->SlotCount; ++Index)
        {
            if (This->SlotPtrs[Index] == nullptr)
                continue;
            This->SlotPtrs[Index]->Slot15c(true);
            This->SlotPtrs[Index] = nullptr;
        }
        ::operator delete(This->SlotPtrs);
        This->SlotPtrs = nullptr;
        return;
    }

    if (This->SlotPtrs == nullptr)
    {
        // 0x00525cf8..0x00525d40: the array rebuilt at ftol(CountIni * DetailScale + 0.5).
        This->SlotCount = static_cast<int>(
            static_cast<double>(This->CountIni) * This->DetailScale + 0.5f);
        This->SlotPtrs = static_cast<FCliDynamicAsteroidGameobj**>(::operator new(
            static_cast<unsigned>(This->SlotCount) * sizeof(FCliDynamicAsteroidGameobj*)));
        for (int Index = 0; Index < This->SlotCount; ++Index)
            This->SlotPtrs[Index] = nullptr;
    }

    // 0x00525d42..0x00525da5: the spawn centre -- the camera position plus the view axis (the
    // orientation's third column, +0x8 / +0x14 / +0x20) times -PlacementRadiusInner.
    ICamera* const Camera = AsCamera(Cam);
    float const* const Orient = Camera->GetOrientation();
    float const NegInner = -This->PlacementRadiusInner;
    float const OffsetX = Orient[2] * NegInner;
    float const OffsetY = Orient[5] * NegInner;
    float const OffsetZ = Orient[8] * NegInner;
    float const* const CamPos = Camera->GetPosition();
    Vector Centre;
    Centre.x = OffsetX + CamPos[0];
    Centre.y = OffsetY + CamPos[1];
    Centre.z = OffsetZ + CamPos[2];
#ifdef FREELANCER_RP9
    // Nomad Legacy Engine band_thickness: the zone's plane through its centre (origin O, normal N = local Y,
    // in-plane U / V), and the camera itself as the centre of recycling and placement.
    float const BandThickness = This->Zone != nullptr ? DynamicBandOf(This) : 0.0f;
    float BandO[3] = {0.0f, 0.0f, 0.0f}, BandN[3] = {0.0f, 1.0f, 0.0f};
    float BandU[3] = {1.0f, 0.0f, 0.0f}, BandV[3] = {0.0f, 0.0f, 1.0f};
    if (BandThickness > 0.0f)
    {
        Centre.x = CamPos[0];
        Centre.y = CamPos[1];
        Centre.z = CamPos[2];
        FTransform ZoneXf;
        static_assert(sizeof(FTransform) == sizeof(Transform), "FTransform matches Transform");
        memcpy(&ZoneXf, &This->Zone->GetTransform(), sizeof(ZoneXf));
        I3DMathEngine* const Math = Acquire3DMathEngine();
        FVector const Local[4] = {{0.0f, 0.0f, 0.0f}, {1.0f, 0.0f, 0.0f}, {0.0f, 1.0f, 0.0f}, {0.0f, 0.0f, 1.0f}};
        FVector World[4];
        for (int K = 0; K < 4; ++K)
            Math->TransformXform(World[K], ZoneXf, Local[K]);
        BandO[0] = World[0].X;
        BandO[1] = World[0].Y;
        BandO[2] = World[0].Z;
        float const NRaw[3] = {World[2].X - BandO[0], World[2].Y - BandO[1], World[2].Z - BandO[2]};
        float const URaw[3] = {World[1].X - BandO[0], World[1].Y - BandO[1], World[1].Z - BandO[2]};
        float const NLength = std::sqrt(NRaw[0] * NRaw[0] + NRaw[1] * NRaw[1] + NRaw[2] * NRaw[2]);
        if (NLength > 0.0f)
            for (int K = 0; K < 3; ++K)
                BandN[K] = NRaw[K] / NLength;
        // U re-orthogonalised against N, V = N x U.
        float const UN = URaw[0] * BandN[0] + URaw[1] * BandN[1] + URaw[2] * BandN[2];
        float UOrtho[3] = {URaw[0] - BandN[0] * UN, URaw[1] - BandN[1] * UN, URaw[2] - BandN[2] * UN};
        float const ULength = std::sqrt(UOrtho[0] * UOrtho[0] + UOrtho[1] * UOrtho[1] + UOrtho[2] * UOrtho[2]);
        if (ULength > 0.0f)
        {
            for (int K = 0; K < 3; ++K)
                BandU[K] = UOrtho[K] / ULength;
            BandV[0] = BandN[1] * BandU[2] - BandN[2] * BandU[1];
            BandV[1] = BandN[2] * BandU[0] - BandN[0] * BandU[2];
            BandV[2] = BandN[0] * BandU[1] - BandN[1] * BandU[0];
        }
    }
#endif

    // 0x00525da9..0x00525e03: no spawning while the player's ship (class & 0x503) is in a
    // tradelane; otherwise only when there is no zone or its immersion at the centre is above
    // 0.001 (FCOMP, TEST AH,0x41 / JZ -> allowed).
    FClientGameobj* const PlayerGo =
        static_cast<FClientGameobj*>(static_cast<IObjRW*>(GetPlayerObjRW()));
    CObject* const PlayerObj = (PlayerGo != nullptr) ? PlayerGo->GetObject() : nullptr;
    if (PlayerObj != nullptr &&
        (static_cast<unsigned>(PlayerObj->ObjectClass) & 0x503u) == 0x503u &&
        static_cast<CShip*>(PlayerObj)->is_using_tradelane())
    {
        This->bSpawnAllowed = 0;
    }
    else if (This->Zone != nullptr && !(This->Zone->GetImmersion(Centre) > kSpawnImmersion))
    {
        This->bSpawnAllowed = 0;
    }
    else
    {
        This->bSpawnAllowed = 1;
    }
    // 0x00525e07..0x00525e2d: an excluded centre (vt+4 is_excluded, type 3) blocks it too.
    if (This->bSpawnAllowed != 0 && ExclusionMgr != nullptr)
    {
        This->bSpawnAllowed =
            ExclusionMgr->is_excluded(Centre, Exclusion::EOT_DynamicAsteroid, nullptr) ? 0 : 1;
    }

    // 0x00525e30..0x00525e62: r^2, the recycle distance r^2 * 1.05 and the fade band r^2 * 0.35
    // (both kept as doubles), and the start of the band (recycle - fade).
    float const Radius = This->PlacementRadius;
    double const RadiusSq = static_cast<double>(Radius) * Radius;
    double const FarSq = kFarFactor * RadiusSq;
    double const FadeSq = RadiusSq * kFadeFactor;
    double const BandStart = FarSq - FadeSq;
    This->bAnyVisible = 0;
#ifdef FREELANCER_RP9
    float FadeFraction = 0.0f, FadeSeconds = 0.0f;
    const bool SmoothVolumeFade = NebulaVolume::DynamicAsteroidFade(This->Zone, &FadeFraction, &FadeSeconds);
#endif

    for (int Index = 0; Index < This->SlotCount; ++Index)
    {
        FCliDynamicAsteroidGameobj* Go = This->SlotPtrs[Index];
        float DistSq = 0.0f;
        bool bFade = false;
        if (Go != nullptr && Go->bPlaced != 0)
        {
            // 0x00525e84..0x00525ec3: the squared distance to the centre (z, y, then x),
            // stored as a float; inside the recycle distance (TEST AH,0x41 / JNZ) -> the fade.
            Vector const& Pos = Go->get_position();
            float const Dx = Pos.x - Centre.x;
            float const Dy = Pos.y - Centre.y;
            float const Dz = Pos.z - Centre.z;
            DistSq = (Dz * Dz + Dy * Dy) + Dx * Dx;
            if (!(DistSq > FarSq))
                bFade = true;
            else
                Go->bPlaced = 0;                                              // 0x00525ecf
        }

        if (bFade)
        {
            // 0x00526121..0x0052616b: alpha 1.0 inside the band start, else (recycle - d^2) /
            // fade; it counts as visible above 0.005.
            if (This->SlotPtrs[Index]->bActive == 0)
                continue;
            double Alpha = 1.0;
            if (DistSq > BandStart)
                Alpha = (FarSq - DistSq) / FadeSq;
#ifdef FREELANCER_RP9
            if (SmoothVolumeFade)
            {
                const double FarRadius = std::sqrt(FarSq);
                const double Distance = std::sqrt((double)DistSq);
                double Keep = (FarRadius - Distance) / (FarRadius * FadeFraction);
                Keep = Keep < 0.0 ? 0.0 : (Keep > 1.0 ? 1.0 : Keep);
                Alpha = Keep * Keep * (3.0 - 2.0 * Keep);
                // Long temporal fade only at the distant recycling edge. A nearby asteroid
                // becomes crisp in 0.12 s instead of remaining transparent as the player passes it.
                const double FarWeight = 1.0 - Keep;
                const double Seconds = 0.12 + (FadeSeconds > 0.12 ? FadeSeconds - 0.12 : 0.0) *
                                                  FarWeight * FarWeight;
                const double Rise = (Dt > 0.0f ? (double)Dt : 0.0) / Seconds;
                if (Alpha > Go->Alpha + Rise)
                    Alpha = Go->Alpha + Rise;
            }
            // Fog supplies the atmospheric fading. The mesh itself stays solid
            // inside an actual nebula, including at the recycling sphere's edge.
            if (NebulaVolume::DynamicAsteroidOpaqueAt(&Go->get_position().x))
                Alpha = 1.0;
#endif
            This->SlotPtrs[Index]->Alpha = static_cast<float>(Alpha);
            if (Alpha > kVisibleAlpha)
                This->bAnyVisible = 1;
            continue;
        }

        if (This->bSpawnAllowed == 0)
        {
            // 0x0052616d..0x00526184: out of range with spawning blocked -- released.
            if (This->SlotPtrs[Index] != nullptr)
            {
                This->SlotPtrs[Index]->Slot15c(true);
                This->SlotPtrs[Index] = nullptr;
            }
            continue;
        }

#ifdef FREELANCER_RP9
        // Nomad Legacy Engine band_thickness: this slot's point in the slab, decided before a gameobj is
        // made for it. The height target is bell-shaped about the plane; the point is on the
        // placement sphere about the camera at that height.
        Vector BandPlace;
        bool bBandPlace = false;
        if (BandThickness > 0.0f)
        {
            float const Target = BandThickness * (rand() / 32768.0f + rand() / 32768.0f + rand() / 32768.0f - 1.5f) * 0.8f;
            float const CamHeight = (CamPos[0] - BandO[0]) * BandN[0] + (CamPos[1] - BandO[1]) * BandN[1] +
                                    (CamPos[2] - BandO[2]) * BandN[2];
            float const Dv = Target - CamHeight;
            bool bReject = std::fabs(Dv) >= This->PlacementRadius;
            if (!bReject)
            {
                float const Across = std::sqrt(This->PlacementRadius * This->PlacementRadius - Dv * Dv);
                float const Angle = rand() / 32768.0f * 6.2831853f;
                float const Cos = std::cos(Angle) * Across;
                float const Sin = std::sin(Angle) * Across;
                BandPlace.x = CamPos[0] + BandN[0] * Dv + BandU[0] * Cos + BandV[0] * Sin;
                BandPlace.y = CamPos[1] + BandN[1] * Dv + BandU[1] * Cos + BandV[1] * Sin;
                BandPlace.z = CamPos[2] + BandN[2] * Dv + BandU[2] * Cos + BandV[2] * Sin;
                bReject = !(This->Zone->GetImmersion(BandPlace) > kSpawnImmersion) ||
                          (ExclusionMgr != nullptr &&
                           ExclusionMgr->is_excluded(BandPlace, Exclusion::EOT_DynamicAsteroid, nullptr));
            }
            if (bReject)
            {
                // Released like the spawning-blocked path: it is tried again next frame.
                if (This->SlotPtrs[Index] != nullptr)
                {
                    This->SlotPtrs[Index]->Slot15c(true);
                    This->SlotPtrs[Index] = nullptr;
                }
                continue;
            }
            bBandPlace = true;
        }
#endif

        // 0x00525ee1..0x00525f55: an empty slot gets a new gameobj (FUN_00526650); both
        // conditions below only warn.
        if (This->SlotPtrs[Index] == nullptr)
        {
            This->SlotPtrs[Index] = CliDynamicAsteroidSpawn(This);
#ifdef FREELANCER_ADOXA
            // Nomad Legacy Engine, adoxa's dynastex.dll (0x00525eec): remember the archetype's hit_pts.
            if (This->SlotPtrs[Index] != nullptr && This->SlotPtrs[Index]->GetObject() != nullptr &&
                NOMAD_PLUGIN_ON("dynastex"))
            {
                FDynastexHealth Entry;
                Entry.HitPts = This->SlotPtrs[Index]->GetObject()->get_archetype()->HitPts;
                Entry.Health = Entry.HitPts;
                DynastexHealth()[This->SlotPtrs[Index]] = Entry;
            }
#endif
        }
        if (This->SlotPtrs[Index] == nullptr)
        {
            FDUMP(0x100002, "%s(%d) : *** WARNING: %s", kCliAsteroidSourceFile, 0x986,
                  "dynamic asteroid not created");
        }
        if (This->SlotPtrs[Index]->bPlaced != 0)
        {
            FDUMP(0x100002, "%s(%d) : *** WARNING: %s", kCliAsteroidSourceFile, 0x988,
                  "dynamic asteroid should be flagged as !valid_pos");
        }

        // 0x00525f58..0x00525fa5: a random point on the placement sphere about the centre.
        float const PlaceRadius = This->PlacementRadius;
        Vector Place;
#ifdef FREELANCER_RP9
        if (bBandPlace)
            Place = BandPlace;
        else
#endif
        {
            Vector const Unit = random_on_unit_sphere();
            Place.x = PlaceRadius * Unit.x + Centre.x;
            Place.y = PlaceRadius * Unit.y + Centre.y;
            Place.z = PlaceRadius * Unit.z + Centre.z;
        }

        // 0x00525fa9..0x00526002: the old effect dropped (FUN_004fcef0), collisions off, the
        // placement (FUN_00525200), collisions on.
        Go = This->SlotPtrs[Index];
        CliEffectListRemove(&Go->EffectList, Go->Companion);
        if (This->SlotPtrs[Index]->GetObject() != nullptr)
            PhySys::SetCollisionState(This->SlotPtrs[Index]->GetObject(), false);
        This->SlotPtrs[Index]->Place(&Place, This->MaxVelocity, This->MaxAngularVelocity);
#ifdef FREELANCER_RP9
        if (NebulaVolume::DynamicAsteroidOpaqueAt(&Place.x))
            This->SlotPtrs[Index]->Alpha = 1.0f;
        else if (SmoothVolumeFade)
            This->SlotPtrs[Index]->Alpha = 0.0f;
#endif
        if (This->SlotPtrs[Index]->GetObject() != nullptr)
            PhySys::SetCollisionState(This->SlotPtrs[Index]->GetObject(), true);

        // 0x00526005..0x00526079: an effect that is still alive (a particle without the
        // deactivated bit, an active sound, a light without anim keys -- the keep tests of
        // FUN_004fd040) warns and is dropped.
        Go = This->SlotPtrs[Index];
        Archetype::DynamicAsteroid* const Arch = This->Arch;
        FParticleEffect* const Particle = static_cast<FParticleEffect*>(Go->Companion[2]);
        ISoundSource* const Sound = static_cast<ISoundSource*>(Go->Companion[1]);
        FGameLight* const Light = static_cast<FGameLight*>(Go->Companion[3]);
        bool bLive = false;
        if (Particle != nullptr && (Particle->Flags08 & 2u) == 0u)
            bLive = true;
        else if (Sound != nullptr && Sound->IsActive() != 0)
            bLive = true;
        else if (Light != nullptr && Light->Anim.Keys == nullptr)
            bLive = true;
        if (bLive)
        {
            FDUMP(0x100002, "%s(%d) : *** WARNING: %s", kCliAsteroidSourceFile, 0x87c,
                  "dynamic asteroid effect already created");
            CliEffectListRemove(&Go->EffectList, Go->Companion);
        }

        // 0x0052607e..0x005260fc: the archetype companion's particle_effect (+0x58 set, +0x54
        // not empty) as a one-shot on the gameobj -- FUN_00503070 on DAT_00674c60 with an
        // identity frame (FUN_004215b0, zero position), the engine index (vt+0x1c) and the
        // companion slot (+0xb8).
        Archetype::ICliObj* const CliComp = Arch->Companion;
        if (CliComp != nullptr && Archetype::CliDynamicAsteroidHasParticleEffect(CliComp))
        {
            FTransform Frame;
            Frame.Rotation.D[0][0] = 1.0f;
            Frame.Rotation.D[0][1] = 0.0f;
            Frame.Rotation.D[0][2] = 0.0f;
            Frame.Rotation.D[1][0] = 0.0f;
            Frame.Rotation.D[1][1] = 1.0f;
            Frame.Rotation.D[1][2] = 0.0f;
            Frame.Rotation.D[2][0] = 0.0f;
            Frame.Rotation.D[2][1] = 0.0f;
            Frame.Rotation.D[2][2] = 1.0f;
            Frame.Translation.X = 0.0f;
            Frame.Translation.Y = 0.0f;
            Frame.Translation.Z = 0.0f;
            int const EngineIndex = static_cast<int>(Go->get_index());
            ID_String const* const EffectId = Archetype::CliDynamicAsteroidParticleEffect(CliComp);
            if (!EffectId->IsEmpty())
            {
                CliCreateEffectOneShot(FindEffectArch(&EffectId->Id), Go, EngineIndex, &Frame,
                                       Go->Companion);
            }
        }

#ifdef FREELANCER_ADOXA
        // Nomad Legacy Engine, adoxa's dynastex.dll (0x0052610e): fresh health, +-10%, on every placement.
        {
            std::map<FCliDynamicAsteroidGameobj const*, FDynastexHealth>::iterator const Found =
                DynastexHealth().find(This->SlotPtrs[Index]);
            if (Found != DynastexHealth().end())
            {
                float Variance = Found->second.HitPts * 0.1f;
                Variance = 2.0f * Variance * static_cast<float>(rand()) / RAND_MAX - Variance;
                Found->second.Health = Found->second.HitPts + Variance;
            }
        }
#endif
        // 0x00526101..0x0052611b.
        This->SlotPtrs[Index]->bPlaced = 1;
        This->SlotPtrs[Index]->bActive = 1;
        This->bAnyVisible = 1;
    }
}

#ifdef FREELANCER_RP9
void CliDynamicAsteroidDrawShadow(FCliDynamicAsteroidGameobj* Go, FSpaceCamera* Cam)
{
    if (!Go || !Cam || !Go->bActive || Go->Alpha < 1.0f ||
        GetGameOption(kGameOptDynAsteroids) == 0) return;
    FCliDynamicAsteroid* This = Go->GetOwner();
    if (!This || !This->Mesh || This->MeshDesc.SrcCount <= 0) return;
    FVertexMemoryLock Lock;
    IVertexBufferManager* VbMgr = DALib::VertexBuffer;
    if (VbMgr->LockVertexMemory(static_cast<unsigned>(This->MeshDesc.SrcFvf),
                              static_cast<unsigned>(This->MeshDesc.SrcCount), &Lock) < 0) return;
    VbMgr->CopyVertexData(Lock.Vertices, Lock.Listing.Fvf, &This->MeshDesc, 0, This->MeshDesc.SrcCount);
    VbMgr->UnlockVertexMemory(&Lock);
    if (This->Material) This->Material->Bind(nullptr);
    IRenderPipeline* Pipe = DALib::Pipeline;
    ApplyRsTable(Pipe, kRsDynOpaque);
    Pipe->SetRenderState(D3DRS_ALPHAREF, 0x7f);
    D3DMATERIAL8 Material = {};
    Material.Diffuse.a = 1.0f; // cutouts must not inherit the previous hull's fade
    Pipe->SetMaterial(&Material);
    FTransform View, World;
    std::memcpy(&View, AsCamera(Cam)->GetViewTransform(), sizeof(View));
    std::memcpy(&World, &Go->get_transform(), sizeof(World));
    int bModelview = 1;
    Pipe->GetPipelineState(7, &bModelview);
    if (bModelview)
    {
        FTransform Combined;
        CliAsteroidMathEngine()->MulTransform(Combined, View, World);
        Pipe->SetModelview(reinterpret_cast<float const*>(&Combined));
    }
    else
    {
        Pipe->SetWorld(reinterpret_cast<float const*>(&World));
        Pipe->SetView(reinterpret_cast<float const*>(&View));
    }
    Pipe->DrawIndexedPrimitiveVb(This->PrimitiveType, Lock.Listing.VertexBuffer,
        static_cast<unsigned>(Lock.Listing.BaseVertex), static_cast<unsigned>(This->MeshDesc.SrcCount),
        This->Mesh->Indices, static_cast<unsigned>(This->Mesh->IndexCount), 0);
}
#endif

void CliDynamicAsteroidDraw(FCliDynamicAsteroid* This, FSpaceCamera* Cam,
                            unsigned char* bAmbientDone, FCliAsteroid* Field)
{
    // FUN_005261b0 (RET 0xc). 0x005261b9..0x005261e1: DYN_ASTEROIDS, a slot array, a camera.
    if (GetGameOption(kGameOptDynAsteroids) == 0)
        return;
    if (This->SlotPtrs == nullptr)
        return;
    if (Cam == nullptr)
        return;

    // 0x005261e7..0x005261fd: the camera position into +0x28 (read by the loot roll).
    ICamera* const Camera = AsCamera(Cam);
    float const* const CamPos = Camera->GetPosition();
    This->CameraPos[0] = CamPos[0];
    This->CameraPos[1] = CamPos[1];
    This->CameraPos[2] = CamPos[2];
    if (This->bAnyVisible == 0)
        return;

    // 0x0052620b..0x00526262: the mesh copy into vertex memory -- lock (FVF +0xa0, count
    // +0xa4), copy (to lock[3], lock[1], the descriptor, 0, count), unlock.
    IVertexBufferManager* const VbMgr = DALib::VertexBuffer;
    FVertexMemoryLock Lock;
    if (VbMgr->LockVertexMemory(static_cast<unsigned int>(This->MeshDesc.SrcFvf),
                                static_cast<unsigned int>(This->MeshDesc.SrcCount), &Lock) < 0)
    {
        // 0x0052632d..0x0052635a.
        FDUMP(0x100002, "%s(%d) : *** WARNING: %s", kCliAsteroidSourceFile, 0x9bd,
              "could not lock the vertex buffer for dynamic asteroids");
        return;
    }
    VbMgr->CopyVertexData(Lock.Vertices, Lock.Listing.Fvf, &This->MeshDesc, 0, This->MeshDesc.SrcCount);
    VbMgr->UnlockVertexMemory(&Lock);

    // 0x00526265..0x00526274: the material's slot 8 with 0.
    if (This->Material != nullptr)
        This->Material->Bind(nullptr);

#ifdef FREELANCER_RP9
    // Nomad Legacy Engine (IRPRockNormals): the [DynamicAsteroids] rocks of a field are drawn right here, as one
    // shared mesh and material through DrawIndexedPrimitiveVb, never through the scene's object list
    // or FMaterial::Submit, so neither the object scope nor the texture profile reaches them. Open
    // the scope for the whole group; ice, nomad, lair and dyson models keep their own shaders.
    struct RockGroupScope
    {
        IRPRockNormals* Rock = nullptr;
        IRPLocalShadows* Surface = nullptr;
        ~RockGroupScope() {
            if(Surface) {Surface->SetLocalShadowReceiver(0);Surface->Release();}
            if (Rock) { Rock->SetRockNormalScope(RPRockOff, 0); Rock->Release(); }
        }
    } rockScope;
    DALib::Pipeline->QueryInterface(Iids::RPLocalShadows,reinterpret_cast<void**>(&rockScope.Surface));
    {
        // Class and size of a group never change: work them out once.
        static std::unordered_map<const FCliDynamicAsteroid*, std::pair<unsigned, float>> Known;
        auto Found = Known.find(This);
        if (Found == Known.end())
        {
            unsigned RockClass = RPRockOff;
            float Radius = 0;
            const char* Model = This->Arch ? This->Arch->DaArchetype.Value : nullptr;
            if (!RockNormalExcludedModel(Model))
            {
                std::string Lower(Model ? Model : "");
                for (char& C : Lower) if (C >= 'A' && C <= 'Z') C = char(C - 'A' + 'a');
                RockClass = Lower.find("debris") != std::string::npos ? RPRockDebris : RPRockAsteroid;
                // The group's own size: the farthest vertex of its mesh from the origin.
                if (This->Mesh && This->Mesh->Verts)
                {
                    double Far2 = 0;
                    for (int V = 0; V < This->Mesh->VertCount; ++V)
                    {
                        const float* P = reinterpret_cast<const float*>(This->Mesh->Verts + V * 0x2C);
                        Far2 = (std::max)(Far2, double(P[0]) * P[0] + double(P[1]) * P[1] + double(P[2]) * P[2]);
                    }
                    Radius = float(std::sqrt(Far2));
                }
            }
            Found = Known.emplace(This, std::make_pair(RockClass, Radius)).first;
        }
        if (Found->second.first != RPRockOff && DALib::Pipeline &&
            DALib::Pipeline->QueryInterface(Iids::RPRockNormals, reinterpret_cast<void**>(&rockScope.Rock)) >= 0 &&
            rockScope.Rock)
            rockScope.Rock->SetRockNormalScope(Found->second.first, Found->second.second);
        else
            rockScope.Rock = nullptr;
    }
#endif

    // 0x00526277..0x005262d1: the opaque table, D3DRS_ALPHAREF (0x18) saved, then 5.
    IRenderPipeline* const Pipe = DALib::Pipeline;
    ApplyRsTable(Pipe, kRsDynOpaque);
    int SavedAlphaBlend = 0;
    Pipe->GetRenderState(D3DRS_ALPHAREF, &SavedAlphaBlend);
    Pipe->SetRenderState(D3DRS_ALPHAREF, 5);

    // 0x005262d7..0x00526379: the 0x44-byte material block zeroed; diffuse = +0xbc..+0xc4;
    // ambient = +0xc8..+0xd0 with LIGHTING (0x18) on, else the diffuse (and its alpha).
    unsigned char bBlending = 0;
    float MaterialBlock[0x11] = {};
    int const bLighting = GetGameOption(kGameOptLighting);
    MaterialBlock[0] = This->TintedDiffuse0;
    MaterialBlock[1] = This->TintedDiffuse1;
    MaterialBlock[2] = This->TintedDiffuse2;
    if (bLighting != 0)
    {
        MaterialBlock[4] = This->TintedAmbient0;
        MaterialBlock[5] = This->TintedAmbient1;
        MaterialBlock[6] = This->TintedAmbient2;
    }
    else
    {
        MaterialBlock[4] = MaterialBlock[0];
        MaterialBlock[7] = MaterialBlock[3];
        MaterialBlock[5] = MaterialBlock[1];
        MaterialBlock[6] = MaterialBlock[2];
    }

    // 0x00526379..0x00526398: the camera's view transform (vt+0x40), 12 floats.
    FTransform View;
    std::memcpy(&View, Camera->GetViewTransform(), sizeof(View));

    for (int Index = 0; Index < This->SlotCount; ++Index)
    {
        FCliDynamicAsteroidGameobj* const Go = This->SlotPtrs[Index];
        if (Go == nullptr || Go->bActive == 0)
            continue;
        // 0x005263c1..0x005263d2: FCOMP 0.005, TEST AH,0x41 / JNP -- below or equal skips.
        if (Go->Alpha <= kVisibleAlpha)
            continue;

        // 0x005263d8..0x005263fd: the field's ambient pass once per frame (FUN_00522700 with
        // 100.0f).
        if (*bAmbientDone == 0)
        {
            CliAsteroidLightAround(Field, Cam, 100.0f);
            *bAmbientDone = 1;
        }

#ifdef FREELANCER_RP9
        // The ambient pass above refreshes the field's actual fog source.
        // Dynamic rocks bypass DrainBucket, so scope them explicitly as well.
        if(rockScope.Surface)
            rockScope.Surface->SetLocalShadowReceiver((SpaceNativeNebulaObject(Go,Cam) ? 256u : 0u) |
                NebulaFogShapeScope(reinterpret_cast<FNebulaEffect const*>(uintptr_t(Field->ZeroD4))));
#endif

        // 0x00526400..0x005264ba: the slot's frame (vt+0x10, 12 floats); pipeline state 7 set
        // -> MulTransform(view, world) into the modelview; otherwise world and view apart.
        FTransform World;
        std::memcpy(&World, &This->SlotPtrs[Index]->get_transform(), sizeof(World));
        int bModelview = 1;
        Pipe->GetPipelineState(7, &bModelview);
        if (bModelview != 0)
        {
            FTransform Combined;
            CliAsteroidMathEngine()->MulTransform(Combined, View, World);
            FTransform Modelview = Combined;
            Pipe->SetModelview(reinterpret_cast<float const*>(&Modelview));
        }
        else
        {
            Pipe->SetWorld(reinterpret_cast<float const*>(&World));
            Pipe->SetView(reinterpret_cast<float const*>(&View));
        }

        // 0x005264bd..0x00526571: the alpha into the material's diffuse alpha; not below 1.0
        // (FCOMP 1.0, TEST AH,5 / JP) -> the opaque table and ALPHAREF 0x7f every time;
        // below 1.0 -> the blend table and 5, once until an opaque slot resets the flag.
        MaterialBlock[3] = This->SlotPtrs[Index]->Alpha;
        if (!(MaterialBlock[3] < 1.0f))
        {
            ApplyRsTable(Pipe, kRsDynOpaque);
            Pipe->SetRenderState(D3DRS_ALPHAREF, 0x7f);
            bBlending = 0;
        }
        else if (bBlending == 0)
        {
            ApplyRsTable(Pipe, kRsDynBlend);
            Pipe->SetRenderState(D3DRS_ALPHAREF, 5);
            bBlending = 1;
        }

        // 0x00526576..0x005265be: the material, then DrawIndexedPrimitiveVb(prim +0xac,
        // lock[0], lock[2], count +0xa4, the indices, their count, 0).
#ifdef FREELANCER_RP9
        // Nomad Legacy Engine: the rocks are drawn here, not through the scene's object list, so the
        // local-shadow receiver path never sees them. In a planet's (or ring's) shadow their
        // direct light (diffuse) drops to [Render] dynamic_asteroid_shadow_floor; ambient stays.
        static float const S_Floor = (std::max)(0.0f, (std::min)(1.0f,
            NomadConfigFloat("Render", "dynamic_asteroid_shadow_floor", 0.15f)));
        float Lit[0x11];
        std::memcpy(Lit, MaterialBlock, sizeof(Lit));
        {
            Vector const& RockPos = This->SlotPtrs[Index]->get_position();
            float const Sunlit = S_Floor + (1.0f - S_Floor) * SolarSunlitAt(&RockPos.x);
            Lit[0] *= Sunlit;
            Lit[1] *= Sunlit;
            Lit[2] *= Sunlit;
        }
        Pipe->SetMaterial((const D3DMATERIAL8*)Lit);
#else
        Pipe->SetMaterial((const D3DMATERIAL8*)MaterialBlock);
#endif
        Pipe->DrawIndexedPrimitiveVb(This->PrimitiveType, Lock.Listing.VertexBuffer,
                                     static_cast<unsigned int>(Lock.Listing.BaseVertex),
                                     static_cast<unsigned int>(This->MeshDesc.SrcCount),
                                     This->Mesh->Indices,
                                     static_cast<unsigned int>(This->Mesh->IndexCount), 0);

        // 0x005265c4..0x005265ea: the particle's intensity = the alpha (vt+0xc), then the
        // effect list swept (FUN_004fd040).
        if (This->SlotPtrs[Index]->Companion[2] != nullptr)
        {
            ParticleSetIntensity(static_cast<FParticleEffect*>(This->SlotPtrs[Index]->Companion[2]),
                                 MaterialBlock[3]);
        }
        GameobjSweepEffectListRetail(&This->SlotPtrs[Index]->EffectList);
    }

    // 0x005265fb..0x0052663a: ALPHAREF restored, the opaque table again.
    Pipe->SetRenderState(D3DRS_ALPHAREF, SavedAlphaBlend);
    ApplyRsTable(Pipe, kRsDynOpaque);
}
