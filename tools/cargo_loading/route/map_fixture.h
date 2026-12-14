// Only the world, gate and rotation interfaces are simulated. The route planner
// and the map preview are compiled from the same functions as Content.dll.
#include <list>
struct FVector {float X,Y,Z;};
struct Placement {float Rotation; FVector Translation;};
struct FTradeLaneRing {unsigned ObjectId; Vector Position; Placement Placement; unsigned Reputation;};
struct FTradeLane {std::vector<FTradeLaneRing> Rings; Vector StartPosition,EndPosition;};
struct FSystemInfo {
    std::vector<FTradeLane> Lanes;
    int Loads=0;
    void Load(bool) {++Loads;}
    void Unload() {--Loads;}
    auto* GetTradeLanes() {return &Lanes;}
} Bismarck, Other;
FSystemInfo* FindSystemInfo(unsigned const* Id) {return *Id==1 ? &Bismarck : &Other;}
std::list<unsigned> GetSystemPath(unsigned From,unsigned To,int) {return {From,To};}
unsigned GetNextHopConnectionObject(unsigned From,unsigned To,int) {return To;}
int GetConnectionPosition(unsigned,unsigned,Vector* Out) {*Out={8000,0,5000};return 0;}
struct MathEngine {
    void TransformMatrix(FVector& Out,float Yaw,FVector const& V) {
        Out={V.Z*std::sin(Yaw),0,V.Z*std::cos(Yaw)};
    }
};
MathEngine* GetSpaceMathEngine() {static MathEngine Engine;return &Engine;}
void SetMatrixIdentity(float* Yaw) {*Yaw=0;}
Vector SubtractVectors(Vector A,Vector B) {return {A.x-B.x,A.y-B.y,A.z-B.z};}
void __cdecl FindEntryRing(FTradeLaneRing*,Vector const*,std::vector<FTradeLaneRing> const*,Vector const*);
