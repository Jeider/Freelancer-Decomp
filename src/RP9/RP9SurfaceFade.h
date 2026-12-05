#pragma once
#include <string>

// Opaque asteroids and solar hulls share one coverage mask for fog extinction.
// Surviving samples keep their material; colour and depth share the same holes.
namespace Rp9SurfaceFade {
inline std::string Composite(std::string const& source) {
    return std::string("#define PSMain Rp9UnfadedMain\n#define SURFACE_PIXEL_COVERAGE 1\n"
        "float4 ObjectCoverage : register(c109);\n")+source+R"(
#undef PSMain
#include "object_fog_visibility.hlsli"
void PSMain(SurfacePixel In,out float4 Colour : COLOR0,out float4 Mask : COLOR1)
{
    Colour=Rp9UnfadedMain(In);
    Mask=float4(1,0,0,1);
    // Keep visibility arithmetic out of the relief/shadow evaluation's live
    // temporaries. SM3 has only 32; a flattened MRT wrapper can exceed that limit.
    [branch] if(ObjectCoverage.w<.5) {
        float Coverage=ObjectFogVisibility(In.ViewPosition,Fog.xy,ObjectCoverage.x);
        Mask=float4(saturate(Coverage),abs(In.ViewPosition.z),0,1);
    }
}
)";
}
inline std::string Wrap(std::string const& source) {
    return std::string("#define PSMain Rp9UnfadedMain\n#define SURFACE_PIXEL_COVERAGE 1\n"
        "float4 ObjectCoverage : register(c109);\n")+source+R"(
#undef PSMain
float4 PSMain(SurfacePixel In, float2 Pixel : VPOS) : COLOR0
{
    float Coverage=ObjectCoverage.x;
    if(ObjectCoverage.y>0 && Fog.w>.5) {
        float Transmission=SurfaceFogPathTransmission(In.ViewPosition);
        Coverage*=Transmission/max(Transmission,ObjectCoverage.y);
    }
    if(ObjectCoverage.z<.5) {
        float2 P=floor(Pixel);
        float2 B0=fmod(P,2), B1=fmod(floor(P*.5),2), B2=fmod(floor(P*.25),2);
        float A=2*abs(B0.x-B0.y)+B0.y;
        float B=2*abs(B1.x-B1.y)+B1.y;
        float C=2*abs(B2.x-B2.y)+B2.y;
        clip(Coverage-(16*A+4*B+C+.5)/64);
    }
    float4 Colour=Rp9UnfadedMain(In);
    Colour.a*=ObjectCoverage.z>.5?Coverage:1;
    return Colour;
}
)";
}
inline bool Variant(std::string prefix) {
    const std::string paint="#define SURFACE_FOG_PAINT 1\n";
    if(prefix.rfind(paint,0)==0)prefix.erase(0,paint.size());
    const std::string cube="#define SURFACE_ENV_CUBE 1\n";
    if(prefix.size()>=cube.size() && prefix.compare(prefix.size()-cube.size(),cube.size(),cube)==0)
        prefix.resize(prefix.size()-cube.size());
    return prefix.empty() || prefix=="#define SURFACE_LOW_DETAIL 1\n" || prefix=="#define SURFACE_NO_SHADOW 1\n" ||
        prefix=="#define SURFACE_SHIP_NORMALS 1\n" || prefix=="#define SURFACE_SHIP_NORMALS 1\n#define SURFACE_NO_SHADOW 1\n" ||
        prefix=="#define SURFACE_ROCK 1\n#define SURFACE_NO_SHADOW 1\n" ||
        prefix=="#define SURFACE_ROCK 1\n";
}
}
