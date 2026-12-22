#pragma once

struct FSpaceCamera;
struct FTransform;
struct FVisEffectArch;

namespace EnergyShield
{
    constexpr float ShutdownSeconds = 1.8f;
    void PrepareSystem();
    void Shutdown();
    bool Draw(FSpaceCamera* Camera, FTransform const& World, FVisEffectArch const& Vis,
              void const* Owner, float Opacity, float ShutdownPhase);
}
