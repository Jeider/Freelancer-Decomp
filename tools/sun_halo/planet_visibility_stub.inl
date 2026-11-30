// Narrow fixture for the extracted production geometry and draw policy.
struct Vector {float x=0,y=0,z=0;};
namespace Universe {
struct IZone {
    Vector Center,Axes;
    Vector const& GetPos() const {return Center;}
    float GetRadius() const {return (std::max)({Axes.x,Axes.y,Axes.z});}
    float GetRadiusAlong(Vector const& d) const {
        return float(1/std::sqrt(double(d.x)*d.x/(Axes.x*Axes.x)+
            double(d.y)*d.y/(Axes.y*Axes.y)+double(d.z)*d.z/(Axes.z*Axes.z)));
    }
};
}
struct FNebulaEffect {
    Universe::IZone* Zone;float FogDistance;
    float ZoneExteriorFactor(float const*);
};
struct FSpaceCamera {
    float Position[3]={};
    float const* GetPosition() const {return Position;}
};
struct FClientGameobj {
    int ManagerKind=2;unsigned Type=2;FNebulaEffect* Field=nullptr;float Depth=0;
    void get_type(unsigned& value) {value=Type;}
    unsigned Slot18c(unsigned* bits) {
        memcpy(bits,&Depth,4);return unsigned(reinterpret_cast<uintptr_t>(Field));
    }
};
static FNebulaEffect* CameraField=nullptr;
static int CameraEnclosure=0;
static bool ReplacesFog=false;
void* GetSpaceFieldController() {return CameraField;}
int GetSpaceFieldEnclosure() {return CameraEnclosure;}
namespace NebulaVolume {bool ReplacesObjectFog(FNebulaEffect*) {return ReplacesFog;}}
