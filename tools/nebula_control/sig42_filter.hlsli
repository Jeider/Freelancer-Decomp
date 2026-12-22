// Each of the four interleaved depth phases reconstructs the same ray.
// Across every pair of columns and rows, interpolate even and odd samples
// separately at Low, then give each phase a quarter of the result.
float4 InterleavedVolume(float2 Low, float Depth)
{
    float2 Base = floor(Low);
    float2 F = Low - Base;
    float4 Wx = float4(1.0 - F.x, 2.0 - F.x, 1.0 + F.x, F.x);
    float4 Wy = float4(1.0 - F.y, 2.0 - F.y, 1.0 + F.y, F.y);
    float Limit = max(Depth, 1.0e-3) * Upsample.z;
    float4 Sum = 0.0;
    float Weight = 0.0;
    [unroll] for (int Y = 0; Y < 4; ++Y)
    [unroll] for (int X = 0; X < 4; ++X)
    {
        float2 Uv = clamp(Base + float2(X, Y) - 0.5, 0.5, LowSize.xy - 0.5) * LowSize.zw;
        float Error = abs(MarchedDepthAt(Uv) - Depth);
        float W = Error < Limit ? Wx[X] * Wy[Y] : 0.0;
        Sum += tex2Dlod(Volume, float4(Uv, 0, 0)) * W;
        Weight += W;
    }
    return Weight > 1.0e-5 ? Sum / Weight : float4(0, 0, 0, -1);
}
