// Offline native CMP/HP loading. Does not launch Freelancer or create a window.
#include "dacom.h"
#include "dacom_iids.h"
#include "engine/engbase.h"
#include "dalib_core.h"
#include "readfile.h"
#include "render/rendcomp.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <fstream>
#include <string>
#include <map>
#include <array>
namespace DALib { DALIB_API extern ICOManager* Dacom; DALIB_API extern IFileSystem* Data; }
static void need(bool ok,const char* text) {
    if(!ok){std::fprintf(stderr,"FAIL %s\n",text);std::exit(1);}
}
static void collect(IEngine* engine,void* instance,std::map<std::string,void*>& parts) {
    FEngineName name={};engine->GetInstanceName(&name,instance);
    need(name.Text && parts.emplace(name.Text,instance).second,"unique native part");
    void* child=G_InvalidEngineHandle;
    while((child=engine->GetRelatedInstance(instance,1,child))!=G_InvalidEngineHandle)
        collect(engine,child,parts);
}
struct HP {unsigned type;float position[3],orientation[9],axis[3],min,max;};
static_assert(sizeof(HP)==0x48,"native hardpoint layout");
static void checkDock(IEngine* engine,IAnimation2* anim,void* script,void* archetype,int dock,float travel) {
    void* root=engine->CreateInstance(archetype,nullptr);
    engine->UpdateInstance(root,0,nullptr);
    std::map<std::string,void*> parts;collect(engine,root,parts);
    std::map<std::string,std::array<float,3>> initial;
    for(auto& row:parts) {
        float* p=engine->GetInstancePosition(row.second);
        initial[row.first]={p[0],p[1],p[2]};
    }
    std::string clip="Sc_open dock"+std::to_string(dock);
    auto playback=anim->PlayScript(script,root,clip.c_str(),nullptr,nullptr);
    need(playback!=~0ul,"dock script bound");
    float duration=anim->GetScriptDuration(AsOpaqueDword(playback));
    need(std::fabs(duration-80.f/24)<.001f,"dock duration");
    anim->EvalPlayback(playback,0,0,1,nullptr,AsOpaqueDword(1.f),AsOpaqueDword(1.f),nullptr);
    auto verify=[&](float fraction) {
        for(auto& row:parts) {
            bool selected=row.first.find(dock==1?"dock_front_":"dock_rear_")==0;
            float delta=selected?travel*fraction*(row.first.find("left")!=std::string::npos?-1:1):0;
            float* p=engine->GetInstancePosition(row.second);
            if(selected)std::printf("DOCK POSE %s fraction %.3f x %.5f expected %.5f\n",row.first.c_str(),fraction,p[0],initial[row.first][0]+delta);
            need(std::fabs(p[0]-initial[row.first][0]-delta)<.003f,"exact independent lateral travel");
            for(int k=1;k<3;++k)need(std::fabs(p[k]-initial[row.first][k])<.00002f,"no vertical/depth drift");
            float* rotation=engine->GetInstanceOrientation(row.second);
            for(int k=0;k<9;++k)need(std::fabs(rotation[k]-(k%4==0?1.f:0.f))<.00002f,"no door rotation");
        }
    };
    anim->MixerWalk((unsigned long)root,0);engine->UpdateInstance(root,0,nullptr);verify(0);
    for(int frame=1;frame<=200;++frame) {
        anim->MixerWalk((unsigned long)root,1.f/60);engine->UpdateInstance(root,0,nullptr);
        if(frame==100)verify(.5f);
    }
    verify(1);
    anim->EvalPlayback(playback,1,-2,1,nullptr,AsOpaqueDword(1.f),AsOpaqueDword(1.f),nullptr);
    for(int frame=0;frame<200;++frame) {
        anim->MixerWalk((unsigned long)root,1.f/60);engine->UpdateInstance(root,0,nullptr);
    }
    verify(0);
    std::printf("PASS DOCK %d: closed, half, open, reverse to closed; other entrance static\n",dock);
    anim->DestroyScript(AsOpaqueDword(playback));engine->DestroyInstance(root);
}
int main(int argc,char** argv) {
    setvbuf(stdout,nullptr,_IONBF,0);
    SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
    need(argc>=4&&argc<=6,"DACOM config, CMP, expected poses, optional docks and travel");
    DALib::Dacom=DACOM_Acquire();
    need(DALib::Dacom->SetINIConfig(argv[1],0)>=0,"DACOM config");
    DALib::OpenData(".");need(DALib::Data!=nullptr,"filesystem");
    struct Desc{unsigned long size;const char* name;}desc={8,"Engine"};IEngine* engine=nullptr;
    need(DALib::Dacom->CreateInstance((AGGDESC*)&desc,(void**)&engine)>=0,"Engine");
    need(engine->LoadEngineComponents(nullptr)>=0,"components");
    IHardpoint* hardpoints=nullptr;
    need(engine->QueryInterface(Iids::Hardpoint,(void**)&hardpoints)>=0,"Hardpoint");
    engine->SetFilesystem(DALib::Data);IFileSystem* fs=nullptr;
    need(engine->CreateFileSystem(argv[2],(void**)&fs,nullptr)>=0 && fs,"CMP filesystem");
    struct LibDesc {unsigned size;const char* name;void* outer;void* inner;const char* value;};
    LibDesc libDesc={20,"VMeshLibrary",nullptr,nullptr,nullptr};
    IDAComponent* libraryObject=nullptr;IVMeshLibrary* library=nullptr;
    if(DALib::Dacom->CreateInstance((AGGDESC*)&libDesc,(void**)&libraryObject)>=0) {
        need(libraryObject->QueryInterface(Iids::VMeshLibrary,(void**)&library)>=0,"VMeshLibrary interface");
        need(library->Load(fs,-1)!=nullptr,"wire backing resources loaded");
        fs->OpenNode("\\");
    }
    FEngineName model={argv[2],DACOM_CRC::GetCRC32(argv[2])};
    void* archetype=engine->CreateArchetypeHandle(&model,fs);
    need(archetype && archetype!=G_InvalidEngineHandle,"CMP archetype");
    void* root=engine->CreateInstance(archetype,nullptr);
    need(root && root!=G_InvalidEngineHandle,"CMP instance");
    engine->UpdateInstance(root,0,nullptr);
    std::map<std::string,void*> parts;collect(engine,root,parts);
    std::ifstream input(argv[3]);unsigned count=0;input>>count;need(parts.size()==count,"expected native parts");
    for(unsigned i=0;i<count;++i) {
        std::string name;float expected[3];input>>name>>expected[0]>>expected[1]>>expected[2];
        need(parts.count(name)!=0,name.c_str());
        float* p=engine->GetInstancePosition(parts[name]);
        std::printf("POSE %s %.4f %.4f %.4f expected %.4f %.4f %.4f\n",name.c_str(),p[0],p[1],p[2],expected[0],expected[1],expected[2]);
        for(int k=0;k<3;++k)need(std::fabs(p[k]-expected[k])<.00002f,"native component origin");
        std::printf("PASS PART %s\n",name.c_str());
    }
    void* hpArch=engine->GetInstanceArchetype(root);
    input>>count;need(count>0,"expected hardpoints");
    for(unsigned i=0;i<count;++i) {
        std::string name;float position[3],orientation[9];input>>name;
        for(float& value:position)input>>value;
        for(float& value:orientation)input>>value;
        FHardpointKey key={name.c_str(),DACOM_CRC::GetCRC32(name.c_str())};HP hp={};
        need(hardpoints->GetHardpoint(hpArch,&key,&hp)!=0,name.c_str());
        for(int k=0;k<3;++k)need(std::fabs(hp.position[k]-position[k])<.00002f,"native HP position");
        for(int k=0;k<9;++k)need(std::fabs(hp.orientation[k]-orientation[k])<.000002f,"native HP orientation");
        std::printf("PASS HP %s %.4f %.4f %.4f\n",name.c_str(),hp.position[0],hp.position[1],hp.position[2]);
    }
    need(!input.fail(),"expected file parsed");
    unsigned wires=0;input>>wires;
    for(unsigned i=0;i<wires;++i) {
        std::string name;unsigned edges;input>>name>>edges;
        IVMeshWire* wire=nullptr;
        // Query the archetype directly: standalone loading has no RenderManager
        // global instance, while the returned IVMeshWire is the same HUD data.
        void* partArch=engine->GetInstanceArchetype(parts.at(name));
        need(engine->QueryEngineComponent((int)partArch,(void*)Iids::VMeshWire,(void**)&wire)>=0 && wire,"native wire interface");
        engine->ReleaseHandle(partArch);
        auto* wd=(FVwireDataHeader*)wire->GetWireData();
        auto* md=(FVmeshDataHeader*)wire->GetMeshData();
        need(wd&&md,"native wire and backing mesh visible");
        need(wd->Count==edges*2 && md->Fvf==0x112,"wire edge count and vertex format");
        auto* ids=(unsigned short*)(wd+1);
        auto* vertices=(float*)((char*)(md+1)+md->FaceGroups*12+md->Indices*2);
        for(unsigned j=0;j<wd->Count;++j) {
            unsigned index=wd->IbBias+ids[j];need(index<md->Vertices,"native wire index bounds");
            for(int k=0;k<3;++k)need(std::isfinite(vertices[index*8+k]),"finite HUD coordinates");
        }
        std::printf("PASS WIRE %s: %u edges through IVMeshWire, backing vertices resolved\n",name.c_str(),edges);
        wire->Release();
    }
    engine->ReleaseHandle(hpArch);engine->DestroyInstance(root);
    if(argc>=5) {
        IAnimation2* anim=nullptr;
        need(engine->QueryInterface(Iids::Animation2,(void**)&anim)>=0,"Animation2");
        fs->OpenNode("\\");void* script=anim->OpenScript(fs);
        need(script&&script!=G_InvalidEngineHandle,"native dock scripts");
        float travel=argc==6?(float)std::atof(argv[5]):13.f;
        checkDock(engine,anim,script,archetype,1,travel);checkDock(engine,anim,script,archetype,2,travel);
        anim->CloseScript(script);
    }
    engine->ReleaseHandle(archetype);
    std::puts("PASS native CMP and all expected hardpoints");return 0;
}
