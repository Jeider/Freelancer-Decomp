#pragma once
#include "dacom.h"

// Optional for the space client's local ALE pass. Each flush is an ordering
// barrier before another renderer, a projection change or the end of a bucket.
struct IAlchemyRibbonBatch : IDAComponent
{
    virtual GENRESULT DACOM_API BeginRibbons() = 0;
    virtual void DACOM_API FlushRibbons() = 0;
};
