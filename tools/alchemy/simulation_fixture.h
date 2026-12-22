// Standalone DLL replay. No game window, simulation state is read only after the join.
#include "alchemy_genericfx.h"
#include "render/IAlchemySimulation.h"
#include "dacom_iids.h"

static unsigned Samples;
static unsigned Points;

extern "C" __declspec(dllexport) void __cdecl FreelancerHitchEvent(
    const char* Category, const char* Name, LONGLONG, LONGLONG)
{
    if (strcmp(Category, "effect_work") || strncmp(Name, "ALE async=", 10)) return;
    puts(Name);
    assert(atoi(Name + 10) > 0);
    ++Samples;
    Points += atoi(strstr(Name, "points=") + 7);
}

static void CheckSimulation(const char* Mode, const char* Output)
{
    bool Worker = !strcmp(Mode, "worker");
    bool Disabled = !strcmp(Mode, "disabled");
    printf("replay %s\n", Mode);
    IAlchemySimulation* Simulation = nullptr;
    if (Worker || Disabled)
        assert(DALib::Alchemy->QueryInterface(Iids::AlchemySimulation, (void**)&Simulation) == GR_OK);
    for (auto Path : {"FX\\beam.txm", "FX\\sarma.txm", "FX\\smoke.txm", "FX\\planetflare.txm"})
    {
        IFileSystem* File = OpenAsset(Path);
        int Group = -1;
        assert(DALib::TextureLib->LoadTextureGroup(File, &Group) >= 0);
        File->Release();
    }

    LoadAle("FX\\engines\\gf_li_largeengine01_trail.ale");
    LoadAle("FX\\engines\\gf_rh_smallengine01_fire.ale");
    LoadAle("FX\\mod\\ku_bship_trail.ale");
    // ku_bship_trail.ale retains this internal ALE name.
    const char* Names[] = {"gf_li_largeengine01_trail", "gf_rh_smallengine01_fire", "gf_ku_smallengine10_trail"};
    FVisEffectArch Visuals[3];
    IFxEffectArchetype* Arch[3] = {};
    for (unsigned i = 0; i < 3; ++i)
    {
        Visuals[i].Nickname = Names[i];
        Visuals[i].EffectCrc = DALib::Alchemy->HashNodeName(Names[i]);
        assert(DALib::FxEffectLibrary->FindByHash(Visuals[i].EffectCrc, &Arch[i]) == GR_OK);
    }

    std::ofstream State(Output, std::ios::binary);
    unsigned Total = 0;
    FLightsCameraParticles Engines[24] = {};
    for (unsigned Frame = 0; Frame < 366; ++Frame)
    {
        unsigned Count = Frame < 4 ? 1 : 24;
        float Dt = (Frame % 3 == 0) ? .016f : .008f;
        if (Worker || Disabled) assert((Simulation->BeginSimulation(Dt) == GR_OK) == Worker);
        if (Worker) assert(Simulation->BeginSimulation(Dt) != GR_OK);
        for (unsigned i = 0; i < Count; ++i)
        {
            if (!Engines[i].Effect) assert(Engines[i].Create(&Visuals[i % 3]));
            float World[] = {1,0,0, 0,1,0, 0,0,1, float(i * 5),float(Frame % 29),float(Frame * 3)};
            auto* Fx = Engines[i].Effect;
            Fx->Slot6(1.f);
            Fx->Slot14(1.f);
            Fx->Slot3(nullptr, World);
            if (Worker)
                Simulation->QueueSimulation(Fx, (i + Frame) % 7 != 0);
            else
            {
                void* Delta = nullptr;
                memcpy(&Delta, &Dt, sizeof(Dt));
                Fx->Slot7(nullptr);
                Fx->Slot8(Delta);
            }
        }
        if (Worker)
        {
            Simulation->StartSimulation();
            if (Frame % 7) Sleep(1);
            Simulation->FinishSimulation();
        }
        for (unsigned i = 0; i < Count; ++i)
        {
            for (unsigned j = 0; j < Arch[i % 3]->GetRec16Count(); ++j)
            {
                FAleRec16 Record = {};
                Arch[i % 3]->GetRec16(j, &Record);
                AlchemyImpl::FGenericFxObjectBase* Node = nullptr;
                assert(Engines[i].Effect->Slot10((void*)Record.D, &Node) == GR_OK && Node);
                float* Matrix = nullptr;
                Node->GetNodeTransform(0, &Matrix);
                State.write((char*)Matrix, 12 * sizeof(float));
                float Age = Node->GetLifetimeAge();
                State.write((char*)&Age, sizeof(Age));
                unsigned Length = 0;
                for (auto* P = Node->GetFirstInstanceParticle(); P; P = P->Next)
                {
                    State.write((char*)&P->PosX, 9 * sizeof(float));
                    ++Length;
                }
                State.write((char*)&Length, sizeof(Length));
                Total += Length;
            }
            if (Frame % 67 == i) Engines[i].Destroy();
        }
    }
    for (auto& Engine : Engines) Engine.Destroy();
    for (auto* Archetype : Arch) Archetype->Release();
    if (Simulation) Simulation->Release();
    printf("particle samples %u\n", Total);
    assert(State.good() && Total > 0);
    assert(Worker ? (Samples > 1 && Points > 0) : Samples == 0);
}
