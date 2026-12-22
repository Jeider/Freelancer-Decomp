#pragma once

#include "render/BeamRibbon.h"
#include "render/IRPVolumeBeam.h"
#include "render/EffectWork.h"
#include <cstring>
#include <vector>

namespace AlchemyImpl
{
    // Frozen after the ALE ramps have run. No camera, node, ramp cache,
    // particle pool or pipeline access from Build().
    struct FCameraRibbon
    {
        FTransform View;
        BeamRibbon::Vec Eye, Right, Up;
        float U0, U1, Near, Fade;
        bool SourceAlpha, CentreVertex;

        void Build(const FRPVolumeBeamPoint* points, unsigned count, FAlDrawContext& output) const
        {
            using namespace BeamRibbon;
            auto vertex = [&](Vec p, unsigned long colour, float u, float v) {
                if (Fade > 0.f)
                {
                    float depth = -(View.Rotation.D[2][0]*p.x + View.Rotation.D[2][1]*p.y +
                                    View.Rotation.D[2][2]*p.z + View.Translation.Z);
                    colour = FadeColour(colour, depth, Near, Fade, SourceAlpha);
                }
                return AlSubmitVertex(output, p.x, p.y, p.z, colour, u, v);
            };
            auto position = [&](unsigned i) {
                const float* p = points[i].Position;
                return Vec{p[0], p[1], p[2]};
            };
            Vec previousSide = {};
            unsigned short left = 0, right = 0;
            for (unsigned i = 0; i < count; ++i)
            {
                const auto& point = points[i];
                Vec centre = position(i);
                Vec before = position(i ? i-1 : i);
                Vec after = position(i+1 < count ? i+1 : i);
                previousSide = Side(before, centre, after, Eye, Right, Up, previousSide);
                Vec side = Mul(previousSide, point.Radius > 0.f ? point.Radius : 0.f);
                unsigned short a = vertex(Sub(centre, side), point.Colour, U0, point.V);
                Vec edge = {centre.x+side.x, centre.y+side.y, centre.z+side.z};
                unsigned short b = vertex(edge, point.Colour, U1, point.V);
                if (i && CentreVertex)
                {
                    Vec mid = {(centre.x+before.x)*.5f, (centre.y+before.y)*.5f, (centre.z+before.z)*.5f};
                    unsigned short m = vertex(mid, point.Colour, .5f, .5f);
                    AlSubmitTriangleIndices(output, left, right, m);
                    AlSubmitTriangleIndices(output, right, b, m);
                    AlSubmitTriangleIndices(output, b, a, m);
                    AlSubmitTriangleIndices(output, a, left, m);
                }
                else if (i)
                    AlSubmitQuadIndices(output, left, right, a, b);
                left = a;
                right = b;
            }
        }
    };

    struct FRibbonBatch
    {
        // Bound both scratch memory and the time before we submit the next draw.
        static constexpr unsigned MaxRibbons = 128;
        static constexpr unsigned MaxPoints = 8192;
        static constexpr unsigned PointsPerWorker = 256;
        struct Ribbon
        {
            FCameraRibbon Frame;
            unsigned First, Count, VertexOffset, IndexOffset, BaseVertex;
            unsigned Vertices() const { return Count * 2 + (Frame.CentreVertex ? Count - 1 : 0); }
            unsigned Indices() const { return (Count - 1) * (Frame.CentreVertex ? 12 : 6); }
        };
        struct Draw
        {
            unsigned First, End, Vertices, Indices;
            unsigned long Texture, Src, Dst;
        };
        Ribbon Ribbons[MaxRibbons];
        Draw Draws[MaxRibbons];
        std::vector<FRPVolumeBeamPoint> Points;
        FAlchemyVertex Vertices[MaxPoints * 3];
        unsigned short Indices[MaxPoints * 12];
        unsigned Count = 0, DrawCount = 0, VertexCount = 0, IndexCount = 0;
        bool Active = false;

        void Clear()
        {
            Count = DrawCount = VertexCount = IndexCount = 0;
            Points.clear();
        }

        void Add(const FCameraRibbon& frame, unsigned first, unsigned long texture,
                 unsigned long src, unsigned long dst, unsigned maxVertices, unsigned maxIndices)
        {
            Ribbon& r = Ribbons[Count];
            r = {frame, first, static_cast<unsigned>(Points.size()) - first, VertexCount, IndexCount, 0};
            unsigned vertices = r.Vertices();
            unsigned indices = r.Indices();
            // Only merge neighbours with exactly the same draw state. In particular
            // local-space trails from different engines often have distinct views.
            Draw* draw = DrawCount ? &Draws[DrawCount-1] : nullptr;
            if (!draw || draw->Texture != texture || draw->Src != src || draw->Dst != dst ||
                draw->Vertices + vertices > maxVertices || draw->Indices + indices > maxIndices ||
                draw->Indices + indices > 0xffffu ||
                std::memcmp(&frame.View, &Ribbons[draw->First].Frame.View, sizeof(frame.View)) != 0)
            {
                draw = &Draws[DrawCount++];
                *draw = {Count, Count, 0, 0, texture, src, dst};
            }
            r.BaseVertex = draw->Vertices;
            draw->End = ++Count;
            draw->Vertices += vertices;
            draw->Indices += indices;
            VertexCount += vertices;
            IndexCount += indices;
        }

        static void BuildOne(void* data, unsigned i)
        {
            auto& batch = *static_cast<FRibbonBatch*>(data);
            const Ribbon& r = batch.Ribbons[i];
            FAlDrawContext output = {};
            output.LockedVerts = batch.Vertices + r.VertexOffset;
            output.LockedIndices = batch.Indices + r.IndexOffset;
            output.VertCount = static_cast<unsigned short>(r.BaseVertex);
            output.RequestedVerts = r.BaseVertex + r.Vertices();
            output.RequestedIndices = r.Indices();
            r.Frame.Build(batch.Points.data() + r.First, r.Count, output);
        }

        void Emit(const Draw& draw, FAlDrawContext& output, bool prepared) const
        {
            if (prepared)
            {
                const Ribbon& first = Ribbons[draw.First];
                std::memcpy(output.LockedVerts, Vertices + first.VertexOffset, draw.Vertices * sizeof(FAlchemyVertex));
                std::memcpy(output.LockedIndices, Indices + first.IndexOffset, draw.Indices * sizeof(unsigned short));
                output.VertCount = static_cast<unsigned short>(draw.Vertices);
                output.IndexCount = static_cast<unsigned short>(draw.Indices);
                output.PrimCount += static_cast<unsigned short>(draw.Indices / 3);
                return;
            }
            for (unsigned i = draw.First; i < draw.End; ++i)
            {
                const Ribbon& r = Ribbons[i];
                r.Frame.Build(Points.data() + r.First, r.Count, output);
            }
        }
    };
}
