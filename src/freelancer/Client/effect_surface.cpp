#include "effect_surface.h"

#ifdef FREELANCER_RP9
#include "client_gameobj.h"
#include "common_cobject.h"
#include "common_id.h"
#include "common_ini.h"
#include "common_misc.h"
#include "common_timing.h"
#include "game_options.h"
#include "graphics_settings.h"
#include "nebula_shell.h"
#include "nebula_volume.h"
#include "render_ex.h"
#include "star_sys.h"
#include "tradelane_visual_noise.h"
#include "vis_effect_arch.h"
#include "DALib.h"
#include "dacom.h"
#include "dacom_iids.h"
#include "x86math.h"
#include "render/IRenderPipeline.h"
#include "render/IRenderPipelineEx.h"
#include "render/IRPSceneCapture.h"
#include <cmath>
#include <cstring>
#include <deque>
#include <string>
#include <utility>
#include <vector>

// Each section owns a mesh and its own material. Attached effects
// follow the existing VisEffect instance. Shell layers follow the exclusion.
struct FEffectSurface
{
    struct Point { float Height, Radius; };
    std::vector<Point> Profile;
    std::string Name, Shader, InteriorShader, InsideWall;
    FEffectSurface const* Boundary = nullptr;
    unsigned System = 0, Owner = 0;
    bool Shell = false, Enabled = true, Mirror = false, AlongZ = false;
    bool Suppress = false;
    float ReferenceRadius = 0, Radius = 0, BillboardRadius = 0, Offset[3] = {};
    int RayCount = 0;
    float Rays[4] = {}; // start, end, start width, end width
    float Color[4] = {1,1,1,1}, Glow[4] = {};
    float Noise[4] = {}, Flow[4] = {}, Density[4] = {}, Edge[4] = {}, Fade[4] = {};
    float Accent[4] = {}, Turbulence[4] = {1,0,1,0}, Ribbons[4] = {1,1,1,1};
    float Liquid[4] = {}, Refraction[4] = {}, Interior[4] = {};
    float Wall[4] = {}; // thickness and samples for each volumetric quality
    bool VolumeBoundary = false;
    bool BenchmarkSkipExclusion = false;
    std::vector<unsigned> NativeNpc;
    float WallResolution = 1;
    FRPExProgram* OpenProgram = nullptr;
    FRPExTexture* OpenWall = nullptr;
    mutable bool OpenReady = false;
    mutable float OpenView[40] = {}, OpenEye[4] = {};
    float ShellOpacity = -1; // inherit the original exclusion fade unless specified
    float NearFade[2] = {};
    float DistanceLod[3] = {}; // start, end, optional far sample count for a volume
    float Samples = 0;
    FVisEffectArch* Vis = nullptr;
    FEffectSurface const* Next = nullptr; // layers of this VisEffect, in file order
    FRPExProgram* Program = nullptr;
    FRPExProgram* InteriorProgram = nullptr;
    FRPExBuffer* Buffer = nullptr;
    unsigned Triangles = 0;
    FRPExBuffer* FarBuffer = nullptr;
    unsigned FarTriangles = 0;
    float MeshRadius = 0;
};

namespace EffectSurface
{
    namespace
    {
        std::deque<FEffectSurface> Surfaces;
        FRPExTexture* Volume = nullptr;
        FRPExTexture* Scene = nullptr;
        IRPSceneCapture* Capture = nullptr;
        struct InteriorView
        {
            ICamera* Camera;
            FRPExProgram* Program;
            float Data[52];
        };
        std::vector<InteriorView> Interiors;
        double TimeOrigin = 0;
        struct Vertex { float X, Y, Z, NX, NY, NZ, U, V; };

        bool ReadValues(INI_Reader& Reader, float* Out, unsigned Count)
        {
            if (Reader.get_num_parameters() != Count) return false;
            for (unsigned I = 0; I < Count; ++I)
            {
                if (Reader.is_value_empty(I)) return false;
                Out[I] = float(Reader.get_value_float(I));
                if (!std::isfinite(Out[I])) return false;
            }
            return true;
        }

        bool ShaderFile(std::string const& File)
        {
            size_t const Length = File.size();
            return Length > 5 && Length + sizeof("SHADERS\\") <= MAX_PATH &&
                   !_stricmp(File.c_str() + Length - 5, ".hlsl") &&
                   std::strspn(File.c_str(), "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-") == Length - 5;
        }

        bool ReadSurface(INI_Reader& Reader, FEffectSurface& S)
        {
            while (Reader.read_value())
            {
                float* Values = nullptr;
                if (Reader.is_value("color")) Values = S.Color;
                else if (Reader.is_value("glow")) Values = S.Glow;
                else if (Reader.is_value("noise")) Values = S.Noise;
                else if (Reader.is_value("flow")) Values = S.Flow;
                else if (Reader.is_value("density")) Values = S.Density;
                else if (Reader.is_value("edge")) Values = S.Edge;
                else if (Reader.is_value("accent")) Values = S.Accent;
                else if (Reader.is_value("turbulence")) Values = S.Turbulence;
                else if (Reader.is_value("ribbons")) Values = S.Ribbons;
                else if (Reader.is_value("liquid")) Values = S.Liquid;
                else if (Reader.is_value("refraction")) Values = S.Refraction;
                else if (Reader.is_value("interior")) Values = S.Interior;
                else if (Reader.is_value("distance_lod"))
                {
                    unsigned const Count = Reader.get_num_parameters();
                    if ((Count != 2 && Count != 3) || !ReadValues(Reader, S.DistanceLod, Count)) return false;
                    if (S.DistanceLod[0] < 0 || S.DistanceLod[1] <= S.DistanceLod[0]) return false;
                    float const Samples = S.DistanceLod[2];
                    if (Count == 3 && (Samples < 1 || Samples > 64 || Samples != std::floor(Samples))) return false;
                    continue;
                }
                else if (Reader.is_value("wall"))
                {
                    if (!ReadValues(Reader, S.Wall, 4) || S.Wall[0] <= 0) return false;
                    for (int I = 1; I <= 3; ++I)
                        if (S.Wall[I] < 1 || S.Wall[I] > 64) return false;
                    continue;
                }
                else if (Reader.is_value("fade")) Values = S.Fade;
                else if (Reader.is_value("rays")) Values = S.Rays;
                if (Values)
                {
                    if (!ReadValues(Reader, Values, 4)) return false;
                    continue;
                }
                if (Reader.is_value("point"))
                {
                    float P[2];
                    if (!ReadValues(Reader, P, 2) || P[1] < 0 || S.Profile.size() >= 256) return false;
                    S.Profile.push_back({P[0], P[1]});
                }
                else if (Reader.is_value("offset"))
                {
                    if (!ReadValues(Reader, S.Offset, 3)) return false;
                }
                else if (Reader.is_value("near_fade"))
                {
                    if (!ReadValues(Reader,S.NearFade,2) || S.NearFade[0] < 0 ||
                        S.NearFade[1] <= S.NearFade[0]) return false;
                }
                else if (Reader.get_num_parameters() != 1 || Reader.is_value_empty(0)) return false;
                else if (Reader.is_value("nickname")) S.Name = Reader.get_value_string();
                else if (Reader.is_value("shader")) S.Shader = Reader.get_value_string();
                else if (Reader.is_value("interior_shader")) S.InteriorShader = Reader.get_value_string();
                else if (Reader.is_value("system")) S.System = CreateID(Reader.get_value_string());
                else if (Reader.is_value("owner")) S.Owner = CreateID(Reader.get_value_string());
                else if (Reader.is_value("enabled")) S.Enabled = Reader.get_value_bool(0);
                else if (Reader.is_value("suppress")) S.Suppress = Reader.get_value_bool(0);
                else if (Reader.is_value("volume_boundary")) S.VolumeBoundary = Reader.get_value_bool(0);
                else if (Reader.is_value("benchmark_skip_exclusion")) S.BenchmarkSkipExclusion = Reader.get_value_bool(0);
                else if (Reader.is_value("native_npc_surface"))
                {
                    if (Reader.get_num_parameters() != 1) return false;
                    S.NativeNpc.push_back(CreateID(Reader.get_value_string()));
                }
                else if (Reader.is_value("wall_resolution"))
                {
                    S.WallResolution = float(Reader.get_value_float(0));
                    if (!(S.WallResolution >= 0.25f && S.WallResolution <= 1)) return false;
                }
                else if (Reader.is_value("inside_wall")) S.InsideWall = Reader.get_value_string();
                else if (Reader.is_value("mirror")) S.Mirror = Reader.get_value_bool(0);
                else if (Reader.is_value("axis"))
                {
                    char const* Axis = Reader.get_value_string();
                    if (_stricmp(Axis, "y") && _stricmp(Axis, "z")) return false;
                    S.AlongZ = !_stricmp(Axis, "z");
                }
                else if (Reader.is_value("ray_count")) S.RayCount = Reader.get_value_int(0);
                else if (Reader.is_value("radius")) S.Radius = float(Reader.get_value_float(0));
                else if (Reader.is_value("billboard_radius")) S.BillboardRadius = float(Reader.get_value_float(0));
                else if (Reader.is_value("shell_opacity"))
                {
                    S.ShellOpacity = float(Reader.get_value_float(0));
                    if (!S.Shell || !(S.ShellOpacity >= 0 && S.ShellOpacity <= 1)) return false;
                }
                else if (Reader.is_value("reference_radius")) S.ReferenceRadius = float(Reader.get_value_float(0));
                else return false;
            }
            if (S.Name.empty()) return false;
            if (S.Suppress)
                return !S.Shell && S.System && S.Owner && S.Shader.empty() && S.InteriorShader.empty();
            if (!ShaderFile(S.Shader)) return false;
            if (!S.InteriorShader.empty() &&
                (S.Shell || !(S.Radius > 0) || !ShaderFile(S.InteriorShader) ||
                 S.Interior[0] < 0 || S.Interior[1] <= S.Interior[0] ||
                 S.Interior[2] < 1 || S.Interior[2] > 64 || S.Interior[3] < 1 || S.Interior[3] > 64 ||
                 S.Refraction[0] < 1 || S.Liquid[3] < 0))
            {
                FDUMP(0x100002, "Invalid interior for '%s', keeping surface only", S.Name.c_str());
                S.InteriorShader.clear();
            }
            if (S.Shell && (!(S.ReferenceRadius > 0) || !std::isfinite(S.ReferenceRadius) || S.Owner))
                return false;
            if (S.VolumeBoundary && S.Wall[0] <= 0) return false;
            if (S.DistanceLod[1] > 0 && (S.DistanceLod[2] > 0) != (S.Wall[0] > 0)) return false;
            if (S.BenchmarkSkipExclusion && !S.VolumeBoundary) return false;
            if (S.WallResolution < 1 && !S.VolumeBoundary) return false;
            if (!S.InsideWall.empty() && (S.Wall[0] > 0 || (S.Shell && _stricmp(S.Name.c_str(),S.InsideWall.c_str()))))
                return false;
            if (S.Wall[0] > 0 && (!S.Shell || S.Wall[0] >= S.Radius || S.Density[3] <= 0))
                return false;
            if (S.RayCount < 0 || S.RayCount > 1024 || !std::isfinite(S.Radius) || S.Radius < 0)
                return false;
            if (S.RayCount && (S.Rays[1] <= S.Rays[0] || S.Rays[2] <= 0 || S.Rays[3] <= 0))
                return false;
            if (!std::isfinite(S.BillboardRadius) || S.BillboardRadius < 0) return false;
            return (int(S.Radius > 0) + int(S.BillboardRadius > 0) + int(S.RayCount > 0) +
                    int(!S.Profile.empty()) == 1) &&
                   S.Profile.size() != 1 && S.Noise[0] > 0 && S.Density[1] > S.Density[0] &&
                   (S.Fade[1] > S.Fade[0] || (S.VolumeBoundary && S.Fade[1] == S.Fade[0])) &&
                   S.Fade[3] > S.Fade[2];
        }

        // The same mesh format carries a meridian (V = distance along the
        // profile / total length), or the two sides of each radial light ray.
        bool CreateMesh(FEffectSurface& S, int Quality)
        {
            constexpr float Pi = 3.14159265f;
            int const Slices = Quality >= 3 ? 128 : Quality == 2 ? 80 : 48;
            std::vector<Vertex> Vertices;
            if (S.BillboardRadius > 0)
            {
                for (int Corner : {0,1,2,2,1,3})
                {
                    float const U = Corner%2 ? 1.f : -1.f;
                    float const V = Corner/2 ? 1.f : -1.f;
                    Vertices.push_back({U*S.BillboardRadius,V*S.BillboardRadius,0, 0,0,1, U,V});
                }
            }
            else if (S.RayCount)
            {
                // Equal solid angles. The vertex shader faces each ribbon to the eye.
                for (int I = 0; I < S.RayCount; ++I)
                {
                    float const Y = 1 - (2.f*I+1)/S.RayCount;
                    float const R = std::sqrt(1-Y*Y);
                    float const Angle = Pi * (3.f-std::sqrt(5.f)) * I;
                    float const X = R*std::cos(Angle), Z = R*std::sin(Angle);
                    for (int Corner : {0,1,2,2,1,3})
                    {
                        int const End = Corner/2;
                        float const D = S.Rays[End];
                        float const Side = Corner%2 ? 1.f : -1.f;
                        Vertices.push_back({X*D,Y*D,Z*D, X,Y,Z, Side*S.Rays[2+End]*0.5f,float(End)});
                    }
                }
            }
            else
            {
                if (S.Radius > 0)
                {
                    for (int I = 0; I <= Slices/2; ++I)
                    {
                        float const A = 2*Pi*I/Slices;
                        S.Profile.push_back({-S.Radius*std::cos(A), I && I<Slices/2 ? S.Radius*std::sin(A) : 0.f});
                    }
                }
                std::vector<float> Arc(S.Profile.size());
                for (size_t I = 1; I < S.Profile.size(); ++I)
                {
                    auto const& A = S.Profile[I-1];
                    auto const& B = S.Profile[I];
                    float const Step = std::hypot(B.Height-A.Height,B.Radius-A.Radius);
                    if (!(Step > 0)) return false;
                    Arc[I] = Arc[I-1] + Step;
                }
                for (int Side = 0; Side <= int(S.Mirror); ++Side)
                {
                    float const Sign = Side ? -1.f : 1.f;
                    std::vector<Vertex> Ring;
                    for (size_t I = 0; I < S.Profile.size(); ++I)
                    {
                        auto const& A = S.Profile[I ? I-1 : I];
                        auto const& P = S.Profile[I];
                        auto const& B = S.Profile[I+1 < S.Profile.size() ? I+1 : I];
                        float const Len = std::hypot(B.Height-A.Height,B.Radius-A.Radius);
                        if (!(Len > 0)) return false;
                        float const NR = (B.Height-A.Height)/Len;
                        float const NY = (A.Radius-B.Radius)/Len;
                        std::vector<Vertex> Next;
                        for (int J = 0; J <= Slices; ++J)
                        {
                            float const Angle = J == Slices ? 0.f : 2*Pi*J/Slices;
                            float const X = std::cos(Angle), Z = std::sin(Angle);
                            Next.push_back({X*P.Radius,Sign*P.Height,Z*P.Radius, X*NR,Sign*NY,Z*NR,
                                            float(J)/Slices,Arc[I]/Arc.back()});
                            if (I && J)
                                Vertices.insert(Vertices.end(), {Ring[J-1],Ring[J],Next[J-1],
                                                                 Next[J-1],Ring[J],Next[J]});
                        }
                        Ring.swap(Next);
                    }
                }
            }
            S.Triangles = unsigned(Vertices.size()/3);
            float RadiusSq = 0;
            for (auto const& V : Vertices)
                RadiusSq = std::fmax(RadiusSq,V.X*V.X+V.Y*V.Y+V.Z*V.Z);
            S.MeshRadius = std::sqrt(RadiusSq);
            if (S.RayCount) S.MeshRadius += std::fmax(S.Rays[2],S.Rays[3]);
            return RenderEx::GetPipelineEx()->CreateExVertexBuffer(unsigned(Vertices.size()*sizeof(Vertex)),
                                                                    Vertices.data(), &S.Buffer) == GR_OK;
        }

        // Keep the hardpoint pose and projection used by the membrane. The
        // colour capture waits until the ship, its lights and exhaust are drawn.
        void QueueInterior(FEffectSurface const& S, ICamera* Camera, float const* V,
                           float const* P, float Distance)
        {
            if (Distance >= S.Interior[1] || V[11] + S.Radius <= 0 ||
                !V[12] || !V[17] || V[33] <= 0) return;
            // Avoid copying the colour buffer for a sphere outside the frustum.
            for (int I = 0; I < 2; ++I)
            {
                float const F = V[12 + 5*I];
                if (std::abs(V[4*I+3]*F) > V[11] + S.Radius*std::sqrt(1 + F*F)) return;
            }
            float const Fade = (Distance-S.Interior[0])/(S.Interior[1]-S.Interior[0]);
            float Weight = P[4];
            if (Fade > 0) Weight *= 1.f-Fade*Fade*(3.f-2.f*Fade);
            if (!(Weight > 0)) return;
            Interiors.push_back({Camera,S.InteriorProgram,{}});
            float* Data = Interiors.back().Data;
            std::memcpy(Data,P,4*sizeof(float));           // eye and simulation time
            std::memcpy(Data+4,V,12*sizeof(float));        // local to view
            Data[16] = V[22]; Data[17] = V[23]; Data[18] = V[26]; Data[19] = V[27];
            std::memcpy(Data+20,V+28,4*sizeof(float));     // viewport
            Data[24] = 1.f/V[12]; Data[25] = 1.f/V[17];
            Data[26] = V[32]; Data[27] = V[33];
            Data[28] = S.Radius; Data[29] = Weight; Data[30] = S.Samples;
            std::memcpy(Data+32,S.Liquid,sizeof(S.Liquid));
            std::memcpy(Data+36,S.Accent,sizeof(S.Accent));
            std::memcpy(Data+40,S.Refraction,sizeof(S.Refraction));
            std::memcpy(Data+44,S.Noise,sizeof(S.Noise));
            std::memcpy(Data+48,S.Flow,sizeof(S.Flow));
        }

        void DrawInterior(InteriorView& View)
        {
            auto* Ex = RenderEx::GetPipelineEx();
            FRPExTexture* Depth = nullptr;
            if (Ex->GetSceneDepth(&Depth) != GR_OK || !Depth || Capture->CaptureSceneColor(Scene) != GR_OK)
                return;
            FRPExPassDesc Pass = {};
            if (Ex->BeginExPass(&Pass) != GR_OK) return;
            FRPExSamplerState Linear = {RPExFilterLinear,RPExMipNone,RPExAddressClamp,RPExAddressClamp,RPExAddressClamp};
            FRPExSamplerState Point = {RPExFilterPoint,RPExMipNone,RPExAddressClamp,RPExAddressClamp,RPExAddressClamp};
            FRPExSamplerState Wrap = {RPExFilterLinear,RPExMipNone,RPExAddressWrap,RPExAddressWrap,RPExAddressWrap};
            if (Ex->BindExProgram(View.Program) == GR_OK &&
                Ex->BindExTexture(0,Scene,&Linear) == GR_OK && Ex->BindExTexture(1,Depth,&Point) == GR_OK &&
                Ex->BindExTexture(2,Volume,&Wrap) == GR_OK && Ex->SetExPixelConstants(0,View.Data,13) == GR_OK)
                RenderEx::GetDrawEx()->DrawFullscreenQuad();
            Ex->EndExPass();
        }

        // A single open-ray integral serves both opaque passes. Never reuse
        // scene depth, which changes when local objects have been drawn.
        bool PrepareOpenWall(FEffectSurface const& S, float* V, float* P, FRPExSamplerState* Wrap)
        {
            if (!S.OpenWall || !S.OpenProgram) return false;
            if (NebulaVolume::ObjectFadeActive() && S.OpenReady &&
                !std::memcmp(V,S.OpenView,sizeof(S.OpenView)) &&
                !std::memcmp(P,S.OpenEye,sizeof(S.OpenEye))) return true;
            S.OpenReady = false;
            auto* Ex = RenderEx::GetPipelineEx();
            FRPExPassDesc Pass = {S.OpenWall,0,0};
            if (Ex->BeginExPass(&Pass) != GR_OK) return false;
            bool const Ok = Ex->BindExProgram(S.OpenProgram) == GR_OK &&
                Ex->BindExTexture(0,Volume,Wrap) == GR_OK &&
                Ex->SetExVertexConstants(0,V,10) == GR_OK &&
                Ex->SetExPixelConstants(0,P,14) == GR_OK &&
                RenderEx::GetDrawEx()->DrawFullscreenQuad() == GR_OK;
            if (Ex->EndExPass() != GR_OK || !Ok) return false;
            std::memcpy(S.OpenView,V,sizeof(S.OpenView));
            std::memcpy(S.OpenEye,P,sizeof(S.OpenEye));
            S.OpenReady = true;
            return true;
        }

        bool Draw(FEffectSurface const& S, ICamera* Camera, FTransform const& World, float Scale,
                  float Opacity, bool BeforeVolume = false)
        {
            // Keep the VisEffect claimed so its original ALE does not replace
            // the measured pass. The outer wall still registers the gas interval.
            if (S.BenchmarkSkipExclusion && !BeforeVolume) return true;
            auto* Ex = RenderEx::GetPipelineEx();
            auto* Pipe = DALib::Pipeline;
            auto* DrawEx = RenderEx::GetDrawEx();
            bool const Wall = S.Wall[0] > 0;
            if (!Ex || !DrawEx || !Volume || (!Wall && !S.Buffer) || !S.Program) return false;
            auto const* Eye = Camera->GetPosition();
            auto const* View = Camera->GetViewTransform();
            auto const& R = World.Rotation.D;
            float Centre[3] = {World.Translation.X,World.Translation.Y,World.Translation.Z};
            float Axes[3][3];
            for (int I = 0; I < 3; ++I)
            {
                for (int J = 0; J < 3; ++J) Centre[I] += Scale*R[I][J]*S.Offset[J];
                Axes[I][0] = R[I][0];
                Axes[I][1] = S.AlongZ ? R[I][2] : R[I][1];
                Axes[I][2] = S.AlongZ ? -R[I][1] : R[I][2];
            }
            float V[40] = {};
            for (int I = 0; I < 3; ++I)
                for (int K = 0; K < 3; ++K)
                    V[4*I+3] += View[3*I+K]*(I == 2 ? -1.f : 1.f)*(Centre[K]-Eye[K]);
            auto OutsideView = [&]() {
                // Cull the complete mesh, including the flare and ribbon corners.
                // A centre test alone would drop the near end of a long funnel.
                if ((!Wall || BeforeVolume) && V[14] == 0 && V[18] == 0 && V[15] == 0 && V[19] == 0)
                {
                    // Outside the sphere, the wall and its halo both require a
                    // positive ray/centre dot product. Test the most favourable corner.
                    if (BeforeVolume && V[12] && V[17] &&
                        V[11]+std::abs(V[3]/V[12])+std::abs(V[7]/V[17]) <= 0) return true;
                    // Include the bright halo beyond the outer radius. The wall
                    // is visible against empty sky even beyond the mesh far plane.
                    float const Bound = Scale*(Wall ? S.Radius+S.Wall[0] : S.MeshRadius);
                    if (V[11]+Bound <= 0 || (!Wall && V[11]-Bound > Camera->GetZFar())) return true;
                    for (int I = 0; I < 2; ++I)
                    {
                        float const F = V[12+5*I];
                        if (std::abs(V[4*I+3]*F) > V[11]+Bound*std::sqrt(1+F*F)) return true;
                    }
                }
                return false;
            };
            // Attached meshes can miss the view even with their owner visible.
            // Walls must register their volume interval before any rejection.
            bool const Projected = !Wall && Pipe->GetProjection(V+12) == GR_OK;
            if (Projected && OutsideView()) return true;

            float P[88] = {};
            for (int I = 0; I < 3; ++I)
            {
                for (int K = 0; K < 3; ++K)
                {
                    float const Axis = View[3*I+K]*(I == 2 ? -1.f : 1.f);
                    for (int J = 0; J < 3; ++J) V[4*I+J] += Axis*Axes[K][J]*Scale;
                    P[I] += Axes[K][I]*(Eye[K]-Centre[K])/Scale;
                }
            }
            float const Distance = std::sqrt(P[0]*P[0]+P[1]*P[1]+P[2]*P[2]);
            // Outside, let the cloud march end at the near face. Once the eye
            // enters the material, the wall itself integrates both intervals.
            // Transparent surfaces are submitted after the volume. Reuse its
            // near column instead of fading at the exclusion or fog boundary.
            auto const* Boundary = S.Boundary;
            FTransform Zone;
            float Radius = 0;
            if (Boundary && !S.Shell && !NebulaShell::FindEnclosingShell(S.InsideWall.c_str(),World,Zone,Radius))
                Boundary = nullptr;
            if (Boundary)
            {
                auto const& Pose = S.Shell ? World : Zone;
                float const WallScale = (S.Shell ? Scale*S.ReferenceRadius : Radius)/Boundary->ReferenceRadius;
                float const Delta[] = {Eye[0]-Pose.Translation.X,Eye[1]-Pose.Translation.Y,Eye[2]-Pose.Translation.Z};
                float DistSq = 0;
                for (int I = 0; I < 3; ++I)
                {
                    for (int K = 0; K < 3; ++K)
                    {
                        float const Axis = Pose.Rotation.D[K][I];
                        P[48+I] += Delta[K]*Axis/WallScale;
                        for (int J = 0; J < 3; ++J)
                            P[52+4*I+J] += Axis*Axes[K][J]*Scale/WallScale;
                    }
                    P[48+I] -= Boundary->Offset[I];
                    DistSq += P[48+I]*P[48+I];
                }
                if (DistSq >= Boundary->Radius*Boundary->Radius) return true;
                float const Inner = Boundary->Radius - Boundary->Wall[0];
                if (DistSq > Inner*Inner)
                {
                    P[51] = Boundary->Radius;
                    P[55] = Boundary->Wall[0];
                    P[59] = Boundary->Samples;
                    int Index = 64;
                    for (auto* Values : {Boundary->Noise,Boundary->Flow,Boundary->Density,Boundary->Edge,Boundary->Turbulence})
                    {
                        std::memcpy(P+Index,Values,4*sizeof(float));
                        Index += 4;
                    }
                }
            }
            else if (Distance >= S.Fade[1]) return true;
            if (BeforeVolume && S.VolumeBoundary && Distance <= S.Radius)
            {
                // The inner pass integrates the plasma up to scene depth. Gas
                // can only start where the ray leaves the outer surface.
                NebulaVolume::NoteEnclosingWall(Centre, Eye, S.Radius*Scale,
                    S.OpenWall ? (S.Radius-S.Wall[0])*Scale : 0.f);
                return true;
            }
            if (S.BenchmarkSkipExclusion || BeforeVolume != (S.VolumeBoundary && Distance > S.Radius)) return true;
            // Cull before querying scene depth or preparing the shared wall texture.
            const float Gap = (Distance - S.Radius) * Scale;
            if (BeforeVolume)
                Opacity *= NebulaVolume::ExteriorWallVisibility(Gap);
            if (!Boundary && !S.Shell && GetGameOption(kGameOptNebula))
                Opacity *= NebulaVolume::EffectVisibility(Eye, Centre);
            // The authored fade can further shorten the visibility range.
            if (!Boundary && Distance > S.Fade[0])
            {
                float const T = (Distance-S.Fade[0])/(S.Fade[1]-S.Fade[0]);
                Opacity *= 1.f-T*T*(3.f-2.f*T);
            }
            if (!(Opacity > 0)) return true;
            if (Wall)
            {
                if (Pipe->GetProjection(V+12) != GR_OK) return false;
                if (OutsideView()) return true;
            }
            else if (!Projected) return false;
            FRPExTexture* Depth = nullptr;
            unsigned long Width = 0, Height = 0;
            if (Ex->GetSceneDepth(&Depth) != GR_OK || !Depth ||
                Ex->GetExTextureSize(Depth,&Width,&Height) != GR_OK || !Width || !Height) return false;
            auto const* Rect = Camera->GetViewport();
            V[28] = float(Rect[2]-Rect[0]+1)/Width;
            V[29] = float(Rect[3]-Rect[1]+1)/Height;
            V[30] = 2.f*Rect[0]/Width + V[28]-1;
            V[31] = 1-V[29]-2.f*Rect[1]/Height;
            if (Pipe->GetDepthRange(V+32,V+33) != GR_OK) return false;
            V[33] -= V[32];
            if (Wall && (!V[12] || !V[17] || V[33] <= 0)) return false;
            V[34] = S.BillboardRadius > 0 ? -1.f : float(S.RayCount != 0);
            std::memcpy(V+36,P,3*sizeof(float));
            P[3] = float(Timing::GetGlobalTime()-TimeOrigin);
            P[4] = Opacity;
            P[5] = S.Fade[2];
            P[6] = 1.f/(S.Fade[3]-S.Fade[2]);
            P[7] = Camera->GetZFar()/Scale;
            int Index = 8;
            for (auto* Values : {S.Color,S.Glow,S.Noise,S.Flow,S.Density,S.Edge,S.Accent,S.Turbulence,S.Ribbons})
            {
                std::memcpy(P+Index,Values,4*sizeof(float));
                Index += 4;
            }
            std::memcpy(P+44,S.NearFade,sizeof(S.NearFade));
            // Share the same distance weight across both wall passes. The
            // attached effects keep their original opacity and depth test.
            if (S.DistanceLod[1] > 0 && Distance > S.DistanceLod[0])
            {
                float const T = std::fmin(1.f,(Distance-S.DistanceLod[0])/(S.DistanceLod[1]-S.DistanceLod[0]));
                P[46] = T*T*(3.f-2.f*T);
                P[47] = std::fmin(S.Samples,S.DistanceLod[2]);
            }
            FRPExSamplerState Sampler = {RPExFilterLinear,RPExMipNone,RPExAddressWrap,RPExAddressWrap,RPExAddressWrap};
            FRPExSamplerState Clamp = {RPExFilterLinear,RPExMipNone,RPExAddressClamp,RPExAddressClamp,RPExAddressClamp};
            if (Wall)
            {
                P[48] = V[22]; P[49] = V[23]; P[50] = V[26]; P[51] = V[27];
                P[52] = S.Radius; P[53] = S.Wall[0]; P[54] = S.Samples; P[55] = 1.f/Scale;
                P[56] = PrepareOpenWall(S,V,P,&Sampler) ? 1.f : 0.f;
            }
            // A wall samples the entire depth-clipped ray, even when the eye
            // is in the material. Detach INTZ so it can be read by the shader.
            FRPExPassDesc Pass = {};
            if (!Wall) Pass.Flags = RPExPassKeepDepth;
            if (Ex->BeginExPass(&Pass) != GR_OK) return false;
            Pipe->SetRenderState(D3DRS_ZENABLE,Wall ? 0 : 1);
            Pipe->SetRenderState(D3DRS_ZWRITEENABLE,0);
            Pipe->SetRenderState(D3DRS_ZFUNC,D3DCMP_LESSEQUAL);
            Pipe->SetRenderState(D3DRS_CULLMODE,D3DCULL_NONE);
            Pipe->SetRenderState(D3DRS_ALPHABLENDENABLE,1);
            Pipe->SetRenderState(D3DRS_SRCBLEND,D3DBLEND_ONE);
            Pipe->SetRenderState(D3DRS_DESTBLEND,D3DBLEND_INVSRCALPHA);
            Pipe->SetRenderState(D3DRS_BLENDOP,D3DBLENDOP_ADD);
            bool Ok = Ex->BindExProgram(S.Program) == GR_OK && Ex->BindExTexture(0,Volume,&Sampler) == GR_OK &&
                Ex->SetExVertexConstants(0,V,10) == GR_OK;
            if (Wall)
            {
                if (P[56] && Ex->BindExTexture(2,S.OpenWall,&Clamp) != GR_OK) P[56] = 0;
                FRPExSamplerState Point = {RPExFilterPoint,RPExMipNone,RPExAddressClamp,RPExAddressClamp,RPExAddressClamp};
                Ok = Ok && Ex->BindExTexture(1,Depth,&Point) == GR_OK &&
                     Ex->SetExPixelConstants(0,P,15) == GR_OK && DrawEx->DrawFullscreenQuad() == GR_OK;
            }
            else
            {
                if (P[51] > 0 && Boundary && Boundary->OpenReady &&
                    Boundary->OpenEye[3] == P[3] &&
                    !std::memcmp(P+48,Boundary->OpenEye,3*sizeof(float)) &&
                    !std::memcmp(V+12,Boundary->OpenView+12,22*sizeof(float)) &&
                    Ex->BindExTexture(2,Boundary->OpenWall,&Clamp) == GR_OK)
                {
                    P[84] = V[28]*.5f; P[85] = -V[29]*.5f;
                    P[86] = .5f+V[30]*.5f; P[87] = .5f-V[31]*.5f;
                }
                bool const FarMesh = S.FarBuffer && Distance >= S.DistanceLod[1];
                Ok = Ok && Ex->SetExPixelConstants(0,P,P[51] > 0 ? 22 : 13) == GR_OK &&
                     DrawEx->DrawExVertexBuffer(FarMesh ? S.FarBuffer : S.Buffer,D3DPT_TRIANGLELIST,
                         D3DFVF_XYZ|D3DFVF_NORMAL|D3DFVF_TEX1,sizeof(Vertex),0,FarMesh ? S.FarTriangles : S.Triangles) == GR_OK;
            }
            Ex->EndExPass();
            if (Ok && BeforeVolume)
                NebulaVolume::NoteExteriorWall(Centre,Eye,S.Radius*Scale,Gap,Opacity);
            if (Ok && S.InteriorProgram) QueueInterior(S,Camera,V,P,Distance);
            return Ok;
        }
    }

    void DrawInteriors(ICamera* Camera)
    {
        for (auto& View : Interiors)
            if (View.Camera == Camera) DrawInterior(View);
        Interiors.clear();
    }

    void Shutdown()
    {
        Interiors.clear();
        auto* Ex = RenderEx::GetPipelineEx();
        for (auto& S : Surfaces)
        {
            if (S.Vis && S.Vis->Surface == &S) S.Vis->Surface = nullptr;
            if (Ex && S.Buffer) Ex->DestroyExVertexBuffer(S.Buffer);
            if (Ex && S.FarBuffer) Ex->DestroyExVertexBuffer(S.FarBuffer);
            if (Ex && S.Program) Ex->DestroyExProgram(S.Program);
            if (Ex && S.OpenProgram) Ex->DestroyExProgram(S.OpenProgram);
            if (Ex && S.OpenWall) Ex->DestroyExTexture(S.OpenWall);
            if (Ex && S.InteriorProgram) Ex->DestroyExProgram(S.InteriorProgram);
        }
        Surfaces.clear();
        if (Ex && Volume) Ex->DestroyExTexture(Volume);
        Volume = nullptr;
        if (Ex && Scene) Ex->DestroyExTexture(Scene);
        Scene = nullptr;
        if (Capture) Capture->Release();
        Capture = nullptr;
    }

    void PrepareSystem()
    {
        Shutdown();
        TimeOrigin = Timing::GetGlobalTime();
        if (!RenderEx::IsAvailable() || !GetGameOption(kGameOptEffectsGroup)) return;
        char Path[MAX_PATH] = {};
        GetFileSysPath(Path, "FX\\vis_effects.ini", RenderEx::GetExtraData());
        INI_Reader Reader;
        if (!Reader.open(Path,false)) return;
        auto* Ex = RenderEx::GetPipelineEx();
        while (Reader.read_header())
        {
            bool const Shell = Reader.is_header("ExclusionShell");
            if (!Shell && !Reader.is_header("VisEffect")) continue;
            int const Quality = GraphicsSettings::Get(Shell ? GraphicsSettings::Nebulae : GraphicsSettings::Anomalies);
            if (Shell && (Quality < 1 || !GetGameOption(kGameOptNebula))) continue;
            FEffectSurface S;
            S.Shell = Shell;
            if (!ReadSurface(Reader,S))
            {
                FDUMP(0x100002, "Invalid effect surface '%s' in %s", S.Name.c_str(), Path);
                continue;
            }
            if (!S.Enabled || (S.System && S.System != StarSysGetActiveSystemId())) continue;
            if (!Shell)
            {
                if (Quality < 2 && !S.Suppress) continue;
                S.Vis = FindVisEffectByNickname(S.Name.c_str());
                if (!S.Vis)
                {
                    FDUMP(0x100002, "Unknown surface VisEffect '%s'", S.Name.c_str());
                    continue;
                }
                if (S.Suppress)
                {
                    Surfaces.push_back(std::move(S));
                    continue;
                }
            }
            if (!Volume)
            {
                constexpr unsigned N = TradeLaneNoiseSize;
                auto const& Data = TradeLaneNoiseTexels();
                if (Ex->CreateExVolumeTexture(N,N,N,RPExFormatA8R8G8B8,Data.data(),&Volume) != GR_OK) return;
            }
            if (S.Wall[0] > 0)
                S.Samples = std::floor(S.Wall[Quality >= 3 ? 3 : Quality]);
            else if (!CreateMesh(S,Quality)) continue;
            else if (S.Radius > 0 && S.DistanceLod[1] > 0 && Quality > 1)
            {
                // A sphere shrinks as a whole. A funnel can still wrap around
                // the camera, so keep its meridian and silhouette intact.
                FEffectSurface FarSphere;
                FarSphere.Radius = S.Radius;
                if (CreateMesh(FarSphere,1))
                {
                    S.FarBuffer = FarSphere.Buffer;
                    S.FarTriangles = FarSphere.Triangles;
                }
            }
            std::string File = "SHADERS\\" + S.Shader;
            Ex->CreateExProgram(RenderEx::GetExtraData(),File.c_str(),"VSMain","PSMain",&S.Program);
            if (S.Program && S.WallResolution < 1)
            {
                FRPExRenderTargetDesc Desc = {0,0,S.WallResolution,RPExFormatA16B16G16R16F};
                if (Ex->CreateExProgram(RenderEx::GetExtraData(),File.c_str(),"VSMain","PSOpen",&S.OpenProgram) == GR_OK)
                    Ex->CreateExRenderTarget(&Desc,&S.OpenWall);
            }
            if (!S.InteriorShader.empty())
            {
                if (!Capture)
                    DALib::Pipeline->QueryInterface(Iids::RPSceneCapture,reinterpret_cast<void**>(&Capture));
                if (Capture && !Scene)
                {
                    FRPExRenderTargetDesc Desc = {0,0,1,RPExFormatA8R8G8B8};
                    Ex->CreateExRenderTarget(&Desc,&Scene);
                }
                if (Scene)
                {
                    S.Samples = std::floor(S.Interior[Quality >= 3 ? 3 : 2]);
                    File = "SHADERS\\" + S.InteriorShader;
                    Ex->CreateExProgram(RenderEx::GetExtraData(),File.c_str(),"VSMain","PSMain",&S.InteriorProgram);
                }
            }
            Surfaces.push_back(std::move(S));
        }
        // Prepend back to front so a later layer can see the earlier ones.
        for (auto I = Surfaces.rbegin(); I != Surfaces.rend(); ++I)
        {
            auto const& Group = I->Shell ? I->Name : I->InsideWall;
            if (!Group.empty())
                for (auto const& S : Surfaces)
                    if (S.VolumeBoundary && S.Program && !_stricmp(S.Name.c_str(),Group.c_str()))
                    {
                        if (!I->InsideWall.empty()) I->Boundary = &S;
                        I->BenchmarkSkipExclusion = S.BenchmarkSkipExclusion;
                        break;
                    }
            if (!I->Vis) continue;
            I->Next = I->Vis->Surface;
            I->Vis->Surface = &*I;
        }
    }

    bool SuppressAttached(FEffectSurface const& S, FClientGameobj const* Owner)
    {
        for (auto* Layer = &S; Layer; Layer = Layer->Next)
            if (Layer->Suppress && Owner && Owner->Object && Owner->Object->Archetype &&
                Owner->Object->Archetype->Nickname.Id == Layer->Owner)
                return true;
        return false;
    }

    static bool MatchesLayer(FEffectSurface const& S, FClientGameobj const* Owner)
    {
        if (!S.Program || !S.Buffer) return false;
        if (!S.Owner) return true;
        return Owner && Owner->Object && Owner->Object->Archetype &&
               Owner->Object->Archetype->Nickname.Id == S.Owner;
    }

    bool NativeNpcSurface(unsigned Archetype, float const* Eye)
    {
        // Use the active exclusion's placement. A system can have several fields
        // and the physical bubble can be smaller than the outer shader radius.
        for (auto const& S : Surfaces)
        {
            if (!S.VolumeBoundary || !S.Program) continue;
            for (unsigned Id : S.NativeNpc)
            {
                if (Id != Archetype) continue;
                FTransform View = {}, Zone;
                View.Translation.X = Eye[0];
                View.Translation.Y = Eye[1];
                View.Translation.Z = Eye[2];
                float Radius;
                if (NebulaShell::FindEnclosingShell(S.Name.c_str(),View,Zone,Radius)) return true;
            }
        }
        return false;
    }

    bool AppliesTo(FEffectSurface const& S, FClientGameobj const* Owner)
    {
        for (auto* Layer = &S; Layer; Layer = Layer->Next)
            if (MatchesLayer(*Layer,Owner)) return true;
        return false;
    }

    bool InsideWall(FEffectSurface const& S, FClientGameobj const* Owner,
                    FTransform const& World, float const* Eye)
    {
        for (auto* Layer = &S; Layer; Layer = Layer->Next)
        {
            auto const* Wall = Layer->Boundary;
            if (!Wall || !MatchesLayer(*Layer,Owner)) continue;
            FTransform Zone;
            float Radius;
            if (!NebulaShell::FindEnclosingShell(Layer->InsideWall.c_str(),World,Zone,Radius)) continue;
            float const Scale = Radius / Wall->ReferenceRadius;
            float Centre[] = {Zone.Translation.X,Zone.Translation.Y,Zone.Translation.Z};
            float DistSq = 0;
            for (int I = 0; I < 3; ++I)
            {
                for (int J = 0; J < 3; ++J)
                    Centre[I] += Scale*Zone.Rotation.D[I][J]*Wall->Offset[J];
                float const D = Eye[I]-Centre[I];
                DistSq += D*D;
            }
            float const Outer = Scale*Wall->Radius;
            if (DistSq < Outer*Outer) return true;
        }
        return false;
    }

    bool DrawAttached(FEffectSurface const& S, ICamera* Camera, FTransform const& World,
                      FClientGameobj const* Owner, float Opacity)
    {
        bool Drawn = false;
        for (auto* Layer = &S; Layer; Layer = Layer->Next)
            if (MatchesLayer(*Layer,Owner) && Draw(*Layer,Camera,World,1.f,Opacity))
                Drawn = true;
        return Drawn;
    }

    void DrawShell(char const* Group, ICamera* Camera, FTransform const& World, float Radius,
                   float Opacity, NebulaShellPass Pass)
    {
        bool const BoundaryPass = Pass != NebulaShellPass::Effects;
        for (auto const& S : Surfaces)
        {
            if (!S.Shell || _stricmp(S.Name.c_str(),Group)) continue;
            if (S.VolumeBoundary != BoundaryPass) continue;
            float Weight = S.Wall[0] > 0 ? 1.f : Opacity;
            if (S.ShellOpacity >= 0) Weight = S.ShellOpacity;
            if (Weight > 0) Draw(S,Camera,World,Radius/S.ReferenceRadius,Weight,Pass == NebulaShellPass::OuterWall);
        }
    }
}
#endif
