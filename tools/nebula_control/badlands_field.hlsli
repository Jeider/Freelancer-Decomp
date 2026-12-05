// Offline study. Lines RGB is baked into a periodic density field once. Both view and
// shadow rays need one volume lookup, like Generic, with no repeated triplanar projections.
#ifndef NEBULA_BADLANDS
#define NEBULA_BADLANDS 0
#endif

#if NEBULA_BADLANDS
sampler3D LinesVolume : register(s3);
float4 NebulaLinesField(float3 Pn)
{
    return tex3Dlod(LinesVolume, float4(Pn * BaseNoise.w + BaseNoise.xyz, 0.0));
}
#endif
