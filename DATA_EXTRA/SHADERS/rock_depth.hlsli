// The distant pass projects z/w = 1 - sceneFar / depth. Its near clip plane
// splits triangles at the same distance as the end of the ordinary projection.
// The local nebula pass retains its own depth convention for the fog composite.
float RockClipZ(float depth, float4 projection, float4 lod)
{
    float z = depth * projection.z + projection.w;
    if (lod.w > 0 && depth > lod.x)
        return depth * lod.w;
    return min(depth, z);
}

float4 RockLimits : register(c15);  // planet count, end of near slice (0 if unbounded)
float4 RockPlanets[16] : register(c16); // groups of four bodies: x, y, z, radius squared

// Closest point on the finite eye-to-fragment segment. A foreground rock in
// front of a planet must remain visible, including where it crosses the limb.
void ClipRock(float3 position)
{
    if (RockLimits.y > 0)
        clip(RockLimits.y + position.z);
    [branch] if (RockLimits.x > 0)
    {
        float invLength2 = rcp(max(dot(position, position), 1.e-6));
        float4 gap = 1.e30;
        [unroll] for (int i = 0; i < 16; i += 4)
        {
            [branch] if (RockLimits.x > i)
            {
                float4 x = RockPlanets[i];
                float4 y = RockPlanets[i+1];
                float4 z = RockPlanets[i+2];
                float4 t = saturate((x * position.x + y * position.y + z * position.z) * invLength2);
                x -= position.x * t;
                y -= position.y * t;
                z -= position.z * t;
                gap = min(gap, x*x + y*y + z*z - RockPlanets[i+3]);
            }
        }
        clip(gap);
    }
}
