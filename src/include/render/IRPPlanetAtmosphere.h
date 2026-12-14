#pragma once
#include "dacom.h"

// Optional Nomad Legacy Engine RP9 interface: the next draws are a planet's atmosphere shell, drawn with
// planet_atmosphere.hlsl instead of the fixed-function pipeline. nullptr ends the scope.
struct FRPPlanetAtmosphere
{
    const char* Name;   // material name (nomad_legacy_engine.ini atmosphere_exclude substrings skip it)
    float MeshRadius;   // object-space radius of the shell mesh (length of a vertex position)
    float Scale;        // the material's Scale (the shell transform includes it)
    float Tint[3];      // material diffuse colour (Dc)
    float Alpha;        // material Alpha
};

struct IRPPlanetAtmosphere : IDAComponent
{
    virtual GENRESULT DACOM_API SetPlanetAtmosphere(const FRPPlanetAtmosphere* Desc) = 0;
};

// Independent vtable: old Shading and old renderers retain their shell route.
// A successful Begin collects shell draws until Composite, after opaque objects.
struct IRPPlanetAtmosphereScene : IDAComponent
{
    virtual GENRESULT DACOM_API BeginPlanetAtmosphereScene(float Near, float Far) = 0;
    virtual GENRESULT DACOM_API AddPlanetAtmosphereOccluder(const float* ViewSphere4) = 0;
    virtual GENRESULT DACOM_API CompositePlanetAtmospheres() = 0;
};
