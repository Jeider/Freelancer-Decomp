#pragma once

struct FAnimScriptSet;
struct ISoundSource;

// All motion belongs to the room's main prop. Its update already walks the mixer.
struct FRoomDoors
{
    bool Bind(FAnimScriptSet& Set, void* Instance);
    void StartLanding();
    void FinishLanding();
    void StartLaunch();
    void Release();

private:
    struct Door
    {
        int Open = -1;
        int Close = -1;
        int Active = -1;
        unsigned long Playback = ~0ul;
    };

    FAnimScriptSet* Scripts = nullptr;
    void* Root = nullptr;
    Door Entry;
    Door Exit;
    int LandingCycle = -1;
    ISoundSource* OpeningSound = nullptr;

    void StopOpeningSound();
    void PlayOpeningSound(float Duration, float Time);
    bool Play(Door& Leaf, int Clip, float Time);
    void Move(Door& Leaf, bool Open);
};
