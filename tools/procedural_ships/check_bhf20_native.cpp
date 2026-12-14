#include "dacom.h"
#include "dacom_iids.h"
#include "engine/engbase.h"
#include "dalib_core.h"
#include "readfile.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <cstdarg>
#include <initializer_list>
namespace DALib { DALIB_API extern ICOManager* Dacom; DALIB_API extern IFileSystem* Data; }
static void __cdecl logDump(int,const char* fmt,...){va_list a;va_start(a,fmt);std::vfprintf(stderr,fmt,a);va_end(a);}
static void need(bool ok,const char* msg){if(!ok){std::fprintf(stderr,"FAIL %s\n",msg);std::exit(1);}}

static void __cdecl point(const char* name,void* context){
    std::printf("HP %s %s\n",static_cast<const char*>(context),name);
}

static void inspect(IEngine* e,IHardpoint* hp,void* part,const char* label){
    std::printf("PART %s\n",label);
    void* arch=e->GetInstanceArchetype(part);
    need(hp->EnumerateHardpoints(point,arch,const_cast<char*>(label))>=0,"enumeration");
    void* child=G_InvalidEngineHandle;
    while((child=e->GetRelatedInstance(part,1,child))!=G_InvalidEngineHandle){
        FEngineName n={};
        e->GetInstanceName(&n,child);
        need(n.Text!=nullptr,"part name");
        inspect(e,hp,child,n.Text);
    }
}

static void sample(IEngine* e,void* root,int frame){
    void* child=G_InvalidEngineHandle;
    while((child=e->GetRelatedInstance(root,1,child))!=G_InvalidEngineHandle){
        FEngineName n={};
        e->GetInstanceName(&n,child);
        float* m=e->GetInstanceTransform(child);
        need(m!=nullptr,"transform");
        std::printf("POSE %d %s",frame,n.Text);
        for(int i=0;i<12;++i){
            need(std::isfinite(m[i]),"finite transform");
            std::printf(" %.9g",m[i]);
        }
        std::puts("");
        sample(e,child,frame);
    }
}

int main(int argc,char**argv){
    setvbuf(stdout,nullptr,_IONBF,0);SetErrorMode(SEM_FAILCRITICALERRORS|SEM_NOGPFAULTERRORBOX);
    need(argc==4,"ini, CMP, review or animated");FDUMP=logDump;
    DALib::Dacom=DACOM_Acquire();need(DALib::Dacom->SetINIConfig(argv[1],0)>=0,"DACOM init");
    char loaded[MAX_PATH]={};GetModuleFileNameA(GetModuleHandleA("EngBase.dll"),loaded,MAX_PATH);
    std::printf("ENGBASE %s\n",loaded);
    DALib::OpenData(".");need(DALib::Data!=nullptr,"filesystem");
    struct Desc{unsigned long size;const char* name;}desc={8,"Engine"};IEngine* e=nullptr;
    need(DALib::Dacom->CreateInstance((AGGDESC*)&desc,(void**)&e)>=0,"Engine");
    need(e->LoadEngineComponents(nullptr)>=0,"components");IAnimation2* a=nullptr;
    need(e->QueryInterface(Iids::Animation2,(void**)&a)>=0,"Animation");e->SetFilesystem(DALib::Data);
    IFileSystem* fs=nullptr;need(e->CreateFileSystem(argv[2],(void**)&fs,nullptr)>=0&&fs,"CMP filesystem");
    FEngineName name={argv[2],DACOM_CRC::GetCRC32(argv[2])};void* arch=e->CreateArchetypeHandle(&name,fs);
    need(arch&&arch!=G_InvalidEngineHandle,"archetype");
    IHardpoint* hp=nullptr;
    need(e->QueryInterface(Iids::Hardpoint,(void**)&hp)>=0,"Hardpoint");
    void* script=nullptr;
    if(!std::strcmp(argv[3],"animated")){
        fs->OpenNode("\\");
        script=a->OpenScript(fs);
        need(script&&script!=G_InvalidEngineHandle,"script");
    }
    void* root=e->CreateInstance(arch,nullptr);
    need(root&&root!=G_InvalidEngineHandle,"instance");
    inspect(e,hp,root,"Root");
    e->UpdateInstance(root,0,nullptr);
    std::puts("ACTION rest");
    sample(e,root,0);
    if(script){
        for(auto action:{"Sc_launch extend","Sc_open baydoor","Sc_extend wing"}){
            auto playback=a->PlayScript(script,root,action,nullptr,nullptr);
            need(playback!=~0ul,"playback");
            float duration=a->GetScriptDuration(AsOpaqueDword(playback));
            need(duration>0&&duration<10,"duration");
            std::printf("ACTION %s\n",action);
            a->EvalPlayback(playback,0,0,1,nullptr,AsOpaqueDword(1.f),AsOpaqueDword(1.f),nullptr);
            int steps=int(duration*24+.5f);
            for(int frame=0;frame<=steps;++frame){
                a->MixerWalk((unsigned long)root,frame?duration/steps:0);
                e->UpdateInstance(root,0,nullptr);
                sample(e,root,frame);
            }
            a->DestroyScript(AsOpaqueDword(playback));
        }
        a->CloseScript(script);
    }
    e->DestroyInstance(root);
    e->ReleaseHandle(arch);
    return 0;
}
