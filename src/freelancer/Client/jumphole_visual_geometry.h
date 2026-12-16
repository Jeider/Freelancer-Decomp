#pragma once
#include <cstdint>
struct FJumpHoleVertex { float Position[3]; std::uint32_t Color; float UV[2]; };
static_assert(sizeof(FJumpHoleVertex) == 24, "jumphole XYZ/DIFFUSE/TEX1");

// The optional flares precede the ordinary dust. Skip them with FirstVertex
// while idle, and draw the same amount of dust at each quality level.
constexpr unsigned JumpHoleFlareTail = 96;
constexpr unsigned JumpHoleFlareCount = 2*3*(3+JumpHoleFlareTail);
constexpr unsigned JumpHoleGrainCount = 65000;
constexpr unsigned JumpHoleParticleCount = JumpHoleFlareCount+JumpHoleGrainCount;
inline void BuildJumpHoleGrains(FJumpHoleVertex* Out)
{
    std::uint32_t Seed=137;
    auto Random=[&Seed]() {
        Seed^=Seed<<13; Seed^=Seed>>17; Seed^=Seed<<5;
        return Seed;
    };
    auto Triangle=[&Out](FJumpHoleVertex V) {
        V.UV[0]=-1; V.UV[1]=-.60f; *Out++=V;
        V.UV[0]=1; *Out++=V;
        V.UV[0]=0; V.UV[1]=1.20f; *Out++=V;
    };
    // Two orbiting lights with smaller followers. Negative size marks a
    // flare, Y is the angular lag and Z is the additive light intensity.
    for(unsigned Arm=0;Arm<2;++Arm)
    {
        for(unsigned I=0;I<3;++I)
        {
            float const Scale=I==0 ? 1.f : I==1 ? .57f : .36f;
            float const Lag=I==0 ? 0.f : I==1 ? .53f : .94f;
            unsigned const Tint=Arm ? 0xff000000 : 0;
            Triangle({{-136*Scale,Lag,.37f*Scale},Tint|0x008080,{}});
            Triangle({{-61*Scale,Lag,.92f*Scale},Tint|0x348080,{}});
            Triangle({{-27*Scale,Lag,1.8f*Scale},Tint|0xed8080,{}});
            for(unsigned J=0;J<JumpHoleFlareTail;++J)
            {
                float const Age=float(J+1)/JumpHoleFlareTail;
                float const Size=Scale*(7.f+float(Random()%10));
                float const Power=.60f*Scale*(1-Age)*(1-Age);
                // A thin continuous trail with loose sparks to either side.
                unsigned const Scatter=J%3 ? Random()&0xffff : 0x8080;
                Triangle({{-Size,Lag+Age*.74f,Power},Tint|0x400000|Scatter,{}});
            }
        }
    }
    Seed=137; // Preserve the idle dust paths.
    for(unsigned I=0;I<JumpHoleGrainCount;++I)
    {
        unsigned const Arm=(I%4==0) ? (I%8==0 ? 127u : 255u) : 0;
        FJumpHoleVertex V={};
        for(float& X:V.Position) X=float(Random()>>8)/16777216.0f;
        V.Color=(Arm<<24)|(Random()&0xffffff);
        Triangle(V);
    }
}
// ClassifySphere expects camera space, with forward along -Z.
inline void JumpHoleWorldToView(float const* View, float const* World, float* Out)
{
    for (unsigned R=0;R<3;++R)
        Out[R]=View[R*3]*World[0]+View[R*3+1]*World[1]+View[R*3+2]*World[2]+View[9+R];
}
// View rows look along -Z; optics rays use +Z. ObjectRotation is local-to-world.
inline void JumpHoleCameraToLocal(float const* View,float const* ObjectRotation,float* Rows)
{
    for (unsigned R=0;R<3;++R)
    {
        for (unsigned C=0;C<3;++C)
        {
            float Value=0;
            for (unsigned K=0;K<3;++K) Value+=ObjectRotation[K*3+R]*View[C*3+K];
            Rows[R*4+C]=Value*(C==2 ? -1.0f : 1.0f);
        }
        Rows[R*4+3]=0;
    }
}
constexpr unsigned JumpHoleLensVertexCount=36;
constexpr unsigned JumpHoleVertexCount=36;
inline void BuildJumpHoleVisualGeometry(FJumpHoleVertex* Vertices)
{
    float const Half[3]={560,500,500};
    int const Order[6]={0,1,2,2,1,3}; unsigned Out=0;
    for(unsigned Axis=0;Axis<3;++Axis) for(unsigned Side=0;Side<2;++Side)
    {
        FJumpHoleVertex Corners[4]={};
        unsigned Bytes[3]={128,128,128}; Bytes[Axis]=Side ? 255 : 0;
        std::uint32_t Color=0xff000000u|(Bytes[0]<<16)|(Bytes[1]<<8)|Bytes[2];
        for(unsigned K=0;K<4;++K)
        {
            Corners[K].Position[Axis]=(Side ? 1.0f : -1.0f)*Half[Axis];
            Corners[K].Position[(Axis+1)%3]=((K&1) ? 1.0f : -1.0f)*Half[(Axis+1)%3];
            Corners[K].Position[(Axis+2)%3]=((K&2) ? 1.0f : -1.0f)*Half[(Axis+2)%3];
            Corners[K].Color=Color;
        }
        for(unsigned K=0;K<6;++K) Vertices[Out++]=Corners[Order[K]];
    }
}
