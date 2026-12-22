// Identity camera, constant ramps and a small in-memory vertex buffer.
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>

struct FVector { float X, Y, Z; };
struct FMatrix { float D[9]; };
struct FTransform { FMatrix Rotation; FVector Position; };
struct ICamera { const float* GetViewTransform() { return nullptr; } } Camera;
std::uintptr_t G_DrawCookie = reinterpret_cast<std::uintptr_t>(&Camera);
struct Math
{
    void TransformXform(FVector& Out, const FTransform&, const FVector& In) { Out = In; }
    void TransformMatrix(FVector& Out, const FMatrix&, const FVector& In) { Out = In; }
} Identity;
Math* G_BasicGeometry3DMath = nullptr;
Math* Create3DMath() { return &Identity; }
void ComposeTransform(float* Out, const float*, const float*) { std::memset(Out, 0, 48); }

struct FPooledParticle
{
    FPooledParticle* Next = nullptr;
    float PosX = 0, PosY = 0, PosZ = -600;
    float VelX = 0, VelY = 0, VelZ = 0;
    float Age = 0, InvDuration = 0.5f;
};
struct FAlchemyVertex { float X, Y, Z; unsigned long Diffuse; float U, V; };
struct Context
{
    FAlchemyVertex Vertices[12] = {};
    FAlchemyVertex* LockedVerts;
    long RequestedVerts = 12, VertCount = 0, IndexCount = 0;
} G_BasicDrawContext;
void StoreQuadIndices(Context& C, int A, int B, int D, int E)
{
    assert(A == C.VertCount - 4 && B == A + 1 && D == A + 2 && E == A + 3);
    C.IndexCount += 6;
}
float FloatFromBits(unsigned Bits) { float Value; std::memcpy(&Value, &Bits, 4); return Value; }
float StreakShiftScale() { return FloatFromBits(0x3d088880u); }
float LoadAppearanceScalar(float Value) { return Value; }
bool IsZeroBasicScale(double Value) { return Value == 0; }
double ForwardAppearanceSingleEval(float Value, float, float) { return Value; }
unsigned ForwardAppearanceColorEval(unsigned Color, float, float) { return Color; }
unsigned AlApplyRenderOpacity(unsigned Color, unsigned) { return Color; }
unsigned Rotations = 0;
void ForwardAppearanceSinCos(float Angle, float* Out)
{
    ++Rotations;
    Out[0] = std::sin(Angle);
    Out[1] = std::cos(Angle);
}
void FlipBasicAppearanceFrame(unsigned, float*) {}
struct FxBasicAppearance
{
    struct Descriptor
    {
        unsigned Flags = 6, ColorRamp = 0xffffff, BlendInfo[2] = {5, 2};
        float EffectScaleRamp = 1, SizeRamp = 1, PrimarySizeRamp = 1;
        float TexFrameRamp = 0, CommonTexFrameRamp = 1, AxisOverrideRamp = 0;
    } Data;
    Descriptor* Descriptor_ = &Data;
    FPooledParticle* InstanceListHead_ = nullptr;
    float AppearanceOuterTime_ = 0, LodInput_ = 0, NodeWorldXform_[12] = {};
    struct Texture
    {
        unsigned FrameCount = 4;
        float Frame[5] = {};
        void LookupFrame(int, float* Out) { Out[2] = 1; Out[3] = 0.25f; Out[4] = 0.75f; }
    } Texture_;
    unsigned LiveInstanceCount_ = 0;
    bool IsNodeDead() { return false; }
    // SPRITE_FIELDS
    unsigned PrepareSprites();
    void FillQuadGeometry();
};

// QUAD_BUILDER

int main()
{
    FxBasicAppearance App;
    FPooledParticle Still, Exhaust, Lateral;
    Exhaust.VelZ = 80;
    Lateral.VelX = 10;
    auto& C = G_BasicDrawContext;
    auto Draw = [&](FPooledParticle& First, int Quads) {
        C.VertCount = C.IndexCount = 0;
        C.LockedVerts = C.Vertices;
        App.InstanceListHead_ = &First;
        App.LiveInstanceCount_ = 0;
        for (auto* P = &First; P; P = P->Next) ++App.LiveInstanceCount_;
        App.Sprites_.clear();
        App.FillQuadGeometry();
        assert(C.VertCount == Quads * 4 && C.IndexCount == Quads * 6);
        FAlchemyVertex Serial[12];
        memcpy(Serial, C.Vertices, sizeof(Serial));
        App.PrepareSprites();
        C.VertCount = C.IndexCount = 0;
        C.LockedVerts = C.Vertices;
        App.FillQuadGeometry();
        assert(C.VertCount == Quads * 4 && C.IndexCount == Quads * 6);
        assert(!memcmp(Serial, C.Vertices, C.VertCount * sizeof(FAlchemyVertex)));
        for (int I = 0; I < C.VertCount; I += 4)
        {
            const auto& A = C.Vertices[I];
            const auto& B = C.Vertices[I + 1];
            const auto& D = C.Vertices[I + 2];
            float Area = (B.X - A.X) * (D.Y - A.Y) - (B.Y - A.Y) * (D.X - A.X);
            assert(std::isfinite(Area) && std::abs(Area) > 0);
        }
    };

    App.Data.PrimarySizeRamp = 200.585f;
    Still.PosX = 90;
    Still.PosY = -300;
    Still.VelY = -0.0f;
    Draw(Still, 0); // gf_continuous_sparks
    App.Data.Flags = 2;
    Draw(Still, 1); // ordinary static billboard
    assert(Rotations == 2);
    App.Data.PrimarySizeRamp = 1;
    App.Data.Flags = 6;
    Draw(Exhaust, 1);
    assert(C.Vertices[0].X == 1 && C.Vertices[0].Y == -1);
    Exhaust.VelZ = -80;
    Draw(Exhaust, 1);
    Draw(Lateral, 1);
    assert(std::abs(C.Vertices[1].X - C.Vertices[0].X) > 2.3f);
    Exhaust.Next = &Still;
    Still.Next = &Lateral;
    Draw(Exhaust, 2);
    Lateral.PosZ = 1;
    Draw(Exhaust, 1);
    assert(Rotations == 2);
    std::puts("Passed: stationary streak, static billboard, both axial directions, lateral streak, mixed batch and depth.");
}
