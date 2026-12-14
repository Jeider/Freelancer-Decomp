float ObjectFogDepthMatch(float DeviceDepth,float MaskDepth,float2 Projection)
{
    // The mask stores half-float metres; INTZ stores nonlinear 24-bit depth.
    // Compare in device space so its last bits cannot disable a distant fade.
    float Depth=max(MaskDepth,1);
    float Expected=Projection.x+Projection.y/Depth;
    float Tolerance=abs(Projection.y)*max(.5,Depth*.0015)/(Depth*Depth)+8.0/16777216.0;
    return MaskDepth>0 && DeviceDepth<1 && abs(DeviceDepth-Expected)<=Tolerance;
}
