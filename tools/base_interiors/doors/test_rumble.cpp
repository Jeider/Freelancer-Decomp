// Record the actual mixer-control calls from Thorn, without opening a sound device.
#include "dacom.h"
#include "dacom_iids.h"
#include "thorn_controls.h"
#include "thorn_iface.h"
#include <cassert>
#include <cstdio>
#include <cstring>

struct SoundRecorder : ISoundControl
{
    int Starts = 0;
    int Stops = 0;
    bool Playing = false;
    float Props[8] = {};

    GENRESULT DACOM_API QueryInterface(char const* iid, void** out) override
    {
        *out = nullptr;
        if (strcmp(iid, Iids::SoundControl))
            return GR_GENERIC;
        *out = static_cast<ISoundControl*>(this);
        return GR_OK;
    }
    unsigned long DACOM_API AddRef() override { return 1; }
    unsigned long DACOM_API Release() override { return 1; }

    GENRESULT DACOM_API StartSound(void* desc, int time) override
    {
        auto const* event = static_cast<FThornSoundEventDesc const*>(desc);
        assert(event->Common.Flags & 8);
        assert(!Playing);
        Playing = true;
        ++Starts;
        return GR_OK;
    }
    GENRESULT DACOM_API StopSound(void*) override
    {
        if (Playing)
            ++Stops;
        Playing = false;
        return GR_OK;
    }
    GENRESULT DACOM_API SetAttenuation(float v) override { Props[0] = v; return GR_OK; }
    GENRESULT DACOM_API SetPan(float v) override { Props[1] = v; return GR_OK; }
    GENRESULT DACOM_API GetAttenuation(float* v) override { *v = Props[0]; return GR_OK; }
    GENRESULT DACOM_API GetPan(float* v) override { *v = Props[1]; return GR_OK; }
    GENRESULT DACOM_API SetAudioProps(float const* props, int mask) override
    {
        for (int i = 0; i < 8; ++i)
            if (mask & (1 << i))
                Props[i] = props[i];
        return GR_OK;
    }
    GENRESULT DACOM_API GetAudioProps(float* props, int mask) override
    {
        for (int i = 0; i < 8; ++i)
            if (mask & (1 << i))
                props[i] = Props[i];
        return GR_OK;
    }
};

void TestRumble(IScriptEngine* thorn, char const* mode)
{
    SoundRecorder sound;
    bool const baseline = !strcmp(mode, "original");
    bool const skip = !strcmp(mode, "skip");
    int id = -1;
    int ship = -1;
    for (unsigned i = 0; i < thorn->Slot6EntityCount(); ++i)
    {
        auto* e = static_cast<FThornEntitySnap const*>(thorn->Slot9Entity(i));
        if (e->TemplateName && !strcmp(e->TemplateName, "PlayerShip"))
            ship = i;
        if (e->Type == kThornEntitySound)
        {
            assert(id == -1);
            id = i;
            if (!baseline)
            {
                assert(!strcmp(e->TemplateName, "engine_playership_rumble"));
                assert((e->Flags & 3) == 2);
            }
        }
    }
    assert(id >= 0 && ship >= 0);
    int attaches = 0;
    for (unsigned i = 0; i < thorn->Slot14EventCount(); ++i)
    {
        auto* event = static_cast<FThornEventDesc const*>(thorn->Slot15EventByIndex(i));
        if (event->PrimaryIndex != id)
        {
            printf("event %d %d %d %d %d %d\n", event->Type, event->StartMs, event->DurationMs,
                   event->Flags, event->PrimaryIndex, event->SecondaryIndex);
        }
        else if (!baseline && event->Type == kThornTypeAttachEntity)
        {
            auto* attach = reinterpret_cast<FThornAttachEventDesc const*>(event);
            assert(event->SecondaryIndex == ship && attach->TargetType == 1);
            assert(!_stricmp(attach->TargetPart, "HpEngine01"));
            ++attaches;
        }
    }
    assert(baseline || attaches == 1);
    if (!baseline)
        assert(thorn->Slot12Attach(id, &sound) >= 0);
    thorn->Slot22Start(0);
    int const end = thorn->Slot17GetDuration() / (skip ? 2 : 1);
    int previous = 0;
    for (int time = 0; ; time += 20)
    {
        if (time > end)
            time = end;
        thorn->Slot26Tick(time - previous);
        printf("%d %d %d %d %.7g", time, sound.Starts, sound.Stops, sound.Playing, sound.Props[0]);
        for (unsigned i = 0; i < thorn->Slot6EntityCount(); ++i)
        {
            auto const* e = static_cast<FThornEntitySnap const*>(thorn->Slot9Entity(i));
            if (e->Type != kThornEntityCamera && i != ship)
                continue;
            for (float v : e->Pos) printf(" %.9g", v);
            for (float v : e->Orient) printf(" %.9g", v);
        }
        printf("\n");
        if (time == end)
            break;
        previous = time;
    }
    if (skip)
        assert(sound.Playing);
    thorn->Slot23Stop();
    if (!baseline)
    {
        printf("stop %d %d %d\n", sound.Starts, sound.Stops, sound.Playing);
        thorn->Slot13Detach(id);
    }
}
