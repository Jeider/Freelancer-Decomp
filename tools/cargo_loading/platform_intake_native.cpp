// Standalone EngBase comparison with the same playback clock as Solar Plant.
#define main SolarPlantCheck
#include "../check_solar_plant.cpp"
#undef main
#include <fstream>
#include <cmath>

struct Point {
    unsigned type;
    float position[3], orientation[9], axis[3], min, max;
};

int main(int argc, char** argv) {
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    check(argc == 4, "DACOM, model, expected hardpoints");
    DALib::Dacom = DACOM_Acquire();
    check(DALib::Dacom->SetINIConfig(argv[1], 0) >= 0, "DACOM config");
    DALib::OpenData(".");
    struct Desc { unsigned long size; const char* name; } desc = {8, "Engine"};
    IEngine* engine = nullptr;
    check(DALib::Dacom->CreateInstance((AGGDESC*)&desc, (void**)&engine) >= 0, "Engine");
    check(engine->LoadEngineComponents(nullptr) >= 0, "Engine components");
    engine->SetFilesystem(DALib::Data);
    IFileSystem* fs = nullptr;
    check(engine->CreateFileSystem(argv[2], (void**)&fs, nullptr) >= 0 && fs, "CMP filesystem");
    FEngineName model = {argv[2], DACOM_CRC::GetCRC32(argv[2])};
    void* arch = engine->CreateArchetypeHandle(&model, fs);
    check(arch && arch != G_InvalidEngineHandle, "archetype");
    void* root = engine->CreateInstance(arch, nullptr);
    check(root && root != G_InvalidEngineHandle, "instance");
    engine->UpdateInstance(root, 0, nullptr);
    Parts parts;
    collect(engine, root, parts);
    IHardpoint* hardpoints = nullptr;
    check(engine->QueryInterface(Iids::Hardpoint, (void**)&hardpoints) >= 0, "Hardpoint");
    std::ifstream input(argv[3]);
    std::string owner, name;
    int count = 0;
    while (input >> owner >> name) {
        auto part = engine->GetInstanceArchetype(parts.at(owner));
        FHardpointKey key = {name.c_str(), DACOM_CRC::GetCRC32(name.c_str())};
        Point hp = {};
        check(hardpoints->GetHardpoint(part, &key, &hp) != 0, name.c_str());
        for (auto field : {hp.position, hp.orientation}) {
            int length = field == hp.position ? 3 : 9;
            for (int i = 0; i < length; ++i) {
                float expected;
                input >> expected;
                check(input.good() && std::abs(field[i]-expected) < .00002f, name.c_str());
            }
        }
        engine->ReleaseHandle(part);
        ++count;
    }
    check(count == 64, "64 hardpoints");
    engine->DestroyInstance(root);
    IAnimation2* anim = nullptr;
    check(engine->QueryInterface(Iids::Animation2, (void**)&anim) >= 0, "Animation2");
    fs->OpenNode("\\");
    void* scripts = anim->OpenScript(fs);
    check(scripts && scripts != G_InvalidEngineHandle, "scripts");
    playback(engine, anim, arch, scripts, "Sc_rotate living quarters", 1200, 10, false);
    playback(engine, anim, arch, scripts, "Sc_rotate living quarters_def", 1580, 10, false);
    anim->CloseScript(scripts);
    engine->ReleaseHandle(arch);
    return 0;
}
