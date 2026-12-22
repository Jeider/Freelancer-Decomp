#pragma once
#include "dacom.h"

struct IFxEffect;

// Optional local space pass. The client owns the effects until FinishSimulation.
// Between Start and Finish the worker has exclusive access to the ALE graphs.
struct IAlchemySimulation : IDAComponent
{
    virtual GENRESULT DACOM_API BeginSimulation(float Dt) = 0;
    virtual void DACOM_API QueueSimulation(IFxEffect* Effect, unsigned long Visible) = 0;
    virtual void DACOM_API StartSimulation() = 0;
    virtual void DACOM_API FinishSimulation() = 0;
};
