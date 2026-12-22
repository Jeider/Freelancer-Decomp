// Nomad Legacy Engine (RP9) far rocks: the distant look of an asteroid field as thousands of lit rock
// impostors, coloured with the diffuse texture of the field's dynamic asteroids. See far_rocks.h
// and docs/re/asteroid_far_look.md.

#include "far_rocks.h"
#include "procedural_asteroid_client.h"
#include "asteroid_decor_data.h"
#include "asteroid_lod_policy.h"
#include "runtime_hitch_log.h"

#ifdef FREELANCER_RP9

#include "cli_asteroid.h"
#include "DALib.h"
#include "common_ini.h"
#include "common_misc.h" // ICamera
#include "common_universe.h"
#include "dacom.h"       // FDUMP
#include "dacom_iids.h"
#include "engine_light.h" // EngineLightGetAmbientRgbBytes
#include "game_options.h"
#include "globals.h"     // GetClientElapsedTime
#include "nebula_volume.h"
#include "cli_nebula.h"
#include "nebula_asteroid_mesh.h"
#include "nebula_fog_shape.h"
#include "nomad_config.h"
#include "render/IRenderPipeline.h"
#include "render/IRenderPipelineEx.h"
#include "render/IRPRockNormals.h"
#include "render/IRPSurfaceShader.h"
#include "render/shading.h"       // ITextureLibrary2
#include "render_ex.h"
#include "solar_spheres.h"
#include "star_sys.h" // StarSysAmbientColor: independent of the previous object's render state
#include "space_scene_obj_draw.h" // GetSpaceFieldEnclosure
#include "texture_shapes.h"       // FTexShape, TexShapeGetGpuHandle

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <map>
#include <set>
#include <unordered_map>
#include <memory>
#include <string>
#include <vector>
#include <windows.h> // GetTickCount

namespace
{
    char const kSource[] = "far_rocks.cpp";
    char const kShader[] = "SHADERS\\far_rocks.hlsl";
    // One DrawExPrimitiveUp call carries at most this many rocks (6 vertices each).
    int const kBatchRocks = 8192;
    int const kVolumeGrid = 24;
    int const kMaxClasses = 6;
    // Cells per axis of the build's walk, rocks per cell.
    int const kMaxCellsPerAxis = 96;
    int const kMaxRocksPerCell = 12;
    int const kMaxFarRocks = 20000;
    double const kPi = 3.14159265358979323846;

    // [FarRocks] as parsed; a negative value means "derive it at build time".
    struct FFarParams
    {
        bool bDebris = false;       // type = debris or mesh: real meshes, not impostors
        bool bDebrisField = false;  // type = debris only: a field of debris, not a mesh asteroid field
        bool bProceduralDebris = false; // shared server recipe locally, large panels in the distance
        bool bNebulaLocal = false; // procedural near layer: world-fixed cells around the camera
        int Count = 8000;
        float SizeMin = 15.0f;
        float SizeMax = 250.0f;
        float ModelScale = 0.0f; // debris: scale of authored geometry; 0 uses the size distribution
        float SizePower = 2.6f;
        float EdgeSoftness = 1.5f;
        float Thickness = -1.0f;
        float ClumpSize = -1.0f;
        float ClumpCoverage = 0.45f;
        float ClumpSoftness = 0.15f;
        float ClumpAmount = 0.7f;
        float StartDist = -1.0f;
        float StartFade = -1.0f;
        float FarDist = -1.0f;
        float FarFade = -1.0f;
        bool bColor = false;
        float ColorA[3] = {0.0f, 0.0f, 0.0f};
        float Brightness = 1.0f;
        float Ambient = 1.0f; // scale of the system ambient at the field
        float MinPixels = 1.5f;
        // solid_pixels: a rock at least this many pixels across in radius is drawn solid (depth
        // written, its rim cut at half cover); smaller ones are soft dots without depth -- a cut
        // rim on a rock of a few pixels sparkles as it moves, and a written dot would punch holes.
        float SolidPixels = 4.0f;
        float Lump = 0.25f;   // how far the outline departs from a circle
        float Bump = 0.5f;    // surface normal bumpiness
        float TextureScale = 1.0f; // the texture's repeats over a rock's face
        bool bDynTexture = true;   // wear the field's dynamic asteroids' diffuse texture
        bool bReplaceBand = true;
    };

    // One rock as the build finds it.
    struct FRock
    {
        float Off[3]; // relative to the zone's centre, world axes
        float Radius;
        float Seed;   // 0..1
        uint8_t TexIndex; // which of the field's dynamic textures the rock wears
        uint8_t Jitter;
        uint8_t Class;
    };

    // A rock corner as drawn: FVF XYZ | DIFFUSE | TEX1. Diffuse: A texture index times 85, R
    // brightness jitter, G / B the corner (0 / 255). Tex: radius, seed.
    struct FRockVertex
    {
        float X, Y, Z;
        uint32_t Diffuse;
        float Radius;
        float Seed;
    };
    static_assert(sizeof(FRockVertex) == 24, "rock vertex is 24 bytes");

    struct FMeshVertex { float Pos[3], Normal[3], Uv[2]; };
    struct FMeshInstance { float CentreRadius[4], Rotation[4]; uint32_t Colour; };
    static_assert(sizeof(FMeshVertex) == 32 && sizeof(FMeshInstance) == 36, "mesh instance stream layout");
    struct FMeshLod
    {
        std::vector<FMeshVertex> Vertices;
        std::vector<unsigned long> Indices;
        FRPExBuffer* IndexBuffer=nullptr;
        float Pixels=0;
        std::vector<FMeshInstance> Instances, Scratch;
        FRPExBuffer* Geometry=nullptr; // level zero uses the source batch geometry
        FRPExBuffer* Placement=nullptr;
        size_t Capacity=0;
    };
    struct FMeshBatch
    {
        float SourceRadius = 0.0f;
        bool RockRelief = false;
        bool Obsidian = false;
        bool Upright = false;
        std::vector<FMeshVertex> Vertices;
        std::vector<unsigned long> Indices;
        FRPExBuffer* IndexBuffer=nullptr;
        std::vector<FMeshInstance> Instances;
        std::vector<FMeshInstance> DrawInstances;
        std::vector<size_t> DrawIndices,DrawSlots,DirtySlots,DirtyDraws;
        std::vector<int> RockIndices; // maps the shared size-class prefix into this model's instances
        FRPExBuffer* Geometry = nullptr;
        FRPExBuffer* Placement = nullptr;
        size_t PlacementCapacity=0;
        FMeshLod Lods[7];
        unsigned LodCount=1;
        std::vector<unsigned char> LastLod;
        unsigned LodCellRevision=0;
    };

    struct FClassRange
    {
        int End;       // rocks [previous End, End) belong to the class
        float RadiusHi;
    };

    struct FFarField
    {
        FFarParams P;
        bool bBuilt = false;
        bool bFailed = false;
        bool bLocalCellValid = false;
        int LocalCell[3] = {};
        unsigned LocalRevision=0;
        unsigned LocalMeshRevision=0, LocalCellRevision=0;
        unsigned LodRevision=~0u;
        unsigned LodInclude=~0u;
        double LodCamera[3]={}, LodPixels=0;
        unsigned ZoneId=0;
        bool NearReady=false, HasNear=false;
        struct LocalSlot {int model;size_t index;float position[3];unsigned revision=0;};
        std::unordered_map<ProceduralAsteroids::Key,LocalSlot> LocalSlots;
        std::vector<ProceduralAsteroids::Key> ChangedKeys;
        std::vector<ProceduralAsteroids::Rock> ExtraRocks;
        // Resolved at build.
        double Anchor[3] = {0.0, 0.0, 0.0};
        float MaxRadius = 0.0f;
        float MaxRockRadius = 0.0f;
        float StartDist = 0.0f;
        float StartFade = 0.0f;
        float FarDist = 0.0f;
        float FarFade = 0.0f;
        float Tint[3] = {0.5f, 0.5f, 0.5f}; // the albedo of a rock without a texture
        // The diffuse textures of the field's dynamic asteroids (library records this field holds a
        // reference to) and the tint each is multiplied by.
        int TexCount = 0;
        FTextureRef Tex[4];
        float TexTint[4][3] = {};
        FMeshBatch Meshes[4];
        // The field's light, made on the CPU (UpdateLighting): the sun, its colour at the field, the
        // planets' shadow at the field's centre, the system ambient.
        bool bHasSun = false;
        float SunPos[3] = {0.0f, 0.0f, 0.0f};
        float SunDir[3] = {0.0f, 1.0f, 0.0f}; // unit, field to sun
        float SunColour[3] = {1.0f, 1.0f, 1.0f};
        float Sunlit = 1.0f;
        float AmbientTint[3] = {1.0f, 1.0f, 1.0f}; // the field's ambient tint times ambient_intensity
        float AmbientRgb[3] = {0.0f, 0.0f, 0.0f};
        unsigned SunFrame = 0;                     // the frame the sun terms were made
        int RockCount = 0;
        std::vector<FRockVertex> Verts; // 6 per rock, the biggest class first
        // The same vertices in a static GPU buffer (far_rocks_static_vb), uploaded once.
        FRPExBuffer* Vb = nullptr;
        FRPExBuffer* Ib = nullptr;
        std::vector<unsigned long> Indices;
        bool bVbBad = false; // a draw from it failed: the upload path from here on
        std::vector<FClassRange> Classes;
    };

    using FieldKey=std::pair<FCliAsteroid const*,bool>; // false distant, true local
    std::map<FieldKey, std::unique_ptr<FFarField>> G_Fields;

    bool UsesFixedAsteroidLod(FFarParams const& P)
    {
        // Both asteroid decoration layers use one mesh and the shared placement
        // stream. Authored debris fields retain their adaptive LOD path.
        return P.bDebris && !P.bDebrisField;
    }

    void SelectFixedAsteroidLod(FMeshBatch& M,unsigned RequestedLevel)
    {
        // All levels already share the source bounds/origin normalization.
        // Retain the source radius and the closest available prepared level.
        for(unsigned Level=(std::min)(RequestedLevel,M.LodCount-1);Level;--Level){
            auto& L=M.Lods[Level];
            if(L.Vertices.empty() || L.Indices.empty())continue;
            M.Vertices.swap(L.Vertices);M.Indices.swap(L.Indices);break;
        }
        // Before UploadVb: only the selected geometry and the shared placement
        // stream are needed. A model without prepared LODs retains its source.
        for(auto& L:M.Lods){
            std::vector<FMeshVertex>().swap(L.Vertices);
            std::vector<unsigned long>().swap(L.Indices);
        }
        M.LodCount=1;
    }

    GENRESULT DrawMeshBatch(IRPDrawEx* DrawEx,FMeshBatch const& M,bool FixedLod,unsigned Count)
    {
        if(!Count)return GR_OK;
        if(FixedLod)
            return DrawEx->DrawExIndexedMeshInstances(M.Geometry,M.IndexBuffer,M.Placement,
                unsigned(M.Vertices.size()),unsigned(M.Indices.size()),0,Count);
        for(unsigned level=0;level<M.LodCount;++level){
            auto const& L=M.Lods[level];if(L.Instances.empty())continue;
            GENRESULT Result=DrawEx->DrawExIndexedMeshInstances(level?L.Geometry:M.Geometry,
                level?L.IndexBuffer:M.IndexBuffer,L.Placement,unsigned(level?L.Vertices.size():M.Vertices.size()),
                unsigned(level?L.Indices.size():M.Indices.size()),0,unsigned(L.Instances.size()));
            if(Result!=GR_OK)return Result;
        }
        return GR_OK;
    }

    FRPExProgram* G_Program = nullptr;
    bool G_bProgramTried = false;
    FRPExProgram* G_DebrisProgram = nullptr;
    bool G_bDebrisProgramTried = false;
    FRPExProgram* G_SimpleProgram=nullptr;
    FRPExProgram* G_SmallProgram = nullptr;
    FRPExBuffer* G_SmallQuad = nullptr;
    FRPExBuffer* G_SmallIndices = nullptr;
    FRPExProgram* G_FogCompositeProgram=nullptr;
    bool G_bFogCompositeTried=false;
    bool G_bSimpleProgramTried=false;

    // The vertex format of a rock corner (see FRockVertex).
    unsigned long const kRockFvf = D3DFVF_XYZ | D3DFVF_DIFFUSE | D3DFVF_TEX1;

    void ReleaseVb(FFarField& F)
    {
        IRenderPipelineEx* const Ex = RenderEx::GetPipelineEx();
        if (Ex != nullptr && F.Vb != nullptr)
            Ex->DestroyExVertexBuffer(F.Vb);
        F.Vb = nullptr;
        if(Ex&&F.Ib)Ex->DestroyExVertexBuffer(F.Ib);F.Ib=nullptr;
        for (FMeshBatch& M : F.Meshes)
        {
            if (Ex && M.Geometry) Ex->DestroyExVertexBuffer(M.Geometry);
            if (Ex && M.Placement) Ex->DestroyExVertexBuffer(M.Placement);
            if (Ex && M.IndexBuffer) Ex->DestroyExVertexBuffer(M.IndexBuffer);
            M.IndexBuffer=nullptr;
            M.Geometry = M.Placement = nullptr;
            M.PlacementCapacity=0;
            for(auto& L:M.Lods){
                if(Ex&&L.Geometry)Ex->DestroyExVertexBuffer(L.Geometry);
                if(Ex&&L.Placement)Ex->DestroyExVertexBuffer(L.Placement);
                if(Ex&&L.IndexBuffer)Ex->DestroyExVertexBuffer(L.IndexBuffer);
                L.IndexBuffer=nullptr;
                L.Geometry=L.Placement=nullptr;L.Capacity=0;L.Instances.clear();
            }
            M.LastLod.clear();
        }
    }

    // Gives the texture records back. The library may be gone already at shutdown: then the
    // pointers are only dropped.
    void ReleaseTextures(FFarField& F)
    {
        for (FTextureRef& Ref : F.Tex)
        {
            if (Ref.Texture != nullptr && DALib::TextureLib != nullptr)
                DALib::TextureLib->ReleaseTextureRecord(Ref.Texture);
            Ref.Texture = nullptr;
        }
        F.TexCount = 0;
    }

    // Uploads a built field's vertices once (nomad_legacy_engine.ini [Render] far_rocks_static_vb, default 1); the
    // upload path stays as the fallback when the pipeline refuses.
    void UploadVb(FFarField& F)
    {
        IRenderPipelineEx* const Ex = RenderEx::GetPipelineEx();
        if (F.P.bDebris)
        {
            for (int I = 0; I < F.TexCount; ++I)
            {
                FMeshBatch& M = F.Meshes[I];
                if (M.Instances.empty() && !F.P.bNebulaLocal) continue;
                if (Ex == nullptr || Ex->CreateExVertexBuffer((unsigned long)(M.Vertices.size() * sizeof(FMeshVertex)),
                    M.Vertices.data(), &M.Geometry) != GR_OK ||
                    Ex->CreateExIndexBuffer(unsigned(M.Indices.size()),M.Indices.data(),&M.IndexBuffer)!=GR_OK ||
                    (!M.Instances.empty() && Ex->CreateExVertexBuffer((unsigned long)(M.Instances.size() * sizeof(FMeshInstance)),
                    M.Instances.data(), &M.Placement) != GR_OK))
                { F.bFailed = true; ReleaseVb(F); return; }
                for(unsigned level=1;level<M.LodCount;++level){
                    auto& L=M.Lods[level];if(L.Vertices.empty())continue;
                    // Unavailable optional LODs fall back to the original mesh.
                    if(Ex->CreateExVertexBuffer(unsigned(L.Vertices.size()*sizeof(FMeshVertex)),L.Vertices.data(),&L.Geometry)!=GR_OK ||
                       Ex->CreateExIndexBuffer(unsigned(L.Indices.size()),L.Indices.data(),&L.IndexBuffer)!=GR_OK){
                        if(L.Geometry)Ex->DestroyExVertexBuffer(L.Geometry);L.Geometry=nullptr;
                        if(L.IndexBuffer)Ex->DestroyExVertexBuffer(L.IndexBuffer);L.IndexBuffer=nullptr;
                    }
                }
            }
            return;
        }
        if (Ex == nullptr || F.Verts.empty() || F.Vb != nullptr)
            return;
        if (Ex->CreateExVertexBuffer(static_cast<unsigned long>(F.Verts.size() * sizeof(FRockVertex)),
                                     &F.Verts[0], &F.Vb) != GR_OK)
            F.Vb = nullptr;
        if(F.Vb && Ex->CreateExIndexBuffer(unsigned(F.Indices.size()),F.Indices.data(),&F.Ib)!=GR_OK){
            Ex->DestroyExVertexBuffer(F.Vb);F.Vb=nullptr;F.bFailed=true;
        }
    }

    // -- the hash and the clump field: space_layers.cpp's (that file's helpers are file-local)
    uint64_t Hash(uint64_t X)
    {
        X += 0x9e3779b97f4a7c15ull;
        X = (X ^ (X >> 30)) * 0xbf58476d1ce4e5b9ull;
        X = (X ^ (X >> 27)) * 0x94d049bb133111ebull;
        return X ^ (X >> 31);
    }

    uint64_t Mix(uint64_t State, uint64_t Value)
    {
        return Hash(State ^ Hash(Value));
    }

    // [0, 1) from the top 24 bits.
    double Unit(uint64_t H)
    {
        return static_cast<double>(H >> 40) * (1.0 / 16777216.0);
    }

    double Smooth(double T)
    {
        return T * T * (3.0 - 2.0 * T);
    }

    double Clamp01(double T)
    {
        return T < 0.0 ? 0.0 : (T > 1.0 ? 1.0 : T);
    }

    double Lattice(int Ix, int Iy, int Iz, int Octave)
    {
        uint64_t H = Hash((static_cast<uint64_t>(static_cast<uint32_t>(Ix)) << 32) |
                          static_cast<uint64_t>(static_cast<uint32_t>(Iy)));
        H = Hash(H ^ (static_cast<uint64_t>(static_cast<uint32_t>(Iz)) << 8) ^ static_cast<uint64_t>(Octave));
        return Unit(H);
    }

    double ValueNoise(double X, double Y, double Z, int Octave)
    {
        double const Fx = std::floor(X);
        double const Fy = std::floor(Y);
        double const Fz = std::floor(Z);
        int const Ix = static_cast<int>(Fx);
        int const Iy = static_cast<int>(Fy);
        int const Iz = static_cast<int>(Fz);
        double const Tx = Smooth(X - Fx);
        double const Ty = Smooth(Y - Fy);
        double const Tz = Smooth(Z - Fz);
        double Plane[2];
        for (int Dz = 0; Dz < 2; ++Dz)
        {
            double const A = Lattice(Ix, Iy, Iz + Dz, Octave);
            double const B = Lattice(Ix + 1, Iy, Iz + Dz, Octave);
            double const C = Lattice(Ix, Iy + 1, Iz + Dz, Octave);
            double const D = Lattice(Ix + 1, Iy + 1, Iz + Dz, Octave);
            double const Low = A + (B - A) * Tx;
            double const High = C + (D - C) * Tx;
            Plane[Dz] = Low + (High - Low) * Ty;
        }
        return Plane[0] + (Plane[1] - Plane[0]) * Tz;
    }

    double Fbm(double X, double Y, double Z)
    {
        double const Weights[3] = {0.5, 0.3, 0.2};
        double Scale = 1.0;
        double Sum = 0.0;
        for (int Octave = 0; Octave < 3; ++Octave)
        {
            Sum += Weights[Octave] * ValueNoise(X * Scale, Y * Scale, Z * Scale, Octave);
            Scale *= 2.03;
        }
        return Sum;
    }

    double Clump(double const* Pos, double ClumpSize, double Coverage, double Softness)
    {
        double const Noise = Fbm(Pos[0] / ClumpSize, Pos[1] / ClumpSize, Pos[2] / ClumpSize);
        double const Low = Coverage - Softness;
        double const High = Coverage + Softness;
        return Smooth(Clamp01((Noise - Low) / (High - Low)));
    }

    // -- the zone's frame: nebula_volume.cpp's ZoneRadii (that file's helpers are file-local)
    void ZoneRadii(Universe::IZone const* Zone, float* Radius)
    {
        const Vector Size = Zone->GetSize();
        switch (Zone->GetShape())
        {
        case Universe::ZoneShapeSphere:
            Radius[0] = Size.x;
            Radius[1] = Size.x;
            Radius[2] = Size.x;
            break;
        case Universe::ZoneShapeEllipsoid:
            Radius[0] = Size.x;
            Radius[1] = Size.y;
            Radius[2] = Size.z;
            break;
        case Universe::ZoneShapeBox:
            Radius[0] = Size.x * 0.5f;
            Radius[1] = Size.y * 0.5f;
            Radius[2] = Size.z * 0.5f;
            break;
        case Universe::ZoneShapeCylinder:
            Radius[0] = Size.x;
            Radius[1] = Size.y * 0.5f;
            Radius[2] = Size.x;
            break;
        case Universe::ZoneShapeRing:
            Radius[0] = Size.x;
            Radius[1] = Size.z * 0.5f;
            Radius[2] = Size.x;
            break;
        default:
        {
            const float R = Zone->GetRadius();
            Radius[0] = R;
            Radius[1] = R;
            Radius[2] = R;
            break;
        }
        }
    }

    // The zone's local axis k in world axes (column k of its orientation).
    void ZoneAxis(Universe::IZone const* Zone, int Axis, double* Out)
    {
        const Matrix& Orientation = Zone->GetOrientation();
        Out[0] = Orientation.E[0][Axis];
        Out[1] = Orientation.E[1][Axis];
        Out[2] = Orientation.E[2][Axis];
    }

    // The relative weight of the rock density at a zone-local position: the ellipsoid profile
    // (1 - |q|^2)^e, a slab about the local XZ plane, and the clump field.
    struct FDensity
    {
        double Radii[3] = {1.0, 1.0, 1.0};
        double Edge = 1.5;
        double Thickness = 0.0;
        double ClumpSize = 1.0;
        double Coverage = 0.45;
        double Softness = 0.15;
        double Amount = 0.7;
        double ClumpOffset[3] = {0.0, 0.0, 0.0};

        double Profile(double const* P) const
        {
            double const Qx = P[0] / Radii[0], Qy = P[1] / Radii[1], Qz = P[2] / Radii[2];
            double const Q2 = Qx * Qx + Qy * Qy + Qz * Qz;
            if (!(Q2 < 1.0))
                return 0.0;
            double W = std::pow(1.0 - Q2, Edge);
            if (Thickness > 0.0)
            {
                double const T = P[1] / Thickness;
                W *= Clamp01(1.0 - T * T);
            }
            return W;
        }

        // The largest the profile gets in the cube [Lo, Lo + Size]^3: at its point nearest the
        // centre of the zone.
        double ProfileBound(double const* Lo, double Size) const
        {
            double Q2 = 0.0;
            double NearestY = 0.0;
            for (int A = 0; A < 3; ++A)
            {
                double const Low = Lo[A], High = Lo[A] + Size;
                double const Nearest = (Low <= 0.0 && High >= 0.0) ? 0.0 : (std::min)(std::fabs(Low), std::fabs(High));
                if (A == 1)
                    NearestY = Nearest;
                Q2 += (Nearest / Radii[A]) * (Nearest / Radii[A]);
            }
            if (!(Q2 < 1.0))
                return 0.0;
            double W = std::pow(1.0 - Q2, Edge);
            if (Thickness > 0.0)
            {
                double const T = NearestY / Thickness;
                W *= Clamp01(1.0 - T * T);
            }
            return W;
        }

        double ClumpFactor(double const* P) const
        {
            if (Amount <= 0.0)
                return 1.0;
            double const Shifted[3] = {P[0] + ClumpOffset[0], P[1] + ClumpOffset[1], P[2] + ClumpOffset[2]};
            return (1.0 - Amount) + Amount * Clump(Shifted, ClumpSize, Coverage, Softness);
        }

        double Weight(double const* P) const
        {
            double const W = Profile(P);
            return W > 0.0 ? W * ClumpFactor(P) : 0.0;
        }
    };

    bool GatesPass()
    {
        static int const S_Enabled = NomadConfigInt("Render", "far_rocks", 1);
        if (S_Enabled == 0 || !RenderEx::IsAvailable())
            return false;
        // The band's own gates.
        if (GetGameOption(kGameOptEffectsGroup) == 0 || GetGameOption(kGameOptAsteroids) == 0)
            return false;
        int const Ext = GetGameOption(kGameOptAsteroidExt);
        if (Ext < 1 || Ext > 2)
            return false;
        FRPExCaps Caps;
        if (!RenderEx::GetCaps(&Caps) || !Caps.bSceneDepth || !Caps.bIndexedDecorations)
            return false;
        return true;
    }

    FFarField* EntryFor(FCliAsteroid const* Field, bool bCreateAuto, bool Local=false)
    {
        if(!Local && !Field->FlagF8)return nullptr; // a distant layer requires [Band]
        auto const Found = G_Fields.find({Field,Local});
        if (Found != G_Fields.end())
            return Found->second.get();
        static int const LocalTrial=NomadConfigInt("Render","nebula_asteroid_mesh_test",1);
        if(Local && bCreateAuto && LocalTrial && Field->Zone) {
            auto const distant = G_Fields.find({Field,false});
            bool const debris = distant!=G_Fields.end() && distant->second->P.bProceduralDebris;
            if(!debris && !ProceduralAsteroids::EnabledField(Field->Zone->GetSystem(),Field->Zone->GetId(),CreateID))
                return nullptr;
            auto& Slot=G_Fields[{Field,true}];Slot.reset(new FFarField());
            auto& P=Slot->P;P.bDebris=true;P.bNebulaLocal=true;P.bReplaceBand=false;
            P.bProceduralDebris=debris;
            P.StartDist=0;P.StartFade=1;
            P.FarDist=NebulaAsteroidMesh::Far;P.FarFade=NebulaAsteroidMesh::FarFade;
            P.MinPixels=2.0f;return Slot.get();
        }
        if (Local || !bCreateAuto || Field->FlagF8 == 0)
            return nullptr;
        std::unique_ptr<FFarField>& Slot = G_Fields[{Field,false}];
        Slot.reset(new FFarField());
        Slot->P.bDebris=true;Slot->P.ModelScale=3; // existing mesh-field scale; explicit values override
        return Slot.get();
    }

    // The fog of a nebula over the field lays over the rocks: they draw only while the volume does
    // the fogging, else the field keeps the retail band. Inside a field enclosure they draw only
    // under the volume as well.
    bool BlockedByFog(FCliAsteroid const* Field, int Enclosure)
    {
        if(EntryFor(Field,false,true)) return false; // keep the mesh replacement even behind the veil
        if (Enclosure != 0 && !NebulaVolume::IsActive())
            return true;
        // Retail's nebula lookup at the zone's centre (CliAsteroidUpdate, once).
        FNebulaEffect const* const Nebula =
            reinterpret_cast<FNebulaEffect const*>(static_cast<uintptr_t>(Field->ZeroD4));
        if (Field->FlagD3 != 0 || Nebula != nullptr)
            return Nebula == nullptr || !NebulaVolume::IsActiveFor(Nebula);
        return false;
    }

    // Frames between two makings of a field's sun terms (the sun does not move and the planets
    // barely do; the ambient is read every frame).
    unsigned const kSunRefreshFrames = 16;

    // The whole field's light, once per field instead of per rock or per pixel: the sun's direction
    // from the zone's centre, its colour there, the planets' shadow at the centre, and the system
    // ambient (the value the field's own asteroids and billboards are lit with).
    void UpdateLighting(FFarField& F, unsigned Frame, bool bForce)
    {
        // D3DRS_AMBIENT may still contain a prior object's fullbright/fade override.
        // Resolve the system value directly, as the asteroid lighting setup does.
        unsigned char const* Ambient = StarSysAmbientColor();
        for (int I = 0; I < 3; ++I)
            F.AmbientRgb[I] = (static_cast<float>(Ambient[I]) / 255.0f) * F.AmbientTint[I] * F.P.Ambient;
        if (!bForce && Frame - F.SunFrame < kSunRefreshFrames)
            return;
        F.SunFrame = Frame;
        float Sun[4];
        F.bHasSun = FindSystemSunSphere(Sun);
        if (!F.bHasSun)
            return;
        float const Centre[3] = {static_cast<float>(F.Anchor[0]), static_cast<float>(F.Anchor[1]),
                                 static_cast<float>(F.Anchor[2])};
        F.SunPos[0] = Sun[0];
        F.SunPos[1] = Sun[1];
        F.SunPos[2] = Sun[2];
        double Dir[3] = {Sun[0] - F.Anchor[0], Sun[1] - F.Anchor[1], Sun[2] - F.Anchor[2]};
        double const Length = std::sqrt(Dir[0] * Dir[0] + Dir[1] * Dir[1] + Dir[2] * Dir[2]);
        if (Length > 1.0)
        {
            for (int I = 0; I < 3; ++I)
                F.SunDir[I] = static_cast<float>(Dir[I] / Length);
        }
        float Rgb[3];
        if (FindSunLightColour(Sun, Centre, Rgb))
        {
            for (int I = 0; I < 3; ++I)
                F.SunColour[I] = (std::max)(0.0f, Rgb[I]);
        }
        F.Sunlit = static_cast<float>(Clamp01(SolarSunlitAt(Centre)));
    }

    // Generates the rocks of one field. Returns false when the field cannot have any.
    bool BuildField(FCliAsteroid const* Field, FFarField& F)
    {
        RuntimeHitchScope Hitch("render_prepare", "FarRocks field geometry");
        DWORD const StartTick = GetTickCount();
        FCliAsteroidFarInfo Info;
        if (!CliAsteroidGetFarInfo(Field, &Info))
            return false;
        Universe::IZone const* const Zone = Info.Zone;
        FFarParams const& P = F.P;
        // Debris fields (type = debris only): the far rocks wear the standard debris (nomad_legacy_engine.ini far_rocks_debris_models, dynamic
        // asteroid nicknames, e.g. din_debris_large_A..C) instead of the field's own, larger models, at
        // model_scale (times far_rocks_debris_scale) times the authored size. Empty: the field's own.
        float ModelScale = P.ModelScale;
        if (P.bDebrisField)  // only type = debris: a mesh asteroid field keeps its own models
        {
            char List[256] = {};
            NomadConfigString("Render", "far_rocks_debris_models", "", List, sizeof(List));
            if (char* Comment = strchr(List, ';'))  // GetPrivateProfileString keeps an inline comment
                *Comment = '\0';
            FCliDynamicAsteroidMesh const* Standard[4] = {};
            char StandardTexture[4][64] = {};
            int StandardCount = 0;
            for (char* Token = strtok(List, ", "); Token != nullptr && StandardCount < 4; Token = strtok(nullptr, ", "))
                if (CliAsteroidGetStandardDynMesh(Token, &Standard[StandardCount], StandardTexture[StandardCount], 64))
                    ++StandardCount;
            if (StandardCount > 0)
            {
                Info.DynMeshCount = StandardCount;
                for (int I = 0; I < StandardCount; ++I)
                {
                    Info.DynMesh[I] = Standard[I];
                    strncpy_s(Info.DynMeshTexture[I], sizeof(Info.DynMeshTexture[I]), StandardTexture[I], _TRUNCATE);
                    Info.DynMeshTint[I][0] = Info.DynMeshTint[I][1] = Info.DynMeshTint[I][2] = 1.0f;
                    Info.DynMeshRockRelief[I] = false; // standard debris keeps its own material
                    Info.DynMeshUpright[I] = false;
                }
                ModelScale *= (std::max)(0.05f, NomadConfigFloat("Render", "far_rocks_debris_scale", 1.0f));
            }
        }

        // The zone's frame.
        float Radii[3];
        ZoneRadii(Zone, Radii);
        for (int I = 0; I < 3; ++I)
            Radii[I] = (std::max)(1.0f, Radii[I]);
        double Axis[3][3];
        for (int K = 0; K < 3; ++K)
            ZoneAxis(Zone, K, Axis[K]);
        Vector const& ZonePos = Zone->GetPos();
        F.Anchor[0] = ZonePos.x;
        F.Anchor[1] = ZonePos.y;
        F.Anchor[2] = ZonePos.z;
        F.MaxRadius = (std::max)(Radii[0], (std::max)(Radii[1], Radii[2]));

        // The defaults from the field's other sections.
        int const Count = (std::max)(500, (std::min)(kMaxFarRocks, P.Count));
        double SizeMin = (std::max)(1.0, static_cast<double>(P.SizeMin));
        double SizeMax = (std::max)(SizeMin, static_cast<double>(P.SizeMax));
        double SizePower = P.SizePower;
        if (SizePower < 1.001)
            SizePower = 1.001;
        double const Thickness = P.Thickness >= 0.0f ? P.Thickness : Info.MaxBandThickness;

        FDensity D;
        for (int I = 0; I < 3; ++I)
            D.Radii[I] = Radii[I];
        D.Edge = (std::max)(0.05f, P.EdgeSoftness);
        D.Thickness = Thickness;
        D.ClumpSize = P.ClumpSize > 1.0f ? P.ClumpSize : 0.35 * F.MaxRadius;
        D.Coverage = P.ClumpCoverage;
        D.Softness = (std::max)(0.001f, P.ClumpSoftness);
        D.Amount = Clamp01(P.ClumpAmount);

        // The field's seed: the zone's position, so it is the same every run and differs per field.
        uint32_t PosBits[3];
        float const PosF[3] = {ZonePos.x, ZonePos.y, ZonePos.z};
        memcpy(PosBits, PosF, sizeof(PosBits));
        uint64_t const FieldSeed = Mix(Mix(Mix(0x4fa2c0de5eedull, PosBits[0]), PosBits[1]), PosBits[2]);
        for (int I = 0; I < 3; ++I)
            D.ClumpOffset[I] = Unit(Mix(FieldSeed, 50 + I)) * 64.0 * D.ClumpSize;

        // Distances. With billboards the rocks take over where they end: asteroid_billboard.cpp
        // BillboardDraw keeps every rock within Float04 + Float00 of the camera (the sphere's centre
        // ahead plus its radius; the band mode's BandFar is the same sum) and fades its alpha out
        // over the last Float2C of it, so the rocks start at that sum minus the fade, and come in over
        // start_fade (20% of it) beyond: the two cross-fade, no gap.
        float Start = P.StartDist;
        if (!(Start > 0.0f) && !P.bNebulaLocal)
        {
            if (Info.bHasBillboards && Info.BillboardCentre > 0.0f && Info.BillboardRadius > 0.0f)
                Start = (std::max)(Info.BillboardCentre,
                                   Info.BillboardCentre + Info.BillboardRadius - Info.BillboardFade);
            else
            {
                float const Cube = Info.bHasCubes ? Info.FillDist + 1.25f * Info.CubeSize : 0.0f;
                Start = (std::max)(1500.0f, (std::max)(1.1f * Info.MaxPlacementRadius, Cube));
            }
        }
        F.StartDist = Start;
        // A long fade-in (half the start distance) so the rocks come out of the distance softly.
        F.StartFade = P.StartFade > 0.0f ? P.StartFade : 0.5f * Start;
        float FarDist = P.FarDist;
        float FarFade = P.FarFade;
        if (!(FarDist > 0.0f))
            FarDist = (Info.bHasBand && Info.BandFade[3] > Info.BandFade[2]) ? Info.BandFade[3] : 70000.0f;
        if (!(FarFade > 0.0f))
            FarFade = (Info.bHasBand && Info.BandFade[3] > Info.BandFade[2]) ? Info.BandFade[3] - Info.BandFade[2]
                                                                            : 10000.0f;
        F.FarDist = FarDist;
        // Fade out over at least the last third of the reach: a short fade made the far rim pop.
        if (!(P.FarFade > 0.0f))
            FarFade = (std::max)(FarFade, FarDist / 3.0f);
        F.FarFade = (std::max)(1.0f, (std::min)(FarFade, FarDist));

        // Colours: the band's (else the billboards') color_shift times the field's diffuse tint.
        float Diffuse[3] = {Info.Diffuse[0], Info.Diffuse[1], Info.Diffuse[2]};
        if (Diffuse[0] + Diffuse[1] + Diffuse[2] < 0.01f)
            Diffuse[0] = Diffuse[1] = Diffuse[2] = 1.0f;
        float Shift[3] = {0.55f, 0.5f, 0.45f};
        if (Info.bHasBand)
            memcpy(Shift, Info.BandColor, sizeof(Shift));
        else if (Info.bHasBillboards)
            memcpy(Shift, Info.BillboardColor, sizeof(Shift));
        for (int I = 0; I < 3; ++I)
            F.Tint[I] = P.bColor ? P.ColorA[I] : static_cast<float>(Clamp01(Shift[I] * Diffuse[I]));

        // The textures: the diffuse texture of each dynamic asteroid of the field (the material of
        // its archetype's mesh, see CliAsteroidGetFarInfo), tinted as that manager tints its
        // rocks; [FarRocks] color replaces the tints. No dynamic asteroid, no texture: the tint
        // colour alone, as before.
        ReleaseTextures(F);
        std::string TextureNames;
        if (P.bDebris)
        {
            FRPExCaps Caps = {};
            if (!RenderEx::GetCaps(&Caps) || !Caps.bMeshInstances) return false;
            for (int I = 0; I < Info.DynMeshCount; ++I)
            {
                FCliDynamicAsteroidMesh const& Source = *Info.DynMesh[I];
                if (!Source.Verts || !Source.Indices || Source.VertCount <= 0 || Source.IndexCount <= 0 ||
                    Source.IndexCount > 65535 || Source.IndexCount % 3) return false;
                FMeshBatch& M = F.Meshes[F.TexCount];
                M.RockRelief = Info.DynMeshRockRelief[I] || (P.bProceduralDebris && P.bNebulaLocal);
                M.Obsidian = M.RockRelief && IsObsidianTexture(Info.DynMeshTexture[I]);
                M.Upright = Info.DynMeshUpright[I];
                M.Vertices.resize(Source.IndexCount);
                float Lo[3] = {1.e30f, 1.e30f, 1.e30f}, Hi[3] = {-1.e30f, -1.e30f, -1.e30f};
                for (int J = 0; J < Source.IndexCount; ++J)
                {
                    if (Source.Indices[J] >= Source.VertCount) return false;
                    unsigned char const* In = Source.Verts + Source.Indices[J] * 44;
                    FMeshVertex& Out = M.Vertices[J];
                    memcpy(Out.Pos, In, 12); memcpy(Out.Normal, In + 12, 12); memcpy(Out.Uv, In + 28, 8);
                    for (int K = 0; K < 3; ++K)
                    {
                        if (!std::isfinite(Out.Pos[K]) || !std::isfinite(Out.Normal[K])) return false;
                        Lo[K] = (std::min)(Lo[K], Out.Pos[K]); Hi[K] = (std::max)(Hi[K], Out.Pos[K]);
                    }
                }
                auto* Simplified=AsteroidDecorData::Find(M.Vertices.data(),unsigned(M.Vertices.size()*sizeof(FMeshVertex)));
                // Exact attribute identity, including normal/UV seams. Never weld just positions.
                std::map<std::string,unsigned long> Unique;
                std::vector<FMeshVertex> Compact;
                for(auto const& V:M.Vertices){
                    std::string key(reinterpret_cast<char const*>(&V),sizeof(V));
                    auto found=Unique.emplace(key,unsigned(Compact.size()));
                    if(found.second)Compact.push_back(V);
                    M.Indices.push_back(found.first->second);
                }
                M.Vertices.swap(Compact);
                double Radius2 = 0.0;
                for (FMeshVertex& V : M.Vertices)
                {
                    double R2 = 0.0;
                    for (int K = 0; K < 3; ++K) {
                        // Physical bodies use the authored origin. Recentering a
                        // procedural mesh would offset its visible collision hull.
                        if(!P.bNebulaLocal)V.Pos[K] -= (Lo[K] + Hi[K]) * 0.5f;
                        R2 += V.Pos[K] * V.Pos[K];
                    }
                    Radius2 = (std::max)(Radius2, R2);
                }
                if (!(Radius2 > 1.e-8)) return false;
                float const InvRadius = static_cast<float>(1.0 / std::sqrt(Radius2));
                M.SourceRadius = static_cast<float>(std::sqrt(Radius2));
                for (FMeshVertex& V : M.Vertices) for (float& X : V.Pos) X *= InvRadius;
                if(Simplified){M.LodCount=Simplified->count;for(unsigned level=1;level<M.LodCount;++level){
                    auto const& S=Simplified->levels[level];auto& L=M.Lods[level];auto& Vertices=L.Vertices;
                    static_assert(sizeof(AsteroidDecorData::Vertex)==sizeof(FMeshVertex),"LOD vertex layout");
                    Vertices.resize(S.verticesCount);std::memcpy(Vertices.data(),S.vertices,S.verticesCount*sizeof(FMeshVertex));
                    L.Indices.assign(S.indices,S.indices+S.indicesCount);L.Pixels=S.pixels;
                    for(auto& V:Vertices)for(int k=0;k<3;++k){
                        if(!P.bNebulaLocal)V.Pos[k]-=(Lo[k]+Hi[k])*.5f;
                        V.Pos[k]*=InvRadius;
                    }
                }}
                if(UsesFixedAsteroidLod(P))SelectFixedAsteroidLod(M,P.bNebulaLocal?2u:1u);
                if (!TextureRefLoad(&F.Tex[F.TexCount], Info.DynMeshTexture[I])) return false;
                for (int C = 0; C < 3; ++C)
                    F.TexTint[F.TexCount][C] = P.bColor ? P.ColorA[C] : Info.DynMeshTint[I][C];
                ++F.TexCount;
                if (!TextureNames.empty()) TextureNames += ", ";
                TextureNames += Info.DynMeshTexture[I];
            }
            if (F.TexCount == 0) return false;
            if (ModelScale > 0.0f)
            {
                SizeMin = SizeMax = F.Meshes[0].SourceRadius * ModelScale;
                for (int I = 1; I < F.TexCount; ++I)
                {
                    double const Radius = F.Meshes[I].SourceRadius * ModelScale;
                    SizeMin = (std::min)(SizeMin, Radius); SizeMax = (std::max)(SizeMax, Radius);
                }
                // A single model still needs a nonzero interval for the placement sampler.
                SizeMax = (std::max)(SizeMax, SizeMin * 1.001);
            }
        }
        else if (P.bDynTexture)
        {
            for (int I = 0; I < Info.DynTextureCount && F.TexCount < 4; ++I)
            {
                FTextureRef& Ref = F.Tex[F.TexCount];
                if (!TextureRefLoad(&Ref, Info.DynTexture[I]))
                    continue;
                float const* const Source = Info.DynTint[I];
                bool const bUnset = Source[0] + Source[1] + Source[2] < 0.01f;
                for (int C = 0; C < 3; ++C)
                    F.TexTint[F.TexCount][C] = P.bColor ? P.ColorA[C]
                                                        : static_cast<float>(Clamp01(bUnset ? 1.0f : Source[C]));
                if (!TextureNames.empty())
                    TextureNames += ", ";
                TextureNames += Info.DynTexture[I];
                ++F.TexCount;
            }
        }
        if (TextureNames.empty())
            TextureNames = "none (tint colour)";

        // The system ambient scale as the field's billboards take it (ambient_intensity times the
        // field's ambient tint); a field with only a band takes the band's.
        float const Intensity = Info.bHasBillboards ? Info.BillboardAmbient : (Info.bHasBand ? Info.BandAmbient : 1.0f);
        for (int I = 0; I < 3; ++I)
            F.AmbientTint[I] = (std::max)(0.0f, Intensity * Info.Ambient[I]);
        if (F.AmbientTint[0] + F.AmbientTint[1] + F.AmbientTint[2] < 0.001f)
            F.AmbientTint[0] = F.AmbientTint[1] = F.AmbientTint[2] = (std::max)(0.0f, Intensity);
        if(P.bNebulaLocal) {
            UpdateLighting(F,0,true);
            for(int I=0;I<F.TexCount;++I) F.MaxRockRadius=(std::max)(F.MaxRockRadius,F.Meshes[I].SourceRadius*1.4f);
            return true; // Geometry is shared; placement is filled after the camera is known.
        }
        UpdateLighting(F, 0, true);
        F.MaxRockRadius = static_cast<float>(SizeMax);

        // The box of the walk, and the effective volume: the weight summed over a coarse grid.
        double Box[3] = {Radii[0], Radii[1], Radii[2]};
        if (Thickness > 0.0)
            Box[1] = (std::min)(Box[1], Thickness);
        double Veff = 0.0;
        {
            double const Voxel = (2.0 * Box[0] / kVolumeGrid) * (2.0 * Box[1] / kVolumeGrid) *
                                 (2.0 * Box[2] / kVolumeGrid);
            for (int Iz = 0; Iz < kVolumeGrid; ++Iz)
                for (int Iy = 0; Iy < kVolumeGrid; ++Iy)
                    for (int Ix = 0; Ix < kVolumeGrid; ++Ix)
                    {
                        double const Pt[3] = {(-1.0 + (Ix + 0.5) * 2.0 / kVolumeGrid) * Box[0],
                                              (-1.0 + (Iy + 0.5) * 2.0 / kVolumeGrid) * Box[1],
                                              (-1.0 + (Iz + 0.5) * 2.0 / kVolumeGrid) * Box[2]};
                        Veff += D.Weight(Pt) * Voxel;
                    }
        }
        if (!(Veff > 0.0))
            return false;

        // Size classes: edges geometric, the share of each from the power law r^-q.
        int Classes = static_cast<int>(std::ceil(std::log(SizeMax / SizeMin) / std::log(2.0)));
        Classes = (std::max)(1, (std::min)(kMaxClasses, Classes));
        double Edges[kMaxClasses + 1];
        for (int J = 0; J <= Classes; ++J)
            Edges[J] = SizeMin * std::pow(SizeMax / SizeMin, static_cast<double>(J) / Classes);
        double const Expo = 1.0 - SizePower;
        double Share[kMaxClasses];
        double ShareSum = 0.0;
        for (int J = 0; J < Classes; ++J)
        {
            Share[J] = (std::pow(Edges[J], Expo) - std::pow(Edges[J + 1], Expo)) / (SizePower - 1.0);
            ShareSum += Share[J];
        }
        if (!(ShareSum > 0.0))
            return false;

        // The cell walk, one pass per class: cells of c (zone-local integer grid), K rocks each
        // from the expected number, thinned to the weight at the rock.
        std::vector<FRock> Rocks;
        Rocks.reserve(static_cast<size_t>(Count) * 12 / 10 + 64);
        size_t CellsTotal = 0;
        double const MaxHalf = (std::max)(Box[0], (std::max)(Box[1], Box[2]));
        for (int J = 0; J < Classes; ++J)
        {
            double const Density = Count * (Share[J] / ShareSum) / Veff; // rocks per m^3 at weight 1
            if (!(Density > 0.0))
                continue;
            double Cell = std::cbrt(1.5 / Density);
            Cell = (std::max)(Cell, 2.0 * Edges[J + 1]);
            Cell = (std::max)(Cell, 2.0 * MaxHalf / kMaxCellsPerAxis);
            int Lo[3], Hi[3];
            for (int A = 0; A < 3; ++A)
            {
                Lo[A] = static_cast<int>(std::floor(-Box[A] / Cell));
                Hi[A] = static_cast<int>(std::ceil(Box[A] / Cell));
            }
            double const CellVolume = Cell * Cell * Cell;
            double const InvA = std::pow(Edges[J], Expo);
            double const InvB = std::pow(Edges[J + 1], Expo);
            for (int Iz = Lo[2]; Iz < Hi[2]; ++Iz)
                for (int Iy = Lo[1]; Iy < Hi[1]; ++Iy)
                    for (int Ix = Lo[0]; Ix < Hi[0]; ++Ix)
                    {
                        ++CellsTotal;
                        // The profile at the cell's point nearest the centre bounds the weight in it;
                        // the clump is taken at the cell's centre.
                        double const CellLo[3] = {Ix * Cell, Iy * Cell, Iz * Cell};
                        double const ProfileMax = D.ProfileBound(CellLo, Cell);
                        if (!(ProfileMax > 1.0e-4))
                            continue;
                        double const Centre[3] = {(Ix + 0.5) * Cell, (Iy + 0.5) * Cell, (Iz + 0.5) * Cell};
                        double const Wc = (std::max)(1.0e-3, ProfileMax * D.ClumpFactor(Centre));
                        uint64_t const CellHash =
                            Mix(Mix(Mix(Mix(FieldSeed, static_cast<uint64_t>(J)), static_cast<uint32_t>(Ix)),
                                    static_cast<uint32_t>(Iy)),
                                static_cast<uint32_t>(Iz));
                        double const Expected = Density * CellVolume * Wc;
                        int const Take = (std::min)(kMaxRocksPerCell,
                                                    static_cast<int>(std::floor(Expected + Unit(Hash(CellHash)))));
                        for (int K = 0; K < Take; ++K)
                        {
                            uint64_t R = Mix(CellHash, 100 + K);
                            double const Pos[3] = {(Ix + Unit(R = Hash(R))) * Cell,
                                                   (Iy + Unit(R = Hash(R))) * Cell,
                                                   (Iz + Unit(R = Hash(R))) * Cell};
                            double const Thin = Unit(R = Hash(R));
                            double const Weight = D.Weight(Pos);
                            if (!(Thin * Wc < Weight))
                                continue;
                            double Radius =
                                std::pow(InvA - Unit(R = Hash(R)) * (InvA - InvB), 1.0 / Expo);
                            // Select before testing exclusions so they use the real enlarged bounds.
                            int const Pick = static_cast<int>(Unit(Hash(R ^ 0xdeb415ull)) * (std::max)(1, F.TexCount));
                            int const Model = (std::max)(0, (std::min)(F.TexCount - 1, Pick));
                            if (P.bDebris && ModelScale > 0.0f)
                                Radius = F.Meshes[Model].SourceRadius * ModelScale;
                            double Off[3];
                            for (int I = 0; I < 3; ++I)
                                Off[I] = Pos[0] * Axis[0][I] + Pos[1] * Axis[1][I] + Pos[2] * Axis[2][I];
                            Vector World;
                            World.x = static_cast<float>(F.Anchor[0] + Off[0]);
                            World.y = static_cast<float>(F.Anchor[1] + Off[1]);
                            World.z = static_cast<float>(F.Anchor[2] + Off[2]);
                            // The exclusion zones are holes in the field.
                            bool bExcluded = false;
                            bExcluded=CliAsteroidExcludesLocalMesh(Field,World,static_cast<float>(Radius));
                            for (int E = 0; E < Info.ExclusionCount && !bExcluded; ++E)
                                bExcluded = Info.Exclusion[E]->InZone(World, static_cast<float>(Radius));
                            if (bExcluded)
                                continue;
                            FRock Rock;
                            Rock.Off[0] = static_cast<float>(Off[0]);
                            Rock.Off[1] = static_cast<float>(Off[1]);
                            Rock.Off[2] = static_cast<float>(Off[2]);
                            Rock.Radius = static_cast<float>(Radius);
                            Rock.Seed = static_cast<float>(Unit(R = Hash(R)));
                            // Which dynamic texture the rock wears, and a small brightness jitter
                            // (the shader maps 0..255 to 0.85..1.1); the shader turns the lumps and
                            // the texture by the seed.
                            int const OriginalPick = static_cast<int>(Unit(R = Hash(R)) * (std::max)(1, F.TexCount));
                            Rock.TexIndex = static_cast<uint8_t>(P.bDebris ? Model
                                : (std::max)(0, (std::min)(F.TexCount - 1, OriginalPick)));
                            Rock.Jitter = static_cast<uint8_t>(Unit(R = Hash(R)) * 255.0 + 0.5);
                            Rock.Class = static_cast<uint8_t>(J);
                            if (P.bDebris && ModelScale > 0.0f)
                            {
                                Rock.Class = 0;
                                while (Rock.Class + 1 < Classes && Radius > Edges[Rock.Class + 1]) ++Rock.Class;
                            }
                            Rocks.push_back(Rock);
                        }
                    }
        }

        // Biggest class first, a class in seed order, so a prefix is a fair sample of it.
        std::sort(Rocks.begin(), Rocks.end(), [](FRock const& A, FRock const& B) {
            return A.Class != B.Class ? A.Class > B.Class : A.Seed < B.Seed;
        });
        size_t const Keep = static_cast<size_t>(Count) * 11 / 10;
        if (Rocks.size() > Keep)
            Rocks.resize(Keep);
        if (Rocks.empty())
            return false;

        F.RockCount = static_cast<int>(Rocks.size());
        F.Classes.clear();
        for (int J = Classes - 1; J >= 0; --J)
        {
            FClassRange Range;
            Range.RadiusHi = static_cast<float>(Edges[J + 1]);
            int End = F.Classes.empty() ? 0 : F.Classes.back().End;
            while (End < F.RockCount && Rocks[End].Class == J)
                ++End;
            Range.End = End;
            F.Classes.push_back(Range);
        }

        if (P.bDebris)
        {
            for (int I = 0; I < F.RockCount; ++I)
            {
                FRock const& Rock = Rocks[I];
                FMeshBatch& M = F.Meshes[Rock.TexIndex];
                FMeshInstance Instance;
                memcpy(Instance.CentreRadius, Rock.Off, sizeof(Rock.Off));
                Instance.CentreRadius[3] = Rock.Radius;
                // Uniform unit quaternion: a fixed world orientation, independent of the camera.
                uint64_t H = Mix(FieldSeed, static_cast<uint64_t>(Rock.Seed * 16777216.0f));
                double const U = Unit(H = Hash(H)), A = 2.0 * kPi * Unit(H = Hash(H)), B = 2.0 * kPi * Unit(Hash(H));
                Instance.Rotation[0] = static_cast<float>(std::sqrt(1.0 - U) * std::sin(A));
                Instance.Rotation[1] = static_cast<float>(std::sqrt(1.0 - U) * std::cos(A));
                Instance.Rotation[2] = static_cast<float>(std::sqrt(U) * std::sin(B));
                Instance.Rotation[3] = static_cast<float>(std::sqrt(U) * std::cos(B));
                if (M.Upright) ProceduralAsteroids::Upright(Instance.Rotation);
                float Position[3];for(int k=0;k<3;++k)Position[k]=float(F.Anchor[k]+Rock.Off[k]);
                // Alpha is a cached medium flag, not material opacity. It is
                // independent of camera position and excludes ring companions.
                Instance.Colour = (NebulaVolume::DynamicAsteroidOpaqueAt(Position)?0xff000000u:0u) |
                    (static_cast<uint32_t>(Rock.Jitter) << 16);
                M.Instances.push_back(Instance); M.RockIndices.push_back(I);
            }
        }
        else
        {
        // Six vertices a rock: (-,-) (+,-) (+,+), (+,+) (-,+) (-,-).
        int const CornerX[4] = {0, 1, 1, 0};
        int const CornerY[4] = {0, 0, 1, 1};
        F.Verts.resize(static_cast<size_t>(F.RockCount) * 4);
        F.Indices.clear();F.Indices.reserve(size_t(F.RockCount)*6);
        for (int I = 0; I < F.RockCount; ++I)
        {
            FRock const& Rock = Rocks[I];
            for(unsigned k:{0u,1u,2u,2u,3u,0u})F.Indices.push_back(I*4+k);
            for (int V = 0; V < 4; ++V)
            {
                FRockVertex& Out = F.Verts[static_cast<size_t>(I) * 4 + V];
                Out.X = Rock.Off[0];
                Out.Y = Rock.Off[1];
                Out.Z = Rock.Off[2];
                Out.Diffuse = (static_cast<uint32_t>(Rock.TexIndex) * 85u << 24) | (static_cast<uint32_t>(Rock.Jitter) << 16) |
                              (static_cast<uint32_t>(CornerX[V] != 0 ? 255 : 0) << 8) |
                              static_cast<uint32_t>(CornerY[V] != 0 ? 255 : 0);
                Out.Radius = Rock.Radius;
                Out.Seed = Rock.Seed;
            }
        }
        }
        FDUMP(0x100003, "%s(%d) : NOTICE:General:far rocks built: %d rocks, %d size classes, %lu cells, "
              "%lu ms (zone radii %.0f x %.0f x %.0f, slab %.0f, start %.0f + %.0f, texture %s)", kSource,
              __LINE__, F.RockCount, Classes, static_cast<unsigned long>(CellsTotal),
              static_cast<unsigned long>(GetTickCount() - StartTick), Radii[0], Radii[1], Radii[2],
              Thickness, F.StartDist, F.StartFade,
              TextureNames.c_str());
        return true;
    }

    #include "procedural_asteroid_mesh.inl"
#include "asteroid_lod_batches.inl"

    // One field found by the visit, with its distance.
    struct FCandidate
    {
        FCliAsteroid* Field;
        FFarField* Far;
        double Distance;
    };

    struct FVisit
    {
        double Cam[3];
        int Enclosure;
        FarRocksPass Pass;
        std::vector<FCandidate>* Out;
    };

    void Collect(FCliAsteroid* Field, void* Ctx)
    {
        FVisit* const Visit = static_cast<FVisit*>(Ctx);
        if (Field == nullptr || Field->Zone == nullptr)
            return;
        const bool Exterior = Visit->Enclosure != 0 && AsteroidFieldBehindVeil(Field);
        if (Exterior && GetSpaceFogOpacity() >= 1.0f)
            return;
        for(bool local:{true,false}){
        FFarField* const Far = EntryFor(Field, true,local);
        if (Far == nullptr || Far->bFailed || BlockedByFog(Field, Visit->Enclosure))
            continue;
        const bool LocalPass = Visit->Enclosure != 0 && !Exterior && EntryFor(Field,false,true);
        if (LocalPass != (Visit->Pass == FarRocksPass::LocalObjects))
            continue;
        Vector const& Pos = Field->Zone->GetPos();
        double const Dx = Visit->Cam[0] - Pos.x, Dy = Visit->Cam[1] - Pos.y, Dz = Visit->Cam[2] - Pos.z;
        double const Distance = std::sqrt(Dx * Dx + Dy * Dy + Dz * Dz);
        float Radii[3];
        ZoneRadii(Field->Zone, Radii);
        double const Reach = Far->bBuilt ? Far->FarDist : 100000.0;
        if (Distance - (std::max)(Radii[0], (std::max)(Radii[1], Radii[2])) > Reach)
            continue;
        FCandidate Candidate = {Field, Far, Distance};
        Visit->Out->push_back(Candidate);
        }
    }

    void Set4(float* Out, float A, float B, float C, float D)
    {
        Out[0] = A;
        Out[1] = B;
        Out[2] = C;
        Out[3] = D;
    }

    float ReadColor255(INI_Reader& Reader, int I)
    {
        return static_cast<float>(Clamp01(Reader.get_value_float(I) / 255.0));
    }

    // The program, compiled on first use (the band skip asks before the first draw). False when the
    // pipeline has no Ex or the shader did not compile.
    bool EnsureProgram(bool bDebris)
    {
        FRPExProgram*& Program = bDebris ? G_DebrisProgram : G_Program;
        bool& bTried = bDebris ? G_bDebrisProgramTried : G_bProgramTried;
        if (Program != nullptr)
            return true;
        if (bTried)
            return false;
        IRenderPipelineEx* const Ex = RenderEx::GetPipelineEx();
        if (Ex == nullptr)
            return false;
        bTried = true;
        if (Ex->CreateExProgram(RenderEx::GetExtraData(), kShader, bDebris ? "VSMesh" : "VSMain",
                                bDebris ? "PSMesh" : "PSMain", &Program) != GR_OK)
        {
            // Failed compiles may still return a reloadable handle. It is not a usable replacement.
            if (Program) Ex->DestroyExProgram(Program);
            Program = nullptr;
        }
        return Program != nullptr;
    }

    // One screen-facing quad shares the native meshes' immutable placement streams.
    // Failure leaves the full geometry active at every distance.
    void PrepareSmallRocks(IRenderPipelineEx* Ex)
    {
        const FMeshVertex Quad[] = {
            {{-1,-1,0}, {}, {}}, {{-1,1,0}, {}, {}}, {{1,1,0}, {}, {}}, {{1,-1,0}, {}, {}}};
        const unsigned long Indices[] = {0,1,2, 0,2,3};
        if (Ex->CreateExVertexBuffer(sizeof(Quad), Quad, &G_SmallQuad) != GR_OK ||
            Ex->CreateExIndexBuffer(6, Indices, &G_SmallIndices) != GR_OK)
            return;
        if (Ex->CreateExProgram(RenderEx::GetExtraData(), "SHADERS\\asteroid_simple.hlsl",
                                "VSSmall", "PSSmall", &G_SmallProgram) != GR_OK)
        {
            if (G_SmallProgram)
                Ex->DestroyExProgram(G_SmallProgram);
            G_SmallProgram = nullptr;
        }
    }

    bool UseSimple(FFarField const& F)
    {
        // Fixed instanced geometry; high adds the shared native relief map.
        if(!F.P.bDebris || F.P.bDebrisField)return false;
        if(!G_SimpleProgram&&!G_bSimpleProgramTried){
            auto* Ex=RenderEx::GetPipelineEx();if(!Ex)return false;
            G_bSimpleProgramTried=true;
            if(Ex->CreateExProgram(RenderEx::GetExtraData(),"SHADERS\\asteroid_simple.hlsl","VSLite","PSLite",&G_SimpleProgram)!=GR_OK){
                if(G_SimpleProgram)Ex->DestroyExProgram(G_SimpleProgram);G_SimpleProgram=nullptr;
            } else PrepareSmallRocks(Ex);
        }
        return G_SimpleProgram!=nullptr;
    }

    bool UseFogComposite(FFarField const& F)
    {
        if(!F.P.bNebulaLocal || !NebulaVolume::ObjectFadeActive()) return false;
        if(!G_FogCompositeProgram && !G_bFogCompositeTried) {
            G_bFogCompositeTried=true;
            auto* Ex=RenderEx::GetPipelineEx();
            if(Ex->CreateExProgram(RenderEx::GetExtraData(),"SHADERS\\asteroid_simple.hlsl",
                "VSLite","PSFogComposite",&G_FogCompositeProgram)!=GR_OK) {
                if(G_FogCompositeProgram) Ex->DestroyExProgram(G_FogCompositeProgram);
                G_FogCompositeProgram=nullptr;
            }
        }
        return G_FogCompositeProgram!=nullptr;
    }

    // Pending fields keep their band until their vertices and shader are ready.
    struct FBuildVisit
    {
        double ElapsedMs;
        int Built;
        int Pending;
    };

    double const kBuildBudgetMs = 4.0; // fallback only; initial preparation runs during loading

    void BuildPending(FCliAsteroid* Field, void* Ctx)
    {
        FBuildVisit* const Visit = static_cast<FBuildVisit*>(Ctx);
        if (Field == nullptr || Field->Zone == nullptr)
            return;
        for(bool local:{true,false}){
        FFarField* const Far = EntryFor(Field, true,local);
        if (Far == nullptr || Far->bBuilt || Far->bFailed)
            continue;
        if (Visit->ElapsedMs >= kBuildBudgetMs)
        {
            ++Visit->Pending;
            return;
        }
        auto const Begin = std::chrono::steady_clock::now();
        Far->bBuilt = BuildField(Field, *Far);
        Far->bFailed = !Far->bBuilt;
        if (Far->bBuilt)
            UploadVb(*Far);
        Visit->ElapsedMs += std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - Begin).count();
        ++Visit->Built;
        }
    }
}

void FarRocksParseSection(FCliAsteroid* Field, INI_Reader& Reader)
{
    std::unique_ptr<FFarField>& Slot = G_Fields[{Field,false}];
    Slot.reset(new FFarField());
    FFarParams& P = Slot->P;
    while (Reader.read_value())
    {
        if (Reader.is_value("type"))
        {
            P.bDebrisField = _stricmp(Reader.get_value_string(), "debris") == 0;
            P.bDebris = P.bDebrisField || _stricmp(Reader.get_value_string(), "mesh") == 0;
        }
        else if (Reader.is_value("procedural_debris"))
            P.bProceduralDebris = Reader.get_value_int(0) != 0;
        else if (Reader.is_value("count"))
            P.Count = (std::max)(500, (std::min)(kMaxFarRocks, static_cast<int>(Reader.get_value_float(0))));
        else if (Reader.is_value("size"))
        {
            P.SizeMin = (std::max)(1.0f, static_cast<float>(Reader.get_value_float(0)));
            P.SizeMax = (std::max)(P.SizeMin, static_cast<float>(Reader.get_value_float(1)));
        }
        else if (Reader.is_value("size_power"))
            P.SizePower = static_cast<float>(Reader.get_value_float(0));
        else if (Reader.is_value("model_scale"))
            P.ModelScale = (std::max)(0.0f, (std::min)(20.0f, static_cast<float>(Reader.get_value_float(0))));
        else if (Reader.is_value("edge_softness"))
            P.EdgeSoftness = static_cast<float>(Reader.get_value_float(0));
        else if (Reader.is_value("thickness"))
            P.Thickness = (std::max)(0.0f, static_cast<float>(Reader.get_value_float(0)));
        else if (Reader.is_value("clump_size"))
            P.ClumpSize = static_cast<float>(Reader.get_value_float(0));
        else if (Reader.is_value("clump_coverage"))
            P.ClumpCoverage = static_cast<float>(Reader.get_value_float(0));
        else if (Reader.is_value("clump_softness"))
            P.ClumpSoftness = static_cast<float>(Reader.get_value_float(0));
        else if (Reader.is_value("clump_amount"))
            P.ClumpAmount = static_cast<float>(Clamp01(Reader.get_value_float(0)));
        else if (Reader.is_value("start_dist"))
            P.StartDist = static_cast<float>(Reader.get_value_float(0));
        else if (Reader.is_value("start_fade"))
            P.StartFade = static_cast<float>(Reader.get_value_float(0));
        else if (Reader.is_value("far_dist"))
            P.FarDist = static_cast<float>(Reader.get_value_float(0));
        else if (Reader.is_value("far_fade"))
            P.FarFade = static_cast<float>(Reader.get_value_float(0));
        else if (Reader.is_value("color"))
        {
            P.bColor = true;
            for (int I = 0; I < 3; ++I)
                P.ColorA[I] = ReadColor255(Reader, I);
        }
        else if (Reader.is_value("lump"))
            P.Lump = static_cast<float>(Clamp01(Reader.get_value_float(0)));
        else if (Reader.is_value("bump"))
            P.Bump = (std::max)(0.0f, static_cast<float>(Reader.get_value_float(0)));
        else if (Reader.is_value("texture_scale"))
            P.TextureScale = (std::max)(0.05f, static_cast<float>(Reader.get_value_float(0)));
        else if (Reader.is_value("dynamic_texture"))
            P.bDynTexture = Reader.get_value_float(0) != 0.0f;
        else if (Reader.is_value("brightness"))
            P.Brightness = (std::max)(0.0f, static_cast<float>(Reader.get_value_float(0)));
        else if (Reader.is_value("ambient"))
            P.Ambient = (std::max)(0.0f, static_cast<float>(Reader.get_value_float(0)));
        else if (Reader.is_value("min_pixels"))
            P.MinPixels = (std::max)(0.25f, static_cast<float>(Reader.get_value_float(0)));
        else if (Reader.is_value("solid_pixels"))
            P.SolidPixels = (std::max)(0.5f, static_cast<float>(Reader.get_value_float(0)));
        else if (Reader.is_value("replace_band"))
            P.bReplaceBand = Reader.get_value_float(0) != 0.0f;
    }
    P.bProceduralDebris = P.bDebrisField && P.bProceduralDebris;
}

void FarRocksForget(FCliAsteroid const* Field)
{
    for(bool local:{false,true}){
    auto const Found = G_Fields.find({Field,local});
    if (Found == G_Fields.end())
        continue;
    ProceduralAsteroidClientRenderer(Found->second->ZoneId,false);
    ReleaseVb(*Found->second);
    ReleaseTextures(*Found->second);
    G_Fields.erase(Found);
    }
}

bool AsteroidFieldBehindVeil(FCliAsteroid const* Field)
{
    if (!Field || !Field->Zone || GetSpaceFieldEnclosure() == 0)
        return false;
    auto* Controller = static_cast<FNebulaEffect*>(GetSpaceFieldController());
    if (!Controller || NebulaVolume::ReplacesFogOverlay(Controller))
        return false;
    // Same field anchor as CliAsteroidUpdate. ZeroD4 can temporarily hold the
    // camera's controller during lighting, even for an unrelated field.
    return Controller->ZoneExteriorFactor(&Field->Zone->GetPos().x) <= 0.0f;
}

bool FarRocksReplacesBand(FCliAsteroid const* Field)
{
    if (!GatesPass())
        return false;
    FFarField const* const Far = EntryFor(Field, true);
    if (Far == nullptr || !Far->bBuilt || Far->bFailed || !Far->P.bReplaceBand ||
        !EnsureProgram(Far->P.bDebris))
        return false;
    return !BlockedByFog(Field, GetSpaceFieldEnclosure());
}

bool FarRocksReplacesBillboards(FCliAsteroid const* Field)
{
    FFarField const* Far = EntryFor(Field, false);
    return Far != nullptr && Far->P.bDebris && FarRocksReplacesBand(Field);
}

void FarRocksShutdown()
{
    IRenderPipelineEx* const Ex = RenderEx::GetPipelineEx();
    if (Ex != nullptr && G_Program != nullptr)
        Ex->DestroyExProgram(G_Program);
    G_Program = nullptr;
    G_bProgramTried = false;
    if (Ex != nullptr && G_DebrisProgram != nullptr)
        Ex->DestroyExProgram(G_DebrisProgram);
    G_DebrisProgram = nullptr;
    G_bDebrisProgramTried = false;
    if(Ex&&G_SimpleProgram)Ex->DestroyExProgram(G_SimpleProgram);
    if (Ex && G_SmallProgram) Ex->DestroyExProgram(G_SmallProgram);
    if (Ex && G_SmallQuad) Ex->DestroyExVertexBuffer(G_SmallQuad);
    if (Ex && G_SmallIndices) Ex->DestroyExVertexBuffer(G_SmallIndices);
    G_SmallProgram = nullptr;
    G_SmallQuad = G_SmallIndices = nullptr;
    if(Ex&&G_FogCompositeProgram)Ex->DestroyExProgram(G_FogCompositeProgram);
    G_FogCompositeProgram=nullptr;G_bFogCompositeTried=false;
    G_SimpleProgram=nullptr;G_bSimpleProgramTried=false;
    for (auto& Entry : G_Fields)
    {
        ProceduralAsteroidClientRenderer(Entry.second->ZoneId,false);
        ReleaseVb(*Entry.second);
        ReleaseTextures(*Entry.second);
    }
    G_Fields.clear();
}

void FarRocksPrepareSystem()
{
    if (!GatesPass()) return;
    RuntimeHitchScope Hitch("preload", "FarRocks system geometry and buffers");
    // All systems, independent of camera direction. Resetting the budget for
    // each loading visit is deliberate; there is no flight-frame budget here.
    CliAsteroidForEach([](FCliAsteroid* Field, void*) {
        FBuildVisit Visit = {};
        BuildPending(Field, &Visit);
        for(bool local:{false,true}){
            auto* Far = EntryFor(Field, false,local);
            if (Far && Far->bBuilt && !Far->bFailed) {EnsureProgram(Far->P.bDebris);UseSimple(*Far);}
        }
    }, nullptr);
}

bool FarRocksProceduralAvailable(){return GatesPass();}

namespace
{
    struct FDraw
    {
        FFarField* Far;
        int Rocks;
        double MinDepth, MaxDepth;
    };

    // Both exterior slices use the same instances, LODs, fades and frame budget.
    void PrepareDraws(std::vector<FDraw>& Draws, int& RemainingRocks, FarRocksPass DrawPass,
                      int Enclosure, const double* CamPos, const float* View, float Near,
                      double ScaleX, double ScaleY, double PxPerUnit)
    {
        // The fields in reach, the nearest first.
        static std::vector<FCandidate> S_Fields;
        S_Fields.clear();
        FVisit Visit = {{CamPos[0], CamPos[1], CamPos[2]}, Enclosure, DrawPass, &S_Fields};
        CliAsteroidForEach(&Collect, &Visit);
        if (S_Fields.empty())
            return;
        std::sort(S_Fields.begin(), S_Fields.end(),
                  [](FCandidate const& A, FCandidate const& B) { return A.Distance < B.Distance; });

        for(auto& entry:G_Fields)entry.second->NearReady=false;
        long long Requested = 0;
        for (FCandidate const& Candidate : S_Fields)
        {
            FFarField& F = *Candidate.Far;
            if (!F.bBuilt || !EnsureProgram(F.P.bDebris))
            {
                if(F.P.bNebulaLocal)ProceduralAsteroidClientRenderer(F.ZoneId,false);
                continue;
            }
            if(F.P.bNebulaLocal && !UpdateLocalMeshes(Candidate.Field,F,CamPos)){
                ProceduralAsteroidClientRenderer(F.ZoneId,false);continue;
            }
            // Reject a whole field before it spends the shared budget. The shader still clips
            // individual quads. Include their corners in the conservative sphere.
            double Centre[3];
            for (int Row = 0; Row < 3; ++Row)
                Centre[Row] = (F.Anchor[0] - CamPos[0]) * View[Row * 3] +
                              (F.Anchor[1] - CamPos[1]) * View[Row * 3 + 1] +
                              (F.Anchor[2] - CamPos[2]) * View[Row * 3 + 2];
            double const Radius = F.MaxRadius + F.MaxRockRadius * 2.0;
            double const Depth = -Centre[2];
            if (Depth + Radius < Near ||
                std::fabs(Centre[0]) * ScaleX - Depth > Radius * std::sqrt(ScaleX * ScaleX + 1.0) ||
                std::fabs(Centre[1]) * ScaleY - Depth > Radius * std::sqrt(ScaleY * ScaleY + 1.0))
                continue;
            double const ToRim = Candidate.Distance - F.MaxRadius;
            if (ToRim > F.FarDist)
                continue;
            // The size classes that can be seen from this near: a rock under a quarter of min_pixels
            // across is not worth its vertices.
            double const DNear = (std::max)(1.0, ToRim);
            int Include = 0;
            for (FClassRange const& Class : F.Classes)
            {
                if (Class.RadiusHi * PxPerUnit / DNear < 0.25 * F.P.MinPixels)
                    break;
                Include = Class.End;
            }
            int const Rocks = Include;
            if (Rocks <= 0)
                continue;
            FDraw Item = {&F, Rocks, Depth - Radius, Depth + Radius};
            Draws.push_back(Item);
            Requested += Rocks;
        }
        if (Draws.empty())
            return;
        // Share an overloaded budget proportionally instead of dropping all later fields.
        int Remaining = RemainingRocks;
        for (FDraw& Item : Draws)
        {
            int const Want = Item.Rocks;
            // Procedural proxies are the authoritative field visual, including its
            // collidable bodies. Never drop a prefix of those to share decoration budget.
            Item.Rocks = !Item.Far->P.bNebulaLocal && Requested > Remaining ? static_cast<int>(static_cast<long long>(Want) * Remaining / Requested)
                                              : Want;
            Requested -= Want;
            Remaining = (std::max)(0,Remaining-Item.Rocks);
        }
        RemainingRocks = Remaining;
        // All buffer preparation happens outside the render pass. A distant field
        // cannot hide itself on behalf of an unprepared local renderer.
        for(auto& item:Draws){auto& f=*item.Far;
            if(f.P.bDebris && !UsesFixedAsteroidLod(f.P) && !PrepareLocalLods(f,CamPos,PxPerUnit,unsigned(item.Rocks))){
                item.Rocks=0;ProceduralAsteroidClientRenderer(f.ZoneId,false);continue;
            }
            if(f.P.bNebulaLocal)f.NearReady=true;
        }
        for(auto const& c:S_Fields)if(!c.Far->P.bNebulaLocal){
            auto* localCache=EntryFor(c.Field,false,true);c.Far->HasNear=localCache!=nullptr;
            c.Far->NearReady=localCache && localCache->NearReady;
        }
    }
}

void FarRocksDrawAll(ICamera* Cam, float Far, int Enclosure, FarRocksPass DrawPass,
                     const FarRockPlanets* Planets)
{
    RuntimeHitchScope Hitch("render_phase", "FarRocks");
    static std::vector<FDraw> Draws;
    if (DrawPass != FarRocksPass::Background)
        Draws.clear();
    if (DrawPass == FarRocksPass::Distant)
        ProceduralAsteroidClientTick(StarSysGetActiveSystemId());
    if (Cam == nullptr || DALib::Pipeline == nullptr || !GatesPass())
        return;
    // Fields only take part when one has [FarRocks] or the auto switch can give one a default.
    static int const S_MaxTotal = NomadConfigInt("Render", "far_rocks_max_total", 24000);
    static unsigned S_Frame = 0;
    static int S_RemainingRocks = 0;
    if (DrawPass == FarRocksPass::Distant)
    {
        ++S_Frame;
        S_RemainingRocks = (std::max)(0, S_MaxTotal);
        // Build pending fields only once per frame, even when both slices are visible.
        static double S_BuildTotalMs = 0.0;
        static int S_BuiltTotal = 0;
        FBuildVisit Build = {0.0, 0, 0};
        CliAsteroidForEach(&BuildPending, &Build);
        if (Build.Built > 0)
        {
            S_BuildTotalMs += Build.ElapsedMs;
            S_BuiltTotal += Build.Built;
            FDUMP(0x100003, "%s(%d) : NOTICE:General:far rocks: built %d field(s) in %.1f ms this frame, %d in %.1f ms "
                  "in all, %d pending", kSource, __LINE__, Build.Built, Build.ElapsedMs, S_BuiltTotal,
                  S_BuildTotalMs, Build.Pending);
        }
    }

    IRenderPipelineEx* const Ex = RenderEx::GetPipelineEx();
    IRPDrawEx* const DrawEx = RenderEx::GetDrawEx();
    FRPExTexture* SceneDepth = nullptr;
    if (Ex->GetSceneDepth(&SceneDepth) != GR_OK || SceneDepth == nullptr)
        return;
    unsigned long FullWidth = 0;
    unsigned long FullHeight = 0;
    if (Ex->GetExTextureSize(SceneDepth, &FullWidth, &FullHeight) != GR_OK || FullWidth == 0 ||
        FullHeight == 0)
        return;

    // Camera: projection and view rotation as space_haze.cpp / nebula_volume.cpp build them.
    float const Near = Cam->GetZNear();
    float const* const CamPosF = Cam->GetPosition();
    double const CamPos[3] = {CamPosF[0], CamPosF[1], CamPosF[2]};
    float const* const View = Cam->GetViewTransform();
    double const Cot = 1.0 / std::tan(kPi / 180.0 * static_cast<double>(Cam->GetFovYDeg()));
    double const ScaleX = Cot / static_cast<double>(Cam->GetAspect());
    double const ScaleY = Cot;
    double const InvDepth = 1.0 / (static_cast<double>(Far) - static_cast<double>(Near));
    if (!(ScaleX != 0.0) || !(ScaleY != 0.0) || !std::isfinite(InvDepth) || !std::isfinite(ScaleX))
        return;
    int const* const Vp = Cam->GetViewport();
    float const VpW = static_cast<float>(Vp[2] - Vp[0]);
    float const VpH = static_cast<float>(Vp[3] - Vp[1]);
    double const PxPerUnit = ScaleY * (VpH > 0.0f ? VpH : static_cast<float>(FullHeight)) * 0.5;

    if (DrawPass != FarRocksPass::Background)
        PrepareDraws(Draws, S_RemainingRocks, DrawPass, Enclosure, CamPos, View, Near,
                     ScaleX, ScaleY, PxPerUnit);

    const bool Distant = DrawPass == FarRocksPass::Distant;
    const bool Local = DrawPass == FarRocksPass::LocalObjects;
    auto InSlice = [=](const FDraw& Item) {
        if (Local)
            return true;
        if (Distant)
            return !Item.Far->P.bNebulaLocal && Item.MaxDepth > Far;
        return Item.Far->P.bNebulaLocal || Item.MinDepth <= Far;
    };
    if (std::none_of(Draws.begin(), Draws.end(), InSlice))
        return;

    // Camera-independent vertex constants.
    float V[9 * 4];
    memset(V, 0, sizeof(V));
    for (int Row = 0; Row < 3; ++Row)
        Set4(&V[4 + Row * 4], View[Row * 3 + 0], View[Row * 3 + 1], View[Row * 3 + 2], 0.0f);
    Set4(&V[16], static_cast<float>(ScaleX), static_cast<float>(ScaleY),
         static_cast<float>(static_cast<double>(Far) * InvDepth),
         static_cast<float>(-static_cast<double>(Far) * Near * InvDepth));
    // Infinite perspective with the scene far plane as its near plane.
    // z/w = 1 - Far/depth keeps the order even on the back of a rock.
    if (Distant)
        Set4(&V[16], static_cast<float>(ScaleX), static_cast<float>(ScaleY), 1.0f, -Far);
    if (VpW > 0.0f && VpH > 0.0f)
    {
        float const Sx = VpW / FullWidth;
        float const Sy = VpH / FullHeight;
        Set4(&V[20], Sx, Sy, 2.0f * Vp[0] / FullWidth + Sx - 1.0f, 1.0f - 2.0f * Vp[1] / FullHeight - Sy);
    }
    else
        Set4(&V[20], 1.0f, 1.0f, 0.0f, 0.0f);

    IRenderPipeline* const Pipe = DALib::Pipeline;
    int SavedEnable = 0, SavedSrc = 0, SavedDest = 0, SavedOp = 0;
    int SavedZWrite = 1;
    Pipe->GetRenderState(D3DRS_ZWRITEENABLE, &SavedZWrite);
    Pipe->GetRenderState(D3DRS_ALPHABLENDENABLE, &SavedEnable);
    Pipe->GetRenderState(D3DRS_SRCBLEND, &SavedSrc);
    Pipe->GetRenderState(D3DRS_DESTBLEND, &SavedDest);
    Pipe->GetRenderState(D3DRS_BLENDOP, &SavedOp);
    // Solid silhouettes write depth; small or fading fragments only alpha blend.
    FRPExPassDesc Pass = {nullptr, RPExPassKeepDepth, 0};
    if (Ex->BeginExPass(&Pass) != GR_OK)
    {
        for(auto const& Item:Draws)if(Item.Far->P.bNebulaLocal)ProceduralAsteroidClientRenderer(Item.Far->ZoneId,false);
        return;
    }
    // The local fog pass uses its own coverage and depth convention.
    float Limits[4] = {0, 0, 0, 0};
    if (Planets && Planets->Count)
    {
        // Pack four bodies per vector group for the ps_3_0 segment tests.
        float Packed[16][4] = {};
        unsigned Count = 0;
        for (unsigned I = 0; I < Planets->Count; ++I)
        {
            const float* Body = Planets->Sphere[I];
            // Usually no distant planet reaches into the ordinary scene.
            if (!Distant && -Body[2] - Body[3] > Far)
                continue;
            unsigned Base = (Count / 4) * 4;
            for (unsigned Axis = 0; Axis < 3; ++Axis)
                Packed[Base + Axis][Count % 4] = Body[Axis];
            Packed[Base + 3][Count % 4] = Body[3] * Body[3];
            ++Count;
        }
        Limits[0] = static_cast<float>(Count);
        if (Count)
            Ex->SetExPixelConstants(16, Packed[0], (Count + 3) & ~3u);
    }
    if (DrawPass == FarRocksPass::Background)
        Limits[1] = Far;
    Ex->SetExPixelConstants(15, Limits, 1);
    IRPRockNormals* RockMaterial=nullptr;
    Pipe->QueryInterface(Iids::RPRockDecorations,reinterpret_cast<void**>(&RockMaterial));
    IRPSurfaceShader* SurfaceMaterial=nullptr;
    Pipe->QueryInterface(Iids::RPSurfaceShader,reinterpret_cast<void**>(&SurfaceMaterial));
    {
        Pipe->SetRenderState(D3DRS_ZENABLE, 1);
        // Depth written: a nearer rock hides a farther one (blended without it they showed
        // through each other); the shader keeps every written pixel at least half covered.
        Pipe->SetRenderState(D3DRS_ZWRITEENABLE, 1);
        Pipe->SetRenderState(D3DRS_ZFUNC, 4); // LESSEQUAL
        Pipe->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE);
        Pipe->SetRenderState(D3DRS_ALPHABLENDENABLE, 1);
        Pipe->SetRenderState(D3DRS_SRCBLEND, D3DBLEND_SRCALPHA);
        Pipe->SetRenderState(D3DRS_DESTBLEND, D3DBLEND_INVSRCALPHA);
        Pipe->SetRenderState(D3DRS_BLENDOP, D3DBLENDOP_ADD);
        // The rock textures wrap: each rock samples at a random offset.
        // Finish every opaque field before alpha fades. Traverse the latter
        // far-to-near without sorting/reuploading the persistent Band instances.
        for(int Kind=0;Kind<2;++Kind)
        for(size_t DrawIndex=0;DrawIndex<Draws.size();++DrawIndex)
        {
            FDraw const& Item=Draws[Kind==0?DrawIndex:Draws.size()-1-DrawIndex];
            if (!InSlice(Item))
                continue;
            FFarField& F = *Item.Far;
            FFarParams const& P = F.P;
            bool const Simple=UseSimple(F);
            bool const Composite=Simple && UseFogComposite(F);
            NebulaVolume::BindObjectFade(false);
            if (Item.Rocks == 0 || Ex->BindExProgram(Composite?G_FogCompositeProgram:Simple?G_SimpleProgram:P.bDebris ? G_DebrisProgram : G_Program) != GR_OK ||
                (Composite && !NebulaVolume::BindObjectFade(true)))
            {
                if(P.bNebulaLocal)ProceduralAsteroidClientRenderer(F.ZoneId,false);
                continue;
            }
            ERPExAddress const Address = RPExAddressWrap;
            FRPExSamplerState const Sampler = {RPExFilterLinear, RPExMipLinear, Address, Address, Address};
            UpdateLighting(F, S_Frame, false);
            // The camera relative to the anchor in double, so the floats stay small.
            Set4(&V[0], static_cast<float>(CamPos[0] - F.Anchor[0]), static_cast<float>(CamPos[1] - F.Anchor[1]),
                 static_cast<float>(CamPos[2] - F.Anchor[2]), 0.0f);
            Set4(&V[24], static_cast<float>(Far), static_cast<float>(PxPerUnit), P.MinPixels,
                 Local ? 1.0f - 1.0f / 4194304.0f : 0.0f);
            Set4(&V[28], F.StartDist, 1.0f / (std::max)(1.0f, F.StartFade), F.FarDist - F.FarFade,
                 1.0f / F.FarFade);
            // The pixel constants: the field's light (the sun's direction in view space, made here
            // once per field, not per rock) and the rocks' textures with their tints.
            float const Sun = F.bHasSun ? 1.0f : 0.0f;
            float const ViewSun[3] = {
                F.SunDir[0] * View[0] + F.SunDir[1] * View[1] + F.SunDir[2] * View[2],
                F.SunDir[0] * View[3] + F.SunDir[1] * View[4] + F.SunDir[2] * View[5],
                F.SunDir[0] * View[6] + F.SunDir[1] * View[7] + F.SunDir[2] * View[8]};
            // Without a sun the rocks are flat lit: the fill alone, as bright as a lit rock.
            float const Fill = F.bHasSun ? 0.0f : 0.6f;
            float const SunGain = Sun * F.Sunlit * P.Brightness;
            float Ps[12 * 4];
            memset(Ps, 0, sizeof(Ps));
            for (int I = 0; I < F.TexCount; ++I)
            {
                void* const Handle = TexShapeGetGpuHandle(&F.Tex[I], 0);
                bool const bBound = Handle != nullptr &&
                                    Ex->BindExPipelineTexture(static_cast<unsigned long>(I), Handle, &Sampler) == GR_OK;
                // A texture that cannot be bound leaves that rock kind on the tint colour.
                if (!bBound)
                    Ex->BindExPipelineTexture(static_cast<unsigned long>(I), nullptr, &Sampler);
                Set4(&Ps[I * 4], F.TexTint[I][0], F.TexTint[I][1], F.TexTint[I][2], bBound ? 1.0f : 0.0f);
            }
            Set4(&Ps[16], F.Tint[0], F.Tint[1], F.Tint[2], static_cast<float>(F.TexCount));
            Set4(&Ps[20], F.AmbientRgb[0] + Fill, F.AmbientRgb[1] + Fill, F.AmbientRgb[2] + Fill, P.Lump);
            Set4(&Ps[24], F.SunColour[0] * SunGain, F.SunColour[1] * SunGain, F.SunColour[2] * SunGain, P.Bump);
            Set4(&Ps[28], Sun > 0.5f ? ViewSun[0] : 0.0f, Sun > 0.5f ? ViewSun[1] : 0.0f,
                 Sun > 0.5f ? ViewSun[2] : 1.0f, P.TextureScale);
            // The relief of the rocks' surface (far_rocks_relief, 0 = off): the pixel shader's c8.
            static float const S_Relief = (std::max)(0.0f, (std::min)(3.0f, NomadConfigFloat("Render", "far_rocks_relief", 1.0f)));
            static float const ScrapGloss = static_cast<float>(Clamp01(NomadConfigFloat("Render","rock_debris_gloss",.55f)));
            Set4(&Ps[32], P.bProceduralDebris ? 0.f : S_Relief, P.bProceduralDebris ? ScrapGloss : 0.f, 0.f, 0.f);
            if(P.bNebulaLocal && DrawPass == FarRocksPass::LocalObjects) {
                // Use the same native fog colour/range as opaque objects. The
                // decorative cells never occupy the field's exclusion zones.
                Vector Eye{CamPosF[0],CamPosF[1],CamPosF[2]};float Immersion=0;
                auto* Nebula=StarSysFindNebula(&Eye,&Immersion,nullptr);
                if(Nebula && Immersion>0 && GetGameOption(kGameOptNebula)!=0) {
                    if(auto* Ambient=Nebula->GetAmbientBytes()) for(int I=0;I<3;++I) Ps[20+I]=Ambient[I]/255.0f;
                    bool Shape=NebulaFogShapeScope(Nebula)!=0;
                    bool Paint=Shape && NebulaVolume::UsesPaintedAsteroidFog(Nebula);
                    if(NebulaVolume::UsesForegroundObjectFog(Nebula)) {
                        // Keep opaque depth, texture cutouts and the handoff mask.
                        // The foreground volume supplies both scattering and extinction.
                        Ps[38]=4.f;
                    } else if(Shape || !NebulaVolume::UsesVolumeForObjectSurfaces(Nebula)) {
                        float Colour[3];Nebula->CopyFogRgb(Colour);
                        // FogFactor expands the range inside authored clear zones.
                        // Mode 2 is surface scattering, without the legacy hard cut.
                        Set4(&Ps[36],Nebula->GetFloat2AC(),Nebula->FogFactor(CamPosF),Paint?3.f:Shape?2.f:1.f,
                            Shape?NomadConfigFloat("Render","nebula_object_fog_shape_strength",.55f):0);
                        Set4(&Ps[40],Colour[0],Colour[1],Colour[2],Shape?NomadConfigFloat("Render","nebula_object_fog_shape_rim",.12f):0);
                        Set4(&Ps[44],ViewSun[0],ViewSun[1],ViewSun[2],0);
                    }
                }
            }
            Ex->SetExPixelConstants(0, Ps, 12);
            if(Ps[38]==3.f) {
                float World[12];
                for(int I=0;I<3;++I)
                    Set4(World+I*4,View[I]*.006f,View[I+3]*.006f,View[I+6]*.006f,CamPosF[I]*.006f);
                Ex->SetExPixelConstants(110,World,3);
            }
            Ex->SetExVertexConstants(9,&Ps[36],1);
            float SpinAngle=ProceduralAsteroidClientClock(F.ZoneId)*ProceduralAsteroids::SpinRate*.5f;
            float Spin[4]={std::sin(SpinAngle),std::cos(SpinAngle),P.bNebulaLocal?1.f:0.f,0};
            Ex->SetExVertexConstants(10,Spin,1);
            if(Simple)Ex->SetExVertexConstants(11,&Ps[20],3);
            float transition[4]={4500.f,1.f/1500.f,P.bNebulaLocal?1.f:F.HasNear?(F.NearReady?2.f:3.f):0.f,0};
            Ex->SetExVertexConstants(14,transition,1);
            // Nebula coverage keeps real depth. Open-space fading samples never
            // write invisible depth; cull their backs to avoid double blending.
            const bool RockMesh=P.bDebris&&!P.bDebrisField;
            Pipe->SetRenderState(D3DRS_ALPHABLENDENABLE, RockMesh && Kind==0 ? 0 : 1);
            Pipe->SetRenderState(D3DRS_CULLMODE, RockMesh && Kind==1 ? D3DCULL_CW : D3DCULL_NONE);
            {
                Pipe->SetRenderState(D3DRS_ZWRITEENABLE, Kind == 0 ? 1 : 0);
                const bool SmallLod = Simple && G_SmallProgram && P.ModelScale > 0 && !P.bNebulaLocal && !Local;
                float Geometry = P.bDebris ? 1.f : 0.f;
                if (SmallLod)
                    Geometry = 2.f;
                Set4(&V[32], static_cast<float>(Kind), P.SolidPixels, Geometry, P.bNebulaLocal ? 1.f : 0.f);
                Ex->SetExVertexConstants(0, V, 9);
                if (P.bDebris)
                {
                    for (int I = 0; I < F.TexCount; ++I)
                    {
                        FMeshBatch const& M = F.Meshes[I];
                        unsigned long const Count = P.bNebulaLocal ? static_cast<unsigned long>(M.DrawInstances.size()) : static_cast<unsigned long>(
                            std::lower_bound(M.RockIndices.begin(), M.RockIndices.end(), Item.Rocks) - M.RockIndices.begin());
                        if (!Count) continue;
                        if(Simple && SurfaceMaterial) {
                            auto profile = M.Obsidian ? RPSurfaceObsidian : RPSurfaceAuto;
                            if(P.bProceduralDebris) profile=RPSurfaceRockDebris;
                            SurfaceMaterial->SetSurfaceShader(profile,0,-1);
                        }
                        if(Simple && (!RockMaterial || RockMaterial->BindRockDecorationMaterial(M.RockRelief)!=GR_OK)) {
                            const float Disabled[4]={};
                            Ex->SetExPixelConstants(103,Disabled,1);
                            Ex->SetExPixelConstants(104,Disabled,1);
                        }
                        if(Simple && SurfaceMaterial) SurfaceMaterial->SetSurfaceShader(RPSurfaceAuto,0,-1);
                        Ex->SetExPixelConstants(0, &Ps[I * 4], 1);
                        Ex->BindExPipelineTexture(0, TexShapeGetGpuHandle(&F.Tex[I], 0), &Sampler);
                        if (SmallLod)
                        {
                            // Skip the native batch altogether if even the nearest
                            // possible instance only covers the small-LOD range.
                            const double Projected = M.SourceRadius * P.ModelScale * PxPerUnit;
                            if (Projected < 5.0 * Item.MaxDepth)
                            {
                                Ex->BindExProgram(G_SmallProgram);
                                Pipe->SetRenderState(D3DRS_CULLMODE, D3DCULL_NONE);
                                GENRESULT Result = DrawEx->DrawExIndexedMeshInstances(
                                    G_SmallQuad, G_SmallIndices, M.Placement, 4, 6, 0, Count);
                                Pipe->SetRenderState(D3DRS_CULLMODE, Kind ? D3DCULL_CW : D3DCULL_NONE);
                                Ex->BindExProgram(G_SimpleProgram);
                                if (Result != GR_OK)
                                {
                                    F.bFailed = true;
                                    break;
                                }
                                if (Projected <= 3.0 * Item.MinDepth)
                                    continue;
                            }
                        }
                        if(DrawMeshBatch(DrawEx,M,UsesFixedAsteroidLod(P),unsigned(Count))!=GR_OK){
                            F.bFailed=true;ProceduralAsteroidClientRenderer(F.ZoneId,false);
                        }
                    }
                    continue;
                }
                // One call from the static buffer (the contiguous prefix is the visible size
                // classes), else the rocks go up in batches.
                if (F.Vb != nullptr && !F.bVbBad)
                {
                    if (DrawEx->DrawExIndexedVertexBuffer(F.Vb,F.Ib,kRockFvf,
                                                   static_cast<unsigned long>(sizeof(FRockVertex)),unsigned(F.Verts.size()),0,
                                                   static_cast<unsigned long>(Item.Rocks) * 6) == GR_OK)
                        continue;
                    F.bVbBad = true;
                }
                F.bFailed=true; // restore the authored band if indexed drawing fails
            }
        }
    }
    Ex->EndExPass();
    if (Distant)
        Pipe->ClearBuffers(2u, nullptr); // preserve colour, start the ordinary scene with empty depth
    if(RockMaterial)RockMaterial->Release();
    if(SurfaceMaterial)SurfaceMaterial->Release();
    Pipe->SetRenderState(D3DRS_ALPHABLENDENABLE, SavedEnable);
    Pipe->SetRenderState(D3DRS_SRCBLEND, SavedSrc);
    Pipe->SetRenderState(D3DRS_DESTBLEND, SavedDest);
    Pipe->SetRenderState(D3DRS_BLENDOP, SavedOp);
    Pipe->SetRenderState(D3DRS_ZWRITEENABLE, SavedZWrite);
}

#else

bool FarRocksProceduralAvailable(){return false;}
void FarRocksParseSection(FCliAsteroid*, INI_Reader&) {}
void FarRocksForget(FCliAsteroid const*) {}
bool FarRocksReplacesBand(FCliAsteroid const*) { return false; }
bool FarRocksReplacesBillboards(FCliAsteroid const*) { return false; }
void FarRocksDrawAll(ICamera*, float, int, FarRocksPass, const FarRockPlanets*) {}
void FarRocksPrepareSystem() {}
void FarRocksShutdown() {}

#endif
