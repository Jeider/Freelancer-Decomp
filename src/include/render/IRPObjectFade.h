#pragma once
#include "dacom.h"

struct FRPExTexture;

// Optional opaque-object visibility attachment, queried through Iids::RPObjectFade.
// The caller owns a full-size G16R16F target: visibility in R, view depth in G.
// Native fogged surfaces write it automatically; Ex geometry brackets its own draws.
// No geometry alpha blending or depth changes. A null target ends the frame scope.
struct IRPObjectFade : IDAComponent
{
    virtual GENRESULT DACOM_API SetObjectFadeTarget(FRPExTexture* Target) = 0;
    virtual GENRESULT DACOM_API BindObjectFadeTarget(bool Enabled) = 0;
};
