#pragma once

struct FNebulaEffect;
struct ICamera;

namespace NebulaExterior
{
    void PrepareSystem();
    void ClearSystem();
    void Shutdown();
    void RefractBackground(ICamera* Camera);
    void EndFill(FNebulaEffect* Nebula, ICamera* Camera);
    void EndClouds(FNebulaEffect* Nebula, ICamera* Camera);
}
