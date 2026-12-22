// Minimal camera, equipment and field state for the real late particle test.
// The renderer has retired the volume entries but the zone is still loaded.
namespace NebulaShell {
    struct Sphere {
        Vec GetPos() const {return Vec(0,0,0);}
        float GetRadius() const {return PocketRadius;}
        FTransform const& GetTransform() const {return Zone;}
    } SphereZone;
    struct Exclusion {Sphere* ZonePtr=&SphereZone;} Pocket;
    struct Replacement {
        FNebulaEffect* Owner=&Field;
        std::string Group=ShellGroup;
        FNebulaShellLook Look={1,.5f,{1,1,1}};
    };
    std::map<Exclusion*,Replacement> Shells={{&Pocket,Replacement()}};
}
namespace NebulaVolume {
    struct FVolumeEntry {
        FNebulaEffect* Nebula=&Field;
        float Wall[4]={};
        float WallInnerRadius=0;
        struct {float ReplaceObjectFog=1;} Settings;
    } GEntries[1];
    int GEntryCount=0;
    bool ReplacesObjectFog(FNebulaEffect const*);
}
struct FSpaceCamera {
    float PlaneX[3]={1,0,0},PlaneY[3]={0,1,0};
};
constexpr int kGameOptParticles=3,kGameOptAlchemyLod=4;
ICamera* AsCamera(FSpaceCamera*){return &Camera;}
// ApplyGenericEffectPerf inverts the in-game slider.
float GetPerfGenericEffectPerf(){return Prometheus?0.f:1.f;}
void* GetSpaceFieldController(){return &Field;}
int GetSpaceFieldEnclosure(){return 2;}
float FogRadius;
float GetSpaceFieldRadiusSq(){return FogRadius*FogRadius;}
struct FEffectTypeInfo {float PbubbleNear=500,PbubbleFar=7000;} Attached,Large{70000,1000000};
FEffectTypeInfo* EffectTypeInfoByIndex(int Index){return Index?&Large:&Attached;}
bool EffectTypeLodBlend(int,ICamera*,float,float*){return true;}
struct FEffectBase {FTransform Pose;};
FClientGameobj* EffectWatchedObject(FEffectBase*){return &Owner;}
void EffectGetWorldTransform(FEffectBase* Effect,FTransform* World){*World=Effect->Pose;}
struct FParticleEffect : FEffectBase {
    FVisEffectArch* Vis;
    float Priority0C=1,Float80=1;
    int EffectTypeId=0;
    unsigned char Flags7C=0;
    float GetWorldPos(FVector* P){*P=Pose.Translation;return EffectTypeId?100000:10000;}
    unsigned char UpdateVisibility(float,FSpaceCamera*);
};
FEffectBase* AsEffectBase(FParticleEffect* Particle){return Particle;}
struct CameraMath {
    void TransformXform(FVector& Out,FTransform const&,FVector P){
        Vec Position(P.X,P.Y,P.Z),V;
        D3DXVec3TransformCoord(&V,&Position,&View);
        Out={V.x,V.y,-V.z};
    }
} Math;
CameraMath* ParticleMath(){return &Math;}
#define FREELANCER_RP9
#include "portal_controller.inl"
#undef FREELANCER_RP9

bool HardpointVisible(FVisEffectArch& Vis,FTransform const& Pose,float Immersion,bool Retail){
    FParticleEffect Particle;
    Particle.Vis=Retail?nullptr:&Vis;
    Particle.Pose=Pose;
    if(Prometheus && &Vis==&::Vis.at("dyson_lightning")){
        Particle.Priority0C=.1f;
        Particle.EffectTypeId=1;
    }
    FogRadius=3000+(PocketFog-3000)*Immersion;
    FSpaceCamera Cam;
    return Particle.UpdateVisibility(0,&Cam)!=0;
}
