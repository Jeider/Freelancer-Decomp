#include "player_magnet.h"
#include "player_cargo_loading.h"
#include "player_magnet_controls.h"
#include "common_cobject.h"
#include "common_cequip.h"
#include "common_iface.h"
#include "common_id.h"
#include "menu_sound_arch.h"
#include "soundmanager.h"
#include "particle_effect.h"
#include "player_behavior.h"
#include "space_letterbox.h"
#include "space_camera.h"
#include "client_objdb.h"
#include "cli_tractor_beam.h"
#include "effect_type_list.h"
#include "texture_shapes.h"
#include "common_archetype.h"
#include "../../IVP/ivp_physics/ivp_surface_manager.h"
#include <algorithm>
#include <cmath>
#include <cstring>
#include <new>

namespace PlayerMagnet
{
namespace
{
FSimpleWatcher heldOwner;
unsigned short heldEquipment=0;
FParticleEffect* effect=nullptr;
float effectTime=0;
bool suspended = false;
ISoundSource* operating = nullptr;
unsigned operatingId = 0;

void StopOperatingSound()
{
    if (operating)
    {
        operating->Stop();
        operating->Release();
        operating = nullptr;
    }
    operatingId = 0;
}

void UpdateOperatingSound(CETractor const& tractor)
{
    unsigned id = TractorMagnet::GetSettings(*tractor.TractorArch()).operatingSound;
    if (id == operatingId) return;
    StopOperatingSound();
    if (!id) return;
    operatingId = id;
    ID_String cue{id};
    auto* arch = LookupClientSoundArch(&cue);
    if (!arch) return;
    operating = static_cast<ISoundSource*>(CreateClientEquipSoundEmitter(arch));
    if (!operating) return;
    auto pose = tractor.GetSourceTransform(false);
    operating->SetPose(tractor.GetOwner()->EngineInstanceId,reinterpret_cast<float const*>(&pose));
    operating->SetLooping(1);
    operating->Start(GetClientEquipSoundEmitterArch(operating),0);
}

IObjRW* Player() { return static_cast<IObjRW*>(GetPlayerObjRW()); }
CSimple* Simple(IObjRW* obj)
{
    auto* c=obj ? static_cast<IObjInspectImpl*>(obj)->Object : nullptr;
    return c && (c->ObjectClass&CObject::ClassSimple)==CObject::ClassSimple ? static_cast<CSimple*>(c) : nullptr;
}
CSimple* NearbyObject(CETractor const& tractor)
{
    auto* database = GetClientObjDb();
    if (!database) return nullptr;
    struct Iterator { void* cursor; void* list; unsigned mask; } iterator{nullptr, nullptr, ~0u};
    Vector point = TractorMagnet::GetPoint(tractor, true).Translation;
    CSimple* nearest = nullptr;
    float nearestDistance = 0;
    // Enumerate world objects directly. Scanner visibility, selection and
    // non_targetable do not participate in physical pickup.
    for (auto* object = database->GetNext(&iterator); object; object = database->GetNext(&iterator))
    {
        auto* candidate = Simple(object);
        if (object->is_dying() || TractorMagnet::CanGrab(tractor, candidate) != TractorMagnet::Result::Ready)
            continue;
        auto const& position = candidate->WorldPosition;
        Vector delta{position.x - point.x, position.y - point.y, position.z - point.z};
        float distance = delta.x*delta.x + delta.y*delta.y + delta.z*delta.z;
        if (!nearest || distance < nearestDistance)
        {
            nearest = candidate;
            nearestDistance = distance;
        }
    }
    return nearest;
}
CETractor* Held()
{
    auto* owner=heldOwner.get();
    return owner && owner->ObjectClass==CObject::ClassShip ?
        CETractor::cast(static_cast<CEqObj*>(owner)->EquipManager.FindByID(heldEquipment)) : nullptr;
}
bool HeldCenter(CETractor const& tractor, Vector& center)
{
    unsigned target = TractorMagnet::GetTarget(tractor);
    auto* database = GetClientObjDb();
    if (!target || !database) return false;
    auto* object = database->FindById(&target);
    auto* cargo = Simple(object);
    if (!cargo || object->is_dying() || !cargo->BodyPtr) return false;

    // Use the mass centre in the visible pose, not the previous physics step.
    float local[3] = {};
    if (cargo->SurfaceManager) cargo->SurfaceManager->get_mass_center(local);
    auto const& r = cargo->Orientation.E;
    auto const& p = cargo->WorldPosition;
    center = {p.x + r[0][0]*local[0] + r[0][1]*local[1] + r[0][2]*local[2],
              p.y + r[1][0]*local[0] + r[1][1]*local[1] + r[1][2]*local[2],
              p.z + r[2][0]*local[0] + r[2][1]*local[1] + r[2][2]*local[2]};
    return std::isfinite(center.x) && std::isfinite(center.y) && std::isfinite(center.z);
}
class MagnetBeam final : public FEffectBase
{
public:
    MagnetBeam() : FEffectBase(0x2d) {}
    void Kill() override { Flags08 |= 2; }
    unsigned char IsAlive() override { return (Flags08 & 2) == 0; }
    unsigned char TickDraw(float, FSpaceCamera*) override { return 1; }
    float GetWorldPos(FVector* out) override
    {
        auto* tractor = Held();
        if (!tractor) return 0;
        Vector source = TractorMagnet::GetBeamSource(*tractor,true,IsFirstPersonCameraCurrent());
        *out = {source.x, source.y, source.z};
        Vector point = TractorMagnet::GetPoint(*tractor, true).Translation;
        Vector delta{point.x - source.x, point.y - source.y, point.z - source.z};
        float radius=std::sqrt(delta.x*delta.x + delta.y*delta.y + delta.z*delta.z)+5;
        Transform pose;Vector minimum,maximum;
        if (TractorMagnet::GetHeldPose(*tractor,pose,minimum,maximum))
        {
            Vector d{pose.Translation.x-source.x,pose.Translation.y-source.y,pose.Translation.z-source.z};
            Vector size{(std::max)(std::abs(minimum.x),std::abs(maximum.x)),
                        (std::max)(std::abs(minimum.y),std::abs(maximum.y)),
                        (std::max)(std::abs(minimum.z),std::abs(maximum.z))};
            radius=(std::max)(radius,std::sqrt(d.x*d.x+d.y*d.y+d.z*d.z)+
                (std::max)(8.f,2.3f*std::sqrt(size.x*size.x+size.y*size.y+size.z*size.z)+2));
        }
        Vector center;
        if (HeldCenter(*tractor, center))
        {
            Vector d{center.x-source.x, center.y-source.y, center.z-source.z};
            radius = (std::max)(radius, std::sqrt(d.x*d.x + d.y*d.y + d.z*d.z) + 5.f);
        }
        return radius;
    }
    unsigned char UpdateVisibility(float, FSpaceCamera* camera) override
    {
        return Held() && !suspended && !IsLetterboxVisible() && EffectInCameraView(this, camera);
    }
    unsigned char BuildGeometry(FSpaceCamera* camera) override
    {
        auto* tractor = Held();
        if (!tractor || suspended || IsLetterboxVisible()) return 0;
        float color[3] = {.3f, .8f, 1.f};
        auto* companion = reinterpret_cast<unsigned char const*>(tractor->TractorArch()->Companion);
        if (companion)
            for (int i = 0; i < 3; ++i) color[i] = companion[0x54 + i] / 255.f;
        Vector point = TractorMagnet::GetPoint(*tractor, true).Translation;
        PlayerCargoLoading::StarterContact(point);
        auto* line = G_EffectShapeDB.Find("line");
        DrawTractorBeamSegment(camera, TractorMagnet::GetBeamSource(*tractor,true,IsFirstPersonCameraCurrent()), point, point,
                              1.f, color, line);
        Vector center;
        if (HeldCenter(*tractor, center))
            DrawTractorBeamSegment(camera, point, center, center, 0.f, color, line);
        PlayerMagnetControls::Draw(*tractor,camera);
        return 1;
    }
};
MagnetBeam* beam = nullptr;
void StopEffect()
{
    if (effect)
    {
        ParticleEffectArmDeath(effect);
        ParticleEffectRelease(effect);
        effect=nullptr;
    }
    effectTime=0;
}
wchar_t const* Reason(TractorMagnet::Result reason,bool ru)
{
    using TractorMagnet::Result;
    switch (reason)
    {
    case Result::Disabled: return ru ? L"\u0423\u0441\u0442\u0440\u043e\u0439\u0441\u0442\u0432\u043e \u043d\u0435\u0434\u043e\u0441\u0442\u0443\u043f\u043d\u043e" : L"Device unavailable";
    case Result::NoTarget: return ru ? L"\u0412\u044b\u0431\u0435\u0440\u0438\u0442\u0435 \u043e\u0431\u044a\u0435\u043a\u0442" : L"Select an object";
    case Result::Self: return ru ? L"\u041d\u0435\u043b\u044c\u0437\u044f \u0437\u0430\u0445\u0432\u0430\u0442\u0438\u0442\u044c \u0441\u0432\u043e\u0439 \u043a\u043e\u0440\u0430\u0431\u043b\u044c" : L"Cannot grab your own ship";
    case Result::Immovable: return ru ? L"\u041e\u0431\u044a\u0435\u043a\u0442 \u0437\u0430\u043a\u0440\u0435\u043f\u043b\u0451\u043d \u0438\u043b\u0438 \u043d\u0435 \u0438\u043c\u0435\u0435\u0442 \u043f\u043e\u0434\u0432\u0438\u0436\u043d\u043e\u0439 \u0444\u0438\u0437\u0438\u043a\u0438" : L"Object is fixed or has no movable physics";
    case Result::DifferentSystem: return ru ? L"\u041e\u0431\u044a\u0435\u043a\u0442 \u0432 \u0434\u0440\u0443\u0433\u043e\u0439 \u0441\u0438\u0441\u0442\u0435\u043c\u0435" : L"Object is in another system";
    case Result::OutOfRange: return ru ? L"\u0412\u043d\u0435 \u0440\u0430\u0434\u0438\u0443\u0441\u0430 \u0437\u0430\u0445\u0432\u0430\u0442\u0430" : L"Outside capture radius";
    case Result::TooHeavy: return ru ? L"\u041f\u0440\u0435\u0432\u044b\u0448\u0435\u043d\u0430 \u0434\u043e\u043f\u0443\u0441\u0442\u0438\u043c\u0430\u044f \u043c\u0430\u0441\u0441\u0430" : L"Mass limit exceeded";
    case Result::Busy: return ru ? L"\u041e\u0431\u044a\u0435\u043a\u0442 \u0443\u0436\u0435 \u0437\u0430\u0445\u0432\u0430\u0447\u0435\u043d" : L"Object is already held";
    case Result::NoPower: return ru ? L"\u041d\u0435\u0434\u043e\u0441\u0442\u0430\u0442\u043e\u0447\u043d\u043e \u044d\u043d\u0435\u0440\u0433\u0438\u0438" : L"Insufficient energy";
    case Result::Traveling: return ru ? L"\u041d\u0435\u0434\u043e\u0441\u0442\u0443\u043f\u043d\u043e \u0432\u043e \u0432\u0440\u0435\u043c\u044f \u043f\u0435\u0440\u0435\u0445\u043e\u0434\u0430 \u0438\u043b\u0438 \u0441\u0442\u044b\u043a\u043e\u0432\u043a\u0438" : L"Unavailable during travel or docking";
    case Result::Multiplayer: return ru ? L"\u041f\u0440\u043e\u0442\u043e\u0442\u0438\u043f \u0434\u043b\u044f \u043e\u0434\u0438\u043d\u043e\u0447\u043d\u043e\u0439 \u0438\u0433\u0440\u044b" : L"Single-player prototype";
    default: return ru ? L"\u041d\u0430\u0436\u043c\u0438\u0442\u0435, \u0447\u0442\u043e\u0431\u044b \u0437\u0430\u0445\u0432\u0430\u0442\u0438\u0442\u044c" : L"Click to grab";
    }
}
}

CETractor* Find(CEqObj* ship)
{
    if (!ship) return nullptr;
    CEquipTraverser walk(EquipTypeTractor);
    for (auto* item=ship->EquipManager.Traverse(walk);item;item=ship->EquipManager.Traverse(walk))
    {
        auto* tractor=CETractor::cast(item);
        if (tractor && TractorMagnet::GetSettings(*tractor->TractorArch()).force>0) return tractor;
    }
    return nullptr;
}
CETractor* ActiveTractor() {return Held();}
TractorMagnet::Result Availability(CETractor const& tractor)
{
    if (IsActive(tractor)) return TractorMagnet::Result::Ready;
    return TractorMagnet::CanUse(tractor);
}
bool IsActive(CETractor const& tractor)
{
    return Held() == &tractor;
}
void Cancel()
{
    StopOperatingSound();
    PlayerMagnetControls::Reset();
    if (auto* tractor=Held()) TractorMagnet::Stop(*tractor);
    heldOwner.watch(nullptr);
    heldEquipment=0;
    suspended = false;
    if (beam)
    {
        EffectTypeListUnlinkAndRelease(beam);
        beam->Release();
        beam = nullptr;
    }
    StopEffect();
}
void Toggle(CETractor& tractor)
{
    if (IsActive(tractor))
    {
        Cancel();
        return;
    }
    if (Availability(tractor)!=TractorMagnet::Result::Ready) return;
    Cancel();
    heldOwner.watch(tractor.GetOwner());
    heldEquipment = tractor.GetID();
    void* memory = EffectAlloc(sizeof(MagnetBeam));
    if (memory)
    {
        beam = ::new(memory) MagnetBeam;
        EffectTypeListLink(beam);
    }
}
std::wstring Tooltip(CETractor const& tractor,bool ru)
{
    auto const& settings=TractorMagnet::GetSettings(*tractor.TractorArch());
    std::wstring text=ru ? L"\u0413\u0440\u0430\u0432\u0438\u043f\u0443\u0448\u043a\u0430: " : L"Gravity gun: ";
    text+=settings.mode==TractorMagnet::Mode::Repel ?
        (ru ? L"\u043e\u0442\u0442\u0430\u043b\u043a\u0438\u0432\u0430\u043d\u0438\u0435. " : L"repulsion. ") :
        (ru ? L"\u043f\u0440\u0438\u0442\u044f\u0436\u0435\u043d\u0438\u0435. " : L"attraction. ");
    if (IsActive(tractor) && !TractorMagnet::GetTarget(tractor))
    {
        text += ru ? L"\u041f\u043e\u0434\u0432\u0435\u0434\u0438\u0442\u0435 \u043a\u043e\u043d\u0435\u0446 \u043b\u0443\u0447\u0430 \u043a \u043e\u0431\u044a\u0435\u043a\u0442\u0443. \u041d\u0430\u0436\u043c\u0438\u0442\u0435, \u0447\u0442\u043e\u0431\u044b \u0432\u044b\u043a\u043b\u044e\u0447\u0438\u0442\u044c" : L"Move the beam tip to an object. Click to switch off";
        return text;
    }
    text+=TractorMagnet::GetTarget(tractor) ?
        (ru ? L"\u041e\u0431\u044a\u0435\u043a\u0442 \u0437\u0430\u0445\u0432\u0430\u0447\u0435\u043d. \u041d\u0430\u0436\u043c\u0438\u0442\u0435, \u0447\u0442\u043e\u0431\u044b \u043e\u0442\u043f\u0443\u0441\u0442\u0438\u0442\u044c" : L"Object held. Click to release") :
        Reason(Availability(tractor),ru);
    return text;
}
void Tick(float dt,bool docking)
{
    auto* tractor=Held();
    if (!tractor || Simple(Player())!=heldOwner.get()) { Cancel(); return; }
    // Travel can suspend the beam; losing or mounting a load only releases it.
    // The player's enabled mode belongs to the device, not to its current load.
    suspended = docking || IsLetterboxVisible() ||
        TractorMagnet::CanUse(*tractor) != TractorMagnet::Result::Ready;
    if (suspended)
    {
        TractorMagnet::Stop(*tractor);
        PlayerMagnetControls::Cancel();
        StopOperatingSound();
        StopEffect();
        return;
    }
    UpdateOperatingSound(*tractor);
    PlayerMagnetControls::Tick();
    if (!(dt>0) || !std::isfinite(dt)) return;
    Vector attached;
    if (PlayerCargoLoading::StarterContact(attached)) {
        StopEffect();
        return;
    }
    if (!TractorMagnet::GetTarget(*tractor))
    {
        auto* object = NearbyObject(*tractor);
        if (object) TractorMagnet::Start(*tractor, object);
    }
    auto const& settings=TractorMagnet::GetSettings(*tractor->TractorArch());
    if (!settings.effect) { StopEffect(); return; }
    effectTime-=dt;
    if (effectTime>0) return;
    StopEffect();
    effectTime=settings.effectInterval;
    unsigned id=settings.effect;
    auto* arch=FindEffectArch(&id);
    if (!arch) return;
    effect=ParticleEffectCreate();
    if (!effect) return;
    auto point=TractorMagnet::GetPoint(*tractor,false);
    FTransform frame;
    static_assert(sizeof(frame)==sizeof(point),"Common and render transforms agree");
    std::memcpy(&frame,&point,sizeof(frame));
    for (int i=0;i<3;++i) for (int j=0;j<3;++j) frame.Rotation.D[i][j]*=settings.effectScale;
    ParticleEffectAttach(effect,Player(),tractor->GetOwner()->EngineInstanceId,&frame);
    if (!ParticleEffectStart(effect,arch))
    {
        ParticleEffectRelease(effect);
        effect=nullptr;
    }
}
}
