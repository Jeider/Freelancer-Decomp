// Both opaque passes use the same path through the gas as the volume march.
// The eye is inside this sphere. Its plasma is drawn separately up to the hull.
float NebulaWallExit(float2 ViewXY, float4 Wall)
{
    float B = dot(normalize(float3(ViewXY, 1)), Wall.xyz);
    return B + sqrt(max(0, B*B + Wall.w - dot(Wall.xyz, Wall.xyz)));
}
