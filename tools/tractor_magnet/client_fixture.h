#pragma once
#include "fixture.h"
#include "player_magnet.h"

struct IObjInspectImpl {CSimple* Object=nullptr;};
struct IObjRW:IObjInspectImpl {bool dying=false;bool is_dying()const{return dying;}};
IObjRW* player=nullptr;
void* GetPlayerObjRW(){return player;}
bool letterbox=false;
bool IsLetterboxVisible(){return letterbox;}
bool IsFirstPersonCameraCurrent(){return false;}
namespace PlayerCargoLoading {bool StarterContact(Vector&){return false;}}
struct ID_String {unsigned id;};
struct ISoundSource {
    void Stop(){}
    void Release(){}
    void SetPose(int,float const*){}
    void SetLooping(int){}
    void Start(void*,int){}
};
void* LookupClientSoundArch(ID_String*){return nullptr;}
void* CreateClientEquipSoundEmitter(void*){return nullptr;}
void* GetClientEquipSoundEmitterArch(ISoundSource*){return nullptr;}
struct ClientDb {
    std::vector<IObjRW*> objects;
    struct Iterator {void* cursor;void* list;unsigned mask;};
    IObjRW* GetNext(void* value){
        auto* iterator=static_cast<Iterator*>(value);
        size_t i=reinterpret_cast<size_t>(iterator->cursor);
        iterator->cursor=reinterpret_cast<void*>(i+1);
        return i<objects.size() ? objects[i] : nullptr;
    }
    IObjRW* FindById(unsigned const* id){
        for(auto* object:objects) if(object->Object && object->Object->Id==*id) return object;
        return nullptr;
    }
} mockDatabase;
ClientDb* GetClientObjDb(){return &mockDatabase;}

struct FSpaceCamera {};
struct FVector {float x,y,z;};
struct FTransform {struct {float D[3][3];} Rotation;FVector Translation;};
struct FEffectBase {
    unsigned Flags08=0;
    explicit FEffectBase(int){}
    virtual ~FEffectBase()=default;
    virtual void Kill()=0;
    virtual unsigned char IsAlive()=0;
    virtual unsigned char TickDraw(float,FSpaceCamera*)=0;
    virtual float GetWorldPos(FVector*)=0;
    virtual unsigned char UpdateVisibility(float,FSpaceCamera*)=0;
    virtual unsigned char BuildGeometry(FSpaceCamera*)=0;
    void Release(){delete this;}
};
int linkedBeams=0;
void* EffectAlloc(size_t size){return ::operator new(size);}
bool EffectInCameraView(FEffectBase*,FSpaceCamera*){return true;}
void EffectTypeListLink(FEffectBase*){++linkedBeams;}
void EffectTypeListUnlinkAndRelease(FEffectBase*){--linkedBeams;}
struct Shapes {void* Find(char const*){return nullptr;}} G_EffectShapeDB;
struct DrawnBeam {Vector source,tip,target;float radius;};
std::vector<DrawnBeam> drawnBeams;
void DrawTractorBeamSegment(FSpaceCamera*,Vector source,Vector tip,Vector target,float radius,float*,void*){
    drawnBeams.push_back({source,tip,target,radius});
}
struct FParticleEffect {};
void* FindEffectArch(unsigned*){return nullptr;}
FParticleEffect* ParticleEffectCreate(){return nullptr;}
void ParticleEffectArmDeath(FParticleEffect*){}
void ParticleEffectRelease(FParticleEffect*){}
void ParticleEffectAttach(FParticleEffect*,IObjRW*,int,FTransform*){}
bool ParticleEffectStart(FParticleEffect*,void*){return false;}
namespace PlayerMagnetControls {
    int resets=0;
    void Reset(){++resets;}
    void Cancel(){}
    void Tick(){}
    void Draw(CETractor&,FSpaceCamera*){}
}
