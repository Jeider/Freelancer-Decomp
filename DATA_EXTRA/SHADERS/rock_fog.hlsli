// Cheap opaque fog coating. Coordinates stay in the world when the camera
// turns; native rocks and their instanced decorations use the same field.
float4 RockFogWorld[3] : register(c110);

float ObjectMaterialTransmission(float3 Position, float2 Range)
{
    return saturate((Range.y - length(Position)) / max(Range.y - Range.x, .0001));
}

float RockFogTransmission(float3 Position, float2 Range)
{
    float4 P = float4(Position, 1);
    float3 World = float3(dot(P, RockFogWorld[0]), dot(P, RockFogWorld[1]), dot(P, RockFogWorld[2]));
    float Patch = dot(sin(World + World.yzx * .37), float3(.40, .35, .25));
    float Keep = ObjectMaterialTransmission(Position, Range);
    return Keep + .3 * Patch * Keep * (1 - Keep);
}

float3 RockFogColour(float3 Colour, float3 Normal, float3 Light, float Keep)
{
    // Broad form survives after fine relief fades. At large optical depth the
    // coating converges to the configured fog colour, without a bright rim.
    float Facing = saturate((dot(Normal, Light) + .35) / 1.35);
    return Colour * (1 + .18 * (2 * Facing - 1) * 4 * Keep * (1 - Keep));
}
