#include "room_doors.h"
#include "anim_script_set.h"
#include "DALib.h"
#include "common_id.h"
#include "engine/engbase.h"
#include "menu_sound_arch.h"
#include "soundmanager.h"

bool FRoomDoors::Bind(FAnimScriptSet& Set, void* Instance)
{
    // A battleship uses one gate in both directions. An outpost has two
    // independent doors. Stations with a fixed exit only have an entry.
    LandingCycle = Set.Find("Sc_entry_land");
    if (LandingCycle >= 0)
    {
        Entry.Open = Set.Find("Sc_entry_open");
        Entry.Close = Set.Find("Sc_entry_close");
        Exit.Open = Set.Find("Sc_exit_open");
        Exit.Close = Set.Find("Sc_exit_close");
        if (Set.Durations[LandingCycle] <= 0.0f || (Exit.Open < 0) != (Exit.Close < 0))
            return false;
    }
    else
    {
        Entry.Open = Set.Find("Sc_gate_open");
        Entry.Close = Set.Find("Sc_gate_close");
    }
    if (Entry.Open < 0 || Entry.Close < 0 ||
        Set.Durations[Entry.Open] <= 0.0f || Set.Durations[Entry.Close] <= 0.0f)
        return false;
    if (Exit.Open >= 0 && (Set.Durations[Exit.Open] <= 0.0f || Set.Durations[Exit.Close] <= 0.0f))
        return false;

    Root = Instance;
    Scripts = &Set;
    // A room load (including return from the bar) is not a landing.
    if (!Play(Entry, Entry.Close, -1.0f) ||
        (Exit.Close >= 0 && !Play(Exit, Exit.Close, -1.0f)))
    {
        Release();
        return false;
    }
    return true;
}

void FRoomDoors::StopOpeningSound()
{
    if (!OpeningSound)
        return;
    OpeningSound->Stop();
    OpeningSound->Release();
    OpeningSound = nullptr;
}

void FRoomDoors::PlayOpeningSound(float Duration, float Time)
{
    if (Time >= Duration)
        return;

    // Both samples include the latch and wind-down. On reversal enter
    // the sample at the current stroke instead of repeating the latch.
    bool const Short = Duration < 4.5f;
    ID_String Sound = {CreateID(Short ? "cargo_doors_open" : "hanger_doors_opening")};
    unsigned Key[6] = {};
    Key[0] = static_cast<unsigned>((Short ? 3000.0f : 6000.0f) * Time / Duration);
    void* Handle = nullptr;
    PlayClientSoundArch(LookupClientSoundArch(&Sound), Key, &Handle, 0);
    OpeningSound = static_cast<ISoundSource*>(Handle);
    if (OpeningSound)
        OpeningSound->SetAttenuation(Short ? -7.0f : -2.0f);
}

bool FRoomDoors::Play(Door& Leaf, int Clip, float Time)
{
    unsigned long Playback = Scripts->Play(Root, Clip);
    if (Playback == ~0ul)
        return false;
    AnimScriptSetStopPlayback(&Leaf.Playback);
    Leaf.Active = -1;
    if (DALib::Anim->EvalPlayback(Playback, 0, Time, 1.0f,
            nullptr, AsOpaqueDword(1.0f), AsOpaqueDword(1.0f), nullptr) == ~0ul)
    {
        AnimScriptSetStopPlayback(&Playback);
        return false;
    }
    Leaf.Playback = Playback;
    Leaf.Active = Clip;
    StopOpeningSound();
    if (Clip == Leaf.Open || Clip == LandingCycle)
        PlayOpeningSound(Scripts->Durations[Leaf.Open], Time);
    DALib::Anim->MixerWalk(reinterpret_cast<unsigned long>(Root), 0.0f);
    DALib::Engine->UpdateInstance(Root, 0, nullptr);
    return true;
}

void FRoomDoors::Move(Door& Leaf, bool Open)
{
    int const Clip = Open ? Leaf.Open : Leaf.Close;
    if (Clip < 0 || Leaf.Active == Clip)
        return;

    // The two cuts follow the same keys in opposite order. Their speeds
    // can differ, so a reversal preserves progress, not elapsed seconds.
    float Start = 0.0f;
    if (Leaf.Active >= 0)
    {
        float const Time = DALib::Anim->GetStoredDuration(Leaf.Playback);
        float const Duration = Scripts->Durations[Leaf.Active];
        if (Leaf.Active == LandingCycle)
        {
            // A skipped landing can end during opening, hold or return.
            if (Time >= Duration - Scripts->Durations[Leaf.Close])
                return; // the original closing segment is already playing
            if (Time >= 0.0f && Time < Scripts->Durations[Leaf.Open])
                Start = (1.0f - Time / Scripts->Durations[Leaf.Open]) * Scripts->Durations[Clip];
        }
        else if (Time >= 0.0f && Time < Duration)
            Start = (1.0f - Time / Duration) * Scripts->Durations[Clip];
    }
    Play(Leaf, Clip, Start);
}

void FRoomDoors::StartLanding()
{
    if (!Scripts)
        return;
    if (LandingCycle >= 0)
        Play(Entry, LandingCycle, 0.0f);
    else
        Move(Entry, true);
}

void FRoomDoors::FinishLanding()
{
    if (Scripts)
        Move(Entry, false);
}

void FRoomDoors::StartLaunch()
{
    if (!Scripts)
        return;
    if (LandingCycle >= 0)
        Move(Exit, true);
    else
        Move(Entry, true);
}

void FRoomDoors::Release()
{
    StopOpeningSound();
    AnimScriptSetStopPlayback(&Entry.Playback);
    AnimScriptSetStopPlayback(&Exit.Playback);
    *this = FRoomDoors();
}
