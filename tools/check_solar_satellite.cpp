// Standalone captive shaft and removable cell checks; only loads the supplied offline CMP.
#include "dacom.h"
#include "dacom_iids.h"
#include "engine/engbase.h"
#include "dalib_core.h"
#include "readfile.h"
#include <cstdio>
#include <cstdlib>
#include <cmath>
#include <fstream>
#include <map>
#include <string>

namespace DALib { DALIB_API extern ICOManager* Dacom; DALIB_API extern IFileSystem* Data; }

static void check(bool ok, const char* message) {
    if (!ok) {
        std::fprintf(stderr, "Failed: %s\n", message);
        std::exit(1);
    }
}

using Parts = std::map<std::string, void*>;

static void collect(IEngine* engine, void* part, Parts& parts) {
    FEngineName name = {};
    engine->GetInstanceName(&name, part);
    check(name.Text && parts.emplace(name.Text, part).second, "part");
    void* child = G_InvalidEngineHandle;
    while ((child = engine->GetRelatedInstance(part, 1, child)) != G_InvalidEngineHandle)
        collect(engine, child, parts);
}


struct HP {unsigned type; float position[3],orientation[9],axis[3],min,max;};
static_assert(sizeof(HP)==0x48);

static void turn(IEngine* engine, void* root, void* key, int input) {
    const float rad = 3.14159265f/180.f;
    float angle = input*rad, readback[7] = {};
    check(engine->SetJointParams(key, 0, &angle) != 0, "write Rev");
    engine->UpdateInstance(root, 0, nullptr);
    check(engine->GetJointParams(key, 0, readback) != 0, "read Rev");
    float expect = (input < -90 ? -90 : (input > 90 ? 90 : input))*rad;
    check(std::fabs(readback[0]-expect)<.00001f, "Rev stops");
    auto p = engine->GetInstancePosition(key);
    auto r = engine->GetInstanceOrientation(key);
    for (int i=0; i<3; ++i) check(std::fabs(p[i])<.00001f, "shaft translated");
    float c = std::cos(expect), s = std::sin(expect);
    float matrix[] = {c,-s,0,s,c,0,0,0,1};
    for (int i=0; i<9; ++i) check(std::fabs(r[i]-matrix[i])<.00001f,"shaft rotation");
}

int main(int argc, char** argv) {
    SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX);
    check(argc == 4, "DACOM config and CMP file required");
    DALib::Dacom = DACOM_Acquire();
    check(DALib::Dacom->SetINIConfig(argv[1], 0) >= 0, "DACOM config");
    DALib::OpenData(".");
    struct Desc { unsigned long size; const char* name; } desc = {8, "Engine"};
    IEngine* engine = nullptr;
    check(DALib::Dacom->CreateInstance((AGGDESC*)&desc, (void**)&engine) >= 0, "Engine");
    check(engine->LoadEngineComponents(nullptr) >= 0, "components");
    engine->SetFilesystem(DALib::Data);
    IFileSystem* fs = nullptr;
    check(engine->CreateFileSystem(argv[2], (void**)&fs, nullptr) >= 0 && fs, "CMP filesystem");
    FEngineName model = {argv[2], DACOM_CRC::GetCRC32(argv[2])};
    void* archetype = engine->CreateArchetypeHandle(&model, fs);
    check(archetype && archetype != G_InvalidEngineHandle, "archetype");
    void* root = engine->CreateInstance(archetype, nullptr);
    check(root && root != G_InvalidEngineHandle, "instance");
    engine->UpdateInstance(root, 0, nullptr);
    Parts parts;
    collect(engine, root, parts);
    IHardpoint* hps = nullptr;
    check(engine->QueryInterface(Iids::Hardpoint,(void**)&hps)>=0,"Hardpoint");
    std::ifstream input(argv[3]);
    unsigned count = 0, n = 0;
    input >> count >> n;
    check(count && n==parts.size(), "parts");
    for (unsigned i=0; i<count; ++i) {
        std::string owner,name;
        input >> owner >> name;
        FHardpointKey id = {name.c_str(),DACOM_CRC::GetCRC32(name.c_str())};
        HP hp = {};
        auto part = engine->GetInstanceArchetype(parts.at(owner));
        check(hps->GetHardpoint(part,&id,&hp)!=0,name.c_str());
        float expected;
        for (auto v:hp.position) {
            input >> expected;
            check(input && std::fabs(v-expected)<.00002f,"HP position");
        }
        for (auto v:hp.orientation) {
            input >> expected;
            check(input && std::fabs(v-expected)<.000002f,"HP orientation");
        }
        std::printf("PASS %s/%s\n",owner.c_str(),name.c_str());
    }
    if (parts.size()==2) {
        auto key = parts.at("Key");
        check(std::fabs(engine->GetInstanceOrientation(key)[0]-1)<.00001f,"rest");
        for (int i=-105; i<=105; ++i) turn(engine,root,key,i);
        for (int i=105; i>=-105; --i) turn(engine,root,key,i);
        std::puts("PASS 422 samples: Rev +Z, stops -90 and 90, no translation");
    }
    engine->DestroyInstance(root);
    engine->ReleaseHandle(archetype);
    return 0;
}
