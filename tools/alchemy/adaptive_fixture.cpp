#include "alchemy_common.h"
#include "alchemy_ribbon.h"
#include "code_beam_flow.h"
#include <algorithm>
#include <cassert>
#include <chrono>
#include <cstdio>

namespace AlchemyImpl
{
// VERTEX_WRITERS
}
using namespace AlchemyImpl;

static FRibbonBatch batch;
struct Render
{
    FAlchemyVertex Vertices[FRibbonBatch::MaxPoints * 3];
    unsigned short Indices[FRibbonBatch::MaxPoints * 12];
};
static Render serial, adaptive;

namespace Device
{
    static FRibbonBatch& CameraRibbons = batch;
    static struct { unsigned Ribbons, Points, Draws, LargestBatch, OffThread; } RibbonStats;
    static unsigned G_DrawCounters[9];
    static FAlDrawContext G_BeamDrawContext;
    static unsigned lockLimit, attempts, drawn;
    static DWORD mainThread;
    struct Pipeline
    {
        unsigned src, dst, texture;
        float viewZ;
        void SetRenderState(int state, unsigned value)
        {
            if (state == D3DRS_SRCBLEND) src = value;
            else if (state == D3DRS_DESTBLEND) dst = value;
            else assert(false);
        }
        void SetTextureStageTexture(int stage, void* value) { assert(stage == 0); texture = uintptr_t(value); }
        void SetModelview(const float* view) { viewZ = view[11]; }
    } pipeline;
    static Pipeline* G_RenderPipeline = &pipeline;
    bool AlDrawContextBegin(FAlDrawContext& output, unsigned long mode, unsigned long verts, unsigned long indices)
    {
        assert(GetCurrentThreadId() == mainThread && mode == 4);
        ++attempts;
        if (verts > lockLimit) return false;
        output = {};
        output.RequestedVerts = verts;
        output.RequestedIndices = indices;
        output.LockedVerts = adaptive.Vertices;
        output.LockedIndices = adaptive.Indices;
        return true;
    }
    unsigned long AlDrawContextEnd(FAlDrawContext& output)
    {
        assert(output.VertCount == output.RequestedVerts && output.IndexCount == output.RequestedIndices);
        for (unsigned i = 0; i < output.IndexCount; ++i) assert(adaptive.Indices[i] < output.VertCount);
        return output.IndexCount;
    }
    GENRESULT AlDrawContextDraw(FAlDrawContext& output)
    {
        assert(GetCurrentThreadId() == mainThread);
        unsigned n = unsigned(adaptive.Vertices[0].Y + .5f);
        assert(pipeline.texture == 11 + n/8 && pipeline.src == ((n/4)%2 ? 5 : 2));
        assert(pipeline.dst == 2 && pipeline.viewZ == -float(n/6));
        if (lockLimit == 192) assert(n == drawn);
        ++drawn;
        return GR_OK;
    }
// RIBBON_DRAWS
}

static void MakeRibbons(unsigned count, unsigned length)
{
    batch.Clear();
    FCameraRibbon frame = {};
    for (unsigned k = 0; k < 3; ++k) frame.View.Rotation.D[k][k] = 1.f;
    frame.Right = {1,0,0};
    frame.Up = {0,1,0};
    frame.Near = .1f;
    frame.U0 = .2f;
    frame.U1 = .8f;
    for (unsigned n = 0; n < count; ++n)
    {
        unsigned first = batch.Points.size();
        frame.CentreVertex = n % 2;
        frame.SourceAlpha = (n / 4) % 2;
        frame.Fade = (n % 3) ? 10.f : 0.f;
        frame.View.Translation.Z = -float(n / 6);
        for (unsigned i = 0; i < length; ++i)
        {
            float t = float(i) * .17f;
            batch.Points.push_back({{std::sin(t),float(n),-t},.1f+t*.005f,0x809963ab,i%2 ? .4f : .8f});
        }
        batch.Add(frame, first, 11 + n / 8, frame.SourceAlpha ? 5 : 2, 2, 1024, 2048);
    }
}

static void RenderRibbons(Render& result, unsigned workers)
{
    if (workers) EffectWork::Run(workers, batch.Count, &batch, FRibbonBatch::BuildOne);
    for (unsigned i = 0; i < batch.DrawCount; ++i)
    {
        auto& draw = batch.Draws[i];
        auto& first = batch.Ribbons[draw.First];
        FAlDrawContext context = {};
        context.LockedVerts = result.Vertices + first.VertexOffset;
        context.LockedIndices = result.Indices + first.IndexOffset;
        context.RequestedVerts = draw.Vertices;
        context.RequestedIndices = draw.Indices;
        batch.Emit(draw, context, workers != 0);
        assert(context.VertCount == draw.Vertices && context.IndexCount == draw.Indices);
    }
}

template<class A, class B>
static void CompareTime(A baseline, B candidate)
{
    using Clock = std::chrono::steady_clock;
    double samples[2][121];
    for (int i = -10; i < 121; ++i)
    {
        for (int k = 0; k < 2; ++k)
        {
            int mode = (i & 1) ^ k;
            auto start = Clock::now();
            if (mode) candidate(); else baseline();
            double us = std::chrono::duration<double, std::micro>(Clock::now()-start).count();
            if (i >= 0) samples[mode][i] = us;
        }
    }
    for (auto& series : samples) std::sort(series, series+121);
    printf(" serial/auto us p50 %.2f/%.2f p95 %.2f/%.2f\n",
           samples[0][60],samples[1][60],samples[0][114],samples[1][114]);
}

static void CheckRibbons(unsigned count, unsigned length)
{
    MakeRibbons(count, length);
    unsigned workers = EffectWork::Workers(batch.Count, batch.Points.size(), FRibbonBatch::PointsPerWorker);
    auto a = [&] { RenderRibbons(serial, 0); };
    auto b = [&] { RenderRibbons(adaptive, workers); };
    a();
    for (unsigned i = 0; i < batch.DrawCount; ++i)
    {
        const auto& d = batch.Draws[i];
        assert(d.Vertices <= 1024 && d.Indices <= 2048);
        assert(d.First == (i ? batch.Draws[i-1].End : 0));
        unsigned j = batch.Ribbons[d.First].IndexOffset;
        for (unsigned n = d.First; n < d.End; ++n)
        {
            const auto& r = batch.Ribbons[n];
            assert(d.Texture == 11 + n/8 && d.Src == (r.Frame.SourceAlpha ? 5 : 2));
            assert(r.Frame.View.Translation.Z == batch.Ribbons[d.First].Frame.View.Translation.Z);
            unsigned end = j + (length-1)*(r.Frame.CentreVertex ? 12 : 6);
            unsigned vertices = length*2 + (r.Frame.CentreVertex ? length-1 : 0);
            for (; j < end; ++j)
                assert(serial.Indices[j] >= r.BaseVertex && serial.Indices[j] < r.BaseVertex + vertices);
        }
    }
    for (int k = 0; k < 10; ++k)
    {
        b();
        assert(!std::memcmp(serial.Vertices, adaptive.Vertices, sizeof(FAlchemyVertex)*batch.VertexCount));
        assert(!std::memcmp(serial.Indices, adaptive.Indices, sizeof(unsigned short)*batch.IndexCount));
    }
    printf("ALE points=%u ribbons=%u draws=%u workers=%u", count*length,count,batch.DrawCount,workers);
    CompareTime(a,b);
}

static void CheckBeams(unsigned count)
{
    std::vector<CodeBeamFlow::Segment> beams;
    std::vector<FEffectVertex> input;
    for (unsigned i = 0; i < count; ++i)
    {
        int size = 8 + int(i % 5) * 4;
        beams.push_back({int(input.size()), size, 1743u*i, {0,0,1,0,1,0,-1,0,0,float(i),20,50}});
        for (int j = 0; j < size; ++j)
            input.push_back({float(i+j),float(j%2),float(j%3),2,3,4,255,float(j%2),0});
    }
    std::vector<FCodeBeamVertex> a(input.size()), b(input.size());
    auto baseline = [&] {
        for (auto& beam : beams)
            CodeBeamFlow::Fill(input.data()+beam.First, a.data()+beam.First, beam.Count, beam.Transform, beam.Seed);
    };
    auto candidate = [&] { CodeBeamFlow::Build(input.data(), b.data(), beams.data(), count, input.size()); };
    baseline();
    candidate();
    assert(!std::memcmp(a.data(),b.data(),a.size()*sizeof(a[0])));
    printf("code_beam beams=%u vertices=%u", count, unsigned(input.size()));
    CompareTime(baseline, candidate);
    assert(!std::memcmp(a.data(),b.data(),a.size()*sizeof(a[0])));
}

static void CheckSubmission()
{
    Device::mainThread = GetCurrentThreadId();
    MakeRibbons(32,64);
    Device::lockLimit = 1024;
    unsigned draws = batch.DrawCount;
    Device::FlushCameraRibbons();
    assert(!batch.Count && batch.Points.empty() && Device::drawn == draws && draws < 32);
    Device::drawn = 0;
    Device::attempts = 0;
    Device::lockLimit = 192;
    MakeRibbons(32,64);
    Device::FlushCameraRibbons();
    assert(Device::drawn == 32 && Device::attempts > 32);
    printf("PASS: main-thread submission, failed combined locks, per-ribbon retry, worker_ribbons=%u\n",
           Device::RibbonStats.OffThread);
}

int main(int argc, char** argv)
{
    assert(argc == 2);
    if (*argv[1] == '0') assert(EffectWork::WorkerLimit() == 0);
    printf("worker limit=%u\n", EffectWork::WorkerLimit());
    assert(EffectWork::Workers(1, 20000, 256) == 0);
    assert(EffectWork::Workers(50, 200, 256) == 0);
    CheckSubmission();
    unsigned control, saved;
    _controlfp_s(&saved, 0, 0);
    for (unsigned precision : {_PC_24, _PC_53, _PC_64})
    {
        _controlfp_s(&control, precision, _MCW_PC);
        MakeRibbons(32,64);
        RenderRibbons(serial, 0);
        RenderRibbons(adaptive, EffectWork::WorkerLimit());
        assert(!std::memcmp(serial.Vertices, adaptive.Vertices, sizeof(FAlchemyVertex)*batch.VertexCount));
        assert(!std::memcmp(serial.Indices, adaptive.Indices, sizeof(unsigned short)*batch.IndexCount));
        _controlfp_s(&control, 0, 0);
        assert((control & _MCW_PC) == precision);
    }
    _controlfp_s(&control, saved, _MCW_PC);
    puts("PASS: x87 24/53/64-bit precision, matching geometry and caller control");
    for (unsigned n : {1u, 4u, 8u, 16u, 32u, 64u, 128u}) CheckRibbons(n, 64);
    for (unsigned n : {1u, 31u, 129u, 193u, 257u, 513u, 1024u}) CheckBeams(n);
    puts("PASS: ordered draws, independent strips, capacity, vertex/index bytes and beam animation");
}
