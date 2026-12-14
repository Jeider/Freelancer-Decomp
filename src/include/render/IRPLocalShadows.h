#pragma once
#include "dacom.h"

// Nomad Legacy Engine, independent of the retail render interfaces. Coordinates passed here
// are game world coordinates; the pipeline keeps shadow calculations camera-relative.
struct IRPLocalShadows : IDAComponent
{
    // Both the exterior hull and the cockpit ignore the player's own depth.
    static constexpr unsigned PlayerReceiver = 3u | 128u;
    static constexpr unsigned ShortCaster = 1u;
    static constexpr unsigned PlayerCaster = 2u;

    // Clears previous-frame receiver/map readiness first. Null inputs reset the
    // frame and return failure without constructing maps (e.g. nebula shadows off).
    virtual GENRESULT DACOM_API BeginLocalShadowFrame(const float* CameraView12,
        const float* CameraPosition3, const float* SunRayDirection3) = 0;
    virtual GENRESULT DACOM_API BeginLocalShadowMap(unsigned long Cascade) = 0;
    virtual GENRESULT DACOM_API EndLocalShadowMap() = 0;
    // 0 = off, 1 = static hull receiver, 3 = ship receiver (shorter quality radius).
    // Bit 2 enables a bounded opaque-instance batching scope for attached solars.
    // Bit 3 selects diffuse/env-only static surfaces; bit 4 uses native materials.
    // Bits 5..6 (value 0..2) lower a ship receiver's shadow quality: 0 the full filter,
    // 1 a moderate fixed filter, 2 a simple single bilinear comparison.
    // Bit 7 marks the player's ship: it uses the high-resolution near maps and
    // full filter budget. Static receivers also sample near maps locally, with
    // cheaper filtering; NPC hulls and distant surfaces use the shared far map.
    // Existing callers passing 0/1 retain their meaning and vtable layout.
    // Bit 8 forces native object materials during flight through dense nebulae.
    // Cleared by the ordinary end-of-object SetLocalShadowReceiver(0).
    // Bit 9 enables the selected-system object fog trial on fogged opaque surfaces.
    // Bit 10 enables material-preserving asteroid spawn coverage; bits 16..23
    // encode its opacity (0..255). Unmarked objects keep their authored material.
    // Bit 11 marks solid solar hulls for the same fog coverage as asteroids.
    // Bit 12 marks a procedural rock material transition; bits 24..31 encode
    // relief strength (0..255). It changes shading, never object opacity/depth.
    // Bit 13 enables detailed near-map reception on a large dynamic hull, with
    // the static receiver's radial fade but the NPC filter/tier budgets.
    // Bit 14 makes the asteroid spawn opacity use alpha blending in open space;
    // the native material stays intact and temporary blend/depth state is restored.
    virtual GENRESULT DACOM_API SetLocalShadowReceiver(unsigned long Enabled) = 0;
    virtual GENRESULT DACOM_API AddLocalShadowPlanet(const float* Center3, float Radius) = 0;
    // Far-cascade static cache: 0 opens a rebuild pass (caller must End),
    // 1 reuses it (no pass opened), negative requests the ordinary full pass.
    // The following BeginLocalShadowMap composites this depth before live casters.
    virtual GENRESULT DACOM_API BeginStaticShadowCache(unsigned long KeyLow, unsigned long KeyHigh) = 0;
    // Inside a shadow map: ShortCaster limits the reach of NPC shadows. PlayerCaster
    // marks the player's hull for exclusion on PlayerReceiver only. Zero resets both.
    virtual GENRESULT DACOM_API SetLocalShadowCaster(unsigned long Flags) = 0;
    // A planet eclipse (nomad_legacy_engine.ini planet_eclipses) on ships: like AddLocalShadowPlanet, but the
    // shadow reaches Range metres behind the planet with a penumbra from the sun's angular radius.
    virtual GENRESULT DACOM_API AddLocalShadowEclipse(const float* Center3, float Radius, float Range,
                                                     float SunAngle) = 0;
};
