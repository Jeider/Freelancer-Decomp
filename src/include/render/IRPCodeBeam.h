#pragma once
#include "dacom.h"

// Optional, scoped to the client's code_beam indexed batch. Does not affect ALE particles.
// RP8 / older RP9 do not expose the IID and keep the native draw.
// v3: the batch carries the simulation phase. TEXCOORD1 still holds local
// transverse XY, axial fraction and a stable per-projectile phase.
const unsigned RPCodeBeamFvf = 0x80242u;
struct IRPCodeBeam : IDAComponent
{
    // On failure keep the native vertex format and skip building animated coordinates.
    virtual GENRESULT DACOM_API SetCodeBeamEnabled(unsigned long Enabled, float Phase) = 0;
};
